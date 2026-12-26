#!/usr/bin/env python3
"""v8.62 tests: kftp FTP client (pure KSHANA).

stdlib/kftp.ksh is a pure-KSHANA FTP client over the existing
TCP/TLS builtins: multiline greeting/replies, FEAT discovery,
USER/PASS login, TYPE I, EPSV (PASV fallback) data channels,
LIST/MLSD/NLST parsing, binary RETR/STOR, DELE/RMD/MKD/CWD/PWD,
SIZE/MDTM, explicit AUTH TLS (PBSZ/PROT P, TLS data channel)
via tlsstart and implicit FTPS. Offline fake FTP oracle on
127.0.0.1 with a self-signed cert: plain full session
(credential + binary payload asserts), EPSV-refused PASV
fallback, AUTH TLS upgrade, implicit TLS, and error paths
(421 greeting, silent timeout, 530 PASS, AUTH TLS not
advertised). Both compilers run every client program."""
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
PAYLOAD = b"hello\x00ftp\xff\n"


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
    rc, out, err = run(cmd + ["run", str(ROOT / "examples" / "v862.ksh")],
                       cwd=td, env=env)
    rc2, out2, err2 = run(
        cmd + ["run", str(ROOT / "tests-symbol" / "115_v862.ksh")],
        cwd=td, env=env)
    rc3, out3, err3 = run(cmd + ["doctor", "--json"], cwd=td, env=env)
    try:
        doc = json.loads(out3)
        version_ok = (doc["version"] == "8.65.0"
                      and doc["stdlib_modules"] >= 58)
    except Exception:
        version_ok = False
    rc4, out4, err4 = run(cmd + ["--version"], cwd=td, env=env)
    check(f"{label} v862 example + canonical + version + doctor",
          rc == 0 and "pasv port:" in out
          and rc2 == 0
          and out2 == (ROOT / "tests-symbol"
                       / "115_v862.expected").read_text()
          and version_ok and out4.strip() == "Kshana 8.65.0",
          out + err + out2 + err2 + out3 + err3 + out4 + err4)


OFFLINE_PROG = """\
&"stdlib/kftp.ksh"
!kftpparsepasv("227 (127,0,0,1,195,80)"),kftpparseepsv("229 (|||49152|)")
!kftpparsepasv("227 no parens"),kftpparseepsv("229 (|||0|)")
e:=kftpparselist("-rw-r--r-- 1 a b 42 Jan 01 2020 x y.txt")
!e.name,e.size,e.dir
w:=kftpparselist("01-01-20  10:00AM <DIR>          sub dir")
!w.name,w.dir
c:=kftpconnect("127.0.0.1",1,500)
!c.ok,|c.err|>0
"""
OFFLINE_EXPECTED = """\
50000 49152
-1 -1
x y.txt 42 false
sub dir true
false true
"""

CLIENT_PROG = """\
&"stdlib/kftp.ksh"
port:=ti(args()[0])
mode:=args()[1]
?mode=="plain"||mode=="epsvfail"{
c:=kftpconnect("127.0.0.1",port,5000)
!c.ok,c.hasfeat("EPSV"),c.hasfeat("MLST"),c.hasfeat("AUTH TLS"),c.code
c=kftplogin(c,"alice@example.com","s3cret")
!c.ok,c.code
c=kftptypei(c)
c=kftppwd(c)
!c.ok,c.pwd
c=kftplist(c,"")
!c.ok,|c.entries|,c.entries[0].name,c.entries[0].size,c.entries[1].name,c.entries[1].dir
c=kftpmlsd(c,"")
!c.ok,|c.entries|,c.entries[0].name,c.entries[0].size,c.entries[1].dir
c=kftpnlist(c,"")
!c.ok,|c.entries|,c.entries[0].name,c.entries[1].name
c=kftpretr(c,"hello.txt")
!c.ok,|c.bytes|,c.bytes[5],c.bytes[9],has(c.data,"hello")
c=kftpstor(c,"upload.txt","uploaded text\\n")
!c.ok,c.code
c=kftpstorb(c,"bin.dat",[0,1,254,255])
!c.ok,c.code
c=kftpsize(c,"hello.txt")
!c.ok,c.size
c=kftpmdtm(c,"hello.txt")
!c.ok,c.mtime
c=kftpmkd(c,"newdir")
c=kftpcwd(c,"newdir")
c=kftpcdup(c)
c=kftpdele(c,"old.txt")
c=kftprmd(c,"newdir")
c=kftpnoop(c)
!c.ok,c.code
c=kftpquit(c)
!c.fd
}
?mode=="authtls"{
c:=kftpconnect("127.0.0.1",port,5000)
c=kftpauthtls(c,false)
!c.ok,c.tls,c.hasfeat("AUTH TLS"),c.hasfeat("EPSV")
c=kftplogin(c,"alice@example.com","s3cret")
c=kftptypei(c)
c=kftpretr(c,"hello.txt")
!c.ok,|c.bytes|,c.bytes[5]
c=kftpstor(c,"upload.txt","secure upload\\n")
!c.ok,c.code
c=kftpquit(c)
}
?mode=="implicit"{
c:=kftpconnecttls("127.0.0.1",port,5000,false)
!c.ok,c.tls
c=kftplogin(c,"alice@example.com","s3cret")
c=kftpmlsd(c,"")
!c.ok,|c.entries|,c.entries[0].name
c=kftpquit(c)
}
?mode=="badgreet"{
c:=kftpconnect("127.0.0.1",port,5000)
!c.ok,c.code,|c.err|>0
}
?mode=="silent"{
c:=kftpconnect("127.0.0.1",port,400)
!c.ok,c.err
}
?mode=="badpass"{
c:=kftpconnect("127.0.0.1",port,5000)
c=kftplogin(c,"alice@example.com","wrong")
!c.ok,c.code,has(c.err,"wrong")
c=kftpdisconnect(c)
}
?mode=="noauthtls"{
c:=kftpconnect("127.0.0.1",port,5000)
c=kftpauthtls(c,false)
!c.ok,c.err
c=kftpdisconnect(c)
}
"""
EXPECTED = {
    "plain": ("true true true true 211\ntrue 230\ntrue /\n"
              "true 2 hello.txt 11 sub dir true\n"
              "true 2 hello.txt 11 true\n"
              "true 2 hello.txt sub dir\n"
              "true 11 0 255 true\ntrue 226\ntrue 226\n"
              "true 11\ntrue 20200101120000\ntrue 200\n-1\n"),
    "authtls": "true true false true\ntrue 11 0\ntrue 226\n",
    "implicit": "true true\ntrue 2 hello.txt\n",
    "badgreet": "false 421 true\n",
    "silent": "false timeout waiting for FTP response\n",
    "badpass": "false 530 false\n",
    "noauthtls": "false server does not advertise AUTH TLS\n",
}
EXPECTED["epsvfail"] = EXPECTED["plain"]

LIST_LINES = [
    "-rw-r--r-- 1 alice staff 11 Jan 01 2020 hello.txt",
    "drwxr-xr-x 2 alice staff 4096 Feb 02 2021 sub dir",
]
MLSD_LINES = [
    "type=file;size=11;modify=20200101120000; hello.txt",
    "type=dir;modify=20210202120000; sub dir",
]


class FakeFtp:
    """One scripted FTP session; records commands and uploads."""

    def __init__(self, mode, cert=None, key=None):
        self.mode = mode
        self.cert, self.key = cert, key
        self.seen = []
        self.uploads = {}
        self.error = ""
        self.port = 0
        self.ready = threading.Event()
        self.data_srv = None
        self.prot = False

    def _send(self, conn, line):
        conn.sendall(line.encode() + b"\r\n")

    def _feat(self, conn):
        feats = ["EPSV", "MLST type*;size*;modify*;", "SIZE",
                 "MDTM", "UTF8"]
        if self.mode != "noauthtls" and not isinstance(
                conn, ssl.SSLSocket):
            feats.insert(0, "AUTH TLS")
        self._send(conn, "211-Features:")
        for f in feats:
            self._send(conn, " " + f)
        self._send(conn, "211 End")

    def _open_data(self):
        if self.data_srv:
            self.data_srv.close()
        self.data_srv = socket.socket(socket.AF_INET,
                                      socket.SOCK_STREAM)
        self.data_srv.setsockopt(socket.SOL_SOCKET,
                                 socket.SO_REUSEADDR, 1)
        self.data_srv.bind(("127.0.0.1", 0))
        self.data_srv.listen(1)
        self.data_srv.settimeout(20)
        return self.data_srv.getsockname()[1]

    def _accept_data(self):
        conn, _ = self.data_srv.accept()
        conn.settimeout(20)
        if self.prot:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(self.cert, self.key)
            conn = ctx.wrap_socket(conn, server_side=True)
        return conn

    def _transfer(self, conn, verb, arg):
        self._send(conn, "150 Opening data connection")
        data = self._accept_data()
        if verb == "LIST":
            data.sendall(("\r\n".join(LIST_LINES) + "\r\n").encode())
        elif verb == "MLSD":
            data.sendall(("\r\n".join(MLSD_LINES) + "\r\n").encode())
        elif verb == "NLST":
            data.sendall(b"hello.txt\r\nsub dir\r\n")
        elif verb == "RETR":
            data.sendall(PAYLOAD)
        elif verb == "STOR":
            got = b""
            while True:
                chunk = data.recv(8192)
                if not chunk:
                    break
                got += chunk
            self.uploads[arg] = got
        data.close()
        self._send(conn, "226 Transfer complete")

    def _session(self, conn):
        f = conn.makefile("rb")
        if self.mode == "badgreet":
            self._send(conn, "421 Service not available")
            return
        if self.mode == "silent":
            f.readline()
            return
        self._send(conn, "220-Welcome to fake FTP")
        self._send(conn, "220 FTP ready")
        while True:
            raw = f.readline()
            if not raw:
                return
            line = raw.decode(errors="replace").rstrip("\r\n")
            self.seen.append(line)
            verb = line.split(" ")[0].upper() if line else ""
            arg = line[len(verb):].strip()
            if verb == "FEAT":
                self._feat(conn)
            elif verb == "AUTH":
                self._send(conn, "234 Proceed with negotiation")
                ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                ctx.load_cert_chain(self.cert, self.key)
                conn = ctx.wrap_socket(conn, server_side=True)
                f = conn.makefile("rb")
            elif verb == "PBSZ":
                self._send(conn, "200 PBSZ set to 0")
            elif verb == "PROT":
                self.prot = arg.upper() == "P"
                self._send(conn, "200 PROT set to P")
            elif verb == "USER":
                self._send(conn, "331 Password required")
            elif verb == "PASS":
                if self.mode == "badpass":
                    self._send(conn, "530 Login incorrect")
                else:
                    self._send(conn, "230 Login successful")
            elif verb == "TYPE":
                self._send(conn, "200 Type set")
            elif verb == "PWD":
                self._send(conn, '257 "/" is the current directory')
            elif verb in ("CWD", "CDUP", "DELE", "RMD"):
                self._send(conn, "250 OK")
            elif verb == "MKD":
                self._send(conn, '257 "newdir" created')
            elif verb == "SIZE":
                self._send(conn, "213 11")
            elif verb == "MDTM":
                self._send(conn, "213 20200101120000")
            elif verb == "EPSV":
                if self.mode == "epsvfail":
                    self._send(conn, "502 EPSV not implemented")
                else:
                    port = self._open_data()
                    self._send(
                        conn,
                        f"229 Entering Extended Passive Mode "
                        f"(|||{port}|)")
            elif verb == "PASV":
                port = self._open_data()
                self._send(
                    conn,
                    f"227 Entering Passive Mode "
                    f"(127,0,0,1,{port // 256},{port % 256})")
            elif verb in ("LIST", "MLSD", "NLST", "RETR", "STOR"):
                self._transfer(conn, verb, arg)
            elif verb == "NOOP":
                self._send(conn, "200 OK")
            elif verb == "QUIT":
                self._send(conn, "221 Goodbye")
                return
            else:
                self._send(conn, "502 Unknown command")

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
            if self.data_srv:
                self.data_srv.close()
        except Exception as exc:
            self.error = repr(exc)
            self.ready.set()


def client_suite(label, cmd, td, mode, cert, key, extra_ok=None):
    server = FakeFtp(mode, cert, key)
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
    check(f"{label} kftp oracle {mode}", ok,
          f"rc={rc} out={out!r} err={err!r} seen={server.seen} "
          f"uploads={server.uploads} server_error={server.error}")


def prog_suite(label, cmd, td, prog, expected, name):
    path = Path(td) / "prog.ksh"
    path.write_text(prog)
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(path)], cwd=td, env=env)
    check(f"{label} {name}", rc == 0 and out == expected,
          f"rc={rc} out={out!r} err={err!r}")


def static_suite():
    kftp = (ROOT / "stdlib" / "kftp.ksh").read_text()
    check("kftp has AUTH TLS + EPSV + MLSD",
          "tlsstart" in kftp and "kftpauthtls" in kftp
          and "kftpmlsd" in kftp and "PROT P" in kftp)
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    check("CI runs v8.62 suite", "run_v862_tests.py" in ci)
    notes = ROOT / "docs" / "releases" / "v8.62.0.md"
    check("release notes v8.62.0 present",
          notes.is_file() and "ftp" in notes.read_text().lower())
    spec = (ROOT / "SPEC.md").read_text()
    check("SPEC documents kftp", "kftp" in spec)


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
                       "kftp offline codec + guards")
            client_suite(
                label, cmd, td, "plain", cert, key,
                lambda s: "USER alice@example.com" in s.seen
                and "PASS s3cret" in s.seen
                and "TYPE I" in s.seen and "QUIT" in s.seen
                and s.uploads.get("upload.txt") == b"uploaded text\n"
                and s.uploads.get("bin.dat") == bytes([0, 1, 254, 255]))
            client_suite(
                label, cmd, td, "epsvfail", cert, key,
                lambda s: "PASV" in s.seen)
            if cert:
                client_suite(
                    label, cmd, td, "authtls", cert, key,
                    lambda s: s.seen.count("AUTH TLS") == 1
                    and "PBSZ 0" in s.seen and "PROT P" in s.seen
                    and s.uploads.get("upload.txt")
                    == b"secure upload\n")
                client_suite(label, cmd, td, "implicit", cert, key,
                             lambda s: "PROT P" in s.seen)
            else:
                print(f"SKIP {label} AUTH TLS/implicit (openssl missing)")
            for mode in ("badgreet", "silent", "badpass", "noauthtls"):
                client_suite(label, cmd, td, mode, cert, key)
    static_suite()
    print(f"v862: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
