#!/usr/bin/env python3
"""v6.7 behaviour tests: TCP sockets (local, ephemeral ports), futures
(ui/await/awaitt/futall/futrace), UTF-8 codepoint builtins, generics
($id<T> monomorphization), LSP references/rename, docs site generator,
webserver example on a real socket -- python compiler aur (KSHANA_BIN
set ho to) self-hosted binary dono par."""
import json, os, subprocess, sys, tempfile, urllib.request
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


def prog(cmd, td, name, src, args=("run",)):
    f = Path(td) / name
    f.write_text(src)
    return run(cmd, list(args) + [str(f)], cwd=td)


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
        return self.read()

    def close(self):
        self.request(99, "shutdown", {})
        self.send({"jsonrpc": "2.0", "method": "exit", "params": {}})
        self.proc.wait(timeout=10)


def suite(label, cmd, td):
    # --- UTF-8 codepoints (Hindi text) ---
    r = prog(cmd, td, "u.ksh",
             '!ulen("नमस्ते"),uat("नमस्ते",0),ucode("अ",0),uchr(2309),'
             'uslice("नमस्ते दुनिया",0,6),uvalid("नमस्ते"),ulen("a😀b")\n')
    check(f"{label} utf8 hindi", r.stdout.strip()
          == "6 न 2309 अ नमस्ते sach 3", r.stdout + r.stderr)
    r = prog(cmd, td, "u2.ksh",
             's:=chr(255)\n!uvalid(s),ulen(s)\n'
             '!uat("abc",-1),ucode("abc",9),uslice("abcdef",2,4),'
             'uslice("abcdef",-3,99),uchr(1114112)==""\n')
    check(f"{label} utf8 edges", r.stdout.strip().splitlines()
          == ["jhooth 1", "c -1 cd def sach"], r.stdout + r.stderr)

    # --- futures ---
    r = prog(cmd, td, "f.ksh",
             "$work(n:i):i{slp(30);^n*n}\n"
             "f:=fut(work,7)\n!awaitt(f,0),await(f)\n"
             "fs:aui:=[fut(work,3),fut(work,4)]\n!futall(fs)\n"
             "$slow(n:i):i{slp(200);^n}\n"
             "rs:aui:=[fut(slow,1),fut(work,5)]\n!futrace(rs)\n")
    check(f"{label} futures", r.stdout.strip().splitlines()
          == ["[0, 0] 49", "[9, 16]", "25"], r.stdout + r.stderr)
    r = prog(cmd, td, "f2.ksh", "$w(n:i):i{^n}\nf:=fut(w,1)\n!await(f),await(f)\n")
    check(f"{label} future single-await", r.stdout.strip() == "1 0",
          r.stdout + r.stderr)
    r = prog(cmd, td, "f3.ksh", "x:=5\n!await(x)\n")
    check(f"{label} await type error", r.returncode != 0
          and "ui future" in r.stderr, r.stderr)

    # --- generics ---
    r = prog(cmd, td, "g.ksh",
             "$id<T>(x:T):T{^x}\n$first<T>(a:aT):T{^a[0]}\n"
             "$wrap<T>(x:T):aT{^[x,x]}\n"
             "!id(42),id(\"s\"),first([1,2]),first([\"a\"]),wrap(3),wrap(\"z\")\n"
             "%Point{x:i,y:i}\n"
             "p:=Point{3,4}\n!id(p).x\n")
    check(f"{label} generics basic+struct", r.stdout.strip().splitlines()
          == ["42 s 1 a [3, 3] [\"z\", \"z\"]", "3"], r.stdout + r.stderr)
    r = prog(cmd, td, "g2.ksh",
             "$id<T>(x:T):T{^x}\n$twice<T>(x:T):T{^id(id(x))}\n"
             "!twice(5),twice(\"a\")\n")
    check(f"{label} generics nested", r.stdout.strip() == "5 a",
          r.stdout + r.stderr)
    r = prog(cmd, td, "g3.ksh", "$id<T>(x:T):T{^x}\n$get(){^5}\ny:=get()\n!id(y)\n")
    check(f"{label} generics infer-fail error", r.returncode != 0
          and "infer nahi hua" in r.stderr, r.stderr)
    r = prog(cmd, td, "g4.ksh",
             "$pair<T>(a:T,b:T):T{^a}\n!pair(1,\"s\")\n")
    check(f"{label} generics conflict error", r.returncode != 0
          and "do type" in r.stderr, r.stderr)
    src = "$id<T>(x:T):T{^x}\n!id(1)\n"
    r = prog(cmd, td, "g5.ksh", src, args=("fmt",))
    check(f"{label} generics fmt stable", r.stdout == src, r.stdout)

    # --- TCP sockets: server future + client, error-as-value ---
    r = prog(cmd, td, "tcp.ksh",
             "srv:=tcplisten(0)\nport:=tcpport(srv)\n"
             "$serve(fd:i):i{c:=tcpacceptt(fd,5000);req:=tcprecv(c,4096);"
             "tcpsend(c,\"pong:\"+req);tcpclose(c);^1}\n"
             "sf:=fut(serve,srv)\n"
             "cli:=tcpconnect(\"127.0.0.1\",port)\n"
             "tcpsend(cli,\"ping\")\n"
             "!tcprecv(cli,4096)\n"
             "tcpclose(cli)\n"
             "!await(sf),tcpclose(srv)\n"
             "!tcpconnect(\"127.0.0.1\",port)<0,tcperr()!=\"\"\n"
             "!tcplisten(-1)<0||true\n")
    check(f"{label} tcp echo", r.stdout.strip().splitlines()
          == ["pong:ping", "1 sach", "sach sach", "sach"],
          r.stdout + r.stderr)
    r = prog(cmd, td, "tcp2.ksh",
             "srv:=tcplisten(0)\n!tcpacceptt(srv,30),tcperr()\n"
             "tcpclose(srv)\n")
    check(f"{label} tcp accept timeout",
          r.stdout.strip() == "-1 timeout", r.stdout + r.stderr)
    r = prog(cmd, td, "tcp3.ksh", "hush(true)\nfd:=tcplisten(0)\ne:=tcperr()\nhush(false)\n!fd,e\n")
    check(f"{label} tcp hush", r.stdout.strip()
          == "-1 hush: socket not opened", r.stdout + r.stderr)

    # --- LSP references / rename ---
    lsp = Lsp(cmd)
    r = lsp.request(1, "initialize", {})
    caps = r["result"]["capabilities"]
    check(f"{label} lsp rename caps",
          caps.get("referencesProvider") is True
          and caps.get("renameProvider", {}).get("prepareProvider") is True,
          json.dumps(caps))
    uri = "file:///tmp/v67.ksh"
    text = ("$double(n:i):i{^n*2}\nx:=double(21) # double comment\n"
            "y:=\"double string\"\n!double(x)\n")
    lsp.notify("textDocument/didOpen",
               {"textDocument": {"uri": uri, "text": text}})
    pos = {"textDocument": {"uri": uri},
           "position": {"line": 3, "character": 2}}
    r = lsp.request(2, "textDocument/references", pos)
    refs = [(x["range"]["start"]["line"], x["range"]["start"]["character"])
            for x in r.get("result") or []]
    check(f"{label} lsp references skip string/comment",
          refs == [(0, 1), (1, 3), (3, 1)], json.dumps(r))
    r = lsp.request(3, "textDocument/prepareRename", pos)
    check(f"{label} lsp prepareRename",
          (r.get("result") or {}).get("start") == {"line": 3, "character": 1},
          json.dumps(r))
    r = lsp.request(4, "textDocument/rename",
                    dict(pos, newName="twice"))
    edits = (r.get("result") or {}).get("changes", {}).get(uri, [])
    check(f"{label} lsp rename edits",
          len(edits) == 3
          and all(e["newText"] == "twice" for e in edits), json.dumps(r))
    r = lsp.request(5, "textDocument/rename", dict(pos, newName="abs"))
    check(f"{label} lsp rename rejects builtin",
          r.get("result") is None, json.dumps(r))
    lsp.close()

    # --- webserver example on a real socket ---
    proc = subprocess.Popen(
        cmd + ["run", str(ROOT / "examples" / "webserver.ksh"),
               "--", "0", "1"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        line = proc.stdout.readline().strip()
        port = int(line.split()[1])
        with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/namaste", timeout=10) as resp:
            body = resp.read().decode("utf-8")
        out, _ = proc.communicate(timeout=30)
        check(f"{label} webserver example",
              "नमस्ते दुनिया" in body and "served 1" in out,
              line + body + out)
    finally:
        if proc.poll() is None:
            proc.kill()


def docs_site(td):
    out = Path(td) / "site"
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_docs.py"),
                        "--out", str(out)],
                       capture_output=True, text=True, timeout=120)
    check("docs site builds", r.returncode == 0, r.stderr)
    index = (out / "index.html").read_text() if (out / "index.html").exists() else ""
    gallery = (out / "examples.html").read_text() \
        if (out / "examples.html").exists() else ""
    check("docs site index+gallery",
          "KSHANA" in index and "webserver.ksh" in gallery
          and "tcplisten" in gallery, index[:200] + gallery[:200])
    pages = list(out.glob("*.html"))
    check("docs site pages", len(pages) >= 8, str(pages))


def main():
    with tempfile.TemporaryDirectory() as td:
        for label, cmd in [("py", PY)] + ([("self", [BIN])] if BIN else []):
            suite(label, cmd, td)
        docs_site(td)
    print(f"\n{passed}/{passed + failed} pass")
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
