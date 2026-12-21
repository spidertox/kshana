#!/usr/bin/env python3
"""v8.0 tests: bigint limb division (Knuth D) + Karatsuba mul,
fuzzed against Python bigint (seeded), large-digit identity,
timing sanity. Both compilers (KSHANA_BIN = self binary)."""
import json
import os
import random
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


def trunc_divmod(a, b):
    q = abs(a) // abs(b)
    if (a < 0) != (b < 0):
        q = -q
    return q, a - q * b


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    random.seed(42)
    cases = []
    for _ in range(60):
        da = random.choice([1, 2, 9, 10, 18, 50, 100, 300])
        db = random.choice([1, 2, 9, 10, 18, 50, 100])
        a = random.randint(0, 10 ** da - 1)
        b = random.randint(1, 10 ** db - 1)
        if random.random() < 0.3:
            a = -a
        if random.random() < 0.3:
            b = -b
        cases.append((a, b))
    cases += [(0, 5), (5, 1), (-5, 1), (10 ** 50, 10 ** 25 - 1),
              (999999999999999999, 999999999),
              (10 ** 100 - 1, 10 ** 50 - 1),
              (123456789 * 10 ** 40, 987654321)]
    with tempfile.TemporaryDirectory() as td:
        rel = os.path.relpath(ROOT / "stdlib", td)
        lines = [f'&"{rel}/kbig.ksh"']
        exp = []
        for a, b in cases:
            lines.append(f'!kbdiv("{a}","{b}"),kbmod("{a}","{b}"),'
                         f'kbmul("{a}","{b}")')
            q, r = trunc_divmod(a, b)
            exp.append(f"{q} {r} {a * b}")
        f = Path(td) / "fuzz.ksh"
        f.write_text("\n".join(lines) + "\n")
        big = Path(td) / "big.ksh"
        big.write_text(
            f'&"{rel}/kbig.ksh"\n'
            'a:=rpt("123456789",3000)\n'
            'b:=rpt("987654321",1500)\n'
            't0:=clock()\nq:=kbdiv(a,b)\n'
            '!"div",|q|,clock()-t0<2\n'
            't0:=clock()\nm:=kbmul(a,a)\n'
            '!"mul",|m|,clock()-t0<2\n'
            '!kbadd(kbmul(q,b),kbmod(a,b))==a\n')
        for label, cmd in cmds:
            r = subprocess.run(cmd + ["run", str(f)], capture_output=True,
                               text=True, cwd=td, timeout=300)
            check(f"{label} bigint fuzz vs python ({len(cases)} cases)",
                  r.returncode == 0
                  and r.stdout.strip().splitlines() == exp,
                  f"rc={r.returncode} err={r.stderr[:200]}")
            r = subprocess.run(cmd + ["run", str(big)], capture_output=True,
                               text=True, cwd=td, timeout=300)
            check(f"{label} bigint 27000-digit div/mul fast + identity",
                  "div 13500 true" in r.stdout
                  and "mul 53999 true" in r.stdout
                  and r.stdout.rstrip().endswith("true"),
                  f"rc={r.returncode} out={r.stdout!r} err={r.stderr[:200]}")
            msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                              "method": "initialize", "params": {}})
            inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
            r = subprocess.run(cmd + ["lsp"], input=inp,
                               capture_output=True, text=True, timeout=60)
            check(f"{label} lsp initialize v8.48.0",
                  '"version":"8.48.0"' in r.stdout.replace(" ", ""),
                  f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
