#!/usr/bin/env python3
"""Benchmark regression gate (v7.5).

Builds each bench/*.ksh once, verifies its output, times the native
binary (min of N runs), and compares against bench/baseline.json
thresholds. Exit 1 if any benchmark exceeds
max(baseline_ms * ratio, baseline_ms + slack_ms) -- the slack keeps
sub-10ms benchmarks from flapping on shared CI runners, the ratio
catches real algorithmic regressions (the builder bench going back
to O(N^2) would be ~1000x, not 2.5x).

Usage:
  python3 bench/regression.py [--runs 3] [--only fib35,sort]
                              [--json] [--update] [--cc gcc]
--update rewrites baseline.json from this machine's numbers; only do
that deliberately (new baseline = accepting the new speed), and say
so in the commit message. Baselines are machine-class specific:
re-measure when the CI runner class changes.
"""
import argparse
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "bench"
BASELINE = BENCH / "baseline.json"
EXPECTED = {
    "fib35": "9227465",
    "sort": "6159 500126379 999999802 866785317",
    "json": "640000",
    "string": "98889 2000000",
    "builder": "100000",
    "sortcmp": "200000 1 99860",
    "loop": "5000000050000000",
}
DEFAULT_RATIO = 2.5
DEFAULT_SLACK_MS = 50.0


def timed(cmd, runs):
    best, out = None, ""
    for _ in range(runs):
        start = time.perf_counter()
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        ms = (time.perf_counter() - start) * 1000
        if r.returncode != 0:
            raise RuntimeError(f"{cmd} failed: {r.stderr[-500:]}")
        out = r.stdout.strip()
        best = ms if best is None else min(best, ms)
    return best, out


def measure(names, runs, cc):
    results = {}
    with tempfile.TemporaryDirectory() as td:
        for name in names:
            binary = Path(td) / name
            build = [sys.executable, str(ROOT / "bootstrap" / "compiler.py"),
                     "build", str(BENCH / f"{name}.ksh"),
                     "-o", str(binary), "--no-cache"]
            if cc:
                build += ["--cc", cc]
            r = subprocess.run(build, capture_output=True, text=True,
                               timeout=300)
            if r.returncode != 0:
                raise RuntimeError(f"build {name} failed: {r.stderr[-500:]}")
            best, out = timed([str(binary)], runs)
            if out != EXPECTED[name]:
                raise RuntimeError(
                    f"{name}: output {out!r} != expected {EXPECTED[name]!r}")
            results[name] = round(best, 2)
    # Compiler speed: check the whole self-hosted CLI (analyzer path).
    kbin = ROOT / "kshana-bin"
    if kbin.is_file():
        best, _ = timed([str(kbin), "check", str(ROOT / "self" / "cli.ksh")],
                        runs)
        results["check_cli"] = round(best, 2)
    return results


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--only", default="")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--update", action="store_true",
                    help="rewrite baseline.json from measured numbers")
    ap.add_argument("--cc", default=None)
    args = ap.parse_args()
    names = [n.strip() for n in args.only.split(",") if n.strip()] \
        or list(EXPECTED)
    bad = [n for n in names if n not in EXPECTED]
    if bad:
        print(f"unknown benchmark(s): {bad}", file=sys.stderr)
        return 2
    try:
        results = measure(names, args.runs, args.cc)
    except RuntimeError as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1
    if args.update:
        data = {"ratio": DEFAULT_RATIO, "slack_ms": DEFAULT_SLACK_MS,
                "baseline_ms": results}
        BASELINE.write_text(json.dumps(data, indent=2) + "\n")
        print(f"baseline updated: {results}")
        return 0
    if not BASELINE.is_file():
        print("bench/baseline.json missing; run with --update first",
              file=sys.stderr)
        return 2
    data = json.loads(BASELINE.read_text())
    ratio = data.get("ratio", DEFAULT_RATIO)
    slack = data.get("slack_ms", DEFAULT_SLACK_MS)
    base = data.get("baseline_ms", {})
    rows, failed = [], 0
    for name, ms in results.items():
        b = base.get(name)
        if b is None:
            rows.append((name, ms, None, None, "no-baseline"))
            continue
        limit = max(b * ratio, b + slack)
        ok = ms <= limit
        failed += not ok
        rows.append((name, ms, b, round(limit, 2),
                     "ok" if ok else "REGRESSION"))
    if args.json:
        print(json.dumps({"ok": failed == 0, "results": [
            {"name": n, "ms": ms, "baseline_ms": b, "limit_ms": lim,
             "status": st} for n, ms, b, lim, st in rows]}))
    else:
        for name, ms, b, lim, st in rows:
            print(f"{st:12s} {name:10s} {ms:9.2f} ms"
                  + (f"  baseline {b} ms  limit {lim} ms" if b else ""))
        print(f"bench regression: {'FAIL' if failed else 'ok'} "
              f"({len(rows)} benchmarks, ratio {ratio}x + {slack} ms slack)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
