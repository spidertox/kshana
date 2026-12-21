#!/usr/bin/env python3
"""v8.21 tests: pure-KSHANA kvalid validators."""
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


CASES = [
    ('kvemail("a@b.co")', True), ('kvemail("a@b")', False),
    ('kvemail(".a@b.co")', False), ('kvemail("a..b@c.co")', False),
    ('kvurl("http://x.co/a")', True), ('kvurl("x.co")', False),
    ('kvipv4("0.0.0.0")', True), ('kvipv4("1.2.3")', False),
    ('kvuuid("550e8400-e29b-41d4-a716-446655440000")', True),
    ('kvuuid("550e8400e29b41d4a716446655440000")', False),
    ('kvphonein("919876543210")', True),
    ('kvphonein("5876543210")', False),
    ('kvslug("a-b-c")', True), ('kvslug("a_b")', False),
]


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            expr = "&&".join(
                f"{e}=={'true' if v else 'false'}" for e, v in CASES)
            prog.write_text(
                f'&"{ROOT}/stdlib/kvalid.ksh"\n!{expr}\n')
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            check(f"{label} kvalid {len(CASES)} cases",
                  r.stdout.strip() == "true",
                  f"out={r.stdout!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v821.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v821 example",
              "email ok: true phone ok: true" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.40.0",
              '"version":"8.40.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
