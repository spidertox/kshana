#!/usr/bin/env python3
"""v8.4 tests: LSP publishDiagnostics carries every lex/parse
error (self server parity with Python), analyzer multi already
worked. Both compilers."""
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


def lsp_diags(cmd, text):
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "textDocument/didOpen",
         "params": {"textDocument": {
             "uri": "file:///tmp/bad.ksh", "languageId": "kshana",
             "version": 1, "text": text}}},
        {"jsonrpc": "2.0", "id": 2, "method": "shutdown", "params": None},
        {"jsonrpc": "2.0", "method": "exit"},
    ]
    inp = b""
    for m in msgs:
        b = json.dumps(m).encode()
        inp += b"Content-Length: " + str(len(b)).encode() + b"\r\n\r\n" + b
    r = subprocess.run(cmd + ["lsp"], input=inp, capture_output=True,
                       timeout=60)
    out = r.stdout
    diags = []
    while b"Content-Length:" in out:
        head, _, rest = out.partition(b"\r\n\r\n")
        length = int(head.split(b"Content-Length:")[1].strip()
                     .split(b"\r")[0])
        body, out = rest[:length], rest[length:]
        try:
            doc = json.loads(body)
        except Exception:
            continue
        if doc.get("method") == "textDocument/publishDiagnostics":
            diags = doc["params"]["diagnostics"]
    return diags


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        d = lsp_diags(cmd, 'x:=1\ny:=2 `\nz:="unterminated\n')
        check(f"{label} lsp lex multi-diagnostics",
              len(d) == 2 and d[0]["code"] == "E100"
              and d[1]["code"] == "E102",
              f"diags={d}")
        d = lsp_diags(cmd, "x:=1+\ny:=2+\nz:=3\n")
        check(f"{label} lsp parse multi-diagnostics",
              len(d) == 2 and all(x["code"] == "E103" for x in d),
              f"diags={d}")
        d = lsp_diags(cmd, "!undefinedvar\n!alsoundefined\n")
        check(f"{label} lsp analyzer multi-diagnostics",
              len(d) >= 2, f"diags={d}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.41.0",
              '"version":"8.41.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
