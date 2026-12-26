#!/usr/bin/env python3
"""v8.42 tests: HTTP/2 client builtins (h2get/h2post/h2req/h2ver/h2last).

Offline oracle: a minimal HTTP/2 cleartext (h2c) Upgrade server written
here with raw sockets + hand-built frames/HPACK (no h2/hypercorn package
needed), plus plain HTTP/1.1 and HTTP/1.0 responders on the same port.
curl --http2 negotiates h2c via Upgrade for http:// and ALPN for
https://; the strict contract under test:

- h2get/h2post/h2req return the body ONLY when HTTP/2 was negotiated.
  On HTTP/1.1/1.0 fallback they return "" and fe() names the actual
  version; h2last() reports it. HTTP/1.1 is never silently called h2.
- h2ver(url) probes: "2"/"1.1"/"1.0", "" + fe() on failure.
- h2last() is per-thread, "" before any request / after a failure.

No external network is used; the suite passes fully offline. If the
local curl were built without HTTP/2, the h2 cases would fail loudly
here (that is the point), while the error-path cases still pass.
"""
import os
import socket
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


# ---- minimal h2c-upgrade + plain HTTP/1.x server (test oracle) ----
def frame(ftype, flags, sid, payload):
    return (len(payload).to_bytes(3, "big") + bytes([ftype, flags])
            + sid.to_bytes(4, "big") + payload)


def hpack_str(b):
    assert len(b) < 127
    return bytes([len(b)]) + b


def headers_block(status, body_len, extra=()):
    # :status literal-without-indexing, name index 8
    blk = bytes([0x08]) + hpack_str(str(status).encode())
    # content-type (31) text/plain, content-length (28)
    blk += bytes([0x0F, 0x10]) + hpack_str(b"text/plain")
    blk += bytes([0x0F, 0x0D]) + hpack_str(str(body_len).encode())
    for name, value in extra:  # literal, new name
        blk += b"\x00" + hpack_str(name) + hpack_str(value)
    return blk


class Server:
    def __init__(self):
        self.sock = socket.socket()
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(50)
        self.port = self.sock.getsockname()[1]
        self.requests = []  # (method, path, headers dict, body, upgraded)
        self.lock = threading.Lock()
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._handle, args=(conn,),
                             daemon=True).start()

    def _handle(self, conn):
        try:
            conn.settimeout(10)
            buf = b""
            while b"\r\n\r\n" not in buf:
                chunk = conn.recv(65536)
                if not chunk:
                    return
                buf += chunk
            head, rest = buf.split(b"\r\n\r\n", 1)
            lines = head.decode("latin1").split("\r\n")
            method, path = lines[0].split(" ")[:2]
            headers = {}
            for ln in lines[1:]:
                if ":" in ln:
                    k, v = ln.split(":", 1)
                    headers[k.strip().lower()] = v.strip()
            body = rest
            want = int(headers.get("content-length", "0") or 0)
            while len(body) < want:
                chunk = conn.recv(65536)
                if not chunk:
                    break
                body += chunk
            body, rest = body[:want], body[want:]
            upgrade = headers.get("upgrade", "").lower() == "h2c"
            plain = path.startswith("/plain11") or path.startswith("/plain10")
            with self.lock:
                self.requests.append((method, path, headers, body,
                                      upgrade and not plain))
            echo = (f"{method} {path} body={body.decode('latin1')} "
                    f"x-test={headers.get('x-test', '-')} "
                    f"ct={headers.get('content-type', '-')}").encode()
            if upgrade and not plain:
                self._h2(conn, method, path, headers, echo, rest)
            else:
                ver = "HTTP/1.0" if path.startswith("/plain10") \
                    else "HTTP/1.1"
                if path.startswith("/plainredir"):
                    loc = f"http://127.0.0.1:{self.port}/plain11/target"
                    conn.sendall(f"{ver} 302 Found\r\nLocation: {loc}\r\n"
                                 f"Content-Length: 0\r\n"
                                 f"Connection: close\r\n\r\n".encode())
                else:
                    status = "404 Not Found" if "status404" in path \
                        else "200 OK"
                    conn.sendall(f"{ver} {status}\r\n"
                                 f"Content-Length: {len(echo)}\r\n"
                                 f"Connection: close\r\n\r\n".encode()
                                 + echo)
        except OSError:
            pass
        finally:
            try:
                conn.close()
            except OSError:
                pass

    def _h2(self, conn, method, path, headers, echo, rest):
        conn.sendall(b"HTTP/1.1 101 Switching Protocols\r\n"
                     b"Connection: Upgrade\r\nUpgrade: h2c\r\n\r\n")
        conn.sendall(frame(0x4, 0, 0, b""))  # server SETTINGS
        buf = rest
        while len(buf) < 24:  # client connection preface
            chunk = conn.recv(65536)
            if not chunk:
                return
            buf += chunk
        assert buf[:24] == b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n", buf[:24]
        buf = buf[24:]
        # read client frames until its SETTINGS arrives, then ACK it
        acked = False
        while not acked:
            while len(buf) < 9:
                chunk = conn.recv(65536)
                if not chunk:
                    return
                buf += chunk
            flen = int.from_bytes(buf[0:3], "big")
            ftype, fflags = buf[3], buf[4]
            while len(buf) < 9 + flen:
                chunk = conn.recv(65536)
                if not chunk:
                    return
                buf += chunk
            buf = buf[9 + flen:]
            if ftype == 0x4 and not (fflags & 0x1):
                conn.sendall(frame(0x4, 0x1, 0, b""))  # SETTINGS ACK
                acked = True
        if path.startswith("/redir"):
            loc = f"http://127.0.0.1:{self.port}/target".encode()
            blk = headers_block(302, 0, [(b"location", loc)])
            conn.sendall(frame(0x1, 0x4 | 0x1, 1, blk))
            # Newer curl/nghttp2 reuses this upgraded h2c connection for
            # same-origin redirects instead of opening a new TCP socket.
            target_echo = (b"GET /target body= x-test=- ct=-")
            served_streams = {1}
            conn.settimeout(2)
            try:
                while True:
                    while len(buf) < 9:
                        chunk = conn.recv(65536)
                        if not chunk:
                            return
                        buf += chunk
                    flen = int.from_bytes(buf[0:3], "big")
                    ftype, fflags = buf[3], buf[4]
                    fsid = int.from_bytes(buf[5:9], "big") & 0x7FFFFFFF
                    while len(buf) < 9 + flen:
                        chunk = conn.recv(65536)
                        if not chunk:
                            return
                        buf += chunk
                    payload, buf = buf[9:9 + flen], buf[9 + flen:]
                    if ftype == 0x4 and not (fflags & 0x1):
                        conn.sendall(frame(0x4, 0x1, 0, b""))
                    elif ftype == 0x6 and not (fflags & 0x1):
                        conn.sendall(frame(0x6, 0x1, 0, payload))
                    elif ftype == 0x1 and fsid > 1 and fsid not in served_streams:
                        served_streams.add(fsid)
                        with self.lock:
                            self.requests.append(("GET", "/target", {}, b"", True))
                        tblk = headers_block(200, len(target_echo),
                                             [(b"x-proto", b"h2")])
                        conn.sendall(frame(0x1, 0x4, fsid, tblk))
                        conn.sendall(frame(0x0, 0x1, fsid, target_echo))
            except OSError:
                pass
            return
        else:
            status = 404 if "status404" in path else 200
            blk = headers_block(status, len(echo),
                                [(b"x-proto", b"h2")])
            conn.sendall(frame(0x1, 0x4, 1, blk))  # HEADERS END_HEADERS
            for i in range(0, len(echo), 16384):
                part = echo[i:i + 16384]
                last = i + 16384 >= len(echo)
                conn.sendall(frame(0x0, 0x1 if last else 0, 1, part))
            if not echo:
                conn.sendall(frame(0x0, 0x1, 1, b""))
        # drain client frames (acks/pings) until it goes away
        conn.settimeout(2)
        try:
            while conn.recv(65536):
                pass
        except OSError:
            pass


def prog(port):
    base = f"http://127.0.0.1:{port}"
    return f'''
!"last0=["+h2last()+"]"
nohdr:as:=[]
b:=h2get("{base}/hello")
!"get: "+b+" last="+h2last()+" fe=["+fe()+"]"
b=h2post("{base}/echo","{{\\"n\\":42}}")
!"post: "+b+" last="+h2last()
b=h2req("PUT","{base}/put","payload",["X-Test: abc"])
!"put: "+b+" last="+h2last()
b=h2req("DELETE","{base}/del","",nohdr)
!"del: "+b+" last="+h2last()
b=h2get("{base}/status404")
!"404: "+b+" last="+h2last()+" fe=["+fe()+"]"
b=h2get("{base}/redir")
!"redir: "+b+" last="+h2last()
big:=rpt("x",40000)
b=h2post("{base}/big",big)
!"big: "+ts(|b|)+" last="+h2last()
v:=h2ver("{base}/hello")
!"ver-h2: "+v+" last="+h2last()+" fe=["+fe()+"]"
b=h2get("{base}/plain11/hello")
!"plain11 get: ["+b+"] last="+h2last()+" fe="+fe()
b=h2post("{base}/plain11/echo","data")
!"plain11 post: ["+b+"] last="+h2last()+" fe="+fe()
v=h2ver("{base}/plain11/hello")
!"ver-11: "+v+" last="+h2last()+" fe=["+fe()+"]"
b=h2get("{base}/plain10/hello")
!"plain10 get: ["+b+"] last="+h2last()+" fe="+fe()
v=h2ver("{base}/plain10/hello")
!"ver-10: "+v+" last="+h2last()
b=hget("{base}/plain11/hello")
!"hget fallback: "+b
b=h2get("file:///etc/passwd")
!"file: ["+b+"] last=["+h2last()+"] fe-set="+ts(fe()!="")
b=h2req("BAD METHOD","{base}/x","",nohdr)
!"badmethod: ["+b+"] last=["+h2last()+"] fe="+fe()
b=h2req("GET","{base}/x","",["X-Bad: a\\rb"])
!"badheader: ["+b+"] last=["+h2last()+"] fe="+fe()
hush(true)
b=h2post("{base}/echo","nope")
hp:="hush post: ["+b+"] fe=["+fe()+"] last=["+h2last()+"]"
b=h2req("POST","{base}/echo","nope",nohdr)
hr:="hush req: ["+b+"] fe=["+fe()+"]"
hush(false)
!hp
!hr
b=h2get("{base}/hello")
!"after hush: "+b+" last="+h2last()
'''


def expected(port):
    return [
        "last0=[]",
        "get: GET /hello body= x-test=- ct=- last=2 fe=[]",
        'post: POST /echo body={"n":42} x-test=- '
        "ct=application/json last=2",
        "put: PUT /put body=payload x-test=abc ct=application/x-www-form-urlencoded last=2",
        "del: DELETE /del body= x-test=- ct=- last=2",
        "404: GET /status404 body= x-test=- ct=- last=2 fe=[]",
        "redir: GET /target body= x-test=- ct=- last=2",
        # echo prefix "POST /big body=" + 40000 x + " x-test=- ct=..."
        f"big: {len('POST /big body=') + 40000 + len(' x-test=- ct=application/json')} last=2",
        "ver-h2: 2 last=2 fe=[]",
        "plain11 get: [] last=1.1 fe=http/2 not negotiated: server "
        "used HTTP/1.1 (use hget/hpost/hreq for HTTP/1.1 fallback)",
        "plain11 post: [] last=1.1 fe=http/2 not negotiated: server "
        "used HTTP/1.1 (use hget/hpost/hreq for HTTP/1.1 fallback)",
        "ver-11: 1.1 last=1.1 fe=[]",
        "plain10 get: [] last=1.0 fe=http/2 not negotiated: server "
        "used HTTP/1.0 (use hget/hpost/hreq for HTTP/1.1 fallback)",
        "ver-10: 1.0 last=1.0",
        "hget fallback: GET /plain11/hello body= x-test=- ct=-",
        "file: [] last=[] fe-set=true",
        "badmethod: [] last=[] fe=invalid HTTP method",
        "badheader: [] last=[] fe=invalid header (CR/LF)",
        "hush post: [] fe=[] last=[]",
        "hush req: [] fe=[]",
        "after hush: GET /hello body= x-test=- ct=- last=2",
    ]


def main():
    srv = Server()
    src = prog(srv.port)
    exp = expected(srv.port)
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "h2.ksh"
            p.write_text(src, encoding="utf-8")
            r = subprocess.run(cmd + ["run", str(p)], capture_output=True,
                               text=True, timeout=300)
            got = r.stdout.rstrip("\n").splitlines()
            if got == exp:
                check(f"{label} h2 oracle corpus ({len(exp)} lines)",
                      True)
            else:
                detail = f"rc={r.returncode} err={r.stderr[:300]}"
                for i, (g, e) in enumerate(zip(got, exp)):
                    if g != e:
                        detail += f" line{i}: got {g!r} want {e!r}"
                        break
                if len(got) != len(exp):
                    detail += f" lines got={len(got)} want={len(exp)}"
                check(f"{label} h2 oracle corpus", False, detail)
        # example against the local h2 server via env URL
        env = dict(os.environ,
                   KSHANA_H2_URL=f"http://127.0.0.1:{srv.port}/hello")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v842.ksh")],
                           capture_output=True, text=True, timeout=180,
                           env=env)
        check(f"{label} v842 example (local h2)",
              "negotiated: 2" in r.stdout
              and "GET /hello" in r.stdout
              and "h2last: 2" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v842.ksh")],
                           capture_output=True, text=True, timeout=180)
        check(f"{label} v842 example (no URL, offline)",
              "KSHANA_H2_URL" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        # LSP initialize version + h2 completion docs
        import json
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp, capture_output=True,
                           text=True, timeout=60)
        check(f"{label} lsp initialize v8.65.0",
              '"version":"8.65.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    # server-side witness: upgrade really happened for h2 paths
    ups = [r for r in srv.requests if r[4]]
    check("server saw h2c upgrades", len(ups) >= 10,
          f"upgrades={len(ups)} total={len(srv.requests)}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
