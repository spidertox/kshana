#!/usr/bin/env python3
"""v7.5 tests: wss websocket (TLS server+client, verify/insecure),
websocket thread pool concurrency, Windows Winsock runtime (emit-c
shape + zig cc cross-compile when zig is available), property-based
testing stdlib (kprop, shrinking), snapshot testing (ksnap),
kshana migrate + W210 deprecation warnings, benchmark regression
gate (bench/regression.py thresholds).
Python compiler aur (KSHANA_BIN set ho to) self binary."""
import base64
import hashlib
import json
import os
import shutil
import socket
import ssl
import struct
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


def ws_frame(op, payload, mask=b"\x01\x02\x03\x04"):
    head = bytes([0x80 | op, 0x80 | len(payload)])
    return head + mask + bytes(b ^ mask[i % 4]
                                for i, b in enumerate(payload))


def ws_read_frame(sock, buf):
    while len(buf) < 2:
        chunk = sock.recv(4096)
        if not chunk:
            return None, buf
        buf += chunk
    ln, pos = buf[1] & 0x7F, 2
    while len(buf) < pos + ln:
        chunk = sock.recv(4096)
        if not chunk:
            break
        buf += chunk
    return (buf[0] & 0x0F, buf[pos:pos + ln]), buf[pos + ln:]


def ws_handshake(sock):
    key = base64.b64encode(b"0123456789abcdef").decode()
    expect = base64.b64encode(hashlib.sha1(
        (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()
    ).digest()).decode()
    sock.sendall((f"GET /chat HTTP/1.1\r\nHost: x\r\n"
                  f"Upgrade: websocket\r\nConnection: Upgrade\r\n"
                  f"Sec-WebSocket-Key: {key}\r\n"
                  f"Sec-WebSocket-Version: 13\r\n\r\n").encode())
    resp = b""
    while b"\r\n\r\n" not in resp:
        resp += sock.recv(4096)
    head, buf = resp.split(b"\r\n\r\n", 1)
    return head, buf, expect


def start_server(cmd, script, args, cwd):
    proc = subprocess.Popen(cmd + ["run", str(script), "--"] + args,
                            cwd=cwd, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    line = proc.stdout.readline()
    return proc, int(line.split()[-1])


def suite(label, cmd, td):
    # kprop + ksnap
    snapdir = Path(td) / f"snaps-{label}"
    r = prog(cmd, td, f"prop-{label}.ksh",
             f'&"{ROOT}/stdlib/kprop.ksh"\n&"{ROOT}/stdlib/ksnap.ksh"\n'
             '%Sq{tag:s}\n$Sq.check(n:i):b{^n*n>=0}\n'
             '%Small{tag:s}\n$Small.check(n:i):b{^n<10}\n'
             'kpseed(7)\n!kprun("sq",Sq{"x"},200,-1000,1000)\n!kp_last\n'
             '!kprun("small",Small{"x"},200,0,100)\n!kp_last\n'
             f'!ksnap("greet","namaste\\n42","{snapdir}")\n!ks_last\n'
             f'!ksnap("greet","namaste\\n42","{snapdir}")\n!ks_last\n'
             f'!ksnapcheck("greet","namaste\\n43","{snapdir}")\n!ks_last\n'
             f'!ksnapcheck("nope","x","{snapdir}")\n'
             '!ksnap("../evil","x","/tmp")\n!ks_last\n')
    lines = r.stdout.strip().splitlines()
    check(f"{label} kprop pass+shrink, ksnap create/ok/diff/reject",
          lines[:4] == ["true", "ok sq 207 cases seed=7", "false",
                        "FAIL small case 2 input=100 shrunk=10 seed=7"]
          and "created greet" in lines and "ok greet" in lines
          and "- 42" in lines and "+ 43" in lines
          and lines[-1].startswith("FAIL ../evil"),
          r.stdout + r.stderr)
    r = prog(cmd, td, f"snapupd-{label}.ksh",
             f'&"{ROOT}/stdlib/ksnap.ksh"\n'
             f'!ksnap("greet","badla hua","{snapdir}")\n!ks_last\n',
             env={"KSHANA_SNAP_UPDATE": "1"})
    check(f"{label} ksnap KSHANA_SNAP_UPDATE rewrites",
          "updated greet" in r.stdout
          and (snapdir / "greet.snap").read_text() == "badla hua",
          r.stdout + r.stderr)

    # migrate + W210 deprecation
    legacy = Path(td) / f"legacy-{label}.ksh"
    legacy.write_text("# purana code\nkaam fib(n):\n    agar n < 2:\n"
                      "        wapas n\n    wapas fib(n-1)+fib(n-2)\n"
                      "bolo fib(10)\nx = sach\nbolo x\n")
    r = run(cmd, ["check", str(legacy)], cwd=td)
    check(f"{label} W210 deprecation warnings (7)",
          r.returncode == 0 and r.stderr.count("warning[W210]") == 7,
          r.stderr)
    r = run(cmd, ["check", "--strict", str(legacy)], cwd=td)
    check(f"{label} W210 strict rejects legacy", r.returncode != 0,
          str(r.returncode))
    r = run(cmd, ["migrate", "--check", "--json", str(legacy)], cwd=td)
    data = json.loads(r.stdout) if r.stdout.strip() else {}
    check(f"{label} migrate --check exit1 + changes",
          r.returncode == 1 and data.get("changed") is True
          and data.get("changes", 0) >= 8
          and "$fib(n)" in data.get("migrated", ""),
          f"{r.returncode} {r.stdout} {r.stderr}")
    r = run(cmd, ["migrate", "--write", str(legacy)], cwd=td)
    migrated = legacy.read_text()
    check(f"{label} migrate --write + .bak backup",
          r.returncode == 0 and "$fib(n)" in migrated
          and "x:=true" in migrated
          and Path(str(legacy) + ".bak").is_file()
          and "kaam" in Path(str(legacy) + ".bak").read_text(),
          r.stdout + r.stderr + migrated)
    r = run(cmd, ["check", "--canonical", str(legacy)], cwd=td)
    check(f"{label} migrated code canonical-clean",
          r.returncode == 0, r.stderr)
    r = run(cmd, ["run", str(legacy)], cwd=td)
    check(f"{label} migrated code runs same",
          r.stdout.strip().splitlines() == ["55", "true"],
          r.stdout + r.stderr)
    r = run(cmd, ["migrate", "--check", str(legacy)], cwd=td)
    check(f"{label} migrate --check canonical exit0",
          r.returncode == 0, f"{r.returncode} {r.stdout}")

    # websocket pool: 4 concurrent clients, 200ms handler, 4 workers
    proc, port = start_server(
        cmd, ROOT / "examples/websocket_pool.ksh", ["0", "4", "4"], td)
    try:
        start = time.perf_counter()
        socks = []
        for k in range(4):
            c = socket.create_connection(("127.0.0.1", port), timeout=15)
            head, buf, expect = ws_handshake(c)
            assert b"101" in head and expect.encode() in head
            c.sendall(ws_frame(1, f"msg{k}".encode()))
            socks.append((c, buf))
        replies = []
        for c, buf in socks:
            frame, buf = ws_read_frame(c, buf)
            replies.append(frame)
            c.sendall(ws_frame(8, struct.pack(">H", 1000)))
            c.close()
        elapsed = time.perf_counter() - start
        check(f"{label} ws pool 4 concurrent echoes",
              all(f is not None and f[0] == 1
                  and f[1].startswith(b"echo: msg") for f in replies),
              repr(replies))
        check(f"{label} ws pool parallel (<600ms, serial=800ms+)",
              elapsed < 0.6, f"{elapsed:.2f}s")
        out, _ = proc.communicate(timeout=30)
        check(f"{label} ws pool handled 4", "handled 4" in out, out)
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        check(f"{label} ws pool", False, str(exc))

    # wss server + client (self-signed cert)
    if not shutil.which("openssl"):
        print(f"SKIP {label} wss (openssl missing)")
        return
    cert, key = f"{td}/cert-{label}.pem", f"{td}/key-{label}.pem"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048",
                    "-keyout", key, "-out", cert, "-days", "1",
                    "-nodes", "-subj", "/CN=localhost"],
                   capture_output=True, timeout=60)
    proc, port = start_server(
        cmd, ROOT / "examples/websocket_wss.ksh",
        ["0", cert, key, "1"], td)
    try:
        ctx = ssl._create_unverified_context()
        raw = socket.create_connection(("127.0.0.1", port), timeout=15)
        c = ctx.wrap_socket(raw, server_hostname="localhost")
        head, buf, expect = ws_handshake(c)
        check(f"{label} wss handshake 101+accept over TLS",
              b"101" in head and expect.encode() in head, repr(head))
        c.sendall(ws_frame(1, b"namaste wss"))
        frame, buf = ws_read_frame(c, buf)
        check(f"{label} wss masked text echo",
              frame == (1, b"echo: namaste wss"), repr(frame))
        c.sendall(ws_frame(9, b"pingdata"))
        frame, buf = ws_read_frame(c, buf)
        check(f"{label} wss ping->pong",
              frame == (10, b"pingdata"), repr(frame))
        c.sendall(ws_frame(8, struct.pack(">H", 1000)))
        frame, buf = ws_read_frame(c, buf)
        check(f"{label} wss close echo",
              frame is not None and frame[0] == 8, repr(frame))
        c.close()
        out, _ = proc.communicate(timeout=30)
        check(f"{label} wss served 1", "served 1" in out, out)
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        check(f"{label} wss server", False, str(exc))

    # wss client kwconnectsi vs python TLS ws server; kwconnects must
    # reject the self-signed cert
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(2)
    sport = srv.getsockname()[1]
    sctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    sctx.load_cert_chain(cert, key)

    def py_wss_server():
        for _ in range(2):
            try:
                conn, _ = srv.accept()
                conn = sctx.wrap_socket(conn, server_side=True)
            except ssl.SSLError:
                continue
            data = b""
            while b"\r\n\r\n" not in data:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                data += chunk
            if b"\r\n\r\n" not in data:
                conn.close()
                continue
            k = [ln.split(":", 1)[1].strip() for ln in
                 data.decode().split("\r\n")
                 if ln.lower().startswith("sec-websocket-key")][0]
            accept = base64.b64encode(hashlib.sha1(
                (k + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()
            ).digest()).decode()
            conn.sendall((f"HTTP/1.1 101 Switching Protocols\r\n"
                          f"Upgrade: websocket\r\nConnection: Upgrade\r\n"
                          f"Sec-WebSocket-Accept: {accept}\r\n\r\n").encode())
            buf = data.split(b"\r\n\r\n", 1)[1]
            while len(buf) < 2:
                buf += conn.recv(4096)
            ln = buf[1] & 0x7F
            while len(buf) < 2 + 4 + ln:
                buf += conn.recv(4096)
            mask = buf[2:6]
            payload = bytes(b ^ mask[i % 4]
                            for i, b in enumerate(buf[6:6 + ln]))
            reply = b"reply:" + payload
            conn.sendall(bytes([0x81, len(reply)]) + reply)
            conn.close()
        srv.close()

    th = threading.Thread(target=py_wss_server, daemon=True)
    th.start()
    client = Path(td) / f"wssclient-{label}.ksh"
    client.write_text(
        f'&"{ROOT}/stdlib/kws.ksh"\n'
        f'bad:=kwconnects("localhost",{sport},"/chat")\n'
        '!bad<0\n'
        f'fd:=kwconnectsi("localhost",{sport},"/chat")\n'
        '!fd>=0\n'
        'kwcsends(fd,"hello")\n'
        '!kwcrecvs(fd)\n'
        'tlsclose(fd)\n')
    r = run(cmd, ["run", str(client)], cwd=td)
    check(f"{label} wss client verify-rejects + insecure-works",
          r.stdout.strip().splitlines() == ["true", "true",
                                            "reply:hello"],
          r.stdout + r.stderr)
    th.join(timeout=10)


def windows_checks(td):
    src = Path(td) / "sock.ksh"
    src.write_text('srv:=tcplisten(0)\n!tcpport(srv)>0\ntcpclose(srv)\n')
    r = run(PY, ["emit-c", str(src)], cwd=td)
    c = r.stdout
    check("windows emit-c Winsock2 real implementation",
          "winsock2.h" in c and "WSAStartup" in c
          and "closesocket" in c and "LoadLibraryA" in c
          and "not supported on Windows" not in c,
          c[:200])
    zig = os.environ.get("ZIG") or shutil.which("zig") or str(
        Path.home() / "workspace/kshana-production/tools/zigpkg"
        / "ziglang/zig")
    if not Path(zig).is_file():
        print("SKIP windows zig compile (zig missing)")
        return
    cfile = Path(td) / "sock.c"
    cfile.write_text(c)
    exe = Path(td) / "sock.exe"
    env = {"ZIG_GLOBAL_CACHE_DIR": str(Path(td) / "zg"),
           "ZIG_LOCAL_CACHE_DIR": str(Path(td) / "zl")}
    r = run([zig], ["cc", "-target", "x86_64-windows-gnu", "-O2",
                    "-std=c11", "-w", str(cfile), "-o", str(exe),
                    "-lm", "-lws2_32"], cwd=td, env=env, timeout=600)
    check("windows zig cc x86_64-windows-gnu compiles (PE)",
          r.returncode == 0 and exe.is_file()
          and exe.read_bytes()[:2] == b"MZ",
          r.stdout + r.stderr)


def bench_checks(td):
    r = run([sys.executable], [str(ROOT / "bench/regression.py"),
                               "--only", "builder", "--runs", "1",
                               "--json"], cwd=td, timeout=300)
    data = json.loads(r.stdout) if r.stdout.strip() else {}
    check("bench regression gate ok (builder)",
          r.returncode == 0 and data.get("ok") is True,
          r.stdout + r.stderr)
    r = run([sys.executable], [str(ROOT / "bench/regression.py"),
                               "--only", "nope"], cwd=td)
    check("bench regression unknown bench exit2", r.returncode == 2,
          str(r.returncode))


def main():
    with tempfile.TemporaryDirectory() as td:
        suite("py", PY, td)
        if BIN:
            suite("self", [BIN], td)
        windows_checks(td)
        bench_checks(td)
    print(f"\n{passed}/{passed + failed} v7.5 tests pass")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
