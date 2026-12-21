#!/usr/bin/env python3
"""v8.14 tests: pure-KSHANA kdiff LCS line diff."""
import difflib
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
    a = ["alpha", "beta", "gamma", "delta", "epsilon"]
    b = ["alpha", "BETA", "gamma", "delta", "zeta", "epsilon"]
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            prog.write_text(
                f'&"{ROOT}/stdlib/kdiff.ksh"\n'
                f"a:as:={json.dumps(a)}\n"
                f"b:as:={json.dumps(b)}\n"
                "!kdstat(a,b)\n"
                # reconstruction: same+added lines == b
                'rec:as:=[]\n@l:kdlines(a,b){?l[0]!="-"{rec<<l[2:]}}\n'
                "!rec==b\n")
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            sm = difflib.SequenceMatcher(a=a, b=b)
            same = sum(m.size for m in sm.get_matching_blocks())
            exp = f"[{len(b) - same}, {len(a) - same}, {same}]\ntrue"
            check(f"{label} kdiff stat+reconstruct vs difflib",
                  r.stdout.strip() == exp,
                  f"out={r.stdout!r} exp={exp!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v814.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v814 example",
              "- world" in r.stdout and "+ kshana" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.39.0",
              '"version":"8.39.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
