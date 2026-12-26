#!/usr/bin/env python3
"""v8.57 tests: UDP builtins + pure-KSHANA DNS client (stdlib/kdns.ksh).

Before v8.57 the runtime had TCP/TLS sockets but no UDP at all, so a
DNS client was impossible. This phase adds seven UDP builtins
(udpconnect/udpbind/udpsendb/udpsendto/udprecvb/udpclose/udperr,
POSIX + Winsock2 + WASI stub, hush-aware, error-as-value) to both
compilers, and stdlib/kdns.ksh on top: query build + response parse
in KSHANA itself (A/AAAA/CNAME/MX/TXT, compression pointers with
backwards-only targets so loops are errors, per-attempt timeout and
retry count from the caller, stray-ID packets ignored).

Offline: a local fake DNS server (this file) answers on 127.0.0.1 —
normal records, NXDOMAIN, a wrong-ID packet before the right one,
malformed packets (truncated rdata, pointer loop), and a dropped
first query to prove retry. The sandbox blocks sendto(), so the
oracle replies via connect()+send() and rebinds its socket between
queries; udpsendto is therefore checked on its error path here and
its success path is compile-verified only in this environment.
Both compilers run every client program. No external network."""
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


def run(cmd, cwd=None, env=None, timeout=300):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd,
                       env=env, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def suite(label, cmd, td):
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(ROOT / "examples" / "v857.ksh")],
                       cwd=td, env=env)
    rc2, out2, err2 = run(
        cmd + ["run", str(ROOT / "tests-symbol" / "110_v857.ksh")],
        cwd=td, env=env)
    rc3, out3, err3 = run(cmd + ["doctor", "--json"], cwd=td, env=env)
    try:
        doc = json.loads(out3)
        version_ok = (doc["version"] == "8.65.0"
                      and doc["stdlib_modules"] >= 54)
    except Exception:
        version_ok = False
    rc4, out4, err4 = run(cmd + ["--version"], cwd=td, env=env)
    check(f"{label} v857 example + canonical + version + doctor",
          rc == 0 and "93.184.216.34" in out
          and "mail.example.com 10" in out
          and rc2 == 0
          and out2 == (ROOT / "tests-symbol"
                       / "110_v857.expected").read_text()
          and version_ok and out4.strip() == "Kshana 8.65.0",
          out + err + out2 + err2 + out3 + err3 + out4 + err4)


UDP_PROG = """\
srv:=udpbind(0)
port:=tcpport(srv)
cli:=udpconnect("127.0.0.1",port)
!srv>=0,port>0,cli>=0
!udpsendb(cli,[72,105,0,255])
!udprecvb(srv,64,2000),udperr()
!udprecvb(cli,64,150),udperr()
!udpclose(cli),udpclose(srv)
hush(true)
hfd:=udpconnect("127.0.0.1",53)
herr:=udperr()
hush(false)
!hfd,herr
!udpconnect("no such host.invalid",53)<0,udperr()!=""
"""
UDP_EXPECTED = """\
true true true
4
[72, 105, 0, 255] 
[] timeout
true true
-1 hush: socket not opened
true true
"""

MALFORMED_PROG = """\
&"stdlib/kdns.ksh"
!kdparse([1,2,3]).err
!kdparse([0,1,1,0,0,1,0,0,0,0,0,0,1,97,0,0,1,0,1]).err
!kdparse([0,1,129,128,0,1,0,1,0,0,0,0,1,97,0,0,1,0,1,192,19,0,1,0,1,0,0,0,60,0,4,1,2,3,4]).err
!kdparse([0,1,129,128,0,1,0,1,0,0,0,0,1,97,0,0,1,0,1,192,30,0,1,0,1,0,0,0,60,0,4,1,2,3,4]).err
!kdparse([0,1,129,128,0,1,0,1,0,0,0,0,1,97,0,0,1,0,1,192,12,0,1,0,1,0,0,0,60,0,4,1,2]).err
!kdparse([0,1,129,128,0,1,0,1,0,0,0,0,1,97,0,0,1,0,1,64,12,0,1,0,1,0,0,0,60,0,4,1,2,3,4]).err
!kdparse([0,1,129,131,0,1,0,0,0,1,0,0,1,97,0,0,1,0,1,192,12,0,6,0,1,0,0,0,60,0,4,1,2,3,4]).err
!kdbuild(1,"bad..name",1),kdbuild(1,"",1),kdbuild(1,"ok.example",0)
!kd_ipv6([0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],0),kd_ipv6([254,128,0,0,0,0,0,0,0,0,0,0,0,0,0,0],0)
"""
MALFORMED_EXPECTED = """\
short packet (3 bytes)
not a response (QR=0)
bad record name
bad record name
truncated rdata
bad record name
rcode 3 (NXDOMAIN)
[] [] []
::1 fe80::
"""

CLIENT_PROG = """\
&"stdlib/kdns.ksh"
port:=ti(args()[0])
r:=kdquery("127.0.0.1",port,"example.com",kdtype("A"),1500,2)
!r.ok,r.first(),r.answers[0].ttl
slp(150)
r=kdquery("127.0.0.1",port,"example.com",kdtype("AAAA"),1500,2)
!r.ok,r.first()
slp(150)
r=kdquery("127.0.0.1",port,"example.com",kdtype("MX"),1500,2)
!r.ok,r.first(),r.answers[0].pref
slp(150)
r=kdquery("127.0.0.1",port,"example.com",kdtype("TXT"),1500,2)
!r.ok,r.first()
slp(150)
r=kdquery("127.0.0.1",port,"www.example.com",kdtype("CNAME"),1500,2)
!r.ok,r.first(),r.additional[0].value
slp(150)
r=kdquery("127.0.0.1",port,"nx.example",kdtype("A"),1500,2)
!r.ok,r.err,r.rcode
slp(150)
r=kdquery("127.0.0.1",port,"stray.example",kdtype("A"),1500,1)
!r.ok,r.first()
slp(150)
r=kdquery("127.0.0.1",port,"bad.example",kdtype("A"),1500,1)
!r.ok,r.err
slp(150)
r=kdquery("127.0.0.1",port,"loop.example",kdtype("A"),1500,1)
!r.ok,r.err
slp(150)
r=kdquery("127.0.0.1",port,"drop.example",kdtype("A"),400,2)
!r.ok,r.first()
slp(150)
r=kdquery("127.0.0.1",port,"silent.example",kdtype("A"),300,2)
!r.ok,r.err
!kdquery("127.0.0.1",port,"bad..name",1,300,1).err
"""
CLIENT_EXPECTED = """\
true 93.184.216.34 300
true 2606:2800:220:1:248:1893:25c8:1946
true mail.example.com 10
true helloworld
true example.com 93.184.216.34
false rcode 3 (NXDOMAIN) 3
true 93.184.216.34
false truncated rdata
false bad record name
true 93.184.216.34
false timeout (after 2 attempt(s))
invalid query name or qtype
"""


def enc_name(n):
    out = b""
    for lab in n.rstrip(".").split("."):
        out += bytes([len(lab)]) + lab.encode()
    return out + b"\0"


def dec_name(pkt, off):
    labels = []
    while pkt[off]:
        ln = pkt[off]
        labels.append(pkt[off + 1:off + 1 + ln].decode())
        off += 1 + ln
    return ".".join(labels), off + 1


def rr(name_b, rtype, ttl, rdata):
    return name_b + struct.pack(">HHIH", rtype, 1, ttl, len(rdata)) + rdata


def build_reply(query):
    qid, flags, qd = struct.unpack(">HHH", query[:6])
    name, off = dec_name(query, 12)
    qtype, _qclass = struct.unpack(">HH", query[off:off + 4])
    question = query[12:off + 4]
    ptr = b"\xc0\x0c"
    answers = b""
    additional = b""
    rcode = 0
    an = ar = 0
    if name == "nx.example":
        rcode = 3
    elif name == "bad.example":
        # header promises 4 rdata bytes, packet carries 2
        answers = ptr + struct.pack(">HHIH", 1, 1, 60, 4) + b"\x01\x02"
        an = 1
    elif name == "loop.example":
        # answer name is a compression pointer to itself
        self_off = 12 + len(question)
        answers = rr(struct.pack(">H", 0xC000 | self_off), 1, 60,
                     bytes([1, 2, 3, 4]))
        an = 1
    elif qtype == 1:
        answers = rr(ptr, 1, 300, bytes([93, 184, 216, 34]))
        an = 1
    elif qtype == 28:
        answers = rr(ptr, 28, 300,
                     bytes.fromhex("26062800022000010248189325c81946"))
        an = 1
    elif qtype == 15:
        answers = rr(ptr, 15, 300,
                     struct.pack(">H", 10) + enc_name("mail.example.com"))
        an = 1
    elif qtype == 16:
        answers = rr(ptr, 16, 300, b"\x05hello\x05world")
        an = 1
    elif qtype == 5:
        answers = rr(ptr, 5, 60, enc_name("example.com"))
        additional = rr(enc_name("example.com"), 1, 300,
                        bytes([93, 184, 216, 34]))
        an = ar = 1
    hdr = struct.pack(">HHHHHH", qid, 0x8180 | rcode, 1, an, 0, ar)
    return hdr + question + answers + additional


class FakeDns(threading.Thread):
    """One query per socket bind (sandbox blocks sendto/disconnect):
    recv, connect to the client, send reply packets, close, rebind."""

    def __init__(self, expected_queries):
        super().__init__(daemon=True)
        self.expected = expected_queries
        self.port = 0
        self.queries = []
        self.ready = threading.Event()
        self.error = ""

    def run(self):
        seen_drop = False
        try:
            for _ in range(self.expected):
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind(("127.0.0.1", self.port))
                self.port = s.getsockname()[1]
                self.ready.set()
                s.settimeout(20)
                data, addr = s.recvfrom(65536)
                name, _ = dec_name(data, 12)
                self.queries.append(name)
                replies = []
                if name == "drop.example" and not seen_drop:
                    seen_drop = True  # drop first, answer the retry
                elif name == "silent.example":
                    pass
                elif name == "stray.example":
                    good = build_reply(data)
                    wrong = struct.pack(">H", (struct.unpack(
                        ">H", data[:2])[0] + 1) % 65536) + good[2:]
                    replies = [wrong, good]
                else:
                    replies = [build_reply(data)]
                if replies:
                    s.connect(addr)
                    for pkt in replies:
                        s.send(pkt)
                s.close()
        except Exception as exc:  # surfaced as a failed check below
            self.error = repr(exc)


def prog_suite(label, cmd, td, prog, expected, name):
    path = Path(td) / "prog.ksh"
    path.write_text(prog)
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(path)], cwd=td, env=env)
    check(f"{label} {name}", rc == 0 and out == expected,
          f"rc={rc} out={out!r} err={err!r}")


def client_suite(label, cmd, td):
    # A AAAA MX TXT CNAME NX stray bad loop drop(x2) silent(x2) = 13
    server = FakeDns(13)
    server.start()
    server.ready.wait(5)
    path = Path(td) / "client.ksh"
    path.write_text(CLIENT_PROG)
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(path), "--", str(server.port)],
                       cwd=td, env=env, timeout=120)
    server.join(25)
    check(f"{label} kdns vs fake DNS oracle (13 queries, retry, stray ID)",
          rc == 0 and out == CLIENT_EXPECTED
          and len(server.queries) == 13 and not server.error
          and server.queries.count("drop.example") == 2
          and server.queries.count("silent.example") == 2,
          f"rc={rc} out={out!r} err={err!r} "
          f"queries={server.queries} server_error={server.error}")


def static_suite():
    kdns = ROOT / "stdlib" / "kdns.ksh"
    check("stdlib/kdns.ksh present (54th module)",
          kdns.is_file() and "kdquery" in kdns.read_text()
          and len(list((ROOT / "stdlib").glob("*.ksh"))) >= 54)
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    check("CI runs v8.57 suite", "run_v857_tests.py" in ci)
    notes = ROOT / "docs" / "releases" / "v8.57.0.md"
    check("release notes v8.57.0 present",
          notes.is_file() and "dns" in notes.read_text().lower())
    spec = (ROOT / "SPEC.md").read_text()
    check("SPEC documents UDP + kdns",
          "udpconnect" in spec and "kdns" in spec)


def main():
    with tempfile.TemporaryDirectory() as td:
        suite("py", PY, td)
        prog_suite("py", PY, td, UDP_PROG, UDP_EXPECTED, "UDP builtins loopback")
        prog_suite("py", PY, td, MALFORMED_PROG, MALFORMED_EXPECTED,
                   "kdparse malformed corpus")
        client_suite("py", PY, td)
    if BIN:
        with tempfile.TemporaryDirectory() as td:
            suite("self", [BIN], td)
            prog_suite("self", [BIN], td, UDP_PROG, UDP_EXPECTED,
                       "UDP builtins loopback")
            prog_suite("self", [BIN], td, MALFORMED_PROG, MALFORMED_EXPECTED,
                       "kdparse malformed corpus")
            client_suite("self", [BIN], td)
    else:
        print("SKIP self (KSHANA_BIN not set)")
    static_suite()
    print(f"v857: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
