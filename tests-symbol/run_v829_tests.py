#!/usr/bin/env python3
"""v8.29 tests: pure-KSHANA kvec vector math."""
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


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            prog.write_text(
                f'&"{ROOT}/stdlib/kvec.ksh"\n'
                "s:=kvsoftmax([1.0,2.0,3.0])\n"
                "!s[0],s[1],s[2],kvnorm(kvunit([3.0,4.0]))\n")
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            ex = [math.exp(v) for v in (1, 2, 3)]
            exp = [e / sum(ex) for e in ex] + [1.0]
            got = [float(v) for v in r.stdout.split()]
            check(f"{label} kvec softmax+unit vs math",
                  len(got) == 4
                  and all(abs(g - e) < 1e-9 for g, e in zip(got, exp)),
                  f"got={got} exp={exp} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v829.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v829 example", "cos: 0" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.42.0",
              '"version":"8.42.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
