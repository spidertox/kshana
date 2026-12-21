#!/usr/bin/env python3
"""v8.24 tests: pure-KSHANA kpath vs posixpath oracle."""
import json
import os
import posixpath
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


NORMS = ["/a/b/../c//./d", "a/../../b", "/../a", "x/y/z",
         "a/./b/./c", "/a/b/c/../../d"]
RELS = [("/a/b", "/a/c/d"), ("/a/b/c", "/a"), ("a/b", "a/c")]


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            lines = [f'!kpnorm({json.dumps(p)})' for p in NORMS]
            lines += [f'!kprel({json.dumps(a)},{json.dumps(b)})'
                      for a, b in RELS]
            prog.write_text(
                f'&"{ROOT}/stdlib/kpath.ksh"\n' + "\n".join(lines) + "\n")
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            exp = "\n".join(
                [posixpath.normpath(p) for p in NORMS]
                + [posixpath.relpath(b, a) for a, b in RELS]) + "\n"
            check(f"{label} kpath vs posixpath", r.stdout == exp,
                  f"out={r.stdout!r} exp={exp!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v824.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v824 example",
              "norm: /home/user/project/main.ksh" in r.stdout,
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
