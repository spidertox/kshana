#!/usr/bin/env python3
"""v8.17 tests: pure-KSHANA kfmt number formatting."""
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
                f'&"{ROOT}/stdlib/kfmt.ksh"\n'
                # round-trip bytes + commas oracle values
                'ok:=true\n'
                '@n:[0,500,1024,1536,1048576,1073741824]{'
                '?kfparsebytes(kfbytes(n))!=n{ok:=false}}\n'
                '!ok,kfcommas(1000000),kfcommas(999),kfpct(2,3)\n')
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            check(f"{label} kfmt roundtrip+commas",
                  r.stdout.strip() == "true 1,000,000 999 66.7%",
                  f"out={r.stdout!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v817.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v817 example",
              "size: 1.5 MiB users: 1,234,567 done: 75.0%" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.64.0",
              '"version":"8.64.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
