#!/usr/bin/env python3
"""v8.36 tests: pure-KSHANA kuf union-find."""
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


PAIRS = [(0, 1), (2, 3), (1, 2), (4, 5), (6, 7), (5, 6),
         (0, 7), (8, 9), (3, 3), (9, 0)]


def oracle():
    parent = list(range(10))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    out = []
    for a, b in PAIRS:
        ra, rb = find(a), find(b)
        out.append(str(ra != rb).lower())
        if ra != rb:
            parent[rb] = ra
    comps = len({find(i) for i in range(10)})
    return "\n".join(out) + f"\n{comps}\n"


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            lines = [f'&"{ROOT}/stdlib/kuf.ksh"', "u:=kufnew(10)"]
            for a, b in PAIRS:
                lines.append(f"!u.union({a},{b})")
            lines.append("!u.components()")
            prog.write_text("\n".join(lines) + "\n")
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            check(f"{label} kuf vs python union-find oracle",
                  r.stdout == oracle(),
                  f"out={r.stdout!r} exp={oracle()!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v836.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v836 example",
              "components: 2" in r.stdout and "0~2: true" in r.stdout,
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
