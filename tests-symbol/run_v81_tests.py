#!/usr/bin/env python3
"""v8.1 tests: lexer multi-error collection. One pass reports
every bad line (text + --json-errors), cap 20, first error
unchanged, good programs unaffected. Both compilers."""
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


def run(cmd, args, cwd):
    return subprocess.run(cmd + args, capture_output=True, text=True,
                          cwd=cwd, timeout=120)


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    with tempfile.TemporaryDirectory() as td:
        bad = Path(td) / "bad.ksh"
        bad.write_text('x:=1\ny:=2 `\nz:="unterminated\nw:=99999999999999999999\n')
        many = Path(td) / "many.ksh"
        many.write_text("\n".join(f"v{i}:=`" for i in range(30)) + "\n")
        good = Path(td) / "good.ksh"
        good.write_text("$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}!fib(10)\n")
        for label, cmd in cmds:
            r = run(cmd, ["check", str(bad)], td)
            check(f"{label} lexer multi-error text",
                  r.returncode == 1
                  and "error[E100]" in r.stderr
                  and "error[E102]" in r.stderr
                  and "(3 errors)" in r.stderr,
                  f"rc={r.returncode} err={r.stderr[:400]}")
            r = run(cmd, ["check", "--json-errors", str(bad)], td)
            try:
                doc = json.loads(r.stderr)
                errs = doc.get("errors", [])
            except Exception:
                errs = []
            check(f"{label} lexer multi-error json",
                  r.returncode == 1 and len(errs) == 3
                  and errs[0]["code"] == "E100"
                  and errs[1]["code"] == "E102",
                  f"rc={r.returncode} err={r.stderr[:300]}")
            r = run(cmd, ["check", "--json-errors", str(many)], td)
            try:
                errs = json.loads(r.stderr).get("errors", [])
            except Exception:
                errs = []
            check(f"{label} lexer multi-error cap 20",
                  r.returncode == 1 and len(errs) == 20,
                  f"rc={r.returncode} n={len(errs)}")
            r = run(cmd, ["run", str(good)], td)
            check(f"{label} good program unaffected",
                  r.returncode == 0 and r.stdout.strip() == "55",
                  f"rc={r.returncode} out={r.stdout!r} err={r.stderr[:200]}")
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
