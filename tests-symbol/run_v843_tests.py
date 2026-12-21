#!/usr/bin/env python3
"""v8.43 tests: HTTP/2 server (h2c prior-knowledge) on the kweb
router + WSS regression.

Phase BJ investigation: secure WebSocket was already complete
(v7.5 kwconnects/kwconnectsi/kwservetls + pool, v7.6
permessage-deflate/subprotocols), so v8.43 ships the fallback:
the HTTP/2 server half (client builtins came in v8.42).

Offline only: curl --http2-prior-knowledge, node http2 client
(both Huffman-encode headers), and a hand-built raw-socket
oracle (frames/HPACK, flow control, CONTINUATION, trailers,
multiplexing, protocol errors). WSS verify-reject/insecure-accept
is re-checked against a local self-signed TLS websocket server.
No public network is used.
"""
import base64
import hashlib
import os
import shutil
import socket
import ssl
import struct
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


def start_server(cmd, args, td, env_extra=None):
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    proc = subprocess.Popen(
        cmd + ["run", str(ROOT / "examples" / "v843.ksh"), "--"] + args,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        cwd=td, env=env)
    port = None
    while True:
        line = proc.stdout.readline()
        if not line:
            raise RuntimeError("server exited early")
        if line.startswith("listening"):
            port = int(line.split()[1])
            break
    return proc, port


def frame(ftype, flags, sid, payload=b""):
    return (len(payload).to_bytes(3, "big") + bytes([ftype, flags])
            + sid.to_bytes(4, "big") + payload)


def hp_str(s):
    b = s.encode() if isinstance(s, str) else s
    assert len(b) < 127
    return bytes([len(b)]) + b


def hp_field(name, value, indexing=False):
    return (b"\x40" if indexing else b"\x00") + hp_str(name) + hp_str(value)


def headers_block(method, path, extra=(), authority="127.0.0.1"):
    blk = b"\x82" if method == "GET" else b"\x83"
    if method not in ("GET", "POST"):
        blk = b"\x02" + hp_str(method)  # literal w/o indexing, name :method
    blk += b"\x86"  # :scheme http
    if path == "/":
        blk += b"\x84"
    else:
        blk += b"\x04" + hp_str(path)
    blk += b"\x41" + hp_str(authority)  # :authority, incremental indexing
    for name, value in extra:
        blk += hp_field(name, value)
    return blk


class H2Conn:
    def __init__(self, port, settings=b""):
        self.sock = socket.create_connection(("127.0.0.1", port),
                                             timeout=20)
        self.buf = b""
        self.sock.sendall(b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n"
                          + frame(4, 0, 0, settings))

    def send(self, data):
        self.sock.sendall(data)

    def read_frame(self):
        while len(self.buf) < 9:
            chunk = self.sock.recv(65536)
            if not chunk:
                return None
            self.buf += chunk
        ln = int.from_bytes(self.buf[:3], "big")
        while len(self.buf) < 9 + ln:
            chunk = self.sock.recv(65536)
            if not chunk:
                return None
            self.buf += chunk
        ftype, flags = self.buf[3], self.buf[4]
        sid = int.from_bytes(self.buf[5:9], "big") & 0x7FFFFFFF
        payload = self.buf[9:9 + ln]
        self.buf = self.buf[9 + ln:]
        return ftype, flags, sid, payload

    def collect(self, want_sids, max_frames=200):
        """Read until END_STREAM/RST for every sid in want_sids.
        Returns {sid: (status, headers, body)}, plus other frames."""
        results = {sid: [None, {}, b""] for sid in want_sids}
        done = set()
        others = []
        for _ in range(max_frames):
            if done >= set(want_sids):
                break
            fr = self.read_frame()
            if fr is None:
                break
            ftype, flags, sid, payload = fr
            if ftype == 1 and sid in results:  # HEADERS
                status, headers = decode_resp_block(payload)
                if status != 100:
                    results[sid][0] = status
                    results[sid][1] = headers
                else:
                    others.append(("interim100", sid))
                if flags & 1:
                    done.add(sid)
            elif ftype == 0 and sid in results:  # DATA
                results[sid][2] += payload
                if flags & 1:
                    done.add(sid)
            elif ftype == 3 and sid in results:  # RST_STREAM
                results[sid][0] = ("rst", int.from_bytes(payload, "big"))
                done.add(sid)
            else:
                others.append((ftype, flags, sid, payload))
        return {sid: tuple(v) for sid, v in results.items()}, others

    def close(self):
        try:
            self.send(frame(7, 0, 0, (0).to_bytes(4, "big") * 2))
        except OSError:
            pass
        self.sock.close()


STATIC = {8: (":status", "200"), 9: (":status", "204"),
          10: (":status", "206"), 11: (":status", "304"),
          12: (":status", "400"), 13: (":status", "404"),
          14: (":status", "500")}


def decode_resp_block(block):
    """Decode our server's response blocks: indexed :status or
    literal-without-indexing raw fields only."""
    pos = 0
    fields = []

    def rd_int(prefix):
        nonlocal pos
        mask = (1 << prefix) - 1
        value = block[pos] & mask
        pos += 1
        if value < mask:
            return value
        shift = 0
        while True:
            b = block[pos]
            pos += 1
            value += (b & 127) << shift
            shift += 7
            if not b & 128:
                return value

    def rd_str():
        nonlocal pos
        assert not block[pos] & 128, "server must not Huffman-encode"
        ln = rd_int(7)
        s = block[pos:pos + ln].decode()
        pos += ln
        return s

    while pos < len(block):
        b = block[pos]
        if b & 128:
            fields.append(STATIC[rd_int(7)])
        else:
            idx = rd_int(4)
            name = ":status" if idx == 8 else rd_str()
            fields.append((name, rd_str()))
    status = None
    headers = {}
    for name, value in fields:
        if name == ":status":
            status = int(value)
        else:
            headers[name] = value
    return status, headers


def curl_h2(port, path, extra=()):
    env = dict(os.environ)
    env["no_proxy"] = "*"
    return subprocess.run(
        ["curl", "-sS", "--noproxy", "*", "--http2-prior-knowledge",
         "-w", "\n[ver=%{http_version} code=%{http_code}]",
         *extra, f"http://127.0.0.1:{port}{path}"],
        capture_output=True, text=True, timeout=30, env=env)


def oracle_tests(label, cmd, td):
    proc, port = start_server(cmd, ["0", "1"], td)
    try:
        c = H2Conn(port)
        # server SETTINGS + WINDOW_UPDATE + SETTINGS ACK arrive first
        seen = []
        # request 1: GET with query + custom header, END_STREAM
        c.send(frame(1, 0x5, 1, headers_block(
            "GET", "/users/42?x=oracle",
            [("x-custom", "Raw-Client")])) +
            frame(6, 0, 0, b"pingping"))
        res, others = c.collect({1})
        status, headers, body = res[1]
        check(f"{label} oracle GET :param+query+header",
              status == 200 and b"id=42" in body
              and b"q=oracle" in body and b"hdr=Raw-Client" in body,
              repr(res[1]))
        check(f"{label} oracle content-type/length headers",
              headers.get("content-type", "").startswith("text/plain")
              and int(headers.get("content-length", -1)) == len(body),
              repr(headers))
        ping_ack = [o for o in others
                    if o[0] == 6 and o[1] & 1 and o[3] == b"pingping"]
        for _ in range(10):
            if ping_ack:
                break
            fr = c.read_frame()
            if fr is None:
                break
            if fr[0] == 6 and fr[1] & 1 and fr[3] == b"pingping":
                ping_ack = [fr]
        check(f"{label} oracle PING -> ACK", bool(ping_ack), repr(others))
        # request 3: POST split DATA + trailers, dynamic-table reuse
        # :authority was inserted by request 1 (entry 62 = 0xbe)
        blk = b"\x83\x86\x04" + hp_str("/echo") + b"\xbe" \
            + hp_field("content-length", "11")
        c.send(frame(1, 0x4, 3, blk))
        c.send(frame(0, 0, 3, b"hello "))
        c.send(frame(0, 0, 3, b"world"))
        c.send(frame(1, 0x5, 3, hp_field("x-trailer", "done")))
        res, _ = c.collect({3})
        check(f"{label} oracle POST split DATA + trailers + dyn reuse",
              res[3][0] == 200 and b"body=hello world" in res[3][2],
              repr(res[3]))
        # multiplexed: two POSTs, interleaved DATA
        for sid, name in ((5, "five"), (7, "seven")):
            blk = b"\x83\x86\x04" + hp_str("/echo") + b"\xbe" \
                + hp_field("content-length", str(len(name)))
            c.send(frame(1, 0x4, sid, blk))
        c.send(frame(0, 0, 7, b"sev"))
        c.send(frame(0, 0, 5, b"fi"))
        c.send(frame(0, 1, 5, b"ve"))
        c.send(frame(0, 1, 7, b"en"))
        res, _ = c.collect({5, 7})
        check(f"{label} oracle multiplexed streams",
              b"body=five" in res[5][2] and b"body=seven" in res[7][2],
              repr(res))
        # CONTINUATION: header block split in two
        blk = headers_block("GET", "/echo?x=cont")
        half = len(blk) // 2
        c.send(frame(1, 0x1, 9, blk[:half]))       # END_STREAM, no END_HEADERS
        c.send(frame(9, 0x4, 9, blk[half:]))       # CONTINUATION END_HEADERS
        res, _ = c.collect({9})
        check(f"{label} oracle CONTINUATION header block",
              res[9][0] == 200 and b"q=cont" in res[9][2], repr(res[9]))
        # padded DATA
        blk = b"\x83\x86\x04" + hp_str("/echo") + b"\xbe" \
            + hp_field("content-length", "3")
        c.send(frame(1, 0x4, 11, blk))
        c.send(frame(0, 0x9, 11, bytes([4]) + b"pad" + b"\x00" * 4))
        res, _ = c.collect({11})
        check(f"{label} oracle padded DATA",
              res[11][0] == 200 and b"body=pad" in res[11][2],
              repr(res[11]))
        # Expect: 100-continue interim response
        blk = b"\x83\x86\x04" + hp_str("/echo") + b"\xbe" \
            + hp_field("content-length", "2") \
            + hp_field("expect", "100-continue")
        c.send(frame(1, 0x4, 13, blk))
        interim = False
        for _ in range(20):
            fr = c.read_frame()
            if fr is None:
                break
            if fr[0] == 1 and fr[2] == 13:
                st, _ = decode_resp_block(fr[3])
                interim = st == 100
                break
        c.send(frame(0, 1, 13, b"ok"))
        res, _ = c.collect({13})
        check(f"{label} oracle Expect 100-continue",
              interim and b"body=ok" in res[13][2],
              f"interim={interim} {res[13]!r}")
        # uppercase header name -> RST_STREAM PROTOCOL_ERROR(1)
        blk = headers_block("GET", "/echo", [("X-Bad", "v")])
        c.send(frame(1, 0x5, 15, blk))
        res, _ = c.collect({15})
        check(f"{label} oracle uppercase header RST",
              res[15][0] == ("rst", 1), repr(res[15]))
        # content-length mismatch -> RST
        blk = b"\x83\x86\x04" + hp_str("/echo") + b"\xbe" \
            + hp_field("content-length", "10")
        c.send(frame(1, 0x4, 17, blk))
        c.send(frame(0, 1, 17, b"short"))
        res, _ = c.collect({17})
        check(f"{label} oracle content-length mismatch RST",
              res[17][0] == ("rst", 1), repr(res[17]))
        # 404 + 201 routes
        c.send(frame(1, 0x5, 19, headers_block("GET", "/nope")))
        c.send(frame(1, 0x5, 21, headers_block("POST", "/status")))
        res, _ = c.collect({19, 21})
        check(f"{label} oracle 404 + 201 json",
              res[19][0] == 404 and res[21][0] == 201
              and res[21][2] == b'{"ok":true}'
              and res[21][1].get("content-type") == "application/json",
              repr(res))
        c.close()
        out, _ = proc.communicate(timeout=30)
        check(f"{label} oracle served count",
              "served 9" in out, out)
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        check(f"{label} oracle", False, repr(exc))


def flow_tests(label, cmd, td):
    proc, port = start_server(cmd, ["0", "1"], td)
    try:
        # tiny client windows: server must wait for WINDOW_UPDATE
        settings = (4).to_bytes(2, "big") + (1000).to_bytes(4, "big")
        c = H2Conn(port, settings=settings)
        c.send(frame(1, 0x5, 1, headers_block("GET", "/big")))
        body = b""
        status = None
        sent_updates = 0
        for _ in range(500):
            fr = c.read_frame()
            if fr is None:
                break
            ftype, flags, sid, payload = fr
            if ftype == 1 and sid == 1:
                status, _ = decode_resp_block(payload)
            elif ftype == 0 and sid == 1:
                body += payload
                if flags & 1:
                    break
                # replenish exactly what arrived
                inc = len(payload).to_bytes(4, "big")
                c.send(frame(8, 0, 0, inc) + frame(8, 0, 1, inc))
                sent_updates += 1
        check(f"{label} flow-control 200000B response",
              status == 200 and len(body) == 200000
              and body == b"x" * 200000 and sent_updates > 10,
              f"status={status} len={len(body)} updates={sent_updates}")
        # large upload: server replenishes our DATA windows
        payload = b"y" * 300000
        blk = b"\x83\x86\x04" + hp_str("/len") + b"\xbe" \
            + hp_field("content-length", str(len(payload)))
        c.send(frame(1, 0x4, 3, blk))
        # our send window is server-advertised 1048576: fits
        for i in range(0, len(payload), 16384):
            chunk = payload[i:i + 16384]
            last = i + len(chunk) >= len(payload)
            c.send(frame(0, 1 if last else 0, 3, chunk))
        res, _ = c.collect({3})
        check(f"{label} large upload 300000B",
              res[3][0] == 200 and res[3][2] == b"len=300000",
              repr(res[3][:1]) + repr(res[3][2][:50]))
        c.close()
        out, _ = proc.communicate(timeout=30)
        check(f"{label} flow served 2", "served 2" in out, out)
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        check(f"{label} flow", False, repr(exc))


def error_tests(label, cmd, td):
    # bad preface: connection closed, served 0 for that conn
    proc, port = start_server(cmd, ["0", "1"], td)
    try:
        s = socket.create_connection(("127.0.0.1", port), timeout=15)
        s.sendall(b"GET / HTTP/1.1\r\nHost: x\r\n\r\n")
        data = s.recv(4096)
        s.close()
        out, _ = proc.communicate(timeout=30)
        check(f"{label} bad preface rejected",
              data == b"" and "served 0" in out, repr(data) + out)
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        check(f"{label} bad preface", False, repr(exc))
    # body over kr_maxbody -> 413
    proc, port = start_server(cmd, ["0", "1"], td,
                              env_extra={"KSHANA_H2_MAXBODY": "10"})
    try:
        c = H2Conn(port)
        blk = b"\x83\x86\x04" + hp_str("/echo") \
            + b"\x41" + hp_str("127.0.0.1") \
            + hp_field("content-length", "20")
        c.send(frame(1, 0x4, 1, blk))
        c.send(frame(0, 1, 1, b"z" * 20))
        res, _ = c.collect({1})
        check(f"{label} body over kr_maxbody -> 413",
              res[1][0] == 413, repr(res[1]))
        c.close()
        proc.communicate(timeout=30)
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        check(f"{label} 413", False, repr(exc))


def client_tests(label, cmd, td):
    if shutil.which("curl"):
        proc, port = start_server(cmd, ["0", "3"], td)
        try:
            r = curl_h2(port, "/echo?x=curl",
                        ["-H", "x-custom: Curl-Huffman"])
            check(f"{label} curl h2 GET",
                  "h2 GET /echo" in r.stdout and "q=curl" in r.stdout
                  and "hdr=Curl-Huffman" in r.stdout
                  and "[ver=2 code=200]" in r.stdout,
                  r.stdout + r.stderr)
            r = curl_h2(port, "/echo",
                        ["-X", "POST", "--data", "curl body text"])
            check(f"{label} curl h2 POST",
                  "body=curl body text" in r.stdout
                  and "[ver=2 code=200]" in r.stdout,
                  r.stdout + r.stderr)
            r = curl_h2(port, "/big")
            check(f"{label} curl h2 200000B",
                  r.stdout.count("x") >= 200000
                  and "[ver=2 code=200]" in r.stdout,
                  r.stdout[-100:] + r.stderr)
            out, _ = proc.communicate(timeout=30)
            check(f"{label} curl served 3", "served 3" in out, out)
        except Exception as exc:  # noqa: BLE001
            proc.kill()
            check(f"{label} curl", False, repr(exc))
    else:
        print(f"SKIP {label} curl (missing)")
    if shutil.which("node"):
        proc, port = start_server(cmd, ["0", "1"], td)
        try:
            js = f"""
const h=require('http2');
const c=h.connect('http://127.0.0.1:{port}');
c.on('error',e=>{{console.log('ERR',e.message);process.exit(1)}});
const r=c.request({{':method':'POST',':path':'/echo?x=node',
  'x-custom':'Node-Huffman-Zebra','content-type':'text/plain'}});
let d='';
r.on('response',hd=>console.log('status',hd[':status']));
r.on('data',ch=>d+=ch);
r.on('end',()=>{{console.log('body',d);c.close()}});
r.end('node payload');
"""
            r = subprocess.run(["node", "-e", js], capture_output=True,
                               text=True, timeout=30)
            check(f"{label} node http2 POST",
                  "status 200" in r.stdout and "q=node" in r.stdout
                  and "hdr=Node-Huffman-Zebra" in r.stdout
                  and "body=node payload" in r.stdout,
                  r.stdout + r.stderr)
            out, _ = proc.communicate(timeout=30)
            check(f"{label} node served 1", "served 1" in out, out)
        except Exception as exc:  # noqa: BLE001
            proc.kill()
            check(f"{label} node", False, repr(exc))
    else:
        print(f"SKIP {label} node (missing)")
    # pool: 2 connections served by workers
    proc, port = start_server(cmd, ["0", "2", "2"], td)
    try:
        results = []

        def one(i):
            c = H2Conn(port)
            c.send(frame(1, 0x5, 1,
                         headers_block("GET", f"/echo?x=pool{i}")))
            res, _ = c.collect({1})
            results.append(res[1][2])
            c.close()

        threads = [threading.Thread(target=one, args=(i,))
                   for i in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)
        out, _ = proc.communicate(timeout=30)
        check(f"{label} h2 pool 2 connections",
              len(results) == 2
              and all(b"h2 GET" in b for b in results)
              and "served 2" in out,
              repr(results) + out)
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        check(f"{label} pool", False, repr(exc))


def wss_regression(label, cmd, td):
    """WSS already shipped (v7.5): verify-reject + insecure-accept."""
    if not shutil.which("openssl"):
        print(f"SKIP {label} wss (openssl missing)")
        return
    cert, key = f"{td}/cert843-{label}.pem", f"{td}/key843-{label}.pem"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048",
                    "-keyout", key, "-out", cert, "-days", "1",
                    "-nodes", "-subj", "/CN=localhost"],
                   capture_output=True, timeout=60)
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
            reply = b"wss:" + payload
            conn.sendall(bytes([0x81, len(reply)]) + reply)
            conn.close()
        srv.close()

    th = threading.Thread(target=py_wss_server, daemon=True)
    th.start()
    client = Path(td) / f"wss843-{label}.ksh"
    client.write_text(
        f'&"{ROOT}/stdlib/kws.ksh"\n'
        f'bad:=kwconnects("localhost",{sport},"/chat")\n'
        '!bad<0\n'
        f'fd:=kwconnectsi("localhost",{sport},"/chat")\n'
        '!fd>=0\n'
        'kwcsends(fd,"hello")\n'
        '!kwcrecvs(fd)\n'
        'tlsclose(fd)\n')
    r = subprocess.run(cmd + ["run", str(client)], capture_output=True,
                       text=True, cwd=td, timeout=120)
    check(f"{label} wss verify-rejects + insecure-works (v7.5)",
          r.stdout.strip().splitlines() == ["true", "true", "wss:hello"],
          r.stdout + r.stderr)
    th.join(timeout=10)


def main():
    compilers = [("py", PY)]
    if BIN:
        compilers.append(("bin", [BIN]))
    with tempfile.TemporaryDirectory() as td:
        for label, cmd in compilers:
            oracle_tests(label, cmd, td)
            flow_tests(label, cmd, td)
            error_tests(label, cmd, td)
            client_tests(label, cmd, td)
            wss_regression(label, cmd, td)
    print(f"v8.43: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
