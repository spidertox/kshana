#!/usr/bin/env python3
"""v6.6 behaviour tests: --fast mode, string speed correctness,
string channels + int-key maps, hush/REPL no-repeat, LSP incremental
sync + go-to-definition, stack guard R110 -- python compiler aur
(KSHANA_BIN set ho to) self-hosted binary dono par."""
import json, os, subprocess, sys, tempfile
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


def run(cmd, args, inp=None, cwd=None):
    return subprocess.run(cmd + args, input=inp, capture_output=True,
                          text=True, cwd=cwd, timeout=180)


def prog(cmd, td, name, src, args=("run",), inp=None):
    f = Path(td) / name
    f.write_text(src)
    return run(cmd, list(args) + [str(f)], inp=inp, cwd=td)


class Lsp:
    def __init__(self, cmd):
        self.proc = subprocess.Popen(cmd + ["lsp"], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE)

    def send(self, obj):
        body = json.dumps(obj).encode()
        self.proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body)
                              + body)
        self.proc.stdin.flush()

    def read(self):
        headers = {}
        while True:
            line = self.proc.stdout.readline().decode().strip()
            if not line:
                break
            key, value = line.split(":", 1)
            headers[key.lower()] = value.strip()
        return json.loads(self.proc.stdout.read(
            int(headers["content-length"])))

    def request(self, msg_id, method, params):
        self.send({"jsonrpc": "2.0", "id": msg_id, "method": method,
                   "params": params})
        return self.read()

    def notify(self, method, params):
        self.send({"jsonrpc": "2.0", "method": method, "params": params})
        return self.read()  # publishDiagnostics

    def close(self):
        self.request(99, "shutdown", None)
        self.send({"jsonrpc": "2.0", "method": "exit"})
        self.proc.wait(timeout=30)


def suite(label, cmd, td):
    r = run(cmd, ["--version"])
    check(f"{label} version 8.41.0", "8.41.0" in r.stdout, r.stdout + r.stderr)

    # int-key maps
    r = prog(cmd, td, "im.ksh",
             'm:ni:={}\nm[7]=70\nm[-1]=1\n!m[7],m[-1],|m|,mkeys(m)\n'
             'x:={1:"a"}\n!x[1]\n')
    check(f"{label} int-key map", r.stdout == "70 1 2 [7, -1]\na\n",
          r.stdout + r.stderr)
    for name, src in [
            ("mixed keys", 'm:={1:"a","b":2}\n!m\n'),
            ("string key on ni", 'm:ni:={1:2}\n!m["x"]\n'),
            ("int key on mi", 'm:mi:={"a":1}\n!m[1]\n'),
            ("mhas wrong key", 'm:ni:={1:2}\n!mhas(m,"x")\n'),
            ("bad key type", 'm:={1.5:"a"}\n!m\n')]:
        r = prog(cmd, td, "bad.ksh", src)
        check(f"{label} map error: {name}", r.returncode != 0
              and "key" in r.stderr, r.stdout + r.stderr)

    # string channels
    r = prog(cmd, td, "ch.ksh",
             'ch:=chnews(0)\n$w(x:i):i{chsends(ch,"ping")\n^x}\n'
             'h:=spn(w,0)\n!chrecvs(ch),join(h)\n'
             '!chsendts(ch,"x",20),fe()\n')
    check(f"{label} string channel rendezvous",
          r.stdout.startswith("ping 0\nfalse"), r.stdout + r.stderr)
    r = prog(cmd, td, "ch2.ksh",
             'ch:=chnew(1)\n??{chsends(ch,"x")}:{!ex()}\n'
             'cs:=chnews(1)\n??{chsend(cs,1)}:{!ex()}\n')
    check(f"{label} channel kind mismatch R111",
          r.stdout.count("channel operation") == 2, r.stdout + r.stderr)

    # hush dry-run
    side = Path(td) / f"hush-side-{label}.txt"
    r = prog(cmd, td, "hush.ksh",
             f'hush(true)\n!"no"\nerr("no")\nout("no")\n'
             f'!fw("{side}","x"),sys("true")\n!hush(false)\n!"yes"\n')
    check(f"{label} hush suppresses + no side effects",
          r.stdout == "true\nyes\n" and r.stderr == ""
          and not side.exists(), r.stdout + r.stderr)

    # REPL: side effects / output do not repeat
    repl_file = Path(td) / f"repl-{label}.txt"
    inp = (f'x:=5\n!x\nfa("{repl_file}","B")\n!fr("{repl_file}")\n'
           f'err("oops")\n!x*2\n:q\n')
    r = run(cmd, ["repl"], inp=inp, cwd=td)
    check(f"{label} repl no-repeat",
          r.stdout == "5\ntrue\nB\n10\n" and r.stderr.count("oops") == 1
          and repl_file.read_text() == "B",
          repr(r.stdout) + repr(r.stderr))

    # stack guard + fast tail call
    r = prog(cmd, td, "deep.ksh",
             '$f(n:i):i{?n<=0{^0}^f(n-1)}\n!f(1000000)\n')
    check(f"{label} deep recursion R110 (no segfault)",
          r.returncode == 1 and "R110" in r.stderr,
          f"rc={r.returncode} {r.stderr}")
    r = prog(cmd, td, "deep.ksh",
             '$f(n:i):i{?n<=0{^0}^f(n-1)}\n!f(1000000)\n',
             args=("--fast", "run"))
    check(f"{label} --fast tail recursion constant stack",
          r.returncode == 0 and r.stdout == "0\n", r.stdout + r.stderr)
    r = prog(cmd, td, "fib.ksh",
             '$fib(n:i):i{?n<2{^n}^fib(n-1)+fib(n-2)}\n!fib(20)\n',
             args=("--fast", "emit-c"))
    check(f"{label} --fast emit-c drops noinline",
          "KS_NOINLINE __attribute__" not in r.stdout
          and "#define KS_NOINLINE\n" in r.stdout, r.stderr)
    r = prog(cmd, td, "trace.ksh",
             '$inner(x:i):i{^x/0}\n$outer(x:i):i{^inner(x)}\n!outer(1)\n')
    check(f"{label} default trace exact",
          r.returncode == 1 and "inner" in r.stderr and "outer" in r.stderr,
          r.stderr)

    # string split/count correctness (dense + edge cases)
    r = prog(cmd, td, "str.ksh",
             '!sp("a,,b,",","),sp("",","),sp("x",""),sp("::","::")\n'
             '!cnt("aaaa","aa"),cnt("abc",""),cnt("abc","d"),cnt("aaa","a")\n'
             '!jn(sp("a,b,c",","),"-")\n')
    check(f"{label} split/cnt edges",
          r.stdout == '["a", "", "b", ""] [""] ["x"] ["", ""]\n'
                      '2 0 0 3\na-b-c\n', r.stdout + r.stderr)

    # LSP incremental sync + definition
    lsp = Lsp(cmd)
    uri = "file:///tmp/v66-lsp.ksh"
    r = lsp.request(1, "initialize", {})
    caps = r["result"]["capabilities"]
    check(f"{label} lsp sync=2 + definitionProvider",
          caps.get("textDocumentSync") == 2
          and caps.get("definitionProvider") is True, json.dumps(caps))
    text = "$add(a:i,b:i):i{^a+b}\nx:=add(1,2)\n!x\n"
    lsp.notify("textDocument/didOpen",
               {"textDocument": {"uri": uri, "text": text}})
    # ranged edit: add(1,2) -> add(3,4)  (line 1, chars 7..10 = "1,2")
    diag = lsp.notify("textDocument/didChange", {
        "textDocument": {"uri": uri},
        "contentChanges": [{
            "range": {"start": {"line": 1, "character": 7},
                      "end": {"line": 1, "character": 10}},
            "text": "3,4"}]})
    check(f"{label} lsp incremental edit no diagnostics",
          diag["params"]["diagnostics"] == [], json.dumps(diag))
    # multi-line ranged edit: replace "!x\n" with "!add(3,4)\n"
    diag = lsp.notify("textDocument/didChange", {
        "textDocument": {"uri": uri},
        "contentChanges": [{
            "range": {"start": {"line": 2, "character": 0},
                      "end": {"line": 2, "character": 2}},
            "text": "!add(3,4)"}]})
    check(f"{label} lsp incremental edit 2 clean",
          all(d["severity"] != 1 for d in diag["params"]["diagnostics"]),
          json.dumps(diag))
    r = lsp.request(2, "textDocument/definition", {
        "textDocument": {"uri": uri},
        "position": {"line": 2, "character": 2}})
    loc = r.get("result") or {}
    check(f"{label} lsp go-to-definition",
          loc.get("uri") == uri
          and loc.get("range", {}).get("start", {}).get("line") == 0,
          json.dumps(r))
    r = lsp.request(3, "textDocument/definition", {
        "textDocument": {"uri": uri},
        "position": {"line": 1, "character": 0}})
    check(f"{label} lsp definition of variable",
          (r.get("result") or {}).get("range", {}).get(
              "start", {}).get("line") == 1, json.dumps(r))
    # full-sync fallback still works
    diag = lsp.notify("textDocument/didChange", {
        "textDocument": {"uri": uri},
        "contentChanges": [{"text": "x:ni:={1:2}\n!x[1]\n"}]})
    check(f"{label} lsp full-sync fallback",
          diag["params"]["diagnostics"] == [], json.dumps(diag))
    lsp.close()


def main():
    with tempfile.TemporaryDirectory() as td:
        for label, cmd in [("py", PY)] + ([("self", [BIN])] if BIN else []):
            suite(label, cmd, td)
    print(f"\n{passed}/{passed + failed} pass")
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
