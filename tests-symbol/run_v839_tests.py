#!/usr/bin/env python3
"""v8.39 tests: LSP file-URI percent-encoding / canonicalization.

Both language servers (Python bootstrap + self-hosted) must produce
byte-identical canonical URIs: RFC 3986 percent-encoding (space, #,
?, %, +, :, Hindi UTF-8 bytes), percent-decoding of client URIs,
file://localhost authority, Windows drive URIs, invalid "%"
sequences kept literal, remote authority passed through, and
open-document override matching the workspace scan even when the
client sends a non-canonical URI (localhost + lowercase hex).
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
PY = [sys.executable, str(ROOT / "bootstrap" / "compiler.py")]
BIN = os.environ.get("KSHANA_BIN", "")
passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    print(f"{'PASS' if cond else 'FAIL'} {name}"
          + (f" {detail}" if not cond else ""))
    passed, failed = passed + bool(cond), failed + (not cond)


def canon(path):
    return "file://" + quote(str(path), safe="/._-~")


def noncanon(path):
    # localhost authority + lowercase percent-hex: same file,
    # different spelling than the canonical URI.
    uri = "file://localhost" + quote(str(path), safe="/._-~")
    return re.sub(r"%[0-9A-F]{2}", lambda m: m.group(0).lower(), uri)


class Lsp:
    def __init__(self, cmd):
        self.proc = subprocess.Popen(cmd + ["lsp"],
                                     stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE)
        self.next_id = 0

    def send(self, obj):
        body = json.dumps(obj).encode()
        self.proc.stdin.write(
            b"Content-Length: %d\r\n\r\n" % len(body) + body)
        self.proc.stdin.flush()

    def read(self):
        headers = {}
        while True:
            line = self.proc.stdout.readline().decode().strip()
            if not line:
                break
            k, v = line.split(":", 1)
            headers[k.lower()] = v.strip()
        return json.loads(self.proc.stdout.read(
            int(headers["content-length"])))

    def request(self, method, params):
        self.next_id += 1
        rid = self.next_id
        self.send({"jsonrpc": "2.0", "id": rid, "method": method,
                   "params": params})
        while True:
            msg = self.read()
            if msg.get("id") == rid:
                return msg.get("result")

    def notify(self, method, params):
        self.send({"jsonrpc": "2.0", "method": method, "params": params})

    def open_doc(self, uri, text):
        self.notify("textDocument/didOpen", {"textDocument": {
            "uri": uri, "languageId": "kshana", "version": 1,
            "text": text}})
        msg = self.read()  # publishDiagnostics
        return msg["params"]["uri"], msg["params"]["diagnostics"]

    def close(self):
        self.request("shutdown", None)
        self.notify("exit", {})
        self.proc.wait(timeout=10)


def suite(label, cmd, td):
    ws = Path(td) / "my proj #1 % + हिंदी:a"
    ws.mkdir(parents=True, exist_ok=True)
    a, b = ws / "a.ksh", ws / "b.ksh"
    a.write_text("$hello839(n:i):i{^n*2}\n", encoding="utf-8")
    b.write_text("!hello839(21)\n", encoding="utf-8")
    exp_a, exp_b = canon(a), canon(b)
    lsp = Lsp(cmd)
    try:
        init = lsp.request("initialize",
                           {"rootUri": noncanon(ws)})
        check(f"{label} lsp initialize v8.41.0",
              init["serverInfo"]["version"] == "8.41.0",
              json.dumps(init)[:200])
        lsp.notify("initialized", {})
        syms = lsp.request("workspace/symbol", {"query": "hello839"})
        uris = [s["location"]["uri"] for s in syms or []]
        check(f"{label} workspace uri canonical (space/#/%/+/:/Hindi)",
              uris == [exp_a], f"{uris} != {[exp_a]}")
        # Open b via a non-canonical URI: diagnostics echo canonical.
        uri, diags = lsp.open_doc(
            noncanon(b), "!hello839(22)\n$extra839():i{^1}\n")
        check(f"{label} didOpen localhost+lowerhex canonicalized",
              uri == exp_b, f"{uri} {diags}")
        # Open a with extra symbol: override, not a duplicate entry.
        lsp.open_doc(noncanon(a),
                     "$hello839(n:i):i{^n*3}\n$onlyopen839():i{^2}\n")
        syms = lsp.request("workspace/symbol", {"query": "839"})
        by_name = {}
        for s in syms or []:
            by_name.setdefault(s["name"], []).append(
                s["location"]["uri"])
        check(f"{label} open-doc override matches scan (no dup)",
              by_name.get("hello839") == [exp_a]
              and by_name.get("onlyopen839") == [exp_a]
              and by_name.get("extra839") == [exp_b],
              repr(by_name))
        # Definition from b (non-canonical uri) lands in a, canonical.
        res = lsp.request("textDocument/definition", {
            "textDocument": {"uri": noncanon(b)},
            "position": {"line": 0, "character": 3}})
        check(f"{label} definition uri canonical",
              bool(res) and res["uri"] == exp_a, repr(res))
        # References span both files, canonical URIs only.
        res = lsp.request("textDocument/references", {
            "textDocument": {"uri": exp_a},
            "position": {"line": 0, "character": 3},
            "context": {"includeDeclaration": True}})
        check(f"{label} references uris canonical",
              sorted(r["uri"] for r in res or [])
              == sorted([exp_a, exp_b]), repr(res))
        # Rename changes keyed by canonical URIs only.
        res = lsp.request("textDocument/rename", {
            "textDocument": {"uri": exp_a},
            "position": {"line": 0, "character": 3},
            "newName": "hello839x"})
        check(f"{label} rename change keys canonical",
              bool(res) and sorted(res["changes"].keys())
              == sorted([exp_a, exp_b]), repr(res))
        # Windows drive: encoded colon + literal '+' canonicalize.
        uri, _ = lsp.open_doc("file:///c%3A/a+b/x.ksh",
                              "$win839():i{^1}\n")
        res = lsp.request("textDocument/definition", {
            "textDocument": {"uri": "file:///c%3A/a+b/x.ksh"},
            "position": {"line": 0, "character": 2}})
        check(f"{label} windows drive uri canonical",
              uri == "file:///c:/a%2Bb/x.ksh"
              and bool(res) and res["uri"] == "file:///c:/a%2Bb/x.ksh",
              f"{uri} {res}")
        # Invalid percent sequences stay literal, then re-encode.
        uri, diags = lsp.open_doc("file:///tmp/%zz%2/x.ksh",
                                  "$bad839():i{^1}\n")
        check(f"{label} invalid % kept literal, no crash",
              uri == "file:///tmp/%25zz%252/x.ksh",
              f"{uri} {diags}")
        # Remote authority passes through unchanged.
        uri, _ = lsp.open_doc("file://server/share/x.ksh",
                              "$rem839():i{^1}\n")
        check(f"{label} remote authority unchanged",
              uri == "file://server/share/x.ksh", uri)
    finally:
        lsp.close()
    r = subprocess.run(cmd + ["run", str(ROOT / "examples/v839.ksh")],
                       capture_output=True, text=True, timeout=120)
    check(f"{label} v839 example",
          "file:///tmp/my%20proj%20%231/a%2Bb.ksh" in r.stdout,
          f"out={r.stdout!r} err={r.stderr[:200]}")


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    else:
        print("SKIP self (KSHANA_BIN not set)")
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            suite(label, cmd, td)
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
