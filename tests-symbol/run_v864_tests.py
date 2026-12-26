#!/usr/bin/env python3
"""v8.64 tests: kmqtt MQTT client + kredis pub/sub & cluster.

stdlib/kmqtt.ksh (60th module) is a pure-KSHANA MQTT 3.1.1
client over the TCP/TLS byte builtins: CONNECT (clean session,
username/password, keepalive), CONNACK refusal codes, PUBLISH
QoS 0/1 (PUBACK wait, interleaved incoming PUBLISH queued for
kmqttnext), SUBSCRIBE/SUBACK (128 refusal keeps the session),
UNSUBSCRIBE, PINGREQ/PINGRESP, DISCONNECT, TLS option, soft
kmqttnext timeout. Offline fake MQTT broker with a self-signed
cert: plain full session (credential/keepalive asserts, split
QoS 1 delivery + PUBACK assert, binary payload, interleaved
publish during PUBACK wait, refused subscription, ping,
timeout, unsubscribe), implicit TLS, refused CONNACK, silent
broker. Both compilers run every client program.

kredis gains pub/sub (PUBLISH, SUBSCRIBE/PSUBSCRIBE
confirmations, UNSUBSCRIBE/PUNSUBSCRIBE, kredisnext with soft
timeout and queueing of messages that arrive during another
command) and cluster redirects: in cluster mode a MOVED/ASK
error is retried exactly once (ASK sends ASKING and keeps the
original session, MOVED adopts the new node, credentials
re-sent). Fake two-node cluster oracle asserts the retry,
ASKING order, re-auth, one-retry limit, and that a
non-cluster session surfaces MOVED as an error."""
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
    rc, out, err = run(cmd + ["run", str(ROOT / "examples" / "v864.ksh")],
                       cwd=td, env=env)
    rc2, out2, err2 = run(
        cmd + ["run", str(ROOT / "tests-symbol" / "117_v864.ksh")],
        cwd=td, env=env)
    rc3, out3, err3 = run(cmd + ["doctor", "--json"], cwd=td, env=env)
    try:
        doc = json.loads(out3)
        version_ok = (doc["version"] == "8.65.0"
                      and doc["stdlib_modules"] >= 60)
    except Exception:
        version_ok = False
    rc4, out4, err4 = run(cmd + ["--version"], cwd=td, env=env)
    check(f"{label} v864 example + canonical + version + doctor",
          rc == 0 and "publish: publish sensors/temp 21 1 7" in out
          and rc2 == 0
          and out2 == (ROOT / "tests-symbol"
                       / "117_v864.expected").read_text()
          and version_ok and out4.strip() == "Kshana 8.65.0",
          out + err + out2 + err2 + out3 + err3 + out4 + err4)


OFFLINE_PROG = """\
&"stdlib/kmqtt.ksh"
&"stdlib/kredis.ksh"
!kmqttbuildconnect("cid","","",60,true)
p:=kmqttparse([32,2,1,5])
!p.kind,p.rc,p.ok
p=kmqttparse([48,6,0,1,97,104,105,33])
!p.kind,p.topic,p.payload,p.qos
p=kmqttparse([48,6,0,1,97])
!p.kind,p.ok
p=kmqttparse([240,0])
!p.kind,p.ok
!|kmqttbuildpublish("a/+",[1],0,false,0)|
!|kmqttbuildpublish("a/b",[300],0,false,0)|
c:=kmqttconnect("127.0.0.1",0,500,"cid")
!c.ok,c.err
c=kmqttconnect("127.0.0.1",1,500,"cid")
!c.ok,|c.err|>0
r:=kredisredirectparse("MOVED 3999 127.0.0.1:7001")
!r.ok,r.kind,r.reply,r.num
r=kredisredirectparse("ASK 1 ::1:7002")
!r.ok,r.kind,r.reply,r.num
r=kredisredirectparse("ERR nope")
!r.ok,r.kind
"""
OFFLINE_EXPECTED = """\
[16, 15, 0, 4, 77, 81, 84, 84, 4, 2, 0, 60, 0, 3, 99, 105, 100]
connack 5 false
publish a hi! 0
incomplete false
malformed false
0
0
false invalid port
false true
true moved 127.0.0.1 7001
true ask ::1 7002
false none
"""

MQTT_PROG = """\
&"stdlib/kmqtt.ksh"
port:=ti(args()[0])
mode:=args()[1]
?mode=="plain"{
c:=kmqttconnectauth("127.0.0.1",port,5000,"kshana-test","alice","s3cret",30)
!c.ok,c.tls,c.rc
c=kmqttsubscribe(c,"sensors/#",1)
!c.ok,c.granted,c.rc
c=kmqttnext(c,5000)
!c.ok,c.kind,c.topic,c.bytes,c.qos
c=kmqttpublish(c,"alerts","hi")
!c.ok
c=kmqttpublishqos(c,"alerts","q1",1,true)
!c.ok,c.packetid>0
c=kmqttnext(c,5000)
!c.ok,c.topic,c.payload,c.qos
c=kmqttsubscribe(c,"refuse/#",1)
!c.ok,c.rc,c.fd>=0
c=kmqttping(c)
!c.ok,c.kind
c=kmqttnext(c,300)
!c.ok,c.kind,c.fd>=0
c=kmqttunsubscribe(c,"sensors/#")
!c.ok
c=kmqttdisconnect(c)
!c.fd
}
?mode=="tls"{
c:=kmqttconnecttls("127.0.0.1",port,5000,"kshana-tls",false)
!c.ok,c.tls
c=kmqttsubscribe(c,"sensors/#",0)
!c.ok,c.granted
c=kmqttnext(c,5000)
!c.ok,c.topic,c.payload
c=kmqttdisconnect(c)
}
?mode=="refused"{
c:=kmqttconnect("127.0.0.1",port,5000,"kshana-test")
!c.ok,c.rc,has(c.err,"not authorized"),c.fd
}
?mode=="silent"{
c:=kmqttconnect("127.0.0.1",port,400,"kshana-test")
!c.ok,has(c.err,"timeout"),c.fd
}
"""
MQTT_EXPECTED = {
    "plain": ("true false 0\ntrue [1] 1\n"
              "true publish sensors/temp [0, 255, 65] 1\ntrue\n"
              "true true\ntrue sensors/hum 55 0\n"
              "false 128 true\ntrue pingresp\n"
              "false timeout true\ntrue\n-1\n"),
    "tls": "true true\ntrue [0]\ntrue sensors/temp 21\n",
    "refused": "false 5 true -1\n",
    "silent": "false true -1\n",
}

REDIS_PROG = """\
&"stdlib/kredis.ksh"
port:=ti(args()[0])
port2:=ti(args()[1])
mode:=args()[2]
?mode=="pubsub"{
c:=kredisconnect("127.0.0.1",port,5000)
c=kredispublish(c,"news","hello")
!c.ok,c.num
c=kredissubscribe(c,["news","alerts"])
!c.ok,c.subs
c=kredisnext(c,5000)
!c.ok,c.kind,c.items[1],c.bytes
c=kredisnext(c,5000)
!c.ok,c.kind,c.items[1],c.items[2],c.reply
c=kredispingmsg(c,"x")
!c.ok,c.items
c=kredisnext(c,5000)
!c.ok,c.kind,c.reply
c=kredisnext(c,300)
!c.ok,c.kind,c.fd>=0
c=kredisunsubscribe(c,["alerts"])
!c.ok,c.subs
c=kredisunsubscribe(c,[])
!c.ok,c.subs
c=kredisquit(c)
!c.fd
}
?mode=="cluster"{
c:=kredisconnectcluster("127.0.0.1",port,5000)
!c.ok,c.cluster
c=kredisauth(c,"s3cret")
!c.ok,c.reply
c=kredisget(c,"k")
!c.ok,c.reply,c.host
c=kredisget(c,"askkey")
!c.ok,c.reply
c=kredisget(c,"loopkey")
!c.ok,has(c.err,"MOVED")
c=kredisping(c)
!c.ok,c.reply
c=kredisquit(c)
d:=kredisconnect("127.0.0.1",port,5000)
d=kredisauth(d,"s3cret")
d=kredisget(d,"k")
!d.ok,has(d.err,"MOVED"),d.fd>=0
d=kredisping(d)
!d.ok,d.reply
d=kredisquit(d)
}
"""
REDIS_EXPECTED = {
    "pubsub": ("true 2\ntrue 2\ntrue message news [0, 255, 65]\n"
               "true pmessage n* news second\n"
               'true ["pong", "x"]\ntrue message queued\n'
               "false timeout true\ntrue 1\ntrue 0\n-1\n"),
    "cluster": ("true true\ntrue OK\ntrue moved-value 127.0.0.1\n"
                "true ask-value\nfalse true\ntrue PONG\n"
                "false true true\ntrue PONG\n"),
}


def mqtt_packet(header, body=b""):
    rl = b""
    n = len(body)
    while True:
        d = n % 128
        n //= 128
        if n:
            d += 128
        rl += bytes([d])
        if not n:
            break
    return bytes([header]) + rl + body


def mqtt_str(s):
    b = s.encode() if isinstance(s, str) else s
    return len(b).to_bytes(2, "big") + b


class FakeMqtt:
    """Stateful MQTT 3.1.1 oracle; records packets for asserts."""

    def __init__(self, mode, cert=None, key=None):
        self.mode = mode
        self.cert, self.key = cert, key
        self.seen = []
        self.error = ""
        self.port = 0
        self.ready = threading.Event()

    def _read_packet(self, f):
        first = f.read(1)
        if not first:
            return None
        rl = 0
        mult = 1
        while True:
            d = f.read(1)[0]
            rl += (d % 128) * mult
            mult *= 128
            if d < 128:
                break
        body = f.read(rl) if rl else b""
        return first[0], body

    def _handle(self, conn, header, body):
        typ, flags = header // 16, header % 16
        if typ == 1:  # CONNECT
            tlen = int.from_bytes(body[0:2], "big")
            proto = body[2:2 + tlen]
            level, cflags = body[2 + tlen], body[3 + tlen]
            keepalive = int.from_bytes(body[4 + tlen:6 + tlen], "big")
            rest = body[6 + tlen:]
            fields = []
            while rest:
                n = int.from_bytes(rest[0:2], "big")
                fields.append(rest[2:2 + n].decode(errors="replace"))
                rest = rest[2 + n:]
            self.seen.append(("connect", proto.decode(), level,
                              cflags, keepalive, fields))
            if self.mode == "refused":
                conn.sendall(mqtt_packet(0x20, bytes([0, 5])))
                return False
            if self.mode == "silent":
                time.sleep(2)
                return False
            conn.sendall(mqtt_packet(0x20, bytes([0, 0])))
        elif typ == 8:  # SUBSCRIBE
            pid = body[0:2]
            n = int.from_bytes(body[2:4], "big")
            topic = body[4:4 + n].decode()
            qos = body[4 + n]
            self.seen.append(("subscribe", topic, qos))
            granted = 128 if topic.startswith("refuse") else qos
            conn.sendall(mqtt_packet(0x90, pid + bytes([granted])))
            if topic == "sensors/#" and self.mode == "plain":
                pkt = mqtt_packet(
                    0x32, mqtt_str("sensors/temp")
                    + (42).to_bytes(2, "big") + bytes([0, 255, 65]))
                conn.sendall(pkt[:4])  # split delivery
                time.sleep(0.2)
                conn.sendall(pkt[4:])
            if topic == "sensors/#" and self.mode == "tls":
                conn.sendall(mqtt_packet(
                    0x30, mqtt_str("sensors/temp") + b"21"))
        elif typ == 3:  # PUBLISH
            qos = (flags % 8) // 2
            retain = flags % 2
            n = int.from_bytes(body[0:2], "big")
            topic = body[2:2 + n].decode()
            rest = body[2 + n:]
            pid = None
            if qos:
                pid = int.from_bytes(rest[0:2], "big")
                rest = rest[2:]
            self.seen.append(("publish", topic, rest, qos, retain))
            if qos == 1:
                # Interleaved incoming publish before PUBACK.
                conn.sendall(mqtt_packet(
                    0x30, mqtt_str("sensors/hum") + b"55"))
                conn.sendall(mqtt_packet(0x40, pid.to_bytes(2, "big")))
        elif typ == 4:  # PUBACK
            self.seen.append(
                ("puback", int.from_bytes(body[0:2], "big")))
        elif typ == 10:  # UNSUBSCRIBE
            pid = body[0:2]
            n = int.from_bytes(body[2:4], "big")
            self.seen.append(("unsubscribe", body[4:4 + n].decode()))
            conn.sendall(mqtt_packet(0xB0, pid))
        elif typ == 12:  # PINGREQ
            self.seen.append(("pingreq",))
            conn.sendall(mqtt_packet(0xD0))
        elif typ == 14:  # DISCONNECT
            self.seen.append(("disconnect",))
            return False
        else:
            raise ValueError(f"unexpected packet type {typ}")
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
            while True:
                pkt = self._read_packet(f)
                if pkt is None or not self._handle(conn, *pkt):
                    break
            conn.close()
            srv.close()
        except Exception as exc:
            self.error = repr(exc)
            self.ready.set()


def bulk(b):
    if b is None:
        return b"$-1\r\n"
    return b"$%d\r\n%s\r\n" % (len(b), b)


def resp_array(items):
    return b"*%d\r\n" % len(items) + b"".join(
        bulk(x if isinstance(x, bytes) else str(x).encode())
        for x in items)


class FakeRedisPubSub:
    def __init__(self):
        self.seen = []
        self.error = ""
        self.port = 0
        self.ready = threading.Event()
        self.subs = 0

    def _read_cmd(self, f):
        line = f.readline()
        if not line:
            return None
        args = []
        for _ in range(int(line.rstrip(b"\r\n")[1:])):
            hdr = f.readline().rstrip(b"\r\n")
            n = int(hdr[1:])
            data = f.read(n)
            f.read(2)
            args.append(data)
        return args

    def _handle(self, conn, args):
        verb = args[0].decode().upper()
        self.seen.append([a.decode(errors="replace") for a in args])
        if verb == "PUBLISH":
            conn.sendall(b":2\r\n")
        elif verb == "SUBSCRIBE":
            for ch in args[1:]:
                self.subs += 1
                conn.sendall(resp_array([b"subscribe", ch, self.subs]))
            conn.sendall(resp_array(
                [b"message", b"news", bytes([0, 255, 65])]))
            conn.sendall(resp_array(
                [b"pmessage", b"n*", b"news", b"second"]))
        elif verb == "PING":
            conn.sendall(resp_array([b"message", b"news", b"queued"]))
            conn.sendall(resp_array([b"pong", args[1]]))
        elif verb in ("UNSUBSCRIBE", "PUNSUBSCRIBE"):
            chans = args[1:] or [b"news"]
            for ch in chans:
                self.subs -= 1
                conn.sendall(resp_array(
                    [verb.lower().encode(), ch, self.subs]))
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
            f = conn.makefile("rb")
            while True:
                args = self._read_cmd(f)
                if args is None or not self._handle(conn, args):
                    break
            conn.close()
            srv.close()
        except Exception as exc:
            self.error = repr(exc)
            self.ready.set()


class FakeClusterNode:
    """One cluster node; peer_port set after both are bound."""

    def __init__(self, name):
        self.name = name
        self.peer_port = 0
        self.seen = []  # (conn_id, [args])
        self.error = ""
        self.port = 0
        self.ready = threading.Event()
        self._conn_seq = 0
        self._lock = threading.Lock()

    def _read_cmd(self, f):
        line = f.readline()
        if not line:
            return None
        args = []
        for _ in range(int(line.rstrip(b"\r\n")[1:])):
            hdr = f.readline().rstrip(b"\r\n")
            n = int(hdr[1:])
            data = f.read(n)
            f.read(2)
            args.append(data)
        return args

    def _handle(self, conn, cid, state, args):
        verb = args[0].decode().upper()
        with self._lock:
            self.seen.append((cid, [a.decode(errors="replace")
                                    for a in args]))
        peer = f"127.0.0.1:{self.peer_port}".encode()
        if verb == "AUTH":
            ok = args[-1] == b"s3cret"
            conn.sendall(b"+OK\r\n" if ok else
                         b"-WRONGPASS invalid password\r\n")
        elif verb == "ASKING":
            state["asking"] = True
            conn.sendall(b"+OK\r\n")
        elif verb == "PING":
            conn.sendall(b"+PONG\r\n")
        elif verb == "GET" and args[1] == b"k":
            if self.name == "A":
                conn.sendall(b"-MOVED 3999 " + peer + b"\r\n")
            else:
                conn.sendall(bulk(b"moved-value"))
        elif verb == "GET" and args[1] == b"askkey":
            if self.name == "B":
                conn.sendall(b"-ASK 12 " + peer + b"\r\n")
            elif state.get("asking"):
                conn.sendall(bulk(b"ask-value"))
            else:
                conn.sendall(b"-MOVED 12 " + peer + b"\r\n")
        elif verb == "GET" and args[1] == b"loopkey":
            conn.sendall(b"-MOVED 7 " + peer + b"\r\n")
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
            srv.listen(8)
            srv.settimeout(60)
            self.port = srv.getsockname()[1]
            self.ready.set()
            while True:
                try:
                    conn, _ = srv.accept()
                except socket.timeout:
                    break
                with self._lock:
                    self._conn_seq += 1
                    cid = self._conn_seq
                threading.Thread(target=self._conn,
                                 args=(conn, cid), daemon=True).start()
            srv.close()
        except Exception as exc:
            self.error = repr(exc)
            self.ready.set()

    def _conn(self, conn, cid):
        try:
            conn.settimeout(20)
            f = conn.makefile("rb")
            state = {}
            while True:
                args = self._read_cmd(f)
                if args is None or not self._handle(
                        conn, cid, state, args):
                    break
            conn.close()
        except Exception as exc:
            self.error = repr(exc)


def prog_suite(label, cmd, td, prog, expected, name, args=()):
    path = Path(td) / "prog.ksh"
    path.write_text(prog)
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(path), "--", *args],
                       cwd=td, env=env, timeout=120)
    check(f"{label} {name}", rc == 0 and out == expected,
          f"rc={rc} out={out!r} err={err!r}")
    return out


def mqtt_suite(label, cmd, td, mode, cert, key, extra_ok=None):
    server = FakeMqtt(mode, cert, key)
    th = threading.Thread(target=server.serve, daemon=True)
    th.start()
    server.ready.wait(5)
    path = Path(td) / "mqtt.ksh"
    path.write_text(MQTT_PROG)
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(path), "--",
                              str(server.port), mode],
                       cwd=td, env=env, timeout=120)
    th.join(25)
    ok = (rc == 0 and out == MQTT_EXPECTED[mode]
          and not server.error
          and (extra_ok is None or extra_ok(server)))
    check(f"{label} mqtt oracle {mode}", ok,
          f"rc={rc} out={out!r} err={err!r} seen={server.seen} "
          f"server_error={server.error}")


def redis_pubsub_suite(label, cmd, td):
    server = FakeRedisPubSub()
    th = threading.Thread(target=server.serve, daemon=True)
    th.start()
    server.ready.wait(5)
    prog_suite(label, cmd, td, REDIS_PROG, REDIS_EXPECTED["pubsub"],
               "redis pub/sub oracle",
               args=(str(server.port), "0", "pubsub"))
    th.join(25)
    check(f"{label} redis pub/sub server clean",
          not server.error
          and ["SUBSCRIBE", "news", "alerts"] in server.seen
          and ["UNSUBSCRIBE"] in server.seen,
          f"seen={server.seen} error={server.error}")


def redis_cluster_suite(label, cmd, td):
    a, b = FakeClusterNode("A"), FakeClusterNode("B")
    ta = threading.Thread(target=a.serve, daemon=True)
    tb = threading.Thread(target=b.serve, daemon=True)
    ta.start()
    tb.start()
    a.ready.wait(5)
    b.ready.wait(5)
    a.peer_port, b.peer_port = b.port, a.port
    prog_suite(label, cmd, td, REDIS_PROG, REDIS_EXPECTED["cluster"],
               "redis cluster oracle",
               args=(str(a.port), str(b.port), "cluster"))
    time.sleep(0.5)

    def cmds(node):
        return [args for _, args in node.seen]

    # B saw re-auth then the retried GET k.
    b_cmds = cmds(b)
    moved_ok = (["AUTH", "s3cret"] in b_cmds
                and ["GET", "k"] in b_cmds
                and b_cmds.index(["AUTH", "s3cret"])
                < b_cmds.index(["GET", "k"]))
    # A saw ASKING immediately before GET askkey on one conn.
    ask_ok = False
    for (cid1, args1), (cid2, args2) in zip(a.seen, a.seen[1:]):
        if args1 == ["ASKING"] and args2 == ["GET", "askkey"] \
                and cid1 == cid2:
            ask_ok = True
    # loopkey retried exactly once: GET loopkey once per node
    # for the cluster session (plus none from plain session).
    loop_ok = (cmds(a).count(["GET", "loopkey"]) == 1
               and cmds(b).count(["GET", "loopkey"]) == 1)
    check(f"{label} redis cluster retry asserts",
          moved_ok and ask_ok and loop_ok
          and not a.error and not b.error,
          f"A={a.seen} B={b.seen} err={a.error}/{b.error}")


def static_suite():
    kmqtt = (ROOT / "stdlib" / "kmqtt.ksh").read_text()
    check("kmqtt has QoS1 + TLS + codec",
          "kmqttpublishqos" in kmqtt and "tlsrecvbt" in kmqtt
          and "kmqttbuildconnect" in kmqtt
          and "kmqttparse" in kmqtt)
    kredis = (ROOT / "stdlib" / "kredis.ksh").read_text()
    check("kredis has pub/sub + cluster redirect",
          "kredissubscribe" in kredis and "kredisnext" in kredis
          and "kredisconnectcluster" in kredis
          and "MOVED" in kredis and "ASKING" in kredis)
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    check("CI runs v8.64 suite", "run_v864_tests.py" in ci)
    notes = ROOT / "docs" / "releases" / "v8.64.0.md"
    check("release notes v8.64.0 present",
          notes.is_file() and "mqtt" in notes.read_text().lower())
    spec = (ROOT / "SPEC.md").read_text()
    check("SPEC documents kmqtt + pub/sub",
          "kmqtt" in spec and "kredissubscribe" in spec)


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
                       "kmqtt/kredis offline codec + guards")
            mqtt_suite(
                label, cmd, td, "plain", cert, key,
                lambda s: ("connect", "MQTT", 4, 0xC2, 30,
                           ["kshana-test", "alice", "s3cret"])
                in s.seen
                and ("puback", 42) in s.seen
                and ("publish", "alerts", b"hi", 0, 0) in s.seen
                and ("publish", "alerts", b"q1", 1, 1) in s.seen
                and ("disconnect",) in s.seen)
            mqtt_suite(label, cmd, td, "refused", cert, key)
            mqtt_suite(label, cmd, td, "silent", cert, key)
            if cert:
                mqtt_suite(label, cmd, td, "tls", cert, key)
            else:
                print(f"SKIP {label} TLS suite (openssl missing)")
            redis_pubsub_suite(label, cmd, td)
            redis_cluster_suite(label, cmd, td)
    static_suite()
    print(f"v864: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
