#!/usr/bin/env python3
"""v8.63 tests: tlsrecvbt builtin + kredis Redis client.

tlsrecvbt(handle,max,ms):ai is the raw-byte TLS receive with
timeout ([] + tlserr()="timeout"), the TLS twin of tcprecvbt,
added to both compilers (POSIX poll + Winsock2 select + WASI
stub, same buffered-plaintext caveat as tlsrecvt). kftp data
reads use it, so an FTPS transfer whose data channel stalls
fails with a timeout instead of blocking until EOF (slow-data
fake-FTP oracle below).

stdlib/kredis.ksh is a pure-KSHANA Redis client over the
TCP/TLS byte builtins: RESP2 encode/parse (RESP3 null/bool/
double/map/set/push flattened), AUTH, PING, SET/SETEX/GET
(binary-safe), DEL/EXISTS, EXPIRE/TTL, INCR/INCRBY,
HSET/HGET/HGETALL, LPUSH/RPUSH/LRANGE/LLEN, SELECT, generic
krediscmd and kredispipeline, TLS option. Offline stateful
fake Redis oracle on 127.0.0.1 with a self-signed cert: plain
full session (NOAUTH gate, credential assert, binary payload,
split reply reassembly, WRONGTYPE keeps session usable,
pipeline with an error reply), implicit TLS, wrong password,
silent timeout. Both compilers run every client program."""
import json
import os
import shutil
import socket
import ssl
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


def run(cmd, cwd=None, env=None, timeout=300):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd,
                       env=env, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def suite(label, cmd, td):
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(ROOT / "examples" / "v863.ksh")],
                       cwd=td, env=env)
    rc2, out2, err2 = run(
        cmd + ["run", str(ROOT / "tests-symbol" / "116_v863.ksh")],
        cwd=td, env=env)
    rc3, out3, err3 = run(cmd + ["doctor", "--json"], cwd=td, env=env)
    try:
        doc = json.loads(out3)
        version_ok = (doc["version"] == "8.65.0"
                      and doc["stdlib_modules"] >= 59)
    except Exception:
        version_ok = False
    rc4, out4, err4 = run(cmd + ["--version"], cwd=td, env=env)
    check(f"{label} v863 example + canonical + version + doctor",
          rc == 0 and "array: array 2 foo 7" in out
          and rc2 == 0
          and out2 == (ROOT / "tests-symbol"
                       / "116_v863.expected").read_text()
          and version_ok and out4.strip() == "Kshana 8.65.0",
          out + err + out2 + err2 + out3 + err3 + out4 + err4)


OFFLINE_PROG = """\
&"stdlib/kredis.ksh"
!kredisencode(["PING"])
r:=kredisparse([37,49,13,10,36,49,13,10,107,13,10,58,51,13,10])
!r.kind,|r.items|,r.items[0],r.items[1]
r=kredisparse([95,13,10])
!r.kind,r.isnull
r=kredisparse([35,116,13,10])
!r.kind,r.reply,r.num
r=kredisparse([36,53,13,10,104,105])
!r.kind,r.ok
r=kredisparse([63,13,10])
!r.kind,r.ok
r=kredisparse([45,69,82,82,32,98,97,100,13,10])
!r.ok,r.kind,r.err
c:=kredisconnect("127.0.0.1",0,500)
!c.ok,c.err
c=kredisconnect("127.0.0.1",1,500)
!c.ok,|c.err|>0
"""
OFFLINE_EXPECTED = """\
[42, 49, 13, 10, 36, 52, 13, 10, 80, 73, 78, 71, 13, 10]
map 2 k 3
null true
bool true 1
incomplete false
malformed false
false error ERR bad
false invalid port
false true
"""

TLSRECVBT_PROG = """\
port:=ti(args()[0])
h:=tlsconnecti("127.0.0.1",port)
!h>=0
!tlsrecvbt(h,64,5000)
!tlsrecvbt(h,64,200),tlserr()
!tlsrecvbt(h,64,5000)
!tlsclose(h)
"""
TLSRECVBT_EXPECTED = """\
true
[1]
[] timeout
[0, 72, 105, 255]
true
"""

CLIENT_PROG = """\
&"stdlib/kredis.ksh"
&"stdlib/kftp.ksh"
port:=ti(args()[0])
mode:=args()[1]
?mode=="plain"{
c:=kredisconnect("127.0.0.1",port,5000)
!c.ok,c.tls
c=kredisping(c)
!c.ok,c.kind,has(c.err,"NOAUTH")
c=kredisauth(c,"s3cret")
!c.ok,c.reply
c=kredisping(c)
!c.ok,c.reply
c=kredispingmsg(c,"namaste")
!c.ok,c.reply
c=kredisset(c,"greeting","hello world")
c=kredisget(c,"greeting")
!c.ok,c.reply,c.isnull
c=kredisget(c,"missing")
!c.ok,c.isnull,|c.bytes|
c=kredissetb(c,"bin",[0,255,65])
c=kredisget(c,"bin")
!c.ok,c.bytes
c=kredisset(c,"split","chunked-reply")
c=kredisget(c,"split")
!c.ok,c.reply
c=kredissetex(c,"temp",100,"x")
c=kredisttl(c,"temp")
!c.ok,c.num>0&&c.num<=100
c=kredisexpire(c,"greeting",1000)
!c.ok,c.num
c=kredisincr(c,"ctr")
!c.ok,c.num
c=kredisincrby(c,"ctr",41)
!c.ok,c.num
c=kredishsetm(c,"h",["f1","v1","f2","v2"])
!c.ok,c.num
c=kredishget(c,"h","f2")
!c.ok,c.reply
c=kredishgetall(c,"h")
!c.ok,c.items
c=kredisget(c,"h")
!c.ok,has(c.err,"WRONGTYPE"),c.fd>=0
c=kredislpush(c,"lst","b")
c=kredislpush(c,"lst","a")
c=kredisrpush(c,"lst","c")
!c.ok,c.num
c=kredislrange(c,"lst",0,-1)
!c.ok,c.items
c=kredisllen(c,"lst")
!c.ok,c.num
c=kredispipeline(c,[["SET","p1","v1"],["INCR","ctr"],["GET","p1"],["PING"]])
!c.ok,c.items
c=kredispipeline(c,[["PING"],["GET","h"]])
!c.ok,|c.items|,c.items[0],has(c.items[1],"WRONGTYPE")
c=kredispipeline(c,[])
!c.ok,c.err
c=kredisexists(c,"greeting")
!c.ok,c.num
c=kredisdel(c,"greeting")
!c.ok,c.num
c=kredisselect(c,2)
!c.ok,c.reply
c=kredisquit(c)
!c.fd
}
?mode=="tls"{
c:=kredisconnecttls("127.0.0.1",port,5000,false)
!c.ok,c.tls
c=kredisauthuser(c,"alice","s3cret")
!c.ok,c.reply
c=kredisset(c,"k","tls-value")
c=kredisget(c,"k")
!c.ok,c.reply
c=kredisquit(c)
}
?mode=="badpass"{
c:=kredisconnect("127.0.0.1",port,5000)
c=kredisauth(c,"wrongpass")
!c.ok,has(c.err,"wrongpass"),has(c.err,"WRONGPASS")
c=kredisping(c)
!c.ok,has(c.err,"NOAUTH")
c=kredisdisconnect(c)
}
?mode=="silent"{
c:=kredisconnect("127.0.0.1",port,400)
c=kredisping(c)
!c.ok,c.err,c.fd
}
?mode=="ftpslow"{
f:=kftpconnect("127.0.0.1",port,600)
f=kftpauthtls(f,false)
!f.ok,f.tls
f=kftplogin(f,"alice","s3cret")
f=kftpretr(f,"big.bin")
!f.ok,f.err
f=kftpdisconnect(f)
}
"""
EXPECTED = {
    "plain": ("true false\nfalse error true\ntrue OK\ntrue PONG\n"
              "true namaste\ntrue hello world false\ntrue true 0\n"
              "true [0, 255, 65]\ntrue chunked-reply\ntrue true\n"
              "true 1\ntrue 1\ntrue 42\ntrue 2\ntrue v2\n"
              'true ["f1", "v1", "f2", "v2"]\nfalse true true\ntrue 3\n'
              'true ["a", "b", "c"]\ntrue 3\ntrue ["OK", "43", "v1", "PONG"]\n'
              "false 2 PONG true\nfalse empty pipeline\n"
              "true 1\ntrue 1\ntrue OK\n-1\n"),
    "tls": "true true\ntrue OK\ntrue tls-value\n",
    "badpass": "false false true\nfalse true\n",
    "silent": "false timeout waiting for Redis response -1\n",
    "ftpslow": "true true\nfalse timeout waiting for FTP data\n",
}


def bulk(b):
    if b is None:
        return b"$-1\r\n"
    return b"$%d\r\n%s\r\n" % (len(b), b)


class FakeRedis:
    """Stateful RESP oracle; records commands for asserts."""

    def __init__(self, mode, cert=None, key=None):
        self.mode = mode
        self.cert, self.key = cert, key
        self.seen = []
        self.error = ""
        self.port = 0
        self.ready = threading.Event()
        self.strings = {}
        self.hashes = {}
        self.lists = {}
        self.expires = {}
        self.authed = False

    def _read_cmd(self, f):
        line = f.readline()
        if not line:
            return None
        line = line.rstrip(b"\r\n")
        if not line.startswith(b"*"):
            raise ValueError(f"bad RESP header {line!r}")
        args = []
        for _ in range(int(line[1:])):
            hdr = f.readline().rstrip(b"\r\n")
            n = int(hdr[1:])
            data = f.read(n)
            f.read(2)
            args.append(data)
        return args

    def _wrongtype(self, conn):
        conn.sendall(b"-WRONGTYPE Operation against a key holding "
                     b"the wrong kind of value\r\n")

    def _handle(self, conn, args):
        verb = args[0].decode().upper() if args else ""
        self.seen.append([a.decode(errors="replace") for a in args])
        if verb == "AUTH":
            ok = args[-1] == b"s3cret" and (
                len(args) == 2 or args[1] == b"alice")
            self.authed = ok
            conn.sendall(b"+OK\r\n" if ok else
                         b"-WRONGPASS invalid password\r\n")
            return True
        if not self.authed:
            conn.sendall(b"-NOAUTH Authentication required.\r\n")
            return True
        if verb == "PING":
            conn.sendall(bulk(args[1]) if len(args) > 1 else b"+PONG\r\n")
        elif verb == "SET":
            self.strings[args[1]] = args[2]
            self.hashes.pop(args[1], None)
            self.lists.pop(args[1], None)
            if len(args) > 4 and args[3].upper() == b"EX":
                self.expires[args[1]] = time.time() + int(args[4])
            conn.sendall(b"+OK\r\n")
        elif verb == "GET":
            if args[1] in self.hashes or args[1] in self.lists:
                self._wrongtype(conn)
            elif args[1] == b"split":
                data = bulk(self.strings.get(args[1]))
                conn.sendall(data[:5])
                time.sleep(0.2)
                conn.sendall(data[5:])
            else:
                conn.sendall(bulk(self.strings.get(args[1])))
        elif verb == "DEL":
            n = 0
            for store in (self.strings, self.hashes, self.lists):
                n += store.pop(args[1], None) is not None
            conn.sendall(b":%d\r\n" % n)
        elif verb == "EXISTS":
            n = int(args[1] in self.strings or args[1] in self.hashes
                    or args[1] in self.lists)
            conn.sendall(b":%d\r\n" % n)
        elif verb == "EXPIRE":
            self.expires[args[1]] = time.time() + int(args[2])
            conn.sendall(b":1\r\n")
        elif verb == "TTL":
            if args[1] not in self.strings:
                conn.sendall(b":-2\r\n")
            elif args[1] not in self.expires:
                conn.sendall(b":-1\r\n")
            else:
                conn.sendall(b":%d\r\n"
                             % int(self.expires[args[1]] - time.time()))
        elif verb in ("INCR", "INCRBY"):
            cur = int(self.strings.get(args[1], b"0"))
            cur += 1 if verb == "INCR" else int(args[2])
            self.strings[args[1]] = str(cur).encode()
            conn.sendall(b":%d\r\n" % cur)
        elif verb == "HSET":
            h = self.hashes.setdefault(args[1], {})
            added = 0
            for i in range(2, len(args), 2):
                added += args[i] not in h
                h[args[i]] = args[i + 1]
            conn.sendall(b":%d\r\n" % added)
        elif verb == "HGET":
            conn.sendall(bulk(self.hashes.get(args[1], {}).get(args[2])))
        elif verb == "HGETALL":
            items = []
            for k, v in self.hashes.get(args[1], {}).items():
                items += [k, v]
            conn.sendall(b"*%d\r\n" % len(items)
                         + b"".join(bulk(x) for x in items))
        elif verb in ("LPUSH", "RPUSH"):
            lst = self.lists.setdefault(args[1], [])
            if verb == "LPUSH":
                lst.insert(0, args[2])
            else:
                lst.append(args[2])
            conn.sendall(b":%d\r\n" % len(lst))
        elif verb == "LRANGE":
            lst = self.lists.get(args[1], [])
            start, stop = int(args[2]), int(args[3])
            if stop < 0:
                stop += len(lst)
            part = lst[start:stop + 1]
            conn.sendall(b"*%d\r\n" % len(part)
                         + b"".join(bulk(x) for x in part))
        elif verb == "LLEN":
            conn.sendall(b":%d\r\n" % len(self.lists.get(args[1], [])))
        elif verb == "SELECT":
            conn.sendall(b"+OK\r\n")
        elif verb == "QUIT":
            conn.sendall(b"+OK\r\n")
            return False
        else:
            conn.sendall(b"-ERR unknown command\r\n")
        return True

    def serve(self):
        try:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind(("127.0.0.1", 0))
            srv.listen(1)
            srv.settimeout(30)
            self.port = srv.getsockname()[1]
            self.ready.set()
            conn, _ = srv.accept()
            conn.settimeout(20)
            if self.mode == "tls":
                ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                ctx.load_cert_chain(self.cert, self.key)
                conn = ctx.wrap_socket(conn, server_side=True)
            f = conn.makefile("rb")
            if self.mode == "silent":
                time.sleep(2)  # never reply: client must time out
            else:
                while True:
                    args = self._read_cmd(f)
                    if args is None or not self._handle(conn, args):
                        break
            conn.close()
            srv.close()
        except Exception as exc:
            self.error = repr(exc)
            self.ready.set()


class SlowTlsDataFtp:
    """AUTH TLS FTP whose TLS data channel stalls mid-transfer."""

    def __init__(self, cert, key):
        self.cert, self.key = cert, key
        self.error = ""
        self.port = 0
        self.ready = threading.Event()

    def _wrap(self, conn):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(self.cert, self.key)
        return ctx.wrap_socket(conn, server_side=True)

    def serve(self):
        try:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind(("127.0.0.1", 0))
            srv.listen(1)
            srv.settimeout(30)
            self.port = srv.getsockname()[1]
            self.ready.set()
            conn, _ = srv.accept()
            conn.settimeout(20)
            data_srv = None
            conn.sendall(b"220 fake ready\r\n")
            f = conn.makefile("rb")
            while True:
                raw = f.readline()
                if not raw:
                    break
                verb = raw.decode(errors="replace").split(" ")[0]
                verb = verb.strip().upper()
                if verb == "FEAT":
                    conn.sendall(b"211-Features:\r\n AUTH TLS\r\n"
                                 b" EPSV\r\n211 End\r\n")
                elif verb == "AUTH":
                    conn.sendall(b"234 proceed\r\n")
                    conn = self._wrap(conn)
                    f = conn.makefile("rb")
                elif verb in ("PBSZ", "PROT"):
                    conn.sendall(b"200 ok\r\n")
                elif verb == "USER":
                    conn.sendall(b"331 password\r\n")
                elif verb == "PASS":
                    conn.sendall(b"230 ok\r\n")
                elif verb == "EPSV":
                    data_srv = socket.socket(socket.AF_INET,
                                             socket.SOCK_STREAM)
                    data_srv.setsockopt(socket.SOL_SOCKET,
                                        socket.SO_REUSEADDR, 1)
                    data_srv.bind(("127.0.0.1", 0))
                    data_srv.listen(1)
                    data_srv.settimeout(20)
                    port = data_srv.getsockname()[1]
                    conn.sendall(b"229 (|||%d|)\r\n" % port)
                elif verb == "RETR":
                    conn.sendall(b"150 opening\r\n")
                    data, _ = data_srv.accept()
                    data.settimeout(20)
                    data = self._wrap(data)
                    data.sendall(b"partial")
                    time.sleep(3)  # stall: client must time out
                    data.close()
                    break
                elif verb == "QUIT":
                    conn.sendall(b"221 bye\r\n")
                    break
                else:
                    conn.sendall(b"502 unknown\r\n")
            conn.close()
            srv.close()
            if data_srv:
                data_srv.close()
        except Exception as exc:
            self.error = repr(exc)
            self.ready.set()


def client_suite(label, cmd, td, mode, cert, key, extra_ok=None):
    server = (SlowTlsDataFtp(cert, key) if mode == "ftpslow"
              else FakeRedis(mode, cert, key))
    th = threading.Thread(target=server.serve, daemon=True)
    th.start()
    server.ready.wait(5)
    path = Path(td) / "client.ksh"
    path.write_text(CLIENT_PROG)
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(path), "--",
                              str(server.port), mode],
                       cwd=td, env=env, timeout=120)
    th.join(25)
    ok = (rc == 0 and out == EXPECTED[mode]
          and (mode == "ftpslow" or not server.error)
          and (extra_ok is None or extra_ok(server)))
    check(f"{label} oracle {mode}", ok,
          f"rc={rc} out={out!r} err={err!r} "
          f"seen={getattr(server, 'seen', [])} "
          f"server_error={server.error}")


def prog_suite(label, cmd, td, prog, expected, name):
    path = Path(td) / "prog.ksh"
    path.write_text(prog)
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(path)], cwd=td, env=env)
    check(f"{label} {name}", rc == 0 and out == expected,
          f"rc={rc} out={out!r} err={err!r}")


def tlsrecvbt_suite(label, cmd, td, cert, key):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    srv.settimeout(30)
    port = srv.getsockname()[1]

    def serve():
        try:
            conn, _ = srv.accept()
            conn.settimeout(20)
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(cert, key)
            conn = ctx.wrap_socket(conn, server_side=True)
            conn.sendall(bytes([1]))  # drain tickets + first byte
            time.sleep(0.6)  # next recv must time out
            conn.sendall(bytes([0, 72, 105, 255]))
            time.sleep(0.5)
            conn.close()
        except Exception:
            pass
        srv.close()

    th = threading.Thread(target=serve, daemon=True)
    th.start()
    path = Path(td) / "tlsbt.ksh"
    path.write_text(TLSRECVBT_PROG)
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(path), "--", str(port)],
                       cwd=td, env=env, timeout=120)
    th.join(10)
    check(f"{label} tlsrecvbt loopback timeout + bytes",
          rc == 0 and out == TLSRECVBT_EXPECTED,
          f"rc={rc} out={out!r} err={err!r}")


def static_suite():
    kftp = (ROOT / "stdlib" / "kftp.ksh").read_text()
    check("kftp data reads use tlsrecvbt",
          "tlsrecvbt(c.datafd" in kftp)
    kredis = (ROOT / "stdlib" / "kredis.ksh").read_text()
    check("kredis has pipeline + TLS + RESP codec",
          "kredispipeline" in kredis and "tlsrecvbt" in kredis
          and "kredisencode" in kredis and "kredisparse" in kredis)
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    check("CI runs v8.63 suite", "run_v863_tests.py" in ci)
    notes = ROOT / "docs" / "releases" / "v8.63.0.md"
    check("release notes v8.63.0 present",
          notes.is_file() and "redis" in notes.read_text().lower())
    spec = (ROOT / "SPEC.md").read_text()
    check("SPEC documents kredis + tlsrecvbt",
          "kredis" in spec and "tlsrecvbt" in spec)


def main():
    with tempfile.TemporaryDirectory() as td:
        cert = key = None
        if shutil.which("openssl"):
            cert, key = f"{td}/cert.pem", f"{td}/key.pem"
            subprocess.run(
                ["openssl", "req", "-x509", "-newkey", "rsa:2048",
                 "-keyout", key, "-out", cert, "-days", "1", "-nodes",
                 "-subj", "/CN=127.0.0.1"],
                capture_output=True, timeout=60)
        for label, cmd in (("py", PY), ("self", [BIN] if BIN else None)):
            if cmd is None:
                print("SKIP self (KSHANA_BIN not set)")
                continue
            suite(label, cmd, td)
            prog_suite(label, cmd, td, OFFLINE_PROG, OFFLINE_EXPECTED,
                       "kredis offline codec + guards")
            client_suite(
                label, cmd, td, "plain", cert, key,
                lambda s: ["AUTH", "s3cret"] in s.seen
                and s.strings.get(b"bin") == bytes([0, 255, 65])
                and ["QUIT"] in s.seen)
            client_suite(label, cmd, td, "badpass", cert, key)
            client_suite(label, cmd, td, "silent", cert, key)
            if cert:
                tlsrecvbt_suite(label, cmd, td, cert, key)
                client_suite(label, cmd, td, "tls", cert, key,
                             lambda s: ["AUTH", "alice", "s3cret"]
                             in s.seen)
                client_suite(label, cmd, td, "ftpslow", cert, key)
            else:
                print(f"SKIP {label} TLS suites (openssl missing)")
    static_suite()
    print(f"v863: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
