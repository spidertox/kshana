#!/usr/bin/env python3
"""v8.61 tests: kpop3 POP3 client (pure KSHANA).

stdlib/kpop3.ksh is a pure-KSHANA POP3 client over the existing
TCP/TLS builtins: greeting + APOP timestamp capture, CAPA
discovery, USER/PASS and APOP (md5 digest) auth, STAT/LIST/UIDL,
RETR/TOP with multiline dot-unstuffing, DELE/NOOP/RSET/QUIT, STLS
(STARTTLS) via tlsstart and implicit TLS. Offline fake POP3
oracle on 127.0.0.1 with a self-signed cert: plain full session
(credential + APOP digest asserts, dot-stuffed RETR assert),
STLS upgrade, implicit TLS, and error paths (-ERR greeting,
silent timeout, -ERR PASS, STLS not advertised). Both compilers
run every client program."""
import hashlib
import json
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
TS = "<12345.678@pop.example>"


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
    rc, out, err = run(cmd + ["run", str(ROOT / "examples" / "v861.ksh")],
                       cwd=td, env=env)
    rc2, out2, err2 = run(
        cmd + ["run", str(ROOT / "tests-symbol" / "114_v861.ksh")],
        cwd=td, env=env)
    rc3, out3, err3 = run(cmd + ["doctor", "--json"], cwd=td, env=env)
    try:
        doc = json.loads(out3)
        version_ok = (doc["version"] == "8.65.0"
                      and doc["stdlib_modules"] >= 57)
    except Exception:
        version_ok = False
    rc4, out4, err4 = run(cmd + ["--version"], cwd=td, env=env)
    check(f"{label} v861 example + canonical + version + doctor",
          rc == 0 and "apop ts:" in out
          and rc2 == 0
          and out2 == (ROOT / "tests-symbol"
                       / "114_v861.expected").read_text()
          and version_ok and out4.strip() == "Kshana 8.65.0",
          out + err + out2 + err2 + out3 + err3 + out4 + err4)


OFFLINE_PROG = """\
&"stdlib/kpop3.ksh"
!kpopts("+OK ready <1896.697170952@dbc.mtview.ca.us>"),kpopapopdigest("<1896.697170952@dbc.mtview.ca.us>","tanstaaf")
!kpopdotunstuff("..a\\r\\nb"),kpopts("+OK no timestamp")
!kpopheader("Subject: one\\r\\n two\\r\\nFrom: x@y.z\\r\\n\\r\\n","subject")
c:=kpopconnect("127.0.0.1",1,500)
!c.ok,|c.err|>0
"""
OFFLINE_EXPECTED = """\
<1896.697170952@dbc.mtview.ca.us> c4c9334bac560ecc979e58001b3e22fb
.a
b 
one two
false true
"""

CLIENT_PROG = """\
&"stdlib/kpop3.ksh"
port:=ti(args()[0])
mode:=args()[1]
?mode=="plain"{
c:=kpopconnect("127.0.0.1",port,5000)
!c.ok,c.hascap("STLS"),c.hascap("UIDL"),c.apop
c=kpoplogin(c,"alice@example.com","s3cret")
!c.ok,c.status
c=kpopstat(c)
!c.ok,c.count,c.bytes
c=kpoplist(c)
!c.ok,|c.msgs|,c.msgs[0].num,c.msgs[0].size,c.msgs[1].size
c=kpoplistn(c,2)
!c.ok,c.msgs[0].num,c.msgs[0].size
c=kpopuidl(c)
!c.ok,c.msgs[0].uidl,c.msgs[1].uidl
c=kpopuidln(c,1)
!c.ok,c.msgs[0].uidl
c=kpopretr(c,1)
!c.ok,c.msgs[0].num,kpopheader(c.msgs[0].headers,"subject")
!c.msgs[0].body
c=kpoptop(c,1,1)
!c.ok,has(c.msgs[0].raw,"body line one"),has(c.msgs[0].raw,"line two")
c=kpopdele(c,2)
!c.ok,c.status
c=kpoprset(c)
c=kpopnoop(c)
!c.ok,c.status
c=kpopquit(c)
!c.fd
}
?mode=="apop"{
c:=kpopconnect("127.0.0.1",port,5000)
c=kpopapop(c,"alice@example.com","s3cret")
!c.ok,c.status
c=kpopstat(c)
!c.ok,c.count
c=kpopquit(c)
}
?mode=="starttls"{
c:=kpopconnect("127.0.0.1",port,5000)
c=kpopstarttls(c,false)
!c.ok,c.tls,c.hascap("STLS"),c.hascap("UIDL")
c=kpoplogin(c,"alice@example.com","s3cret")
c=kpopstat(c)
!c.ok,c.count
c=kpopquit(c)
}
?mode=="implicit"{
c:=kpopconnecttls("127.0.0.1",port,5000,false)
!c.ok,c.tls
c=kpoplogin(c,"alice@example.com","s3cret")
c=kpopstat(c)
!c.ok,c.count,c.bytes
c=kpopquit(c)
}
?mode=="badgreet"{
c:=kpopconnect("127.0.0.1",port,5000)
!c.ok,|c.err|>0
}
?mode=="silent"{
c:=kpopconnect("127.0.0.1",port,400)
!c.ok,c.err
}
?mode=="badpass"{
c:=kpopconnect("127.0.0.1",port,5000)
c=kpoplogin(c,"alice@example.com","wrong")
!c.ok,c.status,has(c.err,"wrong")
c=kpopdisconnect(c)
}
?mode=="nostls"{
c:=kpopconnect("127.0.0.1",port,5000)
c=kpopstarttls(c,false)
!c.ok,c.err
c=kpopdisconnect(c)
}
"""
EXPECTED = {
    "plain": ("true true true <12345.678@pop.example>\ntrue +OK\n"
              "true 2 320\ntrue 2 1 200 120\ntrue 2 120\n"
              "true uid-aaa uid-bbb\ntrue uid-aaa\n"
              "true 1 hello pop\nbody line one\n.hidden dot\n"
              "line two\n\ntrue true false\ntrue +OK\n"
              "true +OK\n-1\n"),
    "apop": "true +OK\ntrue 2\n",
    "starttls": "true true false true\ntrue 2\n",
    "implicit": "true true\ntrue 2 320\n",
    "badgreet": "false true\n",
    "silent": "false timeout waiting for POP3 response\n",
    "badpass": "false -ERR false\n",
    "nostls": "false server does not advertise STLS\n",
}

MSG_LINES = ["From: bob@example.com", "Subject: hello pop", "",
             "body line one", "..hidden dot", "line two"]


class FakePop:
    """One scripted POP3 session; records commands."""

    def __init__(self, mode, cert=None, key=None):
        self.mode = mode
        self.cert, self.key = cert, key
        self.seen = []
        self.error = ""
        self.port = 0
        self.ready = threading.Event()

    def _send(self, conn, line):
        conn.sendall(line.encode() + b"\r\n")

    def _caps(self, conn):
        if self.mode == "nostls":
            return ["TOP", "UIDL", "USER"]
        if isinstance(conn, ssl.SSLSocket):
            return ["TOP", "UIDL", "USER"]
        return ["TOP", "UIDL", "STLS", "USER"]

    def _multi(self, conn, head, lines):
        self._send(conn, head)
        for ln in lines:
            self._send(conn, ln)
        self._send(conn, ".")

    def _session(self, conn):
        f = conn.makefile("rb")
        if self.mode == "badgreet":
            self._send(conn, "-ERR no service here")
            return
        if self.mode == "silent":
            f.readline()
            return
        self._send(conn, f"+OK POP3 ready {TS}")
        while True:
            raw = f.readline()
            if not raw:
                return
            line = raw.decode(errors="replace").rstrip("\r\n")
            self.seen.append(line)
            up = line.upper()
            verb = up.split(" ")[0] if up else ""
            if verb == "CAPA":
                self._multi(conn, "+OK capability list follows",
                            self._caps(conn))
            elif verb == "STLS":
                self._send(conn, "+OK begin TLS")
                ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                ctx.load_cert_chain(self.cert, self.key)
                conn = ctx.wrap_socket(conn, server_side=True)
                f = conn.makefile("rb")
            elif verb == "USER":
                self._send(conn, "+OK user accepted")
            elif verb == "PASS":
                if self.mode == "badpass":
                    self._send(conn, "-ERR authentication failed")
                else:
                    self._send(conn, "+OK mailbox locked and ready")
            elif verb == "APOP":
                want = hashlib.md5((TS + "s3cret").encode()).hexdigest()
                if line == f"APOP alice@example.com {want}":
                    self._send(conn, "+OK mailbox locked and ready")
                else:
                    self._send(conn, "-ERR authentication failed")
            elif verb == "STAT":
                self._send(conn, "+OK 2 320")
            elif verb == "LIST":
                if up == "LIST":
                    self._multi(conn, "+OK 2 messages (320 octets)",
                                ["1 200", "2 120"])
                else:
                    self._send(conn, "+OK 2 120")
            elif verb == "UIDL":
                if up == "UIDL":
                    self._multi(conn, "+OK uid list follows",
                                ["1 uid-aaa", "2 uid-bbb"])
                else:
                    self._send(conn, "+OK 1 uid-aaa")
            elif verb == "RETR":
                self._multi(conn, "+OK 200 octets", MSG_LINES)
            elif verb == "TOP":
                self._multi(conn, "+OK top follows", MSG_LINES[:4])
            elif verb in ("DELE", "NOOP", "RSET"):
                self._send(conn, f"+OK {verb.lower()} done")
            elif verb == "QUIT":
                self._send(conn, "+OK bye")
                return
            else:
                self._send(conn, "-ERR unknown command")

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
            if self.mode == "implicit":
                ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                ctx.load_cert_chain(self.cert, self.key)
                conn = ctx.wrap_socket(conn, server_side=True)
            self._session(conn)
            conn.close()
            srv.close()
        except Exception as exc:
            self.error = repr(exc)
            self.ready.set()


def client_suite(label, cmd, td, mode, cert, key, extra_ok=None):
    server = FakePop(mode, cert, key)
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
    ok = (rc == 0 and out == EXPECTED[mode] and not server.error
          and (extra_ok is None or extra_ok(server)))
    check(f"{label} kpop3 oracle {mode}", ok,
          f"rc={rc} out={out!r} err={err!r} seen={server.seen} "
          f"server_error={server.error}")


def prog_suite(label, cmd, td, prog, expected, name):
    path = Path(td) / "prog.ksh"
    path.write_text(prog)
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(path)], cwd=td, env=env)
    check(f"{label} {name}", rc == 0 and out == expected,
          f"rc={rc} out={out!r} err={err!r}")


def static_suite():
    kpop3 = (ROOT / "stdlib" / "kpop3.ksh").read_text()
    check("kpop3 has STLS + APOP + RETR/TOP",
          "tlsstart" in kpop3 and "kpopapop" in kpop3
          and "kpopretr" in kpop3 and "kpoptop" in kpop3)
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    check("CI runs v8.61 suite", "run_v861_tests.py" in ci)
    notes = ROOT / "docs" / "releases" / "v8.61.0.md"
    check("release notes v8.61.0 present",
          notes.is_file() and "pop3" in notes.read_text().lower())
    spec = (ROOT / "SPEC.md").read_text()
    check("SPEC documents kpop3", "kpop3" in spec)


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
                       "kpop3 offline codec + guards")
            client_suite(
                label, cmd, td, "plain", cert, key,
                lambda s: "USER alice@example.com" in s.seen
                and "PASS s3cret" in s.seen
                and "DELE 2" in s.seen and "QUIT" in s.seen)
            client_suite(label, cmd, td, "apop", cert, key,
                         lambda s: not any(x.startswith("PASS")
                                           for x in s.seen))
            if cert:
                client_suite(label, cmd, td, "starttls", cert, key,
                             lambda s: sum(x == "STLS" for x in s.seen)
                             == 1
                             and sum(x == "CAPA" for x in s.seen) == 2)
                client_suite(label, cmd, td, "implicit", cert, key)
            else:
                print(f"SKIP {label} STLS/implicit (openssl missing)")
            for mode in ("badgreet", "silent", "badpass", "nostls"):
                client_suite(label, cmd, td, mode, cert, key)
    static_suite()
    print(f"v861: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
