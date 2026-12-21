#!/usr/bin/env python3
"""v8.32 tests: pure-KSHANA ktrie prefix trie."""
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


WORDS = ["apple", "app", "application", "apply", "banana",
         "band", "bandana", "can", "candy", "dog"]


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            prog.write_text(
                f'&"{ROOT}/stdlib/ktrie.ksh"\n'
                "t:=ktrnew()\n"
                f"@w:{json.dumps(WORDS)}{{t.add(w)}}\n"
                '!t.complete("app"),t.complete("ban"),t.size(),'
                't.has("can"),t.has("ca")\n')
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            exp = (json.dumps(sorted(w for w in WORDS
                                     if w.startswith("app")))
                   + " " + json.dumps(sorted(w for w in WORDS
                                             if w.startswith("ban")))
                   + f" {len(set(WORDS))} true false\n")
            check(f"{label} ktrie complete vs python filter",
                  r.stdout == exp,
                  f"out={r.stdout!r} exp={exp!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v832.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v832 example",
              '["kotlin", "kshana", "kubernetes"]' in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.53.0",
              '"version":"8.53.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
