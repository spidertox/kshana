#!/usr/bin/env python3
"""v8.22 tests: pure-KSHANA kcolor ANSI colors."""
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
                f'&"{ROOT}/stdlib/kcolor.ksh"\n'
                "kcolforce(true)\n"
                '!hex(kcol("x","red")),hex(kcol("x","bgblue white")),'
                'kstrip(kcol("abc","cyan")),kcol("x","unknownstyle")\n'
                "kcolforce(false)\n"
                '!kcol("x","red"),kcolenabled()\n')
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            exp = ("1b5b33316d781b5b306d 1b5b34343b33376d781b5b306d "
                   "abc x\nx false\n")
            check(f"{label} kcolor exact ANSI", r.stdout == exp,
                  f"out={r.stdout!r} exp={exp!r} err={r.stderr[:200]}")
        # NO_COLOR env disables (stdout is a pipe here anyway)
        env = dict(os.environ, NO_COLOR="1")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v822.ksh")],
                           env=env, capture_output=True, text=True,
                           timeout=120)
        check(f"{label} v822 example plain under NO_COLOR/pipe",
              r.stdout == "success warning\n",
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
