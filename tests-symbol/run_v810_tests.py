#!/usr/bin/env python3
"""v8.10 tests: pure-KSHANA kenv .env parsing, both compilers."""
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
            envf = Path(td) / ".env"
            envf.write_text('A=1\nB="x\\ty"\n# c\nC=off\n')
            prog = Path(td) / "t.ksh"
            prog.write_text(
                f'&"{ROOT}/stdlib/kenv.ksh"\n'
                f'm:=keread("{envf}")\n'
                '!keint(m,"A",0),keget(m,"B","?"),kebool(m,"C",true),'
                'keget(m,"KSHANA_TEST_ENV_X","def")\n')
            env = dict(os.environ, KSHANA_TEST_ENV_X="fromenv")
            r = subprocess.run(cmd + ["run", str(prog)], env=env,
                               capture_output=True, text=True, timeout=120)
            check(f"{label} kenv file+env fallback",
                  r.stdout == "1 x\ty false fromenv\n",
                  f"out={r.stdout!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v810.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v810 example",
              "host: localhost port: 8080 debug: true" in r.stdout,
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
