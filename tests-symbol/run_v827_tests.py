#!/usr/bin/env python3
"""v8.27 tests: pure-KSHANA kqueue deque/ring vs collections."""
import collections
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
                f'&"{ROOT}/stdlib/kqueue.ksh"\n'
                "q:=kqnew()\n"
                '@k:0..49{q.addback(ts(k))}\n'
                '@k:0..19{q.addfront("f"+ts(k))}\n'
                "@k:0..29{q.popfront()}\n"
                "@k:0..9{q.popback()}\n"
                "!q.items()\n"
                "r:=krringnew(4)\n"
                '@k:0..9{r.add(ts(k))}\n!r.items()\n')
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            dq = collections.deque()
            for k in range(50):
                dq.append(str(k))
            for k in range(20):
                dq.appendleft(f"f{k}")
            for _ in range(30):
                dq.popleft()
            for _ in range(10):
                dq.pop()
            exp = (json.dumps(list(dq)) + "\n"
                   + json.dumps(["6", "7", "8", "9"]) + "\n")
            check(f"{label} kqueue vs collections.deque",
                  r.stdout == exp,
                  f"out={r.stdout!r} exp={exp!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v827.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v827 example",
              "next: first left: 1" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.41.0",
              '"version":"8.41.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
