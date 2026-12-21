#!/usr/bin/env python3
"""v8.2 tests: parse multi-error recovery. Bad statements at top
level and inside blocks are collected (one per statement, cap
20), text + --json-errors, identical first errors both
compilers, good programs unaffected."""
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
        top = Path(td) / "top.ksh"
        top.write_text("x:=1+\ny:=2+\nz:=3\n!z\n")
        block = Path(td) / "block.ksh"
        block.write_text("$f(a:i):i{\nx:=1+\ny:=2+\n^a\n}\n!f(1)\n")
        many = Path(td) / "many.ksh"
        many.write_text("\n".join(f"v{i}:=1+" for i in range(30)) + "\n")
        good = Path(td) / "good.ksh"
        good.write_text("$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}!fib(10)\n")
        single = Path(td) / "single.ksh"
        single.write_text("x:=1+\n")
        for label, cmd in cmds:
            for name, f in [("top-level", top), ("block", block)]:
                r = run(cmd, ["check", str(f)], td)
                check(f"{label} parse multi-error {name}",
                      r.returncode == 1
                      and r.stderr.count("error[E103]") == 2
                      and "(2 errors)" in r.stderr,
                      f"rc={r.returncode} err={r.stderr[:400]}")
            r = run(cmd, ["check", "--json-errors", str(top)], td)
            try:
                errs = json.loads(r.stderr).get("errors", [])
            except Exception:
                errs = []
            check(f"{label} parse multi-error json",
                  r.returncode == 1 and len(errs) == 2
                  and errs[0]["line"] == 1 and errs[1]["line"] == 2,
                  f"rc={r.returncode} err={r.stderr[:300]}")
            r = run(cmd, ["check", "--json-errors", str(many)], td)
            try:
                errs = json.loads(r.stderr).get("errors", [])
            except Exception:
                errs = []
            check(f"{label} parse multi-error cap 20",
                  r.returncode == 1 and len(errs) == 20,
                  f"rc={r.returncode} n={len(errs)}")
            r = run(cmd, ["check", str(single)], td)
            check(f"{label} single parse error unchanged",
                  r.returncode == 1
                  and r.stderr.count("error[") == 1
                  and "errors)" not in r.stderr,
                  f"err={r.stderr[:300]}")
            r = run(cmd, ["run", str(good)], td)
            check(f"{label} good program unaffected",
                  r.returncode == 0 and r.stdout.strip() == "55",
                  f"rc={r.returncode} out={r.stdout!r}")
            msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                              "method": "initialize", "params": {}})
            inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
            r = subprocess.run(cmd + ["lsp"], input=inp,
                               capture_output=True, text=True, timeout=60)
            check(f"{label} lsp initialize v8.53.0",
                  '"version":"8.53.0"' in r.stdout.replace(" ", ""),
                  f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
