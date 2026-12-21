#!/usr/bin/env python3
"""v8.8 tests: pure-KSHANA kds set/heap/LRU, both compilers."""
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


def main():
    random.seed(7)
    vals = [random.randint(0, 999) for _ in range(200)]
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            prog.write_text(
                f'&"{ROOT}/stdlib/kds.ksh"\n'
                "h:=kheapnew()\n"
                f"@v:{vals}{{h.add(v)}}\n"
                "out:ai:=[]\n~h.size()>0{out<<h.pop()}\n!out\n")
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            exp = "[" + ", ".join(str(v) for v in sorted(vals)) + "]"
            check(f"{label} heap 200 sorted", r.stdout.strip() == exp,
                  f"out={r.stdout[:120]!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v88.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v88 example",
              "smallest: 1 3" in r.stdout and "cache: v" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.38.0",
              '"version":"8.38.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
