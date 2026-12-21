#!/usr/bin/env python3
"""v8.3 tests: owned-buffer registry. memreset frees array
backing buffers + string-builder buffers registered after the
mark; pre-mark buffers survive; memstat owned fields.
Both compilers."""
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


PROG = r'''
base:=memstat()
keep:ai:=[]
@i:0..999{keep<<i}
@round:0..29{
m:=memmark()
a:ai:=[]
@i:0..4999{a<<i}
s:=""
@j:0..199{s+="0123456789abcdef0123456789abcdef"}
memreset(m)
}
st:=memstat()
!"owned:",jnum(st,"owned_buffers"),jnum(base,"owned_buffers")
!"keep:",|keep|,keep[999],sum(keep)
!"resets:",jnum(st,"resets")>=30
# string builder after reset still works (table entry cleared)
s2:=""
@j:0..99{s2+="xy"}
!"builder:",|s2|
'''


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "owned.ksh"
        f.write_text(PROG)
        for label, cmd in cmds:
            r = subprocess.run(cmd + ["run", str(f)], capture_output=True,
                               text=True, cwd=td, timeout=300)
            check(f"{label} owned buffers freed on reset, keep survives",
                  r.returncode == 0
                  and "owned: 0 0" in r.stdout
                  and "keep: 1000 999 499500" in r.stdout
                  and "resets: true" in r.stdout
                  and "builder: 200" in r.stdout,
                  f"rc={r.returncode} out={r.stdout!r} err={r.stderr[:200]}")
            msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                              "method": "initialize", "params": {}})
            inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
            r = subprocess.run(cmd + ["lsp"], input=inp,
                               capture_output=True, text=True, timeout=60)
            check(f"{label} lsp initialize v8.45.0",
                  '"version":"8.45.0"' in r.stdout.replace(" ", ""),
                  f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
