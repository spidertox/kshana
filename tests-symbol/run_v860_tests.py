#!/usr/bin/env python3
"""v8.60 tests: kimap IMAP client (pure KSHANA).

stdlib/kimap.ksh is a pure-KSHANA IMAP client over the existing
TCP/TLS builtins: greeting/capability discovery, LOGIN (quoted),
SELECT/EXAMINE state, SEARCH/UID SEARCH, FETCH/UID FETCH with
literal ({n}) parsing for headers/body, STORE flags, EXPUNGE,
LIST, APPEND literal, LOGOUT, STARTTLS via tlsstart and implicit
TLS. Offline fake IMAP oracle on 127.0.0.1 with a self-signed
cert: plain full session (credential assert, literal FETCH
assert, STORE/APPEND payload asserts), STARTTLS upgrade,
implicit TLS, and error paths (BYE greeting, silent timeout,
NO login, STARTTLS not advertised). Both compilers run every
client program."""
import json
import os
import re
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
    rc, out, err = run(cmd + ["run", str(ROOT / "examples" / "v860.ksh")],
                       cwd=td, env=env)
    rc2, out2, err2 = run(
        cmd + ["run", str(ROOT / "tests-symbol" / "113_v860.ksh")],
        cwd=td, env=env)
    rc3, out3, err3 = run(cmd + ["doctor", "--json"], cwd=td, env=env)
    try:
        doc = json.loads(out3)
        version_ok = (doc["version"] == "8.65.0"
                      and doc["stdlib_modules"] >= 56)
    except Exception:
        version_ok = False
    rc4, out4, err4 = run(cmd + ["--version"], cwd=td, env=env)
    check(f"{label} v860 example + canonical + version + doctor",
          rc == 0 and "imap caps:" in out
          and rc2 == 0
          and out2 == (ROOT / "tests-symbol"
                       / "113_v860.expected").read_text()
          and version_ok and out4.strip() == "Kshana 8.65.0",
          out + err + out2 + err2 + out3 + err3 + out4 + err4)


OFFLINE_PROG = """\
&"stdlib/kimap.ksh"
!kimparsecaps("* OK [CAPABILITY IMAP4rev1 STARTTLS] hi"),kimparsesearch("* SEARCH 1 4")
!kimquote("a\\"b"),kimseq_ok("2:*"),kimseq_ok("2;DROP")
!kimheader("Subject: one\\r\\n two\\r\\nFrom: x@y.z\\r\\n\\r\\n","subject")
c:=kimconnect("127.0.0.1",1,500)
!c.ok,|c.err|>0
"""
OFFLINE_EXPECTED = """\
["IMAP4REV1", "STARTTLS"] [1, 4]
"a\\"b" true false
one two
false true
"""

CLIENT_PROG = """\
&"stdlib/kimap.ksh"
port:=ti(args()[0])
mode:=args()[1]
?mode=="plain"{
c:=kimconnect("127.0.0.1",port,5000)
!c.ok,c.hascap("STARTTLS"),c.hascap("IMAP4rev1")
c=kimlogin(c,"alice@example.com","s3cret")
!c.ok,c.status
c=kimselect(c,"INBOX")
!c.ok,c.exists,c.recent,c.uidvalidity,c.uidnext,c.unseen,c.readonly
c=kimsearch(c,"UNSEEN")
!c.ok,c.ids
c=kimfetch(c,"2","(UID FLAGS RFC822.SIZE BODY[HEADER] BODY[TEXT])")
!c.ok,|c.msgs|,c.msgs[0].seq,c.msgs[0].uid,c.msgs[0].flags
!kimheader(c.msgs[0].headers,"subject"),c.msgs[0].body
c=kimstore(c,"2","+","\\\\Seen")
!c.ok,c.status
c=kimlist(c,"","*")
!c.ok,c.folders
c=kimappend(c,"INBOX","\\\\Draft","Subject: draft\\r\\n\\r\\nappended body\\r\\n")
!c.ok,c.status
c=kimexpunge(c)
!c.ok,c.ids
c=kimnoop(c)
c=kimlogout(c)
!c.fd
}
?mode=="starttls"{
c:=kimconnect("127.0.0.1",port,5000)
c=kimstarttls(c,false)
!c.ok,c.tls,c.hascap("STARTTLS")
c=kimlogin(c,"alice@example.com","s3cret")
c=kimselect(c,"INBOX")
!c.ok,c.exists
c=kimlogout(c)
}
?mode=="implicit"{
c:=kimconnecttls("127.0.0.1",port,5000,false)
!c.ok,c.tls
c=kimlogin(c,"alice@example.com","s3cret")
c=kimuidsearch(c,"ALL")
!c.ok,c.ids
c=kimlogout(c)
}
?mode=="badgreet"{
c:=kimconnect("127.0.0.1",port,5000)
!c.ok,|c.err|>0
}
?mode=="silent"{
c:=kimconnect("127.0.0.1",port,400)
!c.ok,c.err
}
?mode=="badlogin"{
c:=kimconnect("127.0.0.1",port,5000)
c=kimlogin(c,"alice@example.com","wrong")
!c.ok,c.status
c=kimdisconnect(c)
}
?mode=="nostarttls"{
c:=kimconnect("127.0.0.1",port,5000)
c=kimstarttls(c,false)
!c.ok,c.err
c=kimdisconnect(c)
}
"""
EXPECTED = {
    "plain": ("true true true\ntrue OK\n"
              "true 3 1 4242 99 2 false\ntrue [2, 3]\n"
              "true 1 2 77 \\Seen\nhello imap body line one\n"
              "line two\n\ntrue OK\n"
              'true ["INBOX", "Sent Items"]\ntrue OK\n'
              "true [1]\n-1\n"),
    "starttls": "true true false\ntrue 3\n",
    "implicit": "true true\ntrue [11, 22, 33]\n",
    "badgreet": "false true\n",
    "silent": "false timeout waiting for IMAP response\n",
    "badlogin": "false NO\n",
    "nostarttls": "false server does not advertise STARTTLS\n",
}

HEADERS = b"From: bob@example.com\r\nSubject: hello imap\r\n\r\n"
BODY = b"body line one\r\nline two\r\n"


class FakeImap:
    """One scripted IMAP session; records commands + APPEND data."""

    def __init__(self, mode, cert=None, key=None):
        self.mode = mode
        self.cert, self.key = cert, key
        self.seen = []
        self.data = b""
        self.error = ""
        self.port = 0
        self.ready = threading.Event()

    def _send(self, conn, line):
        if isinstance(line, str):
            line = line.encode()
        conn.sendall(line + b"\r\n")

    def _caps(self, conn):
        if self.mode == "nostarttls":
            caps = "IMAP4rev1 AUTH=PLAIN"
        elif self.mode == "starttls":
            if isinstance(conn, ssl.SSLSocket):
                caps = "IMAP4rev1 AUTH=PLAIN UIDPLUS"
            else:
                caps = "IMAP4rev1 STARTTLS LOGINDISABLED"
        else:
            caps = "IMAP4rev1 STARTTLS AUTH=PLAIN UIDPLUS"
        return caps

    def _session(self, conn):
        f = conn.makefile("rb")
        if self.mode == "badgreet":
            self._send(conn, "* BYE no service here")
            return
        if self.mode == "silent":
            f.readline()
            return
        self._send(conn, f"* OK [CAPABILITY {self._caps(conn)}] "
                         "imap.example ready")
        while True:
            raw = f.readline()
            if not raw:
                return
            line = raw.decode(errors="replace").rstrip("\r\n")
            self.seen.append(line)
            m = re.match(r"^(\S+) (.*)$", line)
            if not m:
                self._send(conn, "* BAD unparseable")
                continue
            tag, rest = m.group(1), m.group(2)
            up = rest.upper()
            if up.startswith("CAPABILITY"):
                self._send(conn, f"* CAPABILITY {self._caps(conn)}")
                self._send(conn, f"{tag} OK capability done")
            elif up.startswith("STARTTLS"):
                self._send(conn, f"{tag} OK begin TLS")
                ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                ctx.load_cert_chain(self.cert, self.key)
                conn = ctx.wrap_socket(conn, server_side=True)
                f = conn.makefile("rb")
            elif up.startswith("LOGIN"):
                if self.mode == "badlogin":
                    self._send(conn, f"{tag} NO login failed")
                else:
                    self._send(conn, f"{tag} OK login done")
            elif up.startswith("SELECT") or up.startswith("EXAMINE"):
                self._send(conn, r"* FLAGS (\Answered \Flagged "
                                 r"\Deleted \Seen \Draft)")
                self._send(conn, "* 3 EXISTS")
                self._send(conn, "* 1 RECENT")
                self._send(conn, "* OK [UIDVALIDITY 4242] uids ok")
                self._send(conn, "* OK [UIDNEXT 99] next uid")
                self._send(conn, "* OK [UNSEEN 2] first unseen")
                self._send(conn, f"{tag} OK [READ-WRITE] selected")
            elif up.startswith("UID SEARCH"):
                self._send(conn, "* SEARCH 11 22 33")
                self._send(conn, f"{tag} OK search done")
            elif up.startswith("SEARCH"):
                self._send(conn, "* SEARCH 2 3")
                self._send(conn, f"{tag} OK search done")
            elif "FETCH" in up:
                size = len(HEADERS) + len(BODY)
                head = (f"* 2 FETCH (UID 77 FLAGS (\\Seen) "
                        f"RFC822.SIZE {size} BODY[HEADER] "
                        f"{{{len(HEADERS)}}}")
                conn.sendall(head.encode() + b"\r\n" + HEADERS +
                             f" BODY[TEXT] {{{len(BODY)}}}"
                             .encode() + b"\r\n" + BODY + b")\r\n")
                self._send(conn, f"{tag} OK fetch done")
            elif "STORE" in up:
                self._send(conn, f"{tag} OK store done")
            elif up.startswith("LIST"):
                self._send(conn, '* LIST (\\HasNoChildren) "/" INBOX')
                self._send(conn, '* LIST (\\HasNoChildren) "/" '
                                 '"Sent Items"')
                self._send(conn, f"{tag} OK list done")
            elif up.startswith("APPEND"):
                n = int(re.search(r"\{(\d+)\}$", rest).group(1))
                self._send(conn, "+ ready for literal")
                self.data = f.read(n)
                f.readline()
                self._send(conn, f"{tag} OK [APPENDUID 4242 100] "
                                 "appended")
            elif up.startswith("EXPUNGE"):
                self._send(conn, "* 1 EXPUNGE")
                self._send(conn, "* 2 EXISTS")
                self._send(conn, f"{tag} OK expunge done")
            elif up.startswith("NOOP"):
                self._send(conn, f"{tag} OK noop done")
            elif up.startswith("LOGOUT"):
                self._send(conn, "* BYE logging out")
                self._send(conn, f"{tag} OK logout done")
                return
            else:
                self._send(conn, f"{tag} BAD unknown command")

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
    server = FakeImap(mode, cert, key)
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
    check(f"{label} kimap oracle {mode}", ok,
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
    kimap = (ROOT / "stdlib" / "kimap.ksh").read_text()
    check("kimap has STARTTLS + literal + FETCH/STORE",
          "tlsstart" in kimap and "kim_literal_len" in kimap
          and "kimfetch" in kimap and "kimstore" in kimap)
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    check("CI runs v8.60 suite", "run_v860_tests.py" in ci)
    notes = ROOT / "docs" / "releases" / "v8.60.0.md"
    check("release notes v8.60.0 present",
          notes.is_file() and "imap" in notes.read_text().lower())
    spec = (ROOT / "SPEC.md").read_text()
    check("SPEC documents kimap", "kimap" in spec)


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
                       "kimap offline codec + guards")
            client_suite(
                label, cmd, td, "plain", cert, key,
                lambda s: any('LOGIN "alice@example.com" "s3cret"'
                              in x for x in s.seen)
                and any("+FLAGS.SILENT" in x for x in s.seen)
                and b"appended body" in s.data)
            if cert:
                client_suite(label, cmd, td, "starttls", cert, key,
                             lambda s: sum("STARTTLS" in x
                                           for x in s.seen) == 1
                             and sum("CAPABILITY" in x
                                     for x in s.seen) == 1)
                client_suite(label, cmd, td, "implicit", cert, key)
            else:
                print(f"SKIP {label} STARTTLS/implicit (openssl missing)")
            for mode in ("badgreet", "silent", "badlogin",
                         "nostarttls"):
                client_suite(label, cmd, td, mode, cert, key)
    static_suite()
    print(f"v860: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
