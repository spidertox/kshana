#!/usr/bin/env python3
"""v8.5 tests: playground subset expansion (crypto/unicode/
assert/jparse/memstat) via node test suite + native parity."""
import json
import os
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
    r = subprocess.run(["node", str(ROOT / "playground/test_playground.js")],
                       capture_output=True, text=True, timeout=120)
    check("playground node suite 49/49",
          r.returncode == 0 and "49/49 playground tests pass" in r.stdout,
          f"rc={r.returncode} out={r.stdout[-300:]}")
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v85.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v85 example native",
              "ba7816bf" in r.stdout and "ulen: 6" in r.stdout,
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
