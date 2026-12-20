#!/usr/bin/env python3
"""v6 behaviour tests: REPL, package manager, strict-canonical, --debug,
JSON error context, runtime stack trace, HTTP headers, fmt comments."""
import json, os, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPILER = str(ROOT / "bootstrap" / "compiler.py")
passed = failed = 0

def run(args, inp=None, env=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    return subprocess.run([sys.executable, COMPILER] + args, input=inp,
                          capture_output=True, text=True, env=e, timeout=120)

def check(name, cond, detail=""):
    global passed, failed
    print(f"{'PASS' if cond else 'FAIL'} {name}" + (f" {detail}" if not cond else ""))
    passed, failed = passed + bool(cond), failed + (not cond)

with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    # REPL: state, expression print, function def, error survival
    r = run(["repl"], inp="x:=5\nx*2\n$f(n){^n*n}\nf(x)\nbadvar+1\nx+1\n:q\n")
    check("repl", r.stdout == "10\n25\n6\n" and r.returncode == 0,
          repr(r.stdout) + r.stderr)
    # package manager: install local dir, import pkg:name, list, remove
    pkg = td / "mypkg"; pkg.mkdir()
    (pkg / "mypkg.ksh").write_text("$double(n:i):i{^n*2}\n")
    home = {"HOME": str(td / "home")}
    r = run(["install", str(pkg)], env=home)
    check("pkg-install", r.returncode == 0 and "installed mypkg" in r.stdout,
          r.stdout + r.stderr)
    use = td / "use.ksh"; use.write_text('&"pkg:mypkg"\n!double(21)\n')
    r = run(["run", str(use)], env=home)
    check("pkg-import", r.stdout == "42\n", r.stdout + r.stderr)
    r = run(["list"], env=home)
    check("pkg-list", "mypkg" in r.stdout, r.stdout)
    r = run(["remove", "mypkg"], env=home)
    check("pkg-remove", r.returncode == 0, r.stdout + r.stderr)
    r = run(["run", str(use)], env=home)
    check("pkg-missing-error", r.returncode == 1 and "install" in r.stderr,
          r.stderr)
    # strict canonical
    strict = td / "strict.ksh"
    strict.write_text("x:=\"hi\"\ny:=1_000\ny++\n!x,y\n")
    r = run(["check", "--canonical", str(strict)])
    check("canonical-allows-aliases", r.returncode == 0, r.stderr)
    r = run(["check", "--strict-canonical", str(strict)])
    check("strict-canonical", r.returncode == 1
          and r.stderr.count("E104") == 2, r.stderr)
    # debug trace
    dbg = td / "dbg.ksh"; dbg.write_text("$f(n:i):i{^n+1}\n!f(1)\n")
    r = run(["run", "--debug", str(dbg)])
    check("debug-trace", r.stdout == "2\n" and "DBG enter f" in r.stderr
          and "DBG line 2" in r.stderr, r.stdout + r.stderr)
    # JSON error context + severity
    bad = td / "bad.ksh"; bad.write_text("x:=1\n!nosuchvar\n")
    r = run(["check", "--json-errors", str(bad)])
    err = json.loads(r.stderr)["error"]
    check("json-context", err["context"] == "!nosuchvar"
          and err["severity"] == "error", r.stderr)
    # runtime stack trace
    stk = td / "stk.ksh"
    stk.write_text("$f(n:i):i{^g(n)}\n$g(n:i):i{a:=[1];^a[n]}\n!f(5)\n")
    r = run(["run", "--debug", str(stk)])
    err = json.loads(r.stderr.strip().split("\n")[-1])["error"]
    check("runtime-stack", err["code"] == "R101"
          and err["stack"] == ["main:1", "f:1", "g:2"], r.stderr)
    # fmt preserves comments and is idempotent
    cm = td / "cm.ksh"
    cm.write_text("# hello\nx:=1 # trailing\n# before print\n!x\n")
    r1 = run(["fmt", str(cm)])
    cm2 = td / "cm2.ksh"; cm2.write_text(r1.stdout)
    r2 = run(["fmt", str(cm2)])
    check("fmt-comments", "# hello" in r1.stdout and "# trailing" in r1.stdout
          and r1.stdout == r2.stdout, r1.stdout + "---" + r2.stdout)
    # HTTP headers against a local server
    seen = {}
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            seen["auth"] = self.headers.get("Authorization")
            body = b'{"ok":true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)
        def do_HEAD(self):
            self.send_response(200)
            self.end_headers()
        def do_POST(self):
            seen["post_auth"] = self.headers.get("X-Test")
            length = int(self.headers.get("Content-Length", 0))
            seen["body"] = self.rfile.read(length).decode()
            self.send_response(201)
            self.end_headers()
            self.wfile.write(b"created")
        def log_message(self, *a):
            pass
    server = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    http = td / "http.ksh"
    http.write_text(
        f'!hgeth("http://127.0.0.1:{port}/", ["Authorization: Bearer abc"])\n'
        f'!hposth("http://127.0.0.1:{port}/", "payload", ["X-Test: yes"])\n'
        f'!has(hhead("http://127.0.0.1:{port}/"), "200")\n')
    r = run(["run", str(http)])
    server.shutdown()
    check("http-headers", r.stdout == '{"ok":true}\ncreated\nsach\n'
          and seen.get("auth") == "Bearer abc"
          and seen.get("post_auth") == "yes"
          and seen.get("body") == "payload",
          r.stdout + r.stderr + repr(seen))

print(f"\n{passed}/{passed + failed} v6 tests pass")
sys.exit(1 if failed else 0)
