#!/usr/bin/env python3
"""v8.37 tests: pure-KSHANA krate token bucket."""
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


EVENTS = [(0.0, 1.0), (0.0, 1.0), (0.0, 1.0), (0.0, 1.0),
          (0.5, 1.0), (1.0, 1.0), (1.0, 2.0), (3.0, 2.0),
          (3.0, 1.0), (100.0, 3.0), (100.0, 1.0)]


def oracle():
    cap, rate, tok, last = 3.0, 1.0, 3.0, -1.0
    out = []
    for now, cost in EVENTS:
        if last < 0:
            last = now
        elif now > last:
            tok = min(cap, tok + rate * (now - last))
            last = now
        if tok >= cost:
            tok -= cost
            out.append("true")
        else:
            out.append("false")
    return "\n".join(out) + "\n"


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            lines = [f'&"{ROOT}/stdlib/krate.ksh"',
                     "r:=krbnew(3.0,1.0)"]
            for now, cost in EVENTS:
                lines.append(f"!r.allowcost({now},{cost})")
            prog.write_text("\n".join(lines) + "\n")
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            check(f"{label} krate vs python token-bucket oracle",
                  r.stdout == oracle(),
                  f"out={r.stdout!r} exp={oracle()!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v837.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v837 example",
              "t=2 allow: true" in r.stdout,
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
