#!/usr/bin/env python3
"""v6.4 behaviour tests: fuzz regressions, memory-safety fixes, security
hardening (HTTP protocol allowlist, curl @file body, header CRLF, package
name/url/ref validation, pkg: import containment), numeric literal range,
nesting depth limit, invalid UTF-8/NUL source -- python compiler aur
(KSHANA_BIN set ho to) self-hosted binary dono par.

ASan/UBSan: CC ko sanitizer wrapper par set karke chalao, jaise
  CC=/path/cc-asan ASAN_OPTIONS=detect_leaks=0 python3 run_v64_tests.py
"""
import http.server
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = [sys.executable, str(ROOT / "bootstrap" / "compiler.py")]
BIN = os.environ.get("KSHANA_BIN", "")
COMPILERS = [("py", PY)] + ([("self", [BIN])] if BIN else [])
passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    print(f"{'PASS' if cond else 'FAIL'} {name}"
          + (f" {detail}" if not cond else ""))
    passed, failed = passed + bool(cond), failed + (not cond)


def run(cmd, args, inp=None, env=None, cwd=None, timeout=120):
    e = dict(os.environ)
    if env:
        e.update(env)
    return subprocess.run(cmd + args, input=inp, capture_output=True,
                          text=True, env=e, cwd=cwd, timeout=timeout)


def run_src(cmd, src, env=None, cwd=None):
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "prog.ksh"
        if isinstance(src, bytes):
            f.write_bytes(src)
        else:
            f.write_text(src)
        return run(cmd, ["run", str(f)], env=env, cwd=cwd)


def check_src(cmd, src, env=None):
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "prog.ksh"
        if isinstance(src, bytes):
            f.write_bytes(src)
        else:
            f.write_text(src)
        return run(cmd, ["check", str(f)], env=env)


for label, cmd in COMPILERS:
    # --- memory safety regressions (found by ASan/fuzz) ---
    r = run_src(cmd, '!hex("")=="",hex("ab"),unhex("")==""\n')
    check(f"{label} hex empty terminator",
          r.returncode == 0 and r.stdout == "sach 6162 sach\n", r.stdout + r.stderr)
    r = run_src(cmd, '!b64d("aGVsbG8"),b64e(""),b64d("")==""\n')
    check(f"{label} b64 edges", r.stdout == "hello  sach\n", r.stdout)
    # rpt multiplication overflow used to heap-overflow (ASan); now R102
    r = run_src(cmd, '!|rpt("abcd",4611686018427387904)|\n')
    check(f"{label} rpt overflow R102 not crash",
          r.returncode == 1 and "R102" in r.stderr, r.stderr[:200])
    r = run_src(cmd, '!|padl("x",9223372036854775807,"*")|\n')
    check(f"{label} padl overflow R102 not crash",
          r.returncode == 1 and "R102" in r.stderr, r.stderr[:200])
    r = run_src(cmd, 'a:as:=[]\n@k:0..999{a<<ts(k)}\n!|jn(a,",")|\n')
    check(f"{label} join many parts", r.stdout.strip() == "3889", r.stdout)
    r = run_src(cmd, '!abs(-9223372036854775807-1)\n!ti("99999999999999999999999")\n'
                     '!chr(0)=="",chr(256)==""\n')
    check(f"{label} int edges",
          r.stdout == "-9223372036854775808\n9223372036854775807\nsach sach\n",
          r.stdout)

    # --- numeric literal range (E105) ---
    for src, needle in [("x:=1e999\n", "E105"),
                        ("x:=99999999999999999999999\n", "E105"),
                        ("x:=9223372036854775808\n", "E105")]:
        r = check_src(cmd, src)
        check(f"{label} literal range {src.strip()}",
              r.returncode == 1 and needle in r.stderr, r.stderr[:160])
    r = run_src(cmd, "!9223372036854775807\n!1e308>0.0\n")
    check(f"{label} literal max ok", r.stdout == "9223372036854775807\nsach\n",
          r.stdout + r.stderr)

    # --- nesting depth limit (E105), no segfault/hang ---
    for name, src in [
            ("paren", "x:=" + "(" * 5000 + "1" + ")" * 5000 + "\n"),
            ("binop", "x:=" + "1+" * 5000 + "1\n"),
            ("block", "?" + "sach{?" * 3000 + "sach{!1}" + "}" * 3000 + "\n"),
            ("unary", "x:=" + "- " * 5000 + "1\n"),
            ("postfix", "a:ai:=[1]\n!a" + "[0]" * 5000 + "\n")]:
        r = check_src(cmd, src)
        check(f"{label} depth limit {name}",
              r.returncode == 1 and "E105" in r.stderr, r.stderr[:160])
    r = run_src(cmd, "x:=" + "(" * 200 + "41+1" + ")" * 200 + "\n!x\n")
    check(f"{label} depth 200 ok", r.stdout == "42\n", r.stdout + r.stderr)

    # --- invalid source bytes: clean E100, no traceback ---
    for name, data in [("utf8", b'x:="\xff\xfe"\n!x\n'),
                       ("nul", b"\x00\x01\x02"),
                       ("overlong", b'x:="\xc0\xaf"\n')]:
        r = check_src(cmd, data)
        check(f"{label} bad source {name}",
              r.returncode == 1 and "E100" in r.stderr
              and "Traceback" not in r.stderr, r.stderr[:200])

    # --- lex errors: same message/code both compilers ---
    r = check_src(cmd, 'x:="abc\n')
    check(f"{label} unterminated string E102",
          r.returncode == 1 and "E102" in r.stderr
          and "string band nahi" in r.stderr, r.stderr[:200])
    r = check_src(cmd, 'x:="a\\qb"\n')
    check(f"{label} unknown escape E102",
          r.returncode == 1 and "E102" in r.stderr, r.stderr[:200])

    # --- HTTP security: protocol allowlist + shell quoting ---
    with tempfile.TemporaryDirectory() as td:
        secret = Path(td) / "secret.txt"
        secret.write_text("SECRET\n")
        r = run_src(cmd, f'!hget("file://{secret}")==""\n!fe()!=""\n')
        check(f"{label} hget file:// blocked",
              r.stdout == "sach\nsach\n", r.stdout + r.stderr)
        pwn = Path(td) / "pwn"
        r = run_src(cmd, f"!hget(\"x';touch {pwn};echo '\")\n")
        check(f"{label} hget shell injection blocked", not pwn.exists())

    # --- package validation ---
    with tempfile.TemporaryDirectory() as td:
        env = {"HOME": td}
        for spec in ["../evil", "..\\evil", "-oProxyCommand=x/y",
                     "ext::sh -c id", "fd::1"]:
            r = run(cmd, ["install", spec], env=env, cwd=td)
            check(f"{label} install rejects {spec!r}",
                  r.returncode != 0
                  and not (Path(td) / "evil").exists(), r.stderr[:160])
        r = run(cmd, ["remove", "../evil"], env=env, cwd=td)
        check(f"{label} remove traversal rejected", r.returncode != 0)
        r = run(cmd, ["remove", "..\\evil"], env=env, cwd=td)
        check(f"{label} remove backslash rejected", r.returncode != 0)
        # pkg: import containment
        r = run_src(cmd, '&"pkg:../../etc/passwd"\n!1\n', env=env)
        check(f"{label} pkg import traversal blocked",
              r.returncode == 1 and "E901" in r.stderr, r.stderr[:200])
        r = run_src(cmd, '&"pkg:foo/../../bar.ksh"\n!1\n', env=env)
        check(f"{label} pkg import sub traversal blocked",
              r.returncode == 1 and "E901" in r.stderr, r.stderr[:200])

# --- HTTP positive path + @file body + header CRLF (local server) ---
class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"hello-http"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        data = self.rfile.read(n)
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
port = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()
for label, cmd in COMPILERS:
    r = run_src(cmd, f'!hget("http://127.0.0.1:{port}/")\n'
                     f'!hcode("http://127.0.0.1:{port}/")\n')
    check(f"{label} http get+code", r.stdout == "hello-http\n200\n",
          r.stdout + r.stderr)
    # body "@/path" must be sent literally, not as file contents
    with tempfile.TemporaryDirectory() as td:
        secret = Path(td) / "s.txt"
        secret.write_text("FILESECRET")
        r = run_src(cmd, f'!hpost("http://127.0.0.1:{port}/","@{secret}")\n')
        check(f"{label} hpost @body literal",
              r.stdout.strip() == f"@{secret}", r.stdout)
    r = run_src(cmd, f'h:as:=["X-Test: a\\r\\nInjected: b"]\n'
                     f'!hgeth("http://127.0.0.1:{port}/",h)==""\n!fe()\n')
    check(f"{label} header CRLF rejected",
          r.stdout == "sach\ninvalid header (CR/LF)\n", r.stdout + r.stderr)
server.shutdown()

print(f"\n{passed}/{passed + failed} v6.4 tests pass")
sys.exit(1 if failed else 0)
