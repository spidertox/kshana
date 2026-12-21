#!/usr/bin/env python3
"""v8.28 tests: pure-KSHANA kmatrix vs numpy-free oracle."""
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


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            prog.write_text(
                f'&"{ROOT}/stdlib/kmatrix.ksh"\n'
                "a:aaf:=[[2.0,1.0,3.0],[0.0,4.0,5.0],[1.0,0.0,6.0]]\n"
                # A * A^-1 == I (within fp), det known: compute below
                "p:=kmmul(a,kminv(a))\n"
                "ok:=true\n"
                "@i:0..2{@j:0..2{want:=0.0;?i==j{want:=1.0};"
                "?abs(p[i][j]-want)>1e-9{ok:=false}}}\n"
                "!ok,kmdet(a)\n")
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            # det by hand: 2*(24-0) -1*(0-5) +3*(0-4) = 48+5-12=41
            check(f"{label} kmatrix inv identity + det",
                  r.stdout.strip() == "true 41",
                  f"out={r.stdout!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v828.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v828 example",
              "det: -2 inv: [[-2, 1], [1.5, -0.5]]" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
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
