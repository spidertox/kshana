#!/usr/bin/env python3
"""v7.4 tests: sha1 + memcheck/arena debug (canary+poison), websocket
RFC6455 server/client over real sockets (masked, fragmented, ping/
pong, close, protocol errors), todo API example (router+SQLite+auth),
LSP workspace symbols/references/rename/definition multi-file,
formatter config (.kshana-fmt.json + flags), lint W206-W209.
Python compiler aur (KSHANA_BIN set ho to) self binary."""
import hashlib
import base64
import json
import os
import socket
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


def run(cmd, args, cwd=None, env=None, timeout=180, inp=None):
    e = dict(os.environ)
    e.update(env or {})
    return subprocess.run(cmd + args, capture_output=True, text=True,
                          cwd=cwd, env=e, timeout=timeout, input=inp)


def prog(cmd, td, name, src, env=None):
    f = Path(td) / name
    f.write_text(src)
    return run(cmd, ["run", str(f)], cwd=td, env=env)


def ws_frame(op, payload, mask=b"\x01\x02\x03\x04", fin=True):
    b0 = (0x80 if fin else 0) | op
    n = len(payload)
    if n < 126:
        head = bytes([b0, 0x80 | n])
    elif n < 65536:
        head = bytes([b0, 0x80 | 126]) + struct.pack(">H", n)
    else:
        head = bytes([b0, 0x80 | 127]) + struct.pack(">Q", n)
    masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    return head + mask + masked


def ws_read_frame(sock, buf):
    while len(buf) < 2:
        chunk = sock.recv(4096)
        if not chunk:
            return None, buf
        buf += chunk
    b0, b1 = buf[0], buf[1]
    ln, pos = b1 & 0x7F, 2
    if ln == 126:
        while len(buf) < pos + 2:
            buf += sock.recv(4096)
        ln = struct.unpack(">H", buf[pos:pos + 2])[0]
        pos += 2
    elif ln == 127:
        while len(buf) < pos + 8:
            buf += sock.recv(4096)
        ln = struct.unpack(">Q", buf[pos:pos + 8])[0]
        pos += 8
    while len(buf) < pos + ln:
        chunk = sock.recv(4096)
        if not chunk:
            break
        buf += chunk
    return (b0 & 0x0F, buf[pos:pos + ln]), buf[pos + ln:]


def start_server(cmd, script, args, cwd, env=None):
    e = dict(os.environ)
    e.update(env or {})
    proc = subprocess.Popen(cmd + ["run", str(script), "--"] + args,
                            cwd=cwd, env=e, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    line = proc.stdout.readline()
    port = int(line.split()[-1])
    return proc, port


def http(port, method, path, body=None, token=None):
    c = socket.create_connection(("127.0.0.1", port), timeout=15)
    headers = "Connection: close\r\n"
    if token:
        headers += f"Authorization: Bearer {token}\r\n"
    data = b""
    if body is not None:
        data = body.encode()
        headers += f"Content-Length: {len(data)}\r\n"
    c.sendall(f"{method} {path} HTTP/1.1\r\nHost: x\r\n{headers}\r\n"
              .encode() + data)
    resp = b""
    while True:
        chunk = c.recv(4096)
        if not chunk:
            break
        resp += chunk
    c.close()
    head, _, payload = resp.partition(b"\r\n\r\n")
    return int(head.split()[1]), payload.decode()


def lsp_session(cmd, td, root, requests):
    proc = subprocess.Popen(cmd + ["lsp"], cwd=td,
                            stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE)

    def send(obj):
        body = json.dumps(obj).encode()
        proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
        proc.stdin.flush()

    def recv():
        length = 0
        while True:
            line = proc.stdout.readline().strip()
            if not line:
                break
            if line.lower().startswith(b"content-length:"):
                length = int(line.split(b":")[1])
        return json.loads(proc.stdout.read(length))

    send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
          "params": {"rootUri": Path(root).as_uri(),
                     "capabilities": {}}})
    init = recv()
    results = {}
    for rid, method, params in requests:
        send({"jsonrpc": "2.0", "id": rid, "method": method,
              "params": params})
        while True:
            msg = recv()
            if msg.get("id") == rid:
                results[rid] = msg.get("result")
                break
    send({"jsonrpc": "2.0", "id": 99, "method": "shutdown"})
    recv()
    send({"jsonrpc": "2.0", "method": "exit"})
    proc.wait(timeout=30)
    return init, results


def suite(label, cmd, td):
    # sha1 + memcheck debug on/off
    r = prog(cmd, td, "mem.ksh",
             '!sha1("abc")\n'
             'm:=memmark()\ns:=rpt("x",5000)\n!memreset(m)>0\n'
             'mc:=memcheck()\n'
             '!jnum(mc,"debug"),jnum(mc,"violations"),'
             'jnum(mc,"poisoned_allocs")>=1,jnum(mc,"checked")>=1\n',
             env={"KSHANA_MEM_DEBUG": "1"})
    check(f"{label} sha1+memcheck debug poison/canary",
          r.stdout.strip().splitlines() == [
              "a9993e364706816aba3e25717850c26c9cd0d89d",
              "true", "1 0 true true"], r.stdout + r.stderr)
    r = prog(cmd, td, "mem2.ksh", '!memcheck()\n')
    check(f"{label} memcheck debug off zero-cost",
          '"debug":0' in r.stdout and '"registered":0' in r.stdout,
          r.stdout + r.stderr)

    # websocket echo server: handshake, masked text, fragment, ping,
    # big (300B) frame, close; then bad handshake + unmasked frame
    proc, port = start_server(
        cmd, ROOT / "examples/websocket_echo.ksh", ["0", "3"], td)
    try:
        key = base64.b64encode(b"0123456789abcdef").decode()
        expect = base64.b64encode(hashlib.sha1(
            (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()
        ).digest()).decode()
        c = socket.create_connection(("127.0.0.1", port), timeout=15)
        c.sendall((f"GET /chat HTTP/1.1\r\nHost: x\r\n"
                   f"Upgrade: websocket\r\nConnection: Upgrade\r\n"
                   f"Sec-WebSocket-Key: {key}\r\n"
                   f"Sec-WebSocket-Version: 13\r\n\r\n").encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            resp += c.recv(4096)
        head, buf = resp.split(b"\r\n\r\n", 1)
        check(f"{label} ws handshake 101+accept",
              b"101" in head and expect.encode() in head, repr(head))
        c.sendall(ws_frame(1, b"namaste"))
        frame, buf = ws_read_frame(c, buf)
        check(f"{label} ws masked text echo",
              frame == (1, b"echo: namaste"), repr(frame))
        c.sendall(ws_frame(1, b"frag-", fin=False)
                  + ws_frame(0, b"ment"))
        frame, buf = ws_read_frame(c, buf)
        check(f"{label} ws fragmented reassembly",
              frame == (1, b"echo: frag-ment"), repr(frame))
        c.sendall(ws_frame(9, b"pingdata"))
        frame, buf = ws_read_frame(c, buf)
        check(f"{label} ws ping->pong",
              frame == (10, b"pingdata"), repr(frame))
        c.sendall(ws_frame(1, b"x" * 300))
        frame, buf = ws_read_frame(c, buf)
        check(f"{label} ws 300B frame (126 length)",
              frame is not None and frame[0] == 1
              and len(frame[1]) == 306, repr(frame)[:80])
        c.sendall(ws_frame(8, struct.pack(">H", 1000)))
        frame, buf = ws_read_frame(c, buf)
        check(f"{label} ws close echo",
              frame is not None and frame[0] == 8, repr(frame))
        c.close()
        # bad handshake -> 400
        c = socket.create_connection(("127.0.0.1", port), timeout=15)
        c.sendall(b"GET / HTTP/1.1\r\nHost: x\r\n\r\n")
        data = c.recv(4096)
        c.close()
        check(f"{label} ws bad handshake 400", b"400" in data, repr(data))
        # unmasked client frame -> close 1002
        c = socket.create_connection(("127.0.0.1", port), timeout=15)
        c.sendall((f"GET / HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\n"
                   f"Sec-WebSocket-Key: {key}\r\n"
                   f"Sec-WebSocket-Version: 13\r\n\r\n").encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            resp += c.recv(4096)
        buf = resp.split(b"\r\n\r\n", 1)[1]
        c.sendall(bytes([0x81, 0x02]) + b"hi")  # unmasked
        frame, buf = ws_read_frame(c, buf)
        check(f"{label} ws unmasked -> close 1002",
              frame is not None and frame[0] == 8
              and struct.unpack(">H", frame[1][:2])[0] == 1002,
              repr(frame))
        c.close()
        out, _ = proc.communicate(timeout=30)
        check(f"{label} ws served 3", "served 3" in out, out)
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        check(f"{label} websocket server", False, str(exc))

    # websocket client kwconnect against a python ws server
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    sport = srv.getsockname()[1]

    def py_ws_server():
        conn, _ = srv.accept()
        data = b""
        while b"\r\n\r\n" not in data:
            data += conn.recv(4096)
        key = [ln.split(":", 1)[1].strip() for ln in
               data.decode().split("\r\n")
               if ln.lower().startswith("sec-websocket-key")][0]
        accept = base64.b64encode(hashlib.sha1(
            (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()
        ).digest()).decode()
        conn.sendall((f"HTTP/1.1 101 Switching Protocols\r\n"
                      f"Upgrade: websocket\r\nConnection: Upgrade\r\n"
                      f"Sec-WebSocket-Accept: {accept}\r\n\r\n").encode())
        buf = data.split(b"\r\n\r\n", 1)[1]
        # read one masked frame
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

    th = threading.Thread(target=py_ws_server, daemon=True)
    th.start()
    client = Path(td) / "wsclient.ksh"
    client.write_text(
        f'&"{ROOT}/stdlib/kws.ksh"\n'
        f'fd:=kwconnect("127.0.0.1",{sport},"/chat")\n'
        '!fd>=0\n'
        'kwcsend(fd,"hello")\n'
        '!kwcrecv(fd)\n'
        'tcpclose(fd)\n')
    r = run(cmd, ["run", str(client)], cwd=td)
    check(f"{label} ws client kwconnect/send/recv",
          r.stdout.strip().splitlines() == ["true", "reply:hello"],
          r.stdout + r.stderr)
    th.join(timeout=10)

    # todo API example end-to-end
    proc, port = start_server(
        cmd, ROOT / "examples/todo_api.ksh", ["0", "13"], td,
        env={"TODO_TOKEN": "secret"})
    try:
        code, body = http(port, "GET", "/health")
        check(f"{label} todo health public",
              code == 200 and '"ok":true' in body, f"{code} {body}")
        code, _ = http(port, "GET", "/todos")
        check(f"{label} todo auth 401", code == 401, str(code))
        code, _ = http(port, "GET", "/todos", token="wrong")
        check(f"{label} todo wrong token 401", code == 401, str(code))
        code, body = http(port, "POST", "/todos",
                          '{"title":"chai piyo"}', token="secret")
        check(f"{label} todo create 201",
              code == 201 and '"id":1' in body
              and "chai piyo" in body, f"{code} {body}")
        code, body = http(port, "POST", "/todos",
                          json.dumps({"title": "x'); drop table todos;--"}),
                          token="secret")
        check(f"{label} todo injection title safe",
              code == 201 and "drop table" in body, f"{code} {body}")
        code, body = http(port, "GET", "/todos", token="secret")
        check(f"{label} todo list 2",
              code == 200 and body.count('"id":') == 2, f"{code} {body}")
        code, body = http(port, "POST", "/todos/1/done",
                          '{"done":true}', token="secret")
        check(f"{label} todo done",
              code == 200 and '"done":true' in body, f"{code} {body}")
        code, body = http(port, "GET", "/todos/1", token="secret")
        check(f"{label} todo get one", code == 200, f"{code} {body}")
        code, _ = http(port, "GET", "/todos/99", token="secret")
        check(f"{label} todo 404", code == 404, str(code))
        code, _ = http(port, "POST", "/todos", '{"title":""}',
                       token="secret")
        check(f"{label} todo validation 400", code == 400, str(code))
        code, _ = http(port, "POST", "/todos", 'not json', token="secret")
        check(f"{label} todo bad json 400", code == 400, str(code))
        code, body = http(port, "DELETE", "/todos/2", token="secret")
        check(f"{label} todo delete",
              code == 200 and '"deleted":2' in body, f"{code} {body}")
        code, body = http(port, "GET", "/todos", token="secret")
        check(f"{label} todo list after delete 1",
              code == 200 and body.count('"id":') == 1, f"{code} {body}")
        out, _ = proc.communicate(timeout=30)
        check(f"{label} todo served 13", "served 13" in out, out)
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        check(f"{label} todo api", False, str(exc))

    # LSP workspace-wide
    ws = Path(td) / "ws"
    ws.mkdir(exist_ok=True)
    (ws / "a.ksh").write_text("$helper(n:i):i{^n*2}\n!helper(21)\n")
    (ws / "b.ksh").write_text("!helper(1)+helper(2)\n")
    a_uri = (ws / "a.ksh").as_uri()
    b_uri = (ws / "b.ksh").as_uri()
    init, res = lsp_session(cmd, td, ws, [
        (2, "workspace/symbol", {"query": "help"}),
        (3, "textDocument/references",
         {"textDocument": {"uri": a_uri},
          "position": {"line": 0, "character": 2}}),
        (4, "textDocument/rename",
         {"textDocument": {"uri": a_uri},
          "position": {"line": 0, "character": 2},
          "newName": "double"}),
        (5, "textDocument/definition",
         {"textDocument": {"uri": b_uri},
          "position": {"line": 0, "character": 2}}),
    ])
    caps = init.get("result", {}).get("capabilities", {})
    check(f"{label} lsp workspaceSymbolProvider",
          caps.get("workspaceSymbolProvider") is True, str(caps))
    syms = res.get(2) or []
    check(f"{label} lsp workspace/symbol finds helper",
          any(s["name"] == "helper"
              and s["location"]["uri"].endswith("a.ksh") for s in syms),
          str(syms))
    refs = res.get(3) or []
    check(f"{label} lsp references multi-file (4)",
          len(refs) == 4
          and {r["uri"].rsplit("/", 1)[-1] for r in refs}
          == {"a.ksh", "b.ksh"}, str(refs))
    changes = (res.get(4) or {}).get("changes", {})
    check(f"{label} lsp rename multi-file",
          {u.rsplit("/", 1)[-1]: len(e) for u, e in changes.items()}
          == {"a.ksh": 2, "b.ksh": 2}, str(changes))
    defin = res.get(5) or {}
    check(f"{label} lsp definition cross-file",
          defin.get("uri", "").endswith("a.ksh"), str(defin))

    # formatter config + flags
    fmt_dir = Path(td) / "fmtproj"
    fmt_dir.mkdir(exist_ok=True)
    src = fmt_dir / "a.ksh"
    src.write_text("$f(n:i):i{?n<2{^n}^f(n-1)+f(n-2)}\n!f(10)\n")
    r = run(cmd, ["fmt", str(src)], cwd=td)
    check(f"{label} fmt default compact",
          r.stdout.startswith("$f(n:i):i{?n<2{^n};"), r.stdout)
    r = run(cmd, ["fmt", "--fmt-expand", "--fmt-indent", "4", str(src)],
            cwd=td)
    check(f"{label} fmt --fmt-expand indent4",
          "\n    ?n<2{^n}\n" in r.stdout, r.stdout)
    expanded = fmt_dir / "b.ksh"
    expanded.write_text(r.stdout)
    r2 = run(cmd, ["fmt", "--fmt-expand", "--fmt-indent", "4",
                   str(expanded)], cwd=td)
    check(f"{label} fmt expand idempotent", r2.stdout == r.stdout,
          r2.stdout)
    (fmt_dir / ".kshana-fmt.json").write_text(
        '{"expand":true,"indent":2,"final_newline":false}')
    r = run(cmd, ["fmt", str(src)], cwd=td)
    check(f"{label} fmt .kshana-fmt.json + final_newline false",
          "\n  ?n<2{^n}\n" in r.stdout and not r.stdout.endswith("\n"),
          repr(r.stdout))
    (fmt_dir / ".kshana-fmt.json").write_text('{"max_line":10}')
    r = run(cmd, ["fmt", str(src)], cwd=td)
    check(f"{label} fmt config max_line expands long only",
          "\n  ?n<2{^n}\n" in r.stdout and "!f(10)\n" in r.stdout,
          r.stdout)
    (fmt_dir / ".kshana-fmt.json").unlink()

    # lint W206-W209
    lint = Path(td) / "lint.ksh"
    lint.write_text("x:=5\nx:=x\nx+=0\n?true{!x}\n~false{!1}\n"
                    "?=x{5{!\"a\"}5{!\"b\"}:{!\"c\"}}\n!x\n")
    r = run(cmd, ["check", str(lint)], cwd=td)
    codes = [w for w in ("W206", "W207", "W208", "W209")
             if w in r.stderr]
    check(f"{label} lint W206-W209",
          codes == ["W206", "W207", "W208", "W209"]
          and r.stderr.count("W207") == 2, r.stderr)
    r = run(cmd, ["check", "--strict", str(lint)], cwd=td)
    check(f"{label} lint strict fails", r.returncode != 0, str(r.returncode))


def main():
    with tempfile.TemporaryDirectory() as td:
        suite("py", PY, td)
        if BIN:
            suite("self", [BIN], td)
    print(f"\n{passed}/{passed + failed} v7.4 tests pass")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
