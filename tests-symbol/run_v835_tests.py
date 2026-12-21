#!/usr/bin/env python3
"""v8.35 tests: pure-KSHANA kheap priority queue."""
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


OPS = [("push", 7, "g"), ("push", 2, "b"), ("push", 9, "i"),
       ("pop",), ("push", 1, "a"), ("push", 5, "e"), ("pop",),
       ("push", 3, "c"), ("push", 8, "h"), ("pop",), ("pop",),
       ("push", 4, "d"), ("pop",), ("pop",), ("pop",), ("pop",)]


def oracle():
    import heapq
    h = []
    out = []
    for op in OPS:
        if op[0] == "push":
            heapq.heappush(h, (op[1], op[2]))
        else:
            out.append(heapq.heappop(h)[1] if h else "")
    return "\n".join(out) + "\n"


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            lines = [f'&"{ROOT}/stdlib/kheap.ksh"', "h:=khpnew()"]
            for op in OPS:
                if op[0] == "push":
                    lines.append(f'h.add({op[1]},"{op[2]}")')
                else:
                    lines.append("!h.pop()")
            prog.write_text("\n".join(lines) + "\n")
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            check(f"{label} kheap vs heapq oracle",
                  r.stdout == oracle(),
                  f"out={r.stdout!r} exp={oracle()!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v835.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v835 example",
              r.stdout == "next: fix crash\nnext: ship release\n"
                          "next: write docs\n",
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
