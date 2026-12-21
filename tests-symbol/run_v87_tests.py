#!/usr/bin/env python3
"""v8.7 tests: pure-KSHANA stdlib kcli + klog, both compilers."""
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
        r = subprocess.run(
            cmd + ["run", str(ROOT / "examples/v87.ksh"), "--",
                   "--name", "krishna", "--fast"],
            capture_output=True, text=True, timeout=120)
        check(f"{label} v87 example args+log",
              "name: krishna fast: true" in r.stdout
              and "[INFO] demo started" in r.stderr,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        with tempfile.TemporaryDirectory() as td:
            logf = Path(td) / "app.log"
            prog = Path(td) / "t.ksh"
            prog.write_text(
                f'&"{ROOT}/stdlib/klog.ksh"\n'
                f'klfile("{logf}")\n'
                'kllevel(2)\nklinfo("hidden")\nklerror("boom")\n'
                f'!has(fr("{logf}"),"[ERROR] boom"),'
                f'has(fr("{logf}"),"hidden")\n')
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            check(f"{label} klog level+file",
                  r.stdout.strip() == "true false"
                  and "[ERROR] boom" in r.stderr
                  and "hidden" not in r.stderr,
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
