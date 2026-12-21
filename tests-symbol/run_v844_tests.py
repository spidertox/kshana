#!/usr/bin/env python3
"""v8.44 tests: TLS ALPN + HTTPS HTTP/2 server (krservetlsh2).

Runtime gains opt-in ALPN: tlslistenh2 (server select callback,
h2 preferred over http/1.1, no overlap = NOACK fallback),
tlsconnecth2/tlsconnecth2i (client offer; verify-by-default /
explicit insecure), tlsalpn(h) negotiated-protocol query.
kweb krservetlsh2 dispatches per connection: ALPN h2 -> the
v8.43 HTTP/2 engine over TLS, http/1.1 or no ALPN -> HTTP/1.1
router, same handlers. Plain tlslisten/tlsconnect stay
ALPN-free (krservetls/wss unchanged).

Offline only: self-signed cert + curl --http2/--http1.1 https,
a raw Python ssl oracle (server preference, no-ALPN, unknown
ALPN), KSHANA client builtins against a Python ALPN server,
verify-default rejection, pool with mixed protocols.
"""
import os
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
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


def make_cert(td, label):
    cert, key = f"{td}/cert844-{label}.pem", f"{td}/key844-{label}.pem"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048",
                    "-keyout", key, "-out", cert, "-days", "1", "-nodes",
                    "-subj", "/CN=localhost",
                    "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1"],
                   capture_output=True, timeout=60, check=True)
    return cert, key


def start_server(cmd, cert, key, maxconn, pool, td):
    proc = subprocess.Popen(
        cmd + ["run", str(ROOT / "examples" / "v844.ksh"), "--",
               "0", cert, key, str(maxconn), str(pool)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        cwd=td)
    port = None
    while True:
        line = proc.stdout.readline()
        if not line:
            raise RuntimeError("server exited early")
        if line.startswith("listening"):
            port = int(line.split()[1])
            break
    return proc, port


def curl_https(port, path, ver, extra=()):
    return subprocess.run(
        ["curl", "-sk", ver, "--max-time", "20",
         "-w", "\n[ver=%{http_version} code=%{http_code}]"]
        + list(extra) + [f"https://127.0.0.1:{port}{path}"],
        capture_output=True, text=True, timeout=30)


def curl_tests(label, cmd, td, cert, key):
    if not shutil.which("curl"):
        print(f"SKIP {label} curl (missing)")
        return
    proc, port = start_server(cmd, cert, key, 5, 0, td)
    try:
        r = curl_https(port, "/echo?x=curl", "--http2",
                       ["-H", "x-custom: Curl-H2"])
        check(f"{label} curl https h2 GET",
              "https GET /echo" in r.stdout and "alpn=h2" in r.stdout
              and "q=curl" in r.stdout and "hdr=Curl-H2" in r.stdout
              and "[ver=2 code=200]" in r.stdout,
              r.stdout + r.stderr)
        r = curl_https(port, "/echo", "--http2",
                       ["-X", "POST", "--data", "tls h2 body"])
        check(f"{label} curl https h2 POST",
              "body=tls h2 body" in r.stdout
              and "[ver=2 code=200]" in r.stdout,
              r.stdout + r.stderr)
        r = curl_https(port, "/big", "--http2")
        check(f"{label} curl https h2 200000B",
              r.stdout.count("x") >= 200000
              and "[ver=2 code=200]" in r.stdout,
              r.stdout[-100:] + r.stderr)
        r = curl_https(port, "/echo?x=old", "--http1.1",
                       ["-H", "Connection: close"])
        check(f"{label} curl https http1.1 fallback",
              "https GET /echo" in r.stdout and "alpn=http/1.1" in r.stdout
              and "q=old" in r.stdout
              and "[ver=1.1 code=200]" in r.stdout,
              r.stdout + r.stderr)
        r = curl_https(port, "/status", "--http2",
                       ["-X", "POST", "--data", "{}"])
        check(f"{label} curl https h2 201",
              '{"ok":true}' in r.stdout
              and "[ver=2 code=201]" in r.stdout,
              r.stdout + r.stderr)
        out, _ = proc.communicate(timeout=30)
        check(f"{label} curl served 5", "served 5" in out, out)
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        check(f"{label} curl", False, repr(exc))


def frame(ftype, flags, sid, payload=b""):
    return (len(payload).to_bytes(3, "big") + bytes([ftype, flags])
            + sid.to_bytes(4, "big") + payload)


def hp_str(s):
    b = s.encode()
    return bytes([len(b)]) + b


def read_frames(conn, want_body=b"alpn=h2"):
    buf, body = b"", b""
    conn.settimeout(20)
    while want_body not in body:
        chunk = conn.recv(65536)
        if not chunk:
            break
        buf += chunk
        while len(buf) >= 9:
            ln = int.from_bytes(buf[:3], "big")
            if len(buf) < 9 + ln:
                break
            ftype, payload = buf[3], buf[9:9 + ln]
            buf = buf[9 + ln:]
            if ftype == 0:
                body += payload
    return body


def oracle_tests(label, cmd, td, cert, key):
    """Raw ssl oracle: server ALPN preference + fallbacks."""
    proc, port = start_server(cmd, cert, key, 4, 0, td)
    try:
        # client prefers http/1.1, server must still pick h2
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        ctx.set_alpn_protocols(["http/1.1", "h2"])
        with ctx.wrap_socket(socket.create_connection(("127.0.0.1", port),
                                                      timeout=20),
                             server_hostname="localhost") as conn:
            check(f"{label} oracle server prefers h2",
                  conn.selected_alpn_protocol() == "h2",
                  repr(conn.selected_alpn_protocol()))
            blk = (b"\x82\x87" + b"\x04" + hp_str("/echo?x=oracle")
                   + b"\x41" + hp_str("127.0.0.1"))
            conn.sendall(b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n"
                         + frame(4, 0, 0)
                         + frame(1, 0x5, 1, blk))
            body = read_frames(conn)
            check(f"{label} oracle h2 over TLS body",
                  b"https GET /echo" in body and b"q=oracle" in body,
                  repr(body))
        # http/1.1 only
        ctx.set_alpn_protocols(["http/1.1"])
        with ctx.wrap_socket(socket.create_connection(("127.0.0.1", port),
                                                      timeout=20),
                             server_hostname="localhost") as conn:
            proto = conn.selected_alpn_protocol()
            conn.sendall(b"GET /echo?x=only11 HTTP/1.1\r\n"
                         b"Host: 127.0.0.1\r\nConnection: close\r\n\r\n")
            data = b""
            while b"q=only11" not in data:
                chunk = conn.recv(65536)
                if not chunk:
                    break
                data += chunk
            check(f"{label} oracle http/1.1 only",
                  proto == "http/1.1" and b"alpn=http/1.1" in data,
                  repr((proto, data[:200])))
        # no ALPN offered at all -> HTTP/1.1, selected None
        ctx2 = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx2.check_hostname = False
        ctx2.verify_mode = ssl.CERT_NONE
        with ctx2.wrap_socket(socket.create_connection(("127.0.0.1", port),
                                                       timeout=20),
                              server_hostname="localhost") as conn:
            proto = conn.selected_alpn_protocol()
            conn.sendall(b"GET /echo?x=noalpn HTTP/1.1\r\n"
                         b"Host: 127.0.0.1\r\nConnection: close\r\n\r\n")
            data = b""
            while b"q=noalpn" not in data:
                chunk = conn.recv(65536)
                if not chunk:
                    break
                data += chunk
            check(f"{label} oracle no-ALPN falls back 1.1",
                  proto is None and b"alpn= id=" in data,
                  repr((proto, data[:200])))
        # unknown ALPN only -> NOACK, handshake survives, 1.1 works
        ctx.set_alpn_protocols(["spdy/3"])
        with ctx.wrap_socket(socket.create_connection(("127.0.0.1", port),
                                                      timeout=20),
                             server_hostname="localhost") as conn:
            proto = conn.selected_alpn_protocol()
            conn.sendall(b"GET /echo?x=spdy HTTP/1.1\r\n"
                         b"Host: 127.0.0.1\r\nConnection: close\r\n\r\n")
            data = b""
            while b"q=spdy" not in data:
                chunk = conn.recv(65536)
                if not chunk:
                    break
                data += chunk
            check(f"{label} oracle unknown-ALPN NOACK fallback",
                  proto is None and b"https GET /echo" in data,
                  repr((proto, data[:200])))
        out, _ = proc.communicate(timeout=30)
        check(f"{label} oracle served 4", "served 4" in out, out)
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        check(f"{label} oracle", False, repr(exc))


def client_tests(label, cmd, td, cert, key):
    """KSHANA client builtins vs a Python ALPN TLS server."""
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(4)
    sport = srv.getsockname()[1]
    sctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    sctx.load_cert_chain(cert, key)
    sctx.set_alpn_protocols(["h2", "http/1.1"])

    def py_server():
        for _ in range(3):
            try:
                conn, _ = srv.accept()
                conn = sctx.wrap_socket(conn, server_side=True)
            except (ssl.SSLError, OSError):
                continue
            try:
                data = conn.recv(4096)
                if data:
                    conn.sendall(b"echo:" + data)
            except (ssl.SSLError, OSError):
                pass
            conn.close()
        srv.close()

    th = threading.Thread(target=py_server, daemon=True)
    th.start()
    client = Path(td) / f"alpn844-{label}.ksh"
    client.write_text(
        # verify-by-default must reject the self-signed cert
        f'bad:=tlsconnecth2("localhost",{sport})\n'
        '!bad<0\n'
        # explicit insecure: offers h2, server picks h2
        f'fd:=tlsconnecth2i("localhost",{sport})\n'
        '!fd>=0,tlsalpn(fd)\n'
        'tlssend(fd,"ping")\n'
        '!tlsrecv(fd,100)\n'
        'tlsclose(fd)\n'
        # plain tlsconnecti offers no ALPN: negotiated stays ""
        f'fd2:=tlsconnecti("localhost",{sport})\n'
        '!fd2>=0,"["+tlsalpn(fd2)+"]"\n'
        'tlsclose(fd2)\n'
        '!tlsalpn(999)=="",tlserr()\n')
    r = subprocess.run(cmd + ["run", str(client)], capture_output=True,
                       text=True, cwd=td, timeout=120)
    check(f"{label} client verify-reject + h2 offer + no-ALPN plain",
          r.stdout.strip().splitlines() == [
              "true", "true h2", "echo:ping", "true []",
              "true invalid TLS handle"],
          r.stdout + r.stderr)
    th.join(timeout=10)


def pool_tests(label, cmd, td, cert, key):
    if not shutil.which("curl"):
        print(f"SKIP {label} pool curl (missing)")
        return
    proc, port = start_server(cmd, cert, key, 2, 2, td)
    try:
        results = {}

        def one(name, ver, extra):
            results[name] = curl_https(port, f"/echo?x={name}", ver, extra)

        threads = [
            threading.Thread(target=one, args=("poolh2", "--http2", [])),
            threading.Thread(target=one, args=(
                "pool11", "--http1.1", ["-H", "Connection: close"])),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)
        out, _ = proc.communicate(timeout=30)
        check(f"{label} tlsh2 pool mixed h2+1.1",
              "alpn=h2" in results["poolh2"].stdout
              and "[ver=2" in results["poolh2"].stdout
              and "alpn=http/1.1" in results["pool11"].stdout
              and "[ver=1.1" in results["pool11"].stdout
              and "served 2" in out,
              repr({k: v.stdout for k, v in results.items()}) + out)
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        check(f"{label} pool", False, repr(exc))


def main():
    if not shutil.which("openssl"):
        print("SKIP v8.44 (openssl missing)")
        return 0
    compilers = [("py", PY)]
    if BIN:
        compilers.append(("bin", [BIN]))
    with tempfile.TemporaryDirectory() as td:
        for label, cmd in compilers:
            cert, key = make_cert(td, label)
            curl_tests(label, cmd, td, cert, key)
            oracle_tests(label, cmd, td, cert, key)
            client_tests(label, cmd, td, cert, key)
            pool_tests(label, cmd, td, cert, key)
    print(f"v8.44: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
