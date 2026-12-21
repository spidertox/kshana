#!/usr/bin/env python3
"""v8.16 tests: pure-KSHANA ktable ASCII/markdown tables."""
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
                f'&"{ROOT}/stdlib/ktable.ksh"\n'
                'h:as:=["id","name"]\n'
                'rows:aas:=[["1","ram"],["22","shyam"],["333"]]\n'
                "!ktrender(h,rows)\n!ktmd(h,rows)\n")
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            exp = ("+-----+-------+\n| id  | name  |\n+-----+-------+\n"
                   "| 1   | ram   |\n| 22  | shyam |\n| 333 |       |\n"
                   "+-----+-------+\n"
                   "| id  | name  |\n| --- | ----- |\n"
                   "| 1   | ram   |\n| 22  | shyam |\n| 333 |       |\n")
            check(f"{label} ktable exact render", r.stdout == exp,
                  f"out={r.stdout!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v816.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v816 example",
              "| kshana | fast  |" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.33.0",
              '"version":"8.33.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
