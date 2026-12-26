#!/usr/bin/env python3
"""v8.31 tests: pure-KSHANA kexpr vs Python eval oracle."""
import json
import math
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


EXPRS = ["1+2*3", "(1+2)*3", "2**10", "10/4", "10%3",
         "x*x+y*y", "sqrt(16)+abs(-2)", "max(1,min(9,5))",
         "-3+ +5", "1.5*4+0.5"]


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            lines = "\n".join(
                f'!kxeval({json.dumps(e)},v)' for e in EXPRS)
            prog.write_text(
                f'&"{ROOT}/stdlib/kexpr.ksh"\n'
                'v:mf:={"x":3.0,"y":4.0}\n' + lines + "\n")
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            env = {"x": 3.0, "y": 4.0, "sqrt": math.sqrt,
                   "abs": abs, "min": min, "max": max}
            exp = [eval(e.replace("**", "**"), {}, env) for e in EXPRS]
            got = [float(x) for x in r.stdout.split()]
            check(f"{label} kexpr vs eval oracle",
                  len(got) == len(exp)
                  and all(abs(g - e) < 1e-9 for g, e in zip(got, exp)),
                  f"got={got} exp={exp} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v831.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v831 example", "total: 1766.46" in r.stdout,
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
