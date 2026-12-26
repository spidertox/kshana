#!/usr/bin/env python3
"""v8.52 tests: production security round 2 (package + router).

Package findings fixed (reproduced on v8.51, both compilers):
escaping symlinks in a package (local copy silently copied the
target content; git clone + meta write followed a planted
.kshana-meta.json symlink and overwrote an arbitrary file),
publish writing through a planted registry index.json symlink,
pkg: entry/subpath symlink escape, manifest name/version/entry
not validated on install, loose semver prerelease
(1.0.0-../../evil published), git URL whitespace/:: transports,
remote registry index pointing at a local path, registry cache
poisoning (foreign repo in the cache slot), plaintext http/git
sources silent, unbounded http index, lockfile entries
unvalidated, predictable self-compiler temp names.
Router findings fixed: Content-Length "5abc"/"0x5"/"5, 5"
accepted as 5/0/5, space-before-colon and no-colon header lines
accepted/ignored, obs-fold accepted, duplicate/unknown
Transfer-Encoding silently reinterpreted, "xchunked" treated as
chunked, bad HTTP version and absolute-form accepted, control
bytes in header values, no default read timeout (slowloris),
oversized headers dropped without 431. Already safe and kept:
CL+TE -> 400, duplicate differing CL -> 400, chunk extensions +
valid trailers, body caps, method-override header NOT honored.
Both compilers, offline (localhost only)."""
import hashlib
import http.server
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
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


def run(cmd, args, cwd, home, timeout=180):
    env = {**os.environ, "HOME": str(home)}
    return subprocess.run(cmd + args, capture_output=True, text=True,
                          cwd=cwd, env=env, timeout=timeout)


def git(cwd, *a):
    subprocess.run(["git", "-C", str(cwd), "-c", "user.email=t@t",
                    "-c", "user.name=t", *a], check=True,
                   capture_output=True)


def mypkg(td, name="mypkg", version="1.0.0", manifest=None):
    pkg = Path(td) / name
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / f"{name}.ksh").write_text(f"${name}():i{{^7}}\n")
    (pkg / "kshana.json").write_text(json.dumps(
        manifest or {"name": name, "version": version}))
    return pkg


def package_suite(label, cmd, td):
    td = Path(td)
    home = td / "home"; home.mkdir()
    work = td / "work"; work.mkdir()

    # escaping symlink in local package: rejected, secret not copied
    secret = td / "secret.txt"; secret.write_text("TOPSECRET\n")
    pkg = mypkg(td, "linkpkg")
    os.symlink(secret, pkg / "stolen.txt")
    r = run(cmd, ["install", str(pkg)], work, home)
    dest = home / ".kshana/packages/linkpkg"
    check(f"{label} pkg escaping symlink rejected",
          r.returncode == 1 and "symlink" in r.stderr
          and not dest.exists(), r.stdout + r.stderr)

    # git package with planted meta symlink: victim untouched
    victim = td / "victim.txt"; victim.write_text("ORIGINAL\n")
    pkg = mypkg(td, "evilpkg")
    os.symlink(victim, pkg / ".kshana-meta.json")
    git(pkg, "init", "-q"); git(pkg, "add", "-A")
    git(pkg, "commit", "-qm", "x"); git(pkg, "tag", "v1.0.0")
    r = run(cmd, ["install", f"{pkg}@^1.0.0"], work, home)
    check(f"{label} pkg meta symlink cannot overwrite",
          r.returncode == 1 and victim.read_text() == "ORIGINAL\n",
          r.stdout + r.stderr)

    # clean install, then entry/subpath symlink escape on import
    pkg = mypkg(td, "cleanpkg")
    r = run(cmd, ["install", str(pkg)], work, home)
    dest = home / ".kshana/packages/cleanpkg"
    outside = td / "outside.ksh"; outside.write_text("$pwned():i{^99}\n")
    (dest / "cleanpkg.ksh").unlink()
    os.symlink(outside, dest / "cleanpkg.ksh")
    os.symlink(outside, dest / "sub.ksh")
    prog = work / "main.ksh"
    prog.write_text('&"pkg:cleanpkg"\n!pwned()\n')
    r1 = run(cmd, ["run", str(prog)], work, home)
    prog.write_text('&"pkg:cleanpkg/sub.ksh"\n!pwned()\n')
    r2 = run(cmd, ["run", str(prog)], work, home)
    check(f"{label} pkg entry/subpath symlink escape blocked",
          r1.returncode != 0 and "99" not in r1.stdout
          and r2.returncode != 0 and "99" not in r2.stdout,
          r1.stdout + r1.stderr + r2.stdout + r2.stderr)

    # manifest validation on install
    bad = mypkg(td, "namepkg", manifest={"name": "other",
                                         "version": "1.0.0"})
    r1 = run(cmd, ["install", str(bad)], work, home)
    bad = mypkg(td, "verpkg", manifest={"name": "verpkg",
                                        "version": "1.0.0-../../evil"})
    r2 = run(cmd, ["install", str(bad)], work, home)
    bad = mypkg(td, "entrypkg", manifest={"name": "entrypkg",
                                          "version": "1.0.0",
                                          "entry": "../../etc/passwd"})
    r3 = run(cmd, ["install", str(bad)], work, home)
    check(f"{label} pkg manifest name/version/entry validated",
          r1.returncode == 1 and r2.returncode == 1
          and r3.returncode == 1,
          r1.stderr + r2.stderr + r3.stderr)

    # publish: index symlink, bad version, plaintext warning
    reg = td / "reg"; reg.mkdir()
    victim2 = td / "victim2.txt"; victim2.write_text("ORIGINAL2\n")
    os.symlink(victim2, reg / "index.json")
    pkg = mypkg(td, "pubpkg")
    r = run(cmd, ["publish", "--registry", str(reg),
                  "--source", "https://example.com/pubpkg.git"],
            pkg, home)
    ok1 = r.returncode == 1 and victim2.read_text() == "ORIGINAL2\n"
    bad = mypkg(td, "pubbad", manifest={"name": "pubbad",
                                        "version": "1.0.0-rc 1"})
    r = run(cmd, ["publish", "--dry-run",
                  "--source", "https://example.com/pubbad.git"],
            bad, home)
    ok2 = r.returncode == 1
    r = run(cmd, ["publish", "--dry-run",
                  "--source", "http://example.com/pubpkg.git"],
            pkg, home)
    ok3 = r.returncode == 0 and "plaintext" in r.stderr
    check(f"{label} publish symlink/version/plaintext",
          ok1 and ok2 and ok3, r.stdout + r.stderr)

    # worked example: publish to local registry, install by name
    src = mypkg(td, "demopkg")
    git(src, "init", "-q"); git(src, "add", "-A")
    git(src, "commit", "-qm", "x"); git(src, "tag", "v1.0.0")
    reg2 = td / "reg2"; reg2.mkdir()
    r1 = run(cmd, ["publish", "--registry", str(reg2),
                   "--source", str(src)], src, home)
    home2 = td / "home2"; home2.mkdir()
    r2 = run(cmd, ["install", "demopkg@^1.0.0", "--index", str(reg2)],
             work, home2)
    prog = work / "use.ksh"
    prog.write_text('&"pkg:demopkg"\n!demopkg()\n')
    r3 = run(cmd, ["run", str(prog)], work, home2)
    check(f"{label} publish->install worked example",
          r1.returncode == 0 and r2.returncode == 0
          and r3.stdout.strip() == "7",
          r1.stderr + r2.stdout + r2.stderr + r3.stdout + r3.stderr)

    # remote (http) index must not point at a local path
    secretpkg = mypkg(td, "secretpkg")
    (secretpkg / "data.txt").write_text("TOPSECRET\n")
    index = {"packages": {"secretpkg": {"source": str(secretpkg),
                                        "versions": ["1.0.0"]}}}
    idxfile = td / "index.json"; idxfile.write_text(json.dumps(index))
    handler = lambda *a, **k: http.server.SimpleHTTPRequestHandler(
        *a, directory=str(td), **k)
    httpd = http.server.HTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{httpd.server_port}/index.json"
        r = run(cmd, ["install", "secretpkg", "--index", url],
                work, home)
    finally:
        httpd.shutdown()
    check(f"{label} remote index local source rejected",
          r.returncode == 1
          and not (home / ".kshana/packages/secretpkg").exists(),
          r.stdout + r.stderr)

    # registry cache poisoning: foreign repo in cache slot ignored
    spec = "https://example.com/registry.git"
    cache = home / ".kshana/registry" / \
        hashlib.sha256(spec.encode()).hexdigest()[:16]
    cache.mkdir(parents=True)
    (cache / "index.json").write_text(json.dumps(
        {"packages": {"poison": {"source": "x/y",
                                 "versions": ["1.0.0"]}}}))
    git(cache, "init", "-q"); git(cache, "add", "-A")
    git(cache, "commit", "-qm", "x")
    git(cache, "remote", "add", "origin",
        "https://evil.example/registry.git")
    r = run(cmd, ["install", "poison", "--index", spec], work, home)
    check(f"{label} registry cache poisoning ignored",
          r.returncode == 1 and "poison" not in r.stdout,
          r.stdout + r.stderr)

    # lockfile tampering + git option injection specs
    lockdir = td / "lockwork"; lockdir.mkdir()
    oks = []
    for entry in ({"../evil": {"source": "x/y", "version": "1.0.0"}},
                  {"evil": {"source": "x/y", "ref": "--upload-pack=id"}},
                  {"evil": {"source": "x/y", "commit": "zzzzzzz"}},
                  {"evil": {"source": "x/y",
                            "version": "1.0.0-../../x"}}):
        (lockdir / "kshana.lock").write_text(json.dumps(
            {"version": 1, "packages": entry}))
        r = run(cmd, ["install", "--locked"], lockdir, home)
        oks.append(r.returncode == 1)
    for spec in ("ext::sh -c id", "https://example.com/x.git#../evil",
                 "https://example.com/x y.git"):
        r = run(cmd, ["install", spec], work, home)
        oks.append(r.returncode == 1)
    check(f"{label} lockfile tamper + git injection rejected",
          all(oks), str(oks))


ROUTER_CASES = [
    ("cl-5abc", b"POST /a HTTP/1.1\r\nHost: x\r\nContent-Length: 5abc\r\n\r\nhello", 400),
    ("cl-0x5", b"POST /a HTTP/1.1\r\nHost: x\r\nContent-Length: 0x5\r\n\r\nhello", 400),
    ("cl-comma", b"POST /a HTTP/1.1\r\nHost: x\r\nContent-Length: 5, 5\r\n\r\nhello", 400),
    ("cl-space-colon", b"POST /a HTTP/1.1\r\nHost: x\r\nContent-Length : 5\r\n\r\nhello", 400),
    ("no-colon", b"POST /a HTTP/1.1\r\nHost: x\r\nContent-Length 5\r\n\r\nhello", 400),
    ("obs-fold", b"POST /a HTTP/1.1\r\nHost: x\r\nContent-Length: 5\r\n folded\r\n\r\nhello", 400),
    ("dup-te", b"POST /a HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\nTransfer-Encoding: identity\r\n\r\n5\r\nhello\r\n0\r\n\r\n", 400),
    ("te-xchunked", b"POST /a HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: xchunked\r\n\r\n5\r\nhello\r\n0\r\n\r\n", 400),
    ("te-gzip", b"POST /a HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: gzip\r\n\r\nhello", 400),
    ("bad-version", b"GET /a HTTP/9.9\r\nHost: x\r\n\r\n", 400),
    ("absolute-form", b"GET http://evil.example/a HTTP/1.1\r\nHost: x\r\n\r\n", 400),
    ("ctrl-header", b"GET /a HTTP/1.1\r\nHost: x\r\nX-A: b\x01c\r\n\r\n", 400),
    ("cl-plus-te", b"POST /a HTTP/1.1\r\nHost: x\r\nContent-Length: 5\r\nTransfer-Encoding: chunked\r\n\r\n0\r\n\r\n", 400),
    ("dup-cl-diff", b"POST /a HTTP/1.1\r\nHost: x\r\nContent-Length: 5\r\nContent-Length: 6\r\n\r\nhello!", 400),
    ("dup-cl-same", b"POST /a HTTP/1.1\r\nHost: x\r\nContent-Length: 5\r\nContent-Length: 5\r\n\r\nhello", 200),
    ("chunk-ext-trailer", b"POST /a HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n5;foo=bar\r\nhello\r\n0\r\nX-Trailer: y\r\n\r\n", 200),
    ("chunk-bad-trailer", b"POST /a HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n5\r\nhello\r\n0\r\nBad Trailer\r\n\r\n", 400),
    ("method-override-ignored", b"POST /a HTTP/1.1\r\nHost: x\r\nX-HTTP-Method-Override: DELETE\r\nContent-Length: 0\r\n\r\n", 200),
    ("many-headers", b"GET /a HTTP/1.1\r\nHost: x\r\n" + b"".join(b"X-H%d: v\r\n" % i for i in range(120)) + b"\r\n", 400),
    ("normal", b"GET /a?n=1 HTTP/1.1\r\nHost: x\r\n\r\n", 200),
]


def router_suite(label, cmd, td):
    td = Path(td)
    src = (f'&"{ROOT}/stdlib/kweb.ksh"\n%H{{tag:s}}\n'
           '$H.handle(req:ms):s{^krtext(req["method"]+" "+req["path"]'
           '+" body="+req["body"])}\n'
           'krroute("*","/*",H{"h"})\n'
           's:=tcplisten(0)\n!"listening "+ts(tcpport(s))\nout("")\n'
           f'!"served "+ts(krservefd(s,{len(ROUTER_CASES)}))\n')
    srv = td / "srv.ksh"; srv.write_text(src)
    proc = subprocess.Popen(cmd + ["run", str(srv)], cwd=td,
                            stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    results = {}
    try:
        port = int(proc.stdout.readline().split()[-1])
        for name, raw, _want in ROUTER_CASES:
            with socket.create_connection(("127.0.0.1", port),
                                          timeout=10) as s:
                s.sendall(raw.replace(b"\r\n\r\n", b"\r\nConnection: close\r\n\r\n", 1)
                          if b"Connection:" not in raw else raw)
                s.settimeout(10)
                data = b""
                try:
                    while True:
                        chunk = s.recv(4096)
                        if not chunk:
                            break
                        data += chunk
                except socket.timeout:
                    data += b"<TIMEOUT>"
            results[name] = data
        proc.wait(timeout=30)
    finally:
        if proc.poll() is None:
            proc.kill()
    bad = []
    for name, _raw, want in ROUTER_CASES:
        data = results.get(name, b"")
        code = int(data.split(b" ")[1]) if data.startswith(b"HTTP/") else 0
        if code != want:
            bad.append(f"{name}={code}!={want}")
    override = results.get("method-override-ignored", b"")
    check(f"{label} router strict parsing ({len(ROUTER_CASES)} cases)",
          not bad and b"POST /a" in override, "; ".join(bad))

    # slowloris: per-read timeout drops a partial header
    src = (f'&"{ROOT}/stdlib/kweb.ksh"\n%H{{tag:s}}\n'
           '$H.handle(req:ms):s{^krtext("hi")}\n'
           'krget("/",H{"h"})\nkr_readtimeout:=300\n'
           's:=tcplisten(0)\n!"listening "+ts(tcpport(s))\nout("")\n'
           '!"served "+ts(krservefd(s,1))\n')
    srv.write_text(src)
    proc = subprocess.Popen(cmd + ["run", str(srv)], cwd=td,
                            stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    try:
        port = int(proc.stdout.readline().split()[-1])
        t0 = time.time()
        with socket.create_connection(("127.0.0.1", port),
                                      timeout=10) as s:
            s.sendall(b"GET / HTTP/1.1\r\nHost: x")
            s.settimeout(10)
            data = s.recv(4096)
        elapsed = time.time() - t0
        # dropped connection served 0; one normal request ends it
        with socket.create_connection(("127.0.0.1", port),
                                      timeout=10) as s2:
            s2.sendall(b"GET / HTTP/1.1\r\nHost: x\r\n"
                       b"Connection: close\r\n\r\n")
            s2.settimeout(10)
            while s2.recv(4096):
                pass
        proc.wait(timeout=30)
    finally:
        if proc.poll() is None:
            proc.kill()
    check(f"{label} router slowloris read timeout",
          data == b"" and elapsed < 5, f"data={data!r} t={elapsed:.1f}")

    # static file helper: containment incl. symlink escape
    www = td / "www"; www.mkdir()
    (www / "ok.txt").write_text("hello static\n")
    secret = td / "secret.txt"; secret.write_text("TOPSECRET\n")
    os.symlink(secret, www / "leak.txt")
    prog = td / "static.ksh"
    prog.write_text(
        f'&"{ROOT}/stdlib/kweb.ksh"\n'
        f'!krstaticfile("{www}","/ok.txt")\n'
        f'!has(krstaticfile("{www}","/../secret.txt"),"TOPSECRET")\n'
        f'!has(krstaticfile("{www}","/leak.txt"),"TOPSECRET")\n'
        f'!has(krstaticfile("{www}","/%2e%2e/secret.txt"),"TOPSECRET")\n')
    r = subprocess.run(cmd + ["run", str(prog)], capture_output=True,
                       text=True, cwd=td, timeout=180)
    check(f"{label} krstaticfile containment",
          "hello static" in r.stdout
          and r.stdout.count("false") == 3,
          r.stdout + r.stderr)


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            package_suite(label, cmd, td)
        with tempfile.TemporaryDirectory() as td:
            router_suite(label, cmd, td)
        r = subprocess.run(cmd + ["run",
                                  str(ROOT / "examples/v852.ksh")],
                           capture_output=True, text=True, timeout=300)
        check(f"{label} v852 example",
              "read timeout default ms: 30000" in r.stdout
              and "static traversal blocked: true" in r.stdout
              and "chunked bad trailer: bad" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.65.0",
              '"version":"8.65.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
