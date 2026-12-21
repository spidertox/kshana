#!/usr/bin/env python3
"""v8.33 tests: pure-KSHANA klru LRU cache."""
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


OPS = [("put","a","1"),("put","b","2"),("put","c","3"),
       ("get","a"),("put","d","4"),("get","b"),("put","c","33"),
       ("del","a"),("put","e","5"),("get","e"),("put","f","6")]


def oracle():
    from collections import OrderedDict
    c = OrderedDict()
    out = []
    for op in OPS:
        if op[0] == "put":
            c[op[1]] = op[2]
            c.move_to_end(op[1])
            while len(c) > 3:
                c.popitem(last=False)
        elif op[0] == "get":
            v = c.get(op[1], "")
            if op[1] in c:
                c.move_to_end(op[1])
            out.append(v)
        else:
            out.append(str(op[1] in c).lower())
            c.pop(op[1], None)
    out.append(json.dumps(list(c.keys())))
    return " ".join(out) + "\n"


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            lines = [f'&"{ROOT}/stdlib/klru.ksh"', "c:=klrunew(3)"]
            for op in OPS:
                if op[0] == "put":
                    lines.append(f'c.put("{op[1]}","{op[2]}")')
                elif op[0] == "get":
                    lines.append(f'!c.get("{op[1]}")')
                else:
                    lines.append(f'!c.del("{op[1]}")')
            lines.append("!c.keys()")
            prog.write_text("\n".join(lines) + "\n")
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            exp = oracle().replace(" ", "\n", 4)
            # gets/dels print one per line; keys last line
            check(f"{label} klru vs OrderedDict oracle",
                  r.stdout == exp,
                  f"out={r.stdout!r} exp={exp!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v833.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v833 example",
              '["user:1", "user:3"]' in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.37.0",
              '"version":"8.37.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
