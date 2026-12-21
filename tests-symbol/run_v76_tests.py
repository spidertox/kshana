#!/usr/bin/env python3
"""v7.6 tests: zlib builtins (zdef/zinf/zdefl/zinfl), websocket
subprotocol + permessage-deflate (RFC 7692, incl. raw-socket Python
client interop), ORM tab/newline hex round-trip, LSP workspace URI
percent-encoding (space/# paths).
Python compiler aur (KSHANA_BIN set ho to) self binary."""
import base64
import hashlib
import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import zlib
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


def run(cmd, args, cwd=None, timeout=180):
    return subprocess.run(cmd + args, capture_output=True, text=True,
                          cwd=cwd, timeout=timeout)


def prog(cmd, td, name, src):
    f = Path(td) / name
    f.write_text(src)
    return run(cmd, ["run", str(f)], cwd=td)


def ws_frame(op, payload, rsv1=False, mask=b"\x01\x02\x03\x04"):
    b0 = 0x80 | (0x40 if rsv1 else 0) | op
    n = len(payload)
    if n < 126:
        head = bytes([b0, 0x80 | n])
    elif n < 65536:
        head = bytes([b0, 0x80 | 126]) + struct.pack(">H", n)
    else:
        head = bytes([b0, 0x80 | 127]) + struct.pack(">Q", n)
    return head + mask + bytes(b ^ mask[i % 4]
                                for i, b in enumerate(payload))


def ws_read_frame(sock, buf):
    def need(n, buf):
        while len(buf) < n:
            chunk = sock.recv(4096)
            if not chunk:
                return None, buf
            buf += chunk
        return buf[:n], buf[n:]

    head, buf = need(2, buf)
    if head is None:
        return None, buf
    b0, b1 = head
    n = b1 & 0x7F
    if n == 126:
        ext, buf = need(2, buf)
        n = struct.unpack(">H", ext)[0]
    elif n == 127:
        ext, buf = need(8, buf)
        n = struct.unpack(">Q", ext)[0]
    if b1 & 0x80:
        mask, buf = need(4, buf)
    else:
        mask = None
    payload, buf = need(n, buf)
    if payload is None:
        return None, buf
    if mask:
        payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    return (b0 & 0x0F, bool(b0 & 0x40), payload), buf


def start_server(cmd, td):
    src = (
        f'&"{ROOT}/stdlib/kws.ksh"\n'
        '%Echo{tag:s}\n'
        '$Echo.onmsg(msg:s):s{^"echo["+kw_negproto()+"]: "+msg}\n'
        'kw_protocols:=["chat","super"]\n'
        'kw_deflate:=true\n'
        'srv:=tcplisten(0)\n'
        '!"listening "+ts(tcpport(srv))\n'
        'out("")\n'
        '!"served "+ts(kwservefd(srv,1,Echo{"e"}))\n')
    f = Path(td) / "ws76_server.ksh"
    f.write_text(src)
    proc = subprocess.Popen(cmd + ["run", str(f)], cwd=td,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True)
    line = proc.stdout.readline()
    port = int(line.split()[-1])
    return proc, port


def suite(label, cmd, td):
    # zlib builtins
    r = prog(cmd, td, f"z_{label}.ksh",
             'b:ai:=[]\n@i:0..999{b<<65+i%26}\n'
             'c:=zdef(b)\n!|c|<100\n'
             'd:=zinf(c)\n!|d|\n'
             'okv:=1\n@i:0..999{?d[i]!=b[i]{okv:=0}}\n!okv\n'
             'bad:=zinf([1,2,3,4,5])\n!|bad|\n!fe()!=""\n'
             's:=zdefl(b,true)\n'
             'stripped:=s[:|s|-4]\n'
             'full:ai:=[]\n@x:stripped{full<<x}\n'
             'full<<0;full<<0;full<<255;full<<255\n'
             '!|zinfl(full,true)|\n')
    check(f"{label} zdef/zinf/zdefl/zinfl round-trip",
          r.stdout.split() == ["true", "1000", "1", "0", "true", "1000"],
          r.stdout + r.stderr)

    # websocket subprotocol + deflate, KSHANA client <-> server
    r = prog(cmd, td, f"ws_{label}.ksh",
             f'&"{ROOT}/stdlib/kws.ksh"\n'
             '%Echo{tag:s}\n'
             '$Echo.onmsg(msg:s):s{^"echo["+kw_negproto()+"]: "+msg}\n'
             'kw_protocols:=["chat","super"]\nkw_deflate:=true\n'
             'srv:=tcplisten(0)\nport:=tcpport(srv)\n'
             '$serve(x:i):i{^kwservefd(srv,1,Echo{"e"})}\n'
             'h:=spn(serve,0)\n'
             'fd:=kwconnectp("127.0.0.1",port,"/","super, chat",true)\n'
             '!kw_negproto()\n!kw_negdeflate()\n'
             'big:=""\n@i:0..99{big+="namaste-duniya-"}\n'
             'kwcsend(fd,big)\n'
             'r:=kwcrecv(fd)\n'
             '!r=="echo[super]: "+big\n'
             'tcpclose(fd)\n!"served="+ts(join(h))\n')
    check(f"{label} ws subprotocol+deflate echo",
          r.stdout.split() == ["super", "true", "true", "served=1"],
          r.stdout + r.stderr)

    # no common subprotocol: connection still works, proto empty
    r = prog(cmd, td, f"wsnp_{label}.ksh",
             f'&"{ROOT}/stdlib/kws.ksh"\n'
             '%Echo{tag:s}\n'
             '$Echo.onmsg(msg:s):s{^"echo: "+msg}\n'
             'kw_protocols:=["chat"]\n'
             'srv:=tcplisten(0)\nport:=tcpport(srv)\n'
             '$serve(x:i):i{^kwservefd(srv,1,Echo{"e"})}\n'
             'h:=spn(serve,0)\n'
             'fd:=kwconnectp("127.0.0.1",port,"/","other",false)\n'
             '!"proto=["+kw_negproto()+"]"\n'
             'kwcsend(fd,"hi")\n!kwcrecv(fd)\n'
             'tcpclose(fd)\n!"served="+ts(join(h))\n')
    check(f"{label} ws no common subprotocol still echoes",
          r.stdout.splitlines() == ["proto=[]", "echo: hi", "served=1"],
          r.stdout + r.stderr)

    # raw Python client interop: offer deflate+protocol, send
    # compressed masked frame, expect RSV1 compressed reply
    proc, port = start_server(cmd, td)
    try:
        c = socket.create_connection(("127.0.0.1", port), timeout=15)
        key = base64.b64encode(os.urandom(16)).decode()
        c.sendall((
            "GET / HTTP/1.1\r\nHost: 127.0.0.1\r\nUpgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n"
            "Sec-WebSocket-Protocol: chat\r\n"
            "Sec-WebSocket-Extensions: permessage-deflate; "
            "client_no_context_takeover\r\n\r\n").encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = c.recv(4096)
            assert chunk
            buf += chunk
        head, buf = buf.split(b"\r\n\r\n", 1)
        expect = base64.b64encode(hashlib.sha1(
            (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()
        ).digest()).decode()
        check(f"{label} ws interop handshake negotiates proto+deflate",
              b"101" in head and expect.encode() in head
              and b"Sec-WebSocket-Protocol: chat" in head
              and b"permessage-deflate" in head, repr(head))
        msg = b"namaste " * 100
        co = zlib.compressobj(6, zlib.DEFLATED, -15)
        comp = co.compress(msg) + co.flush(zlib.Z_SYNC_FLUSH)
        c.sendall(ws_frame(1, comp[:-4], rsv1=True))
        frame, buf = ws_read_frame(c, buf)
        ok = frame is not None and frame[0] == 1 and frame[1]
        plain = b""
        if ok:
            plain = zlib.decompressobj(-15).decompress(
                frame[2] + b"\x00\x00\xff\xff")
        check(f"{label} ws interop RSV1 deflate echo (python zlib)",
              ok and plain == b"echo[chat]: " + msg,
              repr(frame)[:200] + repr(plain)[:100])
        c.sendall(ws_frame(8, struct.pack(">H", 1000)))
        c.close()
        out, _ = proc.communicate(timeout=30)
        check(f"{label} ws interop server served 1", "served 1" in out, out)
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        check(f"{label} ws interop", False, str(exc))

    # ORM tab/newline/NULL round-trip
    r = prog(cmd, td, f"orm_{label}.ksh",
             f'&"{ROOT}/stdlib/korm.ksh"\n'
             'db:=sqlopen(":memory:")\n'
             '!kormtable(db,"t",["name","note"])\n'
             'id:=korminsert(db,"t",{"name":"a\\tb","note":"l1\\nl2"})\n'
             'row:=kormfind(db,"t",id)\n'
             '!row["name"]=="a\\tb"\n'
             '!row["note"]=="l1\\nl2"\n'
             'sqlexec(db,"insert into t (name,note) values (\'x\',null)")\n'
             'all:=kormall(db,"t")\n'
             '!|all|\n!all[1]["name"]\n!all[1]["note"]==""\n'
             'w:=kormwhere(db,"t","name","a\\tb")\n'
             '!|w|\n')
    check(f"{label} ORM tab/newline/NULL round-trip",
          r.stdout.split() == ["true", "true", "true", "2", "x", "true", "1"],
          r.stdout + r.stderr)

    # LSP workspace URI percent-encoding (space + # in path)
    wsdir = Path(td) / "my proj #1"
    wsdir.mkdir(exist_ok=True)
    (wsdir / "a.ksh").write_text("$hello76(n:i):i{^n*2}\n!hello76(1)\n")
    proc = subprocess.Popen(cmd + ["lsp"], cwd=td,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        def send(obj):
            body = json.dumps(obj).encode()
            proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
            proc.stdin.flush()

        def read():
            headers = {}
            while True:
                line = proc.stdout.readline().decode().strip()
                if not line:
                    break
                k, v = line.split(":", 1)
                headers[k.lower()] = v.strip()
            return json.loads(proc.stdout.read(
                int(headers["content-length"])))

        send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
              "params": {"rootUri": wsdir.as_uri()}})
        init = read()
        check(f"{label} lsp initialize v8.37.0",
              init["result"]["serverInfo"]["version"] == "8.37.0",
              json.dumps(init)[:200])
        send({"jsonrpc": "2.0", "method": "initialized", "params": {}})
        send({"jsonrpc": "2.0", "id": 2, "method": "workspace/symbol",
              "params": {"query": "hello76"}})
        resp = read()
        syms = resp.get("result") or []
        uris = [s["location"]["uri"] for s in syms]
        check(f"{label} lsp workspace uri percent-encoded",
              any("%20" in u and "%23" in u and u.endswith("/a.ksh")
                  for u in uris), repr(uris))
        send({"jsonrpc": "2.0", "id": 99, "method": "shutdown",
              "params": None})
        read()
        send({"jsonrpc": "2.0", "method": "exit"})
        proc.wait(timeout=10)
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        check(f"{label} lsp uri encoding", False, str(exc))


def main():
    with tempfile.TemporaryDirectory() as td:
        suite("py", PY, td)
        if BIN:
            suite("self", [BIN], td)
        else:
            print("SKIP self (KSHANA_BIN not set)")
    print(f"\nv7.6 suite: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
