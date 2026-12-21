#!/usr/bin/env python3
"""v8.18 tests: pure-KSHANA ktmpl escape/template vs html oracle."""
import html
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
    raw = '<a href="x">&\'</a>'
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            prog.write_text(
                f'&"{ROOT}/stdlib/ktmpl.ksh"\n'
                f'!ktesc({json.dumps(raw)})\n'
                '!ktunesc(ktesc("<b>&amp;</b>"))\n'
                'v:ms:={"x":"<i>hi</i>"}\n'
                '!ktrender("{{x}}|{{{x}}}|{{nope}}",v)\n')
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            exp = (html.escape(raw, quote=True).replace("&#x27;", "&#39;")
                   + "\n<b>&amp;</b>\n&lt;i&gt;hi&lt;/i&gt;|<i>hi</i>|\n")
            check(f"{label} ktmpl vs html.escape", r.stdout == exp,
                  f"out={r.stdout!r} exp={exp!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v818.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v818 example",
              "Hello Krishna, welcome to KSHANA!" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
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
