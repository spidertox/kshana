#!/usr/bin/env python3
"""v8.34 tests: pure-KSHANA kbloom Bloom filter."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = [sys.executable, str(ROOT / "bootstrap" / "compiler.py")]
BIN = os.environ.get("KSHANA_BIN", "")
passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    print(f"{'PASS' if cond else 'FAIL'} {name}"
          + (f" {detail}" if not cond else ""))
    passed, failed = passed + bool(cond), failed + (not cond)


def oracle():
    M = (1 << 64) - 1

    def s64(v):
        v &= M
        return v - (1 << 64) if v >> 63 else v

    def h1(x):
        h = 2166136261
        for c in x.encode():
            h = s64(h * 16777619 + c)
        return h

    def h2(x):
        h = 5381
        for c in x.encode():
            h = s64(h * 33 + c)
        return s64(h + 1) if h % 2 == 0 else h

    bits = [0] * 1024

    def pos(x, i):
        return s64(h1(x) + i * h2(x)) % 1024

    for i in range(200):
        for j in range(7):
            bits[pos(f"item{i}", j)] = 1
    miss = sum(0 if all(bits[pos(f"item{i}", j)] for j in range(7))
               else 1 for i in range(200))
    fp = sum(1 if all(bits[pos(f"probe{i}", j)] for j in range(7))
             else 0 for i in range(1000))
    return f"{miss} {fp} 200\n"


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            prog.write_text(
                f'&"{ROOT}/stdlib/kbloom.ksh"\n'
                "b:=kblnew(1024,7)\n"
                '@i:0..199{b.add("item"+ts(i))}\n'
                "miss:=0\n"
                '@i:0..199{?!b.has("item"+ts(i)){miss+=1}}\n'
                "fp:=0\n"
                '@i:0..999{?b.has("probe"+ts(i)){fp+=1}}\n'
                "!miss,fp,b.count()\n")
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            check(f"{label} kbloom vs python hash oracle",
                  r.stdout == oracle(),
                  f"out={r.stdout!r} exp={oracle()!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v834.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v834 example",
              "user42 seen: true" in r.stdout
              and "count: 1000" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.65.0",
              '"version":"8.65.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
