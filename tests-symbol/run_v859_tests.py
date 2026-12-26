#!/usr/bin/env python3
"""v8.59 tests: ksmtp SMTP client + tlsstart/tlsstarti builtins.

stdlib/ksmtp.ksh is a pure-KSHANA SMTP client: multiline reply
parsing, EHLO extension/AUTH discovery (HELO fallback), AUTH
PLAIN (initial response) and LOGIN, MAIL/RCPT/DATA with
dot-stuffing, per-recipient accepted/rejected, CRLF-injection
guards. STARTTLS needed one runtime addition in both compilers:
tlsstart(fd,host):i / tlsstarti(fd,host):i upgrade an already
connected TCP fd to client TLS (verify-by-default / explicit
insecure), fd ownership moves to the TLS handle, closed on
failure. Implicit TLS uses tlsconnect/tlsconnecti.

Offline fake SMTP oracle on 127.0.0.1 with a self-signed cert:
plain session (multiline greeting+EHLO, AUTH PLAIN credential
assert, dot-stuffed DATA assert, RSET/NOOP/QUIT), AUTH LOGIN,
one-shot ksmsend2 with a rejected recipient, STARTTLS upgrade
mid-session, implicit TLS, and error paths (554 greeting,
silent-server timeout, 535 auth failure, STARTTLS not
advertised). Both compilers run every client program."""
import base64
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
    rc, out, err = run(cmd + ["run", str(ROOT / "examples" / "v859.ksh")],
                       cwd=td, env=env)
    rc2, out2, err2 = run(
        cmd + ["run", str(ROOT / "tests-symbol" / "112_v859.ksh")],
        cwd=td, env=env)
    rc3, out3, err3 = run(cmd + ["doctor", "--json"], cwd=td, env=env)
    try:
        doc = json.loads(out3)
        version_ok = (doc["version"] == "8.65.0"
                      and doc["stdlib_modules"] >= 55)
    except Exception:
        version_ok = False
    rc4, out4, err4 = run(cmd + ["--version"], cwd=td, env=env)
    check(f"{label} v859 example + canonical + version + doctor",
          rc == 0 and "smtp: 250 STARTTLS" in out
          and rc2 == 0
          and out2 == (ROOT / "tests-symbol"
                       / "112_v859.expected").read_text()
          and version_ok and out4.strip() == "Kshana 8.65.0",
          out + err + out2 + err2 + out3 + err3 + out4 + err4)


OFFLINE_PROG = """\
&"stdlib/ksmtp.ksh"
!ksmparse("250-a\\r\\n250-b\\r\\n250 done").code,ksmparse("250-x\\r\\n251 y").code,ksmparse("").code
!ksmmsg("a@b.c","d@e.f","hi\\r\\nBcc: x@y.z","body")=="",|ksmmsg("a@b.c","d@e.f","hi","body")|>0
!ksmdotstuff(".a\\n..b\\nc")== "..a\\r\\n...b\\r\\nc\\r\\n"
c:=ksmconnect("127.0.0.1",1,"myhost",500)
!c.ok,|c.err|>0
c=ksmsend2("127.0.0.1",25,"myhost","a@b.c",["d@e.f"],"x",500,"bogus","","")
!c.ok,c.err
"""
OFFLINE_EXPECTED = """\
250 0 0
true true
true
false true
false unknown mode: bogus
"""

CLIENT_PROG = """\
&"stdlib/ksmtp.ksh"
port:=ti(args()[0])
mode:=args()[1]
?mode=="plain"{
c:=ksmconnect("127.0.0.1",port,"myhost",5000)
!c.ok,c.greeting,c.hasext("STARTTLS"),c.hasauth("PLAIN"),c.hasauth("LOGIN")
c=ksmauthplain(c,"alice","s3cret")
!c.ok,c.code
c=ksmmail(c,"alice@example.com")
c=ksmrcpt(c,"bob@example.com")
!c.ok,c.code
c=ksmdata(c,ksmmsg("alice@example.com","bob@example.com","hi","line one\\n.dotted\\nbye"))
!c.ok,c.code,c.reply
c=ksmrset(c)
c=ksmnoop(c)
!c.ok
c=ksmquit(c)
!c.fd
}
?mode=="login"{
c:=ksmconnect("127.0.0.1",port,"myhost",5000)
c=ksmauthlogin(c,"alice","s3cret")
!c.ok,c.code
c=ksmquit(c)
}
?mode=="oneshot"{
msg:=ksmmsg("alice@example.com","bob@example.com","yo","body text")
c:=ksmsend("127.0.0.1",port,"myhost","alice@example.com",["bob@example.com","ghost@example.com"],msg,5000)
!c.ok,c.accepted,c.rejected,c.code
}
?mode=="starttls"{
msg:=ksmmsg("alice@example.com","bob@example.com","secure","over starttls")
c:=ksmsend2("127.0.0.1",port,"myhost","alice@example.com",["bob@example.com"],msg,5000,"starttls-i","alice","s3cret")
!c.ok,c.accepted,c.tls,c.code,c.err
}
?mode=="implicit"{
msg:=ksmmsg("alice@example.com","bob@example.com","implicit","over tls")
c:=ksmsend2("127.0.0.1",port,"myhost","alice@example.com",["bob@example.com"],msg,5000,"tls-i","","")
!c.ok,c.accepted,c.tls,c.code
}
?mode=="badgreet"{
c:=ksmconnect("127.0.0.1",port,"myhost",5000)
!c.ok,c.code
}
?mode=="silent"{
c:=ksmconnect("127.0.0.1",port,"myhost",400)
!c.ok,c.err
}
?mode=="badauth"{
c:=ksmconnect("127.0.0.1",port,"myhost",5000)
c=ksmauthplain(c,"alice","wrong")
!c.ok,c.code
c=ksmclose(c)
}
?mode=="nostarttls"{
c:=ksmconnect("127.0.0.1",port,"myhost",5000)
c=ksmstarttls(c,false)
!c.ok,c.err
c=ksmclose(c)
}
"""
EXPECTED = {
    "plain": ("true mail.example ESMTP ready true true true\n"
              "true 235\ntrue 250\ntrue 250 queued as 12345\n"
              "true\n-1\n"),
    "login": "true 235\n",
    "oneshot": 'true ["bob@example.com"] ["ghost@example.com"] 250\n',
    "starttls": 'true ["bob@example.com"] true 250 \n',
    "implicit": 'true ["bob@example.com"] true 250\n',
    "badgreet": "false 554\n",
    "silent": "false timeout waiting for SMTP reply\n",
    "badauth": "false 535\n",
    "nostarttls": "false server does not advertise STARTTLS\n",
}


class FakeSmtp:
    """One scripted SMTP session; records commands + DATA payload."""

    def __init__(self, mode, cert=None, key=None):
        self.mode = mode
        self.cert, self.key = cert, key
        self.seen = []
        self.data = b""
        self.error = ""
        self.port = 0
        self.ready = threading.Event()

    def _send(self, conn, line):
        conn.sendall(line.encode() + b"\r\n")

    def _ehlo(self, conn, exts):
        self._send(conn, "250-mail.example greets myhost")
        for e in exts[:-1]:
            self._send(conn, f"250-{e}")
        self._send(conn, f"250 {exts[-1]}")

    def _session(self, conn):
        f = conn.makefile("rb")
        if self.mode == "badgreet":
            self._send(conn, "554 no service here")
            return
        if self.mode == "silent":
            f.readline()
            return
        self._send(conn, "220-mail.example ESMTP")
        self._send(conn, "220 mail.example ESMTP ready")
        in_data = False
        while True:
            raw = f.readline()
            if not raw:
                return
            line = raw.decode(errors="replace").rstrip("\r\n")
            if in_data:
                if line == ".":
                    in_data = False
                    self._send(conn, "250 queued as 12345")
                else:
                    self.data += raw
                continue
            self.seen.append(line)
            up = line.upper()
            if up.startswith("EHLO"):
                if self.mode == "nostarttls":
                    self._ehlo(conn, ["AUTH PLAIN"])
                elif self.mode == "starttls" and \
                        not isinstance(conn, ssl.SSLSocket):
                    self._ehlo(conn, ["STARTTLS", "AUTH LOGIN"])
                else:
                    self._ehlo(conn, ["STARTTLS", "AUTH PLAIN LOGIN",
                                      "SIZE 10485760"])
            elif up.startswith("STARTTLS"):
                self._send(conn, "220 ready to start TLS")
                ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                ctx.load_cert_chain(self.cert, self.key)
                conn = ctx.wrap_socket(conn, server_side=True)
                f = conn.makefile("rb")
            elif up.startswith("AUTH PLAIN"):
                cred = base64.b64decode(line.split()[-1])
                self.seen.append(f"CRED {cred!r}")
                if self.mode == "badauth":
                    self._send(conn, "535 authentication failed")
                else:
                    self._send(conn, "235 authentication successful")
            elif up == "AUTH LOGIN":
                self._send(conn, "334 VXNlcm5hbWU6")
                user = f.readline().decode().strip()
                self.seen.append(f"LOGINUSER {base64.b64decode(user)!r}")
                self._send(conn, "334 UGFzc3dvcmQ6")
                pw = f.readline().decode().strip()
                self.seen.append(f"LOGINPASS {base64.b64decode(pw)!r}")
                self._send(conn, "235 authentication successful")
            elif up.startswith("MAIL FROM"):
                self._send(conn, "250 sender ok")
            elif up.startswith("RCPT TO"):
                if "ghost@" in line:
                    self._send(conn, "550 no such user")
                else:
                    self._send(conn, "250 recipient ok")
            elif up == "DATA":
                in_data = True
                self._send(conn, "354 end with <CR><LF>.<CR><LF>")
            elif up in ("RSET", "NOOP"):
                self._send(conn, "250 ok")
            elif up == "QUIT":
                self._send(conn, "221 bye")
                return
            else:
                self._send(conn, "502 command not implemented")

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
    server = FakeSmtp(mode, cert, key)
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
    check(f"{label} ksmtp oracle {mode}", ok,
          f"rc={rc} out={out!r} err={err!r} seen={server.seen} "
          f"data={server.data!r} server_error={server.error}")


def prog_suite(label, cmd, td, prog, expected, name):
    path = Path(td) / "prog.ksh"
    path.write_text(prog)
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(path)], cwd=td, env=env)
    check(f"{label} {name}", rc == 0 and out == expected,
          f"rc={rc} out={out!r} err={err!r}")


def static_suite():
    ksmtp = (ROOT / "stdlib" / "ksmtp.ksh").read_text()
    check("ksmtp has STARTTLS + AUTH + dot-stuffing",
          "tlsstart" in ksmtp and "ksmauthplain" in ksmtp
          and "ksmdotstuff" in ksmtp)
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    check("CI runs v8.59 suite", "run_v859_tests.py" in ci)
    notes = ROOT / "docs" / "releases" / "v8.59.0.md"
    check("release notes v8.59.0 present",
          notes.is_file() and "smtp" in notes.read_text().lower())
    spec = (ROOT / "SPEC.md").read_text()
    check("SPEC documents ksmtp + tlsstart",
          "ksmtp" in spec and "tlsstart" in spec)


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
                       "ksmtp offline codec + guards")
            client_suite(label, cmd, td, "plain", cert, key,
                         lambda s: any("CRED b'\\x00alice\\x00s3cret'"
                                       in x for x in s.seen)
                         and b"\r\n..dotted\r\n" in s.data
                         and b"Subject: hi" in s.data)
            client_suite(label, cmd, td, "login", cert, key,
                         lambda s: any("LOGINUSER b'alice'" in x
                                       for x in s.seen)
                         and any("LOGINPASS b's3cret'" in x
                                 for x in s.seen))
            client_suite(label, cmd, td, "oneshot", cert, key)
            if cert:
                client_suite(label, cmd, td, "starttls", cert, key,
                             lambda s: s.seen.count("STARTTLS") == 1
                             and sum(x.startswith("EHLO")
                                     for x in s.seen) == 2
                             and b"over starttls" in s.data)
                client_suite(label, cmd, td, "implicit", cert, key,
                             lambda s: b"over tls" in s.data)
            else:
                print(f"SKIP {label} STARTTLS/implicit (openssl missing)")
            for mode in ("badgreet", "silent", "badauth", "nostarttls"):
                client_suite(label, cmd, td, mode, cert, key)
    static_suite()
    print(f"v859: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
