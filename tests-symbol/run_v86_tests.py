#!/usr/bin/env python3
"""v8.6 tests: Montgomery kbpowmod vs Python pow() oracle."""
import json
import os
import random
import subprocess
import sys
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
    random.seed(99)
    cases = []
    for _ in range(30):
        a = random.randint(-10 ** random.randint(1, 80),
                           10 ** random.randint(1, 80))
        n = random.randint(0, 500)
        m = random.randint(1, 10 ** random.randint(1, 60))
        cases.append((a, n, m))
    src = '&"stdlib/kbig.ksh"\n' + "\n".join(
        f'!kbpowmod("{a}",{n},"{m}")' for a, n, m in cases) + "\n"
    prog = ROOT / "mont-fuzz-tmp.ksh"
    prog.write_text(src)
    exp = [str(pow(a, n, m)) for a, n, m in cases]
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    try:
        for label, cmd in cmds:
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=300)
            check(f"{label} kbpowmod fuzz 30 vs pow()",
                  r.stdout.strip().split("\n") == exp,
                  f"out={r.stdout[:200]!r} err={r.stderr[:200]}")
            r = subprocess.run(cmd + ["run", str(ROOT / "examples/v86.ksh")],
                               capture_output=True, text=True, timeout=120)
            check(f"{label} v86 example",
                  "4^13 mod 497 = 445" in r.stdout,
                  f"out={r.stdout!r} err={r.stderr[:200]}")
            msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                              "method": "initialize", "params": {}})
            inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
            r = subprocess.run(cmd + ["lsp"], input=inp,
                               capture_output=True, text=True, timeout=60)
            check(f"{label} lsp initialize v8.53.0",
                  '"version":"8.53.0"' in r.stdout.replace(" ", ""),
                  f"out={r.stdout[:200]!r}")
    finally:
        prog.unlink(missing_ok=True)
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
