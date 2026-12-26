#!/usr/bin/env python3
"""v8.58 tests: kdns EDNS0 + TCP fallback, tcprecvbt builtin.

BX (v8.57) left two DNS limits: no EDNS0 (512-byte classic limit,
big TXT/SPF answers truncated) and no TCP fallback (TC surfaced to
the caller). This phase closes both in pure KSHANA (stdlib/kdns.ksh):
kdquery advertises EDNS0 at 1232 bytes, retries once without EDNS0
on FORMERR, and retries a TC answer over TCP with the 2-byte length
prefix (RFC 1035 4.2.2). That needed one runtime addition in both
compilers: tcprecvbt(fd,max,ms):ai, raw byte receive with timeout
([] + tcperr()="timeout"), POSIX poll + Winsock2 select + WASI stub.

Offline fake DNS oracle on 127.0.0.1, UDP and TCP on the same port:
a >512-byte TXT answer over EDNS0 UDP, a TC answer completed over
TCP (reply sent in two chunks), FORMERR-then-plain retry, TC
surfaced when fallback is off, and a direct kdquerytcp. The oracle
also asserts the OPT record shape in the queries it receives.
Both compilers run every client program. No external network."""
import json
import os
import socket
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


def run(cmd, cwd=None, env=None, timeout=300):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd,
                       env=env, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def suite(label, cmd, td):
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(ROOT / "examples" / "v858.ksh")],
                       cwd=td, env=env)
    rc2, out2, err2 = run(
        cmd + ["run", str(ROOT / "tests-symbol" / "111_v858.ksh")],
        cwd=td, env=env)
    rc3, out3, err3 = run(cmd + ["doctor", "--json"], cwd=td, env=env)
    try:
        doc = json.loads(out3)
        version_ok = (doc["version"] == "8.65.0"
                      and doc["stdlib_modules"] >= 54)
    except Exception:
        version_ok = False
    rc4, out4, err4 = run(cmd + ["--version"], cwd=td, env=env)
    check(f"{label} v858 example + canonical + version + doctor",
          rc == 0 and "v=spf1 -all" in out and "edns 1232" in out
          and rc2 == 0
          and out2 == (ROOT / "tests-symbol"
                       / "111_v858.expected").read_text()
          and version_ok and out4.strip() == "Kshana 8.65.0",
          out + err + out2 + err2 + out3 + err3 + out4 + err4)


TCPRECVBT_PROG = """\
srv:=tcplisten(0)
port:=tcpport(srv)
cli:=tcpconnect("127.0.0.1",port)
acc:=tcpacceptt(srv,2000)
!srv>=0,port>0,cli>=0,acc>=0
!tcprecvbt(cli,64,150),tcperr()
!tcpsendb(acc,[0,72,105,255])
!tcprecvbt(cli,64,2000),tcperr()
!tcpclose(cli),tcpclose(acc),tcpclose(srv)
"""
TCPRECVBT_EXPECTED = """\
true true true true
[] timeout
4
[0, 72, 105, 255] 
true true true
"""

OFFLINE_PROG = """\
&"stdlib/kdns.ksh"
!kdbuild2(7,"example.com",16,1232)[11],kd_edns_clamp(0),kd_edns_clamp(100),kd_edns_clamp(99999)
pkt:ai:=[0,1,129,128,0,1,0,0,0,0,0,1,1,97,0,0,1,0,1,0,0,41,2,0,1,0,0,0,0,0,0]
r:=kdparse(pkt)
!r.ok,r.err,r.rcode,r.edns_size
!kdparse([0,1,129,128,0,1,0,0,0,0,0,0,1,97,0,0,1,0,1]).edns_size
"""
OFFLINE_EXPECTED = """\
1 0 512 4096
false rcode 16 16 512
0
"""

CLIENT_PROG = """\
&"stdlib/kdns.ksh"
port:=ti(args()[0])
r:=kdquery("127.0.0.1",port,"big.example",kdtype("TXT"),2000,1)
!r.ok,|r.first()|,r.edns_size,r.via_tcp
slp(200)
r=kdquery("127.0.0.1",port,"trunc.example",kdtype("A"),2000,1)
!r.ok,r.first(),r.via_tcp,r.tc
slp(200)
r=kdquery("127.0.0.1",port,"formerr.example",kdtype("A"),2000,1)
!r.ok,r.first(),r.edns_size
slp(200)
r=kdquery2("127.0.0.1",port,"trunc2.example",kdtype("A"),2000,1,0,false)
!r.ok,r.tc,r.via_tcp,|r.answers|
slp(200)
r=kdquerytcp("127.0.0.1",port,"direct.example",kdtype("TXT"),2000)
!r.ok,r.first(),r.via_tcp
"""
CLIENT_EXPECTED = """\
true 600 1232 false
true 93.184.216.34 true false
true 93.184.216.34 0
true true false 0
true over-tcp true
"""


def dec_name(pkt, off):
    labels = []
    while pkt[off]:
        ln = pkt[off]
        labels.append(pkt[off + 1:off + 1 + ln].decode())
        off += 1 + ln
    return ".".join(labels), off + 1


def opt_rr(size=1232):
    return b"\0" + struct.pack(">HHIH", 41, size, 0, 0)


def build_reply(query, tcp=False):
    qid = struct.unpack(">H", query[:2])[0]
    name, off = dec_name(query, 12)
    qtype = struct.unpack(">H", query[off:off + 2])[0]
    question = query[12:off + 4]
    arcount = struct.unpack(">H", query[10:12])[0]
    has_opt = arcount > 0
    ptr = b"\xc0\x0c"
    answers = b""
    additional = b""
    flags = 0x8180
    an = ar = 0
    if name == "formerr.example" and has_opt:
        flags = 0x8181  # FORMERR: this fake old server hates EDNS0
    elif name in ("trunc.example", "trunc2.example") and not tcp:
        flags = 0x8380  # TC set, no answers
    elif qtype == 16 and name == "big.example":
        chunk = b"\x14" + b"abcdefghijklmnopqrst"
        rdata = chunk * 30  # 630 bytes of TXT, over the 512 classic cap
        answers = ptr + struct.pack(">HHIH", 16, 1, 300, len(rdata)) + rdata
        an = 1
        additional = opt_rr()
        ar = 1
    elif qtype == 16:
        rdata = b"\x08over-tcp"
        answers = ptr + struct.pack(">HHIH", 16, 1, 300, len(rdata)) + rdata
        an = 1
        additional = opt_rr()
        ar = 1
    else:
        answers = ptr + struct.pack(">HHIH", 1, 1, 300, 4) \
            + bytes([93, 184, 216, 34])
        an = 1
        if tcp or has_opt:
            additional = opt_rr()
            ar = 1
    hdr = struct.pack(">HHHHHH", qid, flags, 1, an, 0, ar)
    return hdr + question + answers + additional


class FakeDns:
    """UDP oracle (rebind per query; sandbox blocks sendto) plus a
    TCP listener on the same port for the fallback queries."""

    def __init__(self, udp_queries, tcp_queries):
        self.udp_queries = udp_queries
        self.tcp_queries = tcp_queries
        self.port = 0
        self.seen = []       # (transport, name, has_opt, opt_size)
        self.error = ""
        self.ready = threading.Event()

    def _note(self, transport, data):
        name, off = dec_name(data, 12)
        arcount = struct.unpack(">H", data[10:12])[0]
        opt_size = 0
        if arcount:
            # OPT sits right after the question in our queries
            tail = data[off + 4:]
            if len(tail) >= 11 and tail[0] == 0 \
                    and struct.unpack(">H", tail[1:3])[0] == 41:
                opt_size = struct.unpack(">H", tail[3:5])[0]
        self.seen.append((transport, name, arcount > 0, opt_size))

    def udp_run(self):
        try:
            for _ in range(self.udp_queries):
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind(("127.0.0.1", self.port))
                s.settimeout(20)
                data, addr = s.recvfrom(65536)
                self._note("udp", data)
                s.connect(addr)
                s.send(build_reply(data))
                s.close()
        except Exception as exc:
            self.error = f"udp {exc!r}"

    def tcp_run(self):
        try:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind(("127.0.0.1", 0))
            srv.listen(4)
            srv.settimeout(25)
            self.port = srv.getsockname()[1]
            self.ready.set()
            for _ in range(self.tcp_queries):
                conn, _addr = srv.accept()
                conn.settimeout(10)
                hdr = b""
                while len(hdr) < 2:
                    hdr += conn.recv(2 - len(hdr))
                mlen = struct.unpack(">H", hdr)[0]
                body = b""
                while len(body) < mlen:
                    body += conn.recv(mlen - len(body))
                self._note("tcp", body)
                reply = build_reply(body, tcp=True)
                framed = struct.pack(">H", len(reply)) + reply
                conn.sendall(framed[:3])   # split: length + 1 byte,
                time.sleep(0.05)           # then the rest, to prove
                conn.sendall(framed[3:])   # exact-length reassembly
                conn.close()
            srv.close()
        except Exception as exc:
            self.error = f"tcp {exc!r}"
            self.ready.set()


def prog_suite(label, cmd, td, prog, expected, name):
    path = Path(td) / "prog.ksh"
    path.write_text(prog)
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(path)], cwd=td, env=env)
    check(f"{label} {name}", rc == 0 and out == expected,
          f"rc={rc} out={out!r} err={err!r}")


def client_suite(label, cmd, td):
    # UDP: big, trunc, formerr x2, trunc2 = 5; TCP: fallback, direct = 2
    server = FakeDns(5, 2)
    tcp_thread = threading.Thread(target=server.tcp_run, daemon=True)
    tcp_thread.start()
    server.ready.wait(5)
    udp_thread = threading.Thread(target=server.udp_run, daemon=True)
    udp_thread.start()
    path = Path(td) / "client.ksh"
    path.write_text(CLIENT_PROG)
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(path), "--", str(server.port)],
                       cwd=td, env=env, timeout=120)
    udp_thread.join(25)
    tcp_thread.join(25)
    seen = server.seen
    check(f"{label} kdns EDNS0 + TCP fallback oracle (5 UDP + 2 TCP)",
          rc == 0 and out == CLIENT_EXPECTED and not server.error
          and ("udp", "big.example", True, 1232) in seen
          and ("udp", "trunc.example", True, 1232) in seen
          and ("tcp", "trunc.example", True, 1232) in seen
          and ("udp", "formerr.example", True, 1232) in seen
          and ("udp", "formerr.example", False, 0) in seen
          and ("udp", "trunc2.example", False, 0) in seen
          and ("tcp", "direct.example", True, 1232) in seen
          and len(seen) == 7,
          f"rc={rc} out={out!r} err={err!r} seen={seen} "
          f"server_error={server.error}")


def static_suite():
    kdns = (ROOT / "stdlib" / "kdns.ksh").read_text()
    check("kdns has EDNS0 + TCP fallback",
          "kdquery2" in kdns and "kdquerytcp" in kdns
          and "tcprecvbt" in kdns)
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    check("CI runs v8.58 suite", "run_v858_tests.py" in ci)
    notes = ROOT / "docs" / "releases" / "v8.58.0.md"
    check("release notes v8.58.0 present",
          notes.is_file() and "edns" in notes.read_text().lower())
    spec = (ROOT / "SPEC.md").read_text()
    check("SPEC documents EDNS0 + tcprecvbt",
          "EDNS0" in spec and "tcprecvbt" in spec)


def main():
    with tempfile.TemporaryDirectory() as td:
        suite("py", PY, td)
        prog_suite("py", PY, td, TCPRECVBT_PROG, TCPRECVBT_EXPECTED,
                   "tcprecvbt loopback timeout")
        prog_suite("py", PY, td, OFFLINE_PROG, OFFLINE_EXPECTED,
                   "EDNS0 offline codec")
        client_suite("py", PY, td)
    if BIN:
        with tempfile.TemporaryDirectory() as td:
            suite("self", [BIN], td)
            prog_suite("self", [BIN], td, TCPRECVBT_PROG,
                       TCPRECVBT_EXPECTED, "tcprecvbt loopback timeout")
            prog_suite("self", [BIN], td, OFFLINE_PROG, OFFLINE_EXPECTED,
                       "EDNS0 offline codec")
            client_suite("self", [BIN], td)
    else:
        print("SKIP self (KSHANA_BIN not set)")
    static_suite()
    print(f"v858: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
