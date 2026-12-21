#!/usr/bin/env python3
"""v8.15 tests: pure-KSHANA kglob vs fnmatch (single-segment)."""
import fnmatch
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


CASES = [("*.ksh", "main.ksh"), ("*.ksh", "main.txt"),
         ("file?.txt", "file1.txt"), ("file?.txt", "file12.txt"),
         ("[a-c]x", "bx"), ("[a-c]x", "zx"),
         ("[!a-c]x", "zx"), ("[!a-c]x", "bx"),
         ("a*c", "abbbc"), ("a*c", "ac"), ("*", ""),
         ("hello", "hello"), ("hello", "helloo")]


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            expr = "&&".join(
                f'kgmatch("{p}","{s}")=='
                f'{"true" if fnmatch.fnmatchcase(s, p) else "false"}'
                for p, s in CASES)
            prog.write_text(
                f'&"{ROOT}/stdlib/kglob.ksh"\n!{expr}\n')
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            check(f"{label} kglob vs fnmatch {len(CASES)} cases",
                  r.stdout.strip() == "true",
                  f"out={r.stdout!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v815.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v815 example",
              'ksh files: ["main.ksh", "src/util.ksh"]' in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.45.0",
              '"version":"8.45.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
