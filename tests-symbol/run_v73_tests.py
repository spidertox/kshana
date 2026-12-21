#!/usr/bin/env python3
"""v7.3 tests: arena mark/reset/stats + mem report, thread-local
slots, router thread pool (concurrent slow handlers), chunked
request/response, 100-continue, smuggling guards, termux package
simulate, zig cross-compile windows/macos (skip if no zig).
Python compiler aur (KSHANA_BIN set ho to) self binary."""
import json
import os
import shutil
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


def run(cmd, args, cwd=None, env=None, timeout=180):
    e = dict(os.environ)
    e.update(env or {})
    return subprocess.run(cmd + args, capture_output=True, text=True,
                          cwd=cwd, env=e, timeout=timeout)


def prog(cmd, td, name, src, env=None):
    f = Path(td) / name
    f.write_text(src)
    return run(cmd, ["run", str(f)], cwd=td, env=env)


def suite(label, cmd, td):
    # arena scope: bounded live bytes over many rounds + nested marks
    r = prog(cmd, td, "mem.ksh",
             'base:=jnum(memstat(),"live_bytes")\n'
             '@round:0..49{\n'
             'm:=memmark()\n'
             's:=""\n@i:0..199{s+=rpt("x",1000)}\n'
             '?memreset(m)<=0{!"reset fail"}\n}\n'
             'after:=jnum(memstat(),"live_bytes")\n'
             '!after-base<65536,jnum(memstat(),"resets"),'
             'jnum(memstat(),"freed_bytes")>1000000\n'
             'a:=memmark()\nx:=rpt("a",5000)\n'
             'b:=memmark()\ny:=rpt("b",5000)\n'
             '!memreset(a)>0,memreset(b),memreset(a)\n'
             '!memreset(0),memreset(-5),memreset(65)\n')
    check(f"{label} arena mark/reset bounded+nested",
          r.stdout.strip().splitlines() == ["true 50 true",
                                            "true -1 -1",
                                            "-1 -1 -1"],
          r.stdout + r.stderr)

    # mem report env: JSON on stderr, stdout clean
    r = prog(cmd, td, "memrep.ksh",
             's:=rpt("x",100000)\n!"done",|s|\n',
             env={"KSHANA_MEM_REPORT": "1"})
    ok = False
    try:
        rep = json.loads(r.stderr.strip().splitlines()[-1])["kshana_mem"]
        ok = (rep["allocs"] >= 1 and rep["live_bytes"] >= 100000
              and rep["chunks"] >= 1 and rep["peak_chunks"] >= 1)
    except Exception:  # noqa: BLE001
        pass
    check(f"{label} KSHANA_MEM_REPORT leak report",
          ok and r.stdout.strip() == "done 100000",
          r.stdout + r.stderr)

    # thread-local isolation
    r = prog(cmd, td, "tls.ksh",
             'tlsset("who","main")\n'
             '$w(id:i):i{\n'
             'tlsset("who","w"+ts(id))\nslp(30)\n'
             '?tlsget("who")=="w"+ts(id){^1}\n^0\n}\n'
             'hs:ai:=[]\n@i:0..7{hs<<spn(w,i)}\n'
             'total:=0\n@h:hs{total+=join(h)}\n'
             '!total,tlsget("who")\n')
    check(f"{label} tlsset/tlsget thread isolation",
          r.stdout.strip() == "8 main", r.stdout + r.stderr)

    # router pool + chunked, real sockets
    srv = Path(td) / "poolsrv.ksh"
    srv.write_text(
        '&"stdlib/kweb.ksh"\n'
        '%Slow{tag:s}\n'
        '$Slow.handle(req:ms):s{slp(600);^krtext("slow")}\n'
        '%Echo{tag:s}\n'
        '$Echo.handle(req:ms):s{^krtext("echo:"+req["body"])}\n'
        '%Ch{tag:s}\n'
        '$Ch.handle(req:ms):s{^krchunked(200,"text/plain","chunked-reply")}\n'
        'krget("/slow",Slow{"s"})\n'
        'krpost("/echo",Echo{"e"})\n'
        'krget("/ch",Ch{"c"})\n'
        'kr_maxbody:=64\n'
        's:=tcplisten(0)\n!"listening "+ts(tcpport(s))\nout("")\n'
        '!"served "+ts(krservepoolfd(s,9,4))\n')
    proc = subprocess.Popen(cmd + ["run", str(srv)], cwd=td,
                            stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    try:
        port = int(proc.stdout.readline().split()[-1])

        def fetch(path, results, idx):
            c = socket.create_connection(("127.0.0.1", port), timeout=15)
            c.sendall(f"GET {path} HTTP/1.1\r\nHost: x\r\n"
                      "Connection: close\r\n\r\n".encode())
            data = b""
            while True:
                chunk = c.recv(4096)
                if not chunk:
                    break
                data += chunk
            results[idx] = data
            c.close()

        # 4 concurrent slow (600ms each): pool => ~0.6s, serial => 2.4s
        results = [b""] * 4
        t0 = time.time()
        threads = [threading.Thread(target=fetch,
                                     args=("/slow", results, i))
                   for i in range(4)]
        for th in threads:
            th.start()
        for th in threads:
            th.join()
        elapsed = time.time() - t0
        check(f"{label} router pool concurrent ({elapsed:.2f}s)",
              all(b"slow" in d for d in results) and elapsed < 1.8,
              f"{elapsed} {results!r}")

        # chunked request with extension + trailer, pipelined GET after
        c = socket.create_connection(("127.0.0.1", port), timeout=15)
        c.sendall(b"POST /echo HTTP/1.1\r\nHost: x\r\n"
                  b"Transfer-Encoding: chunked\r\n\r\n"
                  b"5;ext=1\r\nhello\r\n6\r\n world\r\n"
                  b"0\r\nX-Trailer: 1\r\n\r\n"
                  b"GET /ch HTTP/1.1\r\nHost: x\r\n"
                  b"Connection: close\r\n\r\n")
        data = b""
        while b"chunked-reply" not in data:
            chunk = c.recv(4096)
            if not chunk:
                break
            data += chunk
        c.close()
        check(f"{label} chunked request+trailer+pipelined chunked resp",
              b"echo:hello world" in data
              and b"Transfer-Encoding: chunked" in data
              and b"d\r\nchunked-reply\r\n0\r\n\r\n" in data,
              repr(data))

        # chunked + Content-Length = 400 smuggling guard
        c = socket.create_connection(("127.0.0.1", port), timeout=15)
        c.sendall(b"POST /echo HTTP/1.1\r\nHost: x\r\n"
                  b"Content-Length: 3\r\n"
                  b"Transfer-Encoding: chunked\r\n\r\n"
                  b"3\r\nabc\r\n0\r\n\r\n")
        d = c.recv(4096)
        c.close()
        check(f"{label} chunked+CL 400", b"400" in d, repr(d))

        # oversize chunked = 413 (maxbody 64)
        c = socket.create_connection(("127.0.0.1", port), timeout=15)
        c.sendall(b"POST /echo HTTP/1.1\r\nHost: x\r\n"
                  b"Transfer-Encoding: chunked\r\n\r\n"
                  b"64\r\n" + b"x" * 100 + b"\r\n0\r\n\r\n")
        d = c.recv(4096)
        c.close()
        check(f"{label} chunked oversize 413", b"413" in d, repr(d))

        # bad chunk size = 400
        c = socket.create_connection(("127.0.0.1", port), timeout=15)
        c.sendall(b"POST /echo HTTP/1.1\r\nHost: x\r\n"
                  b"Transfer-Encoding: chunked\r\n\r\n"
                  b"zz\r\nabc\r\n")
        d = c.recv(4096)
        c.close()
        check(f"{label} bad chunk 400", b"400" in d, repr(d))

        # Expect: 100-continue answered before body
        c = socket.create_connection(("127.0.0.1", port), timeout=15)
        c.sendall(b"POST /echo HTTP/1.1\r\nHost: x\r\n"
                  b"Content-Length: 2\r\nExpect: 100-continue\r\n\r\n")
        d1 = c.recv(4096)
        c.sendall(b"hi")
        d2 = c.recv(4096)
        c.close()
        check(f"{label} 100-continue",
              b"100 Continue" in d1 and b"echo:hi" in d2,
              repr(d1 + d2))

        out, _ = proc.communicate(timeout=30)
        # 9 connections: 4 slow + chunked + 400 + 413 + bad + 100c
        check(f"{label} pool served count",
              "served 10" in out, out)  # pipelined = 2 requests
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        check(f"{label} router pool/chunked", False, str(exc))


def termux_suite(td):
    build = (ROOT / "termux/kshana/build.sh").read_text()
    check("termux build.sh v7.4 + clang/curl deps",
          "TERMUX_PKG_VERSION=8.33.0" in build
          and 'TERMUX_PKG_DEPENDS="clang, curl"' in build
          and "release/kshana.c" in build, build[:200])
    # simulate install.sh with a fake Termux-style PREFIX and clang
    prefix = Path(td) / "data/data/com.termux/files/usr"
    env = {"CC": "clang", "TMPDIR": td}
    r = subprocess.run(["sh", str(ROOT / "install.sh"),
                        "--prefix", str(prefix)],
                       capture_output=True, text=True, cwd=ROOT,
                       env={**os.environ, **env}, timeout=600)
    installed = prefix / "bin/kshana"
    ok = r.returncode == 0 and installed.is_file()
    ver = ""
    if ok:
        ver = subprocess.run([str(installed), "--version"],
                             capture_output=True, text=True).stdout
        fib = Path(td) / "fib.ksh"
        fib.write_text("$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}!fib(20)\n")
        out = subprocess.run([str(installed), "run", str(fib)],
                             capture_output=True, text=True,
                             cwd=td, timeout=180)
        ok = ok and "6765" in out.stdout
    check("termux install.sh simulate (clang, fake PREFIX)",
          ok and "8.33.0" in ver, r.stdout + r.stderr + ver)


def cross_suite(td):
    zig = os.environ.get("ZIG", "") or shutil.which("zig") or ""
    cand = (Path.home() / "workspace/kshana-production/tools"
            / "zigpkg/ziglang/zig")
    if not zig and cand.is_file():
        zig = str(cand)
    if not zig:
        print("SKIP cross-compile (zig not found)")
        return
    env = {**os.environ,
           "ZIG_GLOBAL_CACHE_DIR": str(Path(td) / "zigcache"),
           "ZIG_LOCAL_CACHE_DIR": str(Path(td) / "ziglocal")}
    for target, name, magic in [
            ("x86_64-windows-gnu", "kshana.exe", b"MZ"),
            ("x86_64-macos-none", "kshana-macos", b"\xcf\xfa\xed\xfe"),
            ("aarch64-macos-none", "kshana-macos-arm", b"\xcf\xfa\xed\xfe"),
            ("aarch64-linux-musl", "kshana-aarch64-musl", b"\x7fELF")]:
        out = Path(td) / name
        r = subprocess.run(
            [zig, "cc", "-target", target, "-O2", "-std=c11", "-w",
             "-fno-omit-frame-pointer", str(ROOT / "release/kshana.c"),
             "-o", str(out), "-lm"],
            capture_output=True, text=True, env=env, timeout=900)
        ok = (r.returncode == 0 and out.is_file()
              and out.read_bytes()[:len(magic)] == magic)
        size = out.stat().st_size if out.is_file() else 0
        check(f"cross-compile {target} ({size} bytes)", ok,
              (r.stdout + r.stderr)[-500:])


def main():
    with tempfile.TemporaryDirectory() as td:
        (Path(td) / "stdlib").mkdir()
        for f in (ROOT / "stdlib").glob("*.ksh"):
            shutil.copy(f, Path(td) / "stdlib" / f.name)
        suite("py", PY, td)
        if BIN:
            suite("self", [BIN], td)
        termux_suite(td)
        cross_suite(td)
    print(f"\n{passed}/{passed + failed} v7.3 tests pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
