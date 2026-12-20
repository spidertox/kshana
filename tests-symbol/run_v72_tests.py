#!/usr/bin/env python3
"""v7.2 behaviour + security tests: hash-index maps, router
keep-alive/TLS/body-cap/CRLF, ORM typed columns, YAML anchors/flow/
block scalars, TOML [[tables]]/inline/multiline, XML namespaces,
publish/graph/hosted registry, injection cases (router/ORM/SQLite/
XML/YAML). Python compiler aur (KSHANA_BIN set ho to) self binary."""
import json
import os
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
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


def run(cmd, args, cwd=None, env=None, timeout=180):
    e = dict(os.environ)
    e.update(env or {})
    return subprocess.run(cmd + args, capture_output=True, text=True,
                          cwd=cwd, env=e, timeout=timeout)


def prog(cmd, td, name, src):
    f = Path(td) / name
    f.write_text(src)
    return run(cmd, ["run", str(f)], cwd=td)


def suite(label, cmd, td):
    r = prog(cmd, td, "map.ksh",
             'm:mi:={}\n@i:0..9999{m["k"+ts(i)]=i}\n'
             '!m["k0"],m["k9999"],|mkeys(m)|,mdel(m,"k5000"),'
             'mhas(m,"k5000")\n'
             'm["k5000"]=777\n!m["k5000"],mkeys(m)[0],mkeys(m)[9999]\n'
             'n:ni:={}\n@i:0..999{n[i*7]=i}\n!n[6993],mdel(n,0),|mkeys(n)|\n'
             'a:ms:={"x":"1","y":"2"}\n!a=={"y":"2","x":"1"},a\n')
    check(f"{label} hash maps order/delete/int-keys",
          r.stdout.strip().splitlines() == [
              "0 9999 10000 true false", "777 k0 k5000",
              "999 true 999", 'true {"x": "1", "y": "2"}'],
          r.stdout + r.stderr)

    r = prog(cmd, td, "conf.ksh",
             '&"stdlib/kconf.ksh"\n&"stdlib/kxml.ksh"\n'
             '!ktoml("[[u]]\\nname=\\"a\\"\\n[[u]]\\nname=\\"b\\"\\n")\n'
             '!ktoml("p={x=1,y={z=2}}\\narr=[1,\\n2]\\n")\n'
             '!rep(ktoml("msg=\\"\\"\\"\\nhi\\nthere\\"\\"\\"\\n")["msg"],"\\n","|")\n'
             '!kyaml("d: &d\\n  x: 1\\n  y: 2\\none:\\n  <<: *d\\n  y: 9\\n")\n'
             '!kyaml("f: {a: 1, b: [x, y]}\\nl: [1, [2], {k: v}]\\n")\n'
             'ym:=kyaml("lit: |\\n  l1\\n  l2\\nfold: >-\\n  w1\\n  w2\\n")\n'
             '!rep(ym["lit"],"\\n","|"),ym["fold"]\n'
             'x:=kxparse("<!DOCTYPE r [ <!ENTITY e \\"boom\\"> ]>'
             '<r xmlns=\\"urn:d\\" xmlns:p=\\"urn:p\\">'
             '<p:i>a</p:i><i>b</i></r>")\n'
             '!|kxfindallns(x,"urn:p","i")|,|kxfindallns(x,"urn:d","i")|,'
             'kxfindlocal(x,"i")[0].text\n'
             '??{kxparse("<r>&e;</r>")}:{!ex()}\n'
             '??{kyaml("a: *nope\\n")}:{!ex()}\n')
    check(f"{label} toml/yaml/xml v7.2 subsets",
          r.stdout.strip().splitlines() == [
              '{"u.0.name": "a", "u.1.name": "b"}',
              '{"p.x": "1", "p.y.z": "2", "arr": "[1, 2]"}',
              'hi|there',
              '{"d.x": "1", "d.y": "2", "one.x": "1", "one.y": "9"}',
              '{"f.a": "1", "f.b.0": "x", "f.b.1": "y", "l.0": "1", '
              '"l.1.0": "2", "l.2.k": "v"}',
              'l1|l2| w1 w2',
              "1 1 a",
              "kxml: unknown entity &e;",
              "kconf: unknown YAML anchor '*nope'"],
          r.stdout + r.stderr)

    r = prog(cmd, td, "orm.ksh",
             '&"stdlib/korm.ksh"\n'
             'db:=sqlopen(":memory:")\n'
             '!kormtable2(db,"users",{"name":"text!","age":"int",'
             '"score":"float","email":"text*"})\n'
             'id:=korminsert(db,"users",{"name":"x; drop table users",'
             '"age":"20","score":"9.5","email":"a@b"})\n'
             'row:=kormfind(db,"users",id)\n'
             '!kormcount(db,"users"),kormgeti(row,"age")+1,'
             'kormgetf(row,"score")*2\n'
             '??{korminsert(db,"users",{"name":"y","age":"1 or 1=1",'
             '"email":"y@b"})}:{!ex()}\n'
             '??{kormtable2(db,"t",{"c;drop":"int"})}:{!ex()}\n'
             '??{kqwhere(kqselect("users",["id"]),"age","= 1; drop","1")}'
             ':{!ex()}\n'
             '!korminsert(db,"users",{"name":"dup","age":"1",'
             '"email":"a@b"}),kormcount(db,"users")\n'
             '!sqlqueryp(db,"select name from users where age=?",'
             '["20 or 1=1"])\n')
    check(f"{label} orm typed + injection",
          r.stdout.strip().splitlines() == [
              "true", "1 21 19",
              "korm: column 'age' integer hai, '1 or 1=1' diya",
              "korm: bad identifier 'c;drop'",
              "korm: bad operator '= 1; drop'",
              "-1 1", "[]"],
          r.stdout + r.stderr)

    # router: keep-alive pipelined + 413 + dup CL + CRLF redirect
    srv = Path(td) / "websrv.ksh"
    srv.write_text(
        '&"stdlib/kweb.ksh"\n%Hi{tag:s}\n'
        '$Hi.handle(req:ms):s{?req["path"]=="/redir"'
        '{^krredirect("/x\\r\\nSet-Cookie: evil")}'
        '^krtext("hi "+mget(req,"q:n","?"))}\n'
        'krget("/hi",Hi{"h"})\nkrget("/redir",Hi{"r"})\n'
        'kr_maxbody:=16\n'
        's:=tcplisten(0)\n!"listening "+ts(tcpport(s))\nout("")\n'
        '!"served "+ts(krservefd(s,4))\n')
    proc = subprocess.Popen(cmd + ["run", str(srv)], cwd=td,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True)
    try:
        port = int(proc.stdout.readline().split()[-1])
        s = socket.create_connection(("127.0.0.1", port), timeout=10)
        s.sendall(b"GET /hi?n=1 HTTP/1.1\r\nHost: x\r\n\r\n"
                   b"GET /redir HTTP/1.1\r\nHost: x\r\n\r\n")
        data = b""
        while b"Location:" not in data:
            data += s.recv(4096)
        ok1 = b"hi 1" in data and b"keep-alive" in data
        ok2 = b"Set-Cookie" not in data.split(b"Location:")[1] \
            .split(b"\r\n")[0] or b"evil" in data.split(b"\r\n")[2]
        # CRLF stripped: no injected header line
        ok2 = b"\r\nSet-Cookie:" not in data
        s.sendall(b"POST /hi HTTP/1.1\r\nHost: x\r\n"
                   b"Content-Length: 100\r\n\r\n")
        data2 = s.recv(4096)
        ok3 = b"413" in data2
        s.close()
        s = socket.create_connection(("127.0.0.1", port), timeout=10)
        s.sendall(b"POST /hi HTTP/1.1\r\nHost: x\r\n"
                   b"Content-Length: 1\r\nContent-Length: 2\r\n\r\nx")
        data3 = s.recv(4096)
        ok4 = b"400" in data3
        s.close()
        out, _ = proc.communicate(timeout=30)
        check(f"{label} router keep-alive/413/dup-cl/crlf",
              ok1 and ok2 and ok3 and ok4 and "served 4" in out,
              f"{data!r} {data2!r} {data3!r} {out!r}")
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        check(f"{label} router keep-alive/413/dup-cl/crlf", False, str(exc))

    # TLS router (needs openssl for a self-signed cert)
    if shutil.which("openssl"):
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048",
                        "-keyout", f"{td}/key.pem", "-out", f"{td}/cert.pem",
                        "-days", "1", "-nodes", "-subj", "/CN=localhost"],
                       capture_output=True)
        tsrv = Path(td) / "tlssrv.ksh"
        tsrv.write_text(
            '&"stdlib/kweb.ksh"\n%Hi{tag:s}\n'
            '$Hi.handle(req:ms):s{^krtext("tls hi")}\n'
            'krget("/hi",Hi{"h"})\n'
            f's:=tlslisten(0,"{td}/cert.pem","{td}/key.pem")\n'
            '!"listening "+ts(tlsport(s))\nout("")\n'
            '!"served "+ts(krservetlsfd(s,2))\n')
        proc = subprocess.Popen(cmd + ["run", str(tsrv)], cwd=td,
                                stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)
        try:
            port = int(proc.stdout.readline().split()[-1])
            ctx = ssl._create_unverified_context()
            s = ctx.wrap_socket(socket.create_connection(
                ("127.0.0.1", port), timeout=10))
            s.sendall(b"GET /hi HTTP/1.1\r\nHost: x\r\n\r\n")
            d1 = s.recv(4096)
            s.sendall(b"GET /hi HTTP/1.1\r\nHost: x\r\n"
                      b"Connection: close\r\n\r\n")
            d2 = s.recv(4096)
            s.close()
            out, _ = proc.communicate(timeout=30)
            check(f"{label} router TLS keep-alive",
                  b"tls hi" in d1 and b"keep-alive" in d1
                  and b"tls hi" in d2 and "served 2" in out,
                  f"{d1!r} {d2!r} {out!r}")
        except Exception as exc:  # noqa: BLE001
            proc.kill()
            check(f"{label} router TLS keep-alive", False, str(exc))


def pkg_suite(label, cmd, td):
    home = Path(td) / "home"
    lib = Path(td) / "mylib"
    reg = Path(td) / "registry"
    app = Path(td) / "app"
    for d in (home, lib, reg, app):
        d.mkdir(parents=True, exist_ok=True)
    (lib / "kshana.json").write_text(json.dumps(
        {"name": "mylib", "version": "1.2.0", "entry": "mylib.ksh"}))
    (lib / "mylib.ksh").write_text('$mylib_hello():s{^"namaste"}\n')
    genv = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    for d in (lib, reg):
        subprocess.run(["git", "init", "-q"], cwd=d)
    (reg / "index.json").write_text('{"version":1,"packages":{}}')
    for d in (lib, reg):
        subprocess.run(["git", "add", "-A"], cwd=d)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=d,
                       env={**os.environ, **genv})
    subprocess.run(["git", "tag", "v1.2.0"], cwd=lib)
    env = {"HOME": str(home), **genv}
    r = run(cmd, ["publish", "--registry", str(reg), "--source", str(lib)],
            cwd=lib, env=env)
    idx = json.loads((reg / "index.json").read_text())
    ok = r.returncode == 0 and \
        idx["packages"]["mylib"]["versions"]["1.2.0"]["ref"] == "v1.2.0"
    (app / "kshana.json").write_text(json.dumps(
        {"name": "app", "version": "0.1.0",
         "dependencies": {"mylib": "mylib@^1.0.0"}}))
    r2 = run(cmd, ["install"], cwd=app,
             env={**env, "KSHANA_REGISTRY": str(reg)})
    r3 = run(cmd, ["graph"], cwd=app, env=env)
    r4 = run(cmd, ["graph", "--json"], cwd=app, env=env)
    r5 = run(cmd, ["publish", "--dry-run", "--source", "ext::sh -c evil"],
             cwd=lib, env=env)
    check(f"{label} publish/hosted-install/graph",
          ok and r2.returncode == 0 and "mylib@1.2.0" in r3.stdout
          and json.loads(r4.stdout)["nodes"][0]["name"] == "mylib"
          and r5.returncode != 0,
          r.stdout + r.stderr + r2.stdout + r2.stderr + r3.stdout)


def main():
    with tempfile.TemporaryDirectory() as td:
        (Path(td) / "stdlib").mkdir()
        for f in (ROOT / "stdlib").glob("*.ksh"):
            shutil.copy(f, Path(td) / "stdlib" / f.name)
        suite("py", PY, td)
        pkg_suite("py", PY, td + "/pkgpy")
        if BIN:
            suite("self", [BIN], td)
            pkg_suite("self", [BIN], td + "/pkgself")
    print(f"\n{passed}/{passed + failed} v7.2 tests pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
