#!/usr/bin/env python3
"""v8.11 tests: pure-KSHANA ktime durations/backoff."""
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
                f'&"{ROOT}/stdlib/ktime.ksh"\n'
                # round-trip + backoff bounds
                'ok:=true\n'
                '@ms:[0,500,1000,90000,5400000,90061000,604800000]{'
                '?ktdur(ktfmt(ms))!=ms{ok:=false}}\n'
                '@a:0..12{b:=ktbackoff(a,100,5000);'
                '?b<0||b>5000{ok:=false}}\n'
                '!ok,ktdur("1w"),ktdur("1.5h")\n')
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            check(f"{label} ktime roundtrip+backoff bounds",
                  r.stdout.strip() == "true 604800000 5400000",
                  f"out={r.stdout!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v811.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v811 example",
              "1h30m = 5400000 ms = 1h30m" in r.stdout,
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
