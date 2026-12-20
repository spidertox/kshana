#!/usr/bin/env python3
"""KSHANA public benchmark suite.

Builds each bench/*.ksh once (native binary via the C backend), verifies
its output, then times the binary (min + median of N runs). Where a
direct Python equivalent exists it is timed too. Prints a Markdown table.

Usage: python3 bench/run_bench.py [--runs 5] [--cc gcc|clang]
Honest notes: numbers include process startup (~1-3 ms); fib/loop are
affected by the always-on stack-trace frame pointers; sort/thread have
no Python equivalent here (different RNG / GIL), so no ratio is shown.
"""
import argparse
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "bench"

EXPECTED = {
    "fib35": "9227465",
    "sort": "6159 500126379 999999802 866785317",
    "json": "640000",
    "string": "98889 2000000",
    "thread": "1989994892",
    "loop": "5000000050000000",
    "builder": "100000",
    "sortcmp": "200000 1 99860",
}
DESCR = {
    "fib35": "fib(35) recursion",
    "sort": "sort 200k ints + checksum",
    "json": "20k x jget/jkeys on one doc",
    "string": "join 10k parts, 100x split+count",
    "thread": "8 threads x sum loop (spn/join)",
    "loop": "sum 1..100,000,000 loop",
    "builder": "100k owned s+=x concats (string builder)",
    "sortcmp": "sortcmp 200k reversed ints (merge sort)",
}
PY_EQUIV = {
    "fib35": "def fib(n):\n    return n if n < 2 else fib(n-1)+fib(n-2)\nprint(fib(35))",
    # jget/jkeys re-parse the document per call, so the Python equivalent
    # also json.loads() inside the loop (3 parses per iteration).
    "json": ("import json\n"
             "src='{\\\"age\\\":21,\\\"addr\\\":{\\\"city\\\":\\\"Patna\\\"},\\\"name\\\":\\\"k\\\","
             "\\\"score\\\":9.5,\\\"tags\\\":[\\\"ai\\\",\\\"code\\\"],\\\"ok\\\":true}'\n"
             "t=0\nfor _ in range(20000):\n"
             "    t+=json.loads(src)['age']\n"
             "    t+=len(json.loads(src)['addr']['city'])\n"
             "    t+=len(json.loads(src))\nprint(t)"),
    "string": ("parts=['item-%d'%k for k in range(10000)]\ns=','.join(parts)\nt=0\n"
               "for _ in range(100):\n    t+=len(s.split(',')); t+=s.count('item-')\n"
               "print(len(s),t)"),
    "loop": "total=0\nfor i in range(1,100000001):\n    total+=i\nprint(total)",
    "builder": "s=''\nfor k in range(100000):\n    s+='x'\nprint(len(s))",
}


def timed(cmd, runs):
    times, out = [], ""
    for _ in range(runs):
        start = time.perf_counter()
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        times.append((time.perf_counter() - start) * 1000)
        out = r.stdout.strip()
        assert r.returncode == 0, (cmd, r.stderr)
    return min(times), statistics.median(times), out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--cc", default=None)
    ap.add_argument("--python-runs", type=int, default=1)
    args = ap.parse_args()
    rows = []
    with tempfile.TemporaryDirectory() as td:
        for name in ["fib35", "sort", "json", "string", "builder", "sortcmp", "thread", "loop"]:
            binary = Path(td) / name
            build_cmd = [sys.executable, str(ROOT / "bootstrap" / "compiler.py"),
                         "build", str(BENCH / f"{name}.ksh"),
                         "-o", str(binary), "--no-cache"]
            if args.cc:
                build_cmd += ["--cc", args.cc]
            start = time.perf_counter()
            r = subprocess.run(build_cmd, capture_output=True, text=True)
            compile_ms = (time.perf_counter() - start) * 1000
            assert r.returncode == 0, r.stderr
            best, med, out = timed([str(binary)], args.runs)
            ok = out == EXPECTED[name]
            assert ok, f"{name}: output {out!r} != expected {EXPECTED[name]!r}"
            py_best = None
            if name in PY_EQUIV:
                py_best, _, py_out = timed(
                    [sys.executable, "-c", PY_EQUIV[name]], args.python_runs)
            rows.append((name, DESCR[name], compile_ms, best, med, py_best))
    print("| benchmark | workload | compile (ms) | kshana best (ms) | "
          "kshana median (ms) | python best (ms) | speedup |")
    print("|---|---|---:|---:|---:|---:|---:|")
    for name, descr, compile_ms, best, med, py_best in rows:
        py = f"{py_best:,.0f}" if py_best else "—"
        ratio = (f"{py_best / best:,.0f}x" if py_best / best >= 10 else f"{py_best / best:.2f}x") if py_best else "—"
        print(f"| {name} | {descr} | {compile_ms:,.0f} | {best:,.1f} | "
              f"{med:,.1f} | {py} | {ratio} |")
    # --fast fib35: approximate traces, inline/tail-call (v6.6)
    with tempfile.TemporaryDirectory() as td:
        binary = Path(td) / "fib35-fast"
        build_cmd = [sys.executable, str(ROOT / "bootstrap" / "compiler.py"),
                     "--fast", "build", str(BENCH / "fib35.ksh"),
                     "-o", str(binary), "--no-cache"]
        if args.cc:
            build_cmd += ["--cc", args.cc]
        r = subprocess.run(build_cmd, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        best, med, out = timed([str(binary)], args.runs)
        assert out == EXPECTED["fib35"], out
        print(f"| fib35 --fast | fib(35), approximate trace | — | "
              f"{best:,.1f} | {med:,.1f} | — | — |")
    print()
    print("Notes: min/median of "
          f"{args.runs} runs, includes process startup. Python equivalents "
          "are the same algorithm in plain CPython (loop = for-loop, not "
          "sum(range())); gcc may closed-form the loop, so loop is not a "
          "per-iteration cost. sort/thread: no Python column (RNG/GIL differ).")


if __name__ == "__main__":
    main()
