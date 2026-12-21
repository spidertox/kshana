#!/usr/bin/env python3
"""v7.1 behaviour tests: bigint div/mod/gcd/powmod, decimal/money,
date/time parse/format/add/diff/tz, CSV/XML/TOML/YAML stdlib, HTTP
router (dispatch + real socket server), query builder + ORM-lite --
python compiler aur (KSHANA_BIN set ho to) self-hosted binary dono par.
Expected values Python se cross-check kiye gaye hain."""
import os, shutil, subprocess, sys, tempfile, urllib.request, urllib.error
from datetime import datetime, timezone, timedelta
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


def run(cmd, args, cwd=None):
    return subprocess.run(cmd + args, capture_output=True, text=True,
                          cwd=cwd, timeout=180)


def prog(cmd, td, name, src):
    f = Path(td) / name
    f.write_text(src)
    return run(cmd, ["run", str(f)], cwd=td)


def suite(label, cmd, td):
    big_a, big_b = 2**200, 10**30 + 7
    r = prog(cmd, td, "big.ksh",
             '&"stdlib/kbig.ksh"\n'
             f'!kbdiv("{big_a}","{big_b}")\n'
             f'!kbmod("{big_a}","{big_b}")\n'
             '!kbdiv("-100","7"),kbmod("-100","7"),kbdiv("100","-7"),'
             'kbmod("100","-7")\n'
             '!kbgcd("1071","462"),kbpowmod("4",13,"497")\n'
             '??{kbdiv("1","0")}:{!ex()}\n')
    check(f"{label} bigint div/mod/gcd/powmod",
          r.stdout.strip().splitlines() == [
              str(big_a // big_b), str(big_a % big_b),
              "-14 -2 -14 2", "21 445", "kbdiv: division by zero"],
          r.stdout + r.stderr)

    r = prog(cmd, td, "dec.ksh",
             '&"stdlib/kdec.ksh"\n'
             '!kdadd("0.1","0.2"),kdsub("1","0.999"),kdmul("19.99","3")\n'
             '!kddiv("1","3",10),kddiv("2","3",2),kddiv("-1","8",2)\n'
             '!kdround("2.5",0),kdround("-2.5",0),kdround("123.455",2)\n'
             '!kdmoney("1234567.8","Rs "),kdmoney("-999.995","Rs ")\n'
             '!kdcmp("1.10","1.1"),kdvalid("12.3.4"),kdfmt("5",2),'
             'kdint("-9.99")\n'
             '??{kddiv("1","0",2)}:{!ex()}\n')
    check(f"{label} decimal/money exact",
          r.stdout.strip().splitlines() == [
              "0.3 0.001 59.97", "0.3333333333 0.67 -0.13",
              "3 -3 123.46", "Rs 12,34,567.80 -Rs 1,000.00",
              "0 false 5.00 -9", "kdec: division by zero"],
          r.stdout + r.stderr)

    epoch = int(datetime(2026, 12, 20, 18, 59, 54,
                         tzinfo=timezone(timedelta(hours=5, minutes=30))
                         ).timestamp())
    r = prog(cmd, td, "date.ksh",
             '&"stdlib/kdate.ksh"\n'
             '!ktparse("1970-01-01T00:00:00Z"),'
             'ktparse("2026-12-20T18:59:54+05:30")\n'
             '!ktformat(0,330),ktformat(-1,0)\n'
             '!ktweekday(ktparse("2024-02-29"),0),'
             'ktwdname(ktparse("2024-02-29"),0)\n'
             '!ktvalid("2023-02-29"),ktvalid("2024-02-29"),'
             'ktvalid("2026-13-01")\n'
             '!ktdiffdays(ktparse("2027-01-01"),'
             'ktparse("2026-12-20T18:59:54+05:30"),330)\n'
             '!ktfmt(ktparse("2026-12-20T18:59:54+05:30"),330,'
             '"%a %d %b %Y %H:%M")\n'
             '!ktdate(ktadddays(ktparse("2026-12-31"),1),0),'
             'ktleap(2000),ktleap(1900)\n')
    check(f"{label} date/time parse/format/diff/tz",
          r.stdout.strip().splitlines() == [
              f"0 {epoch}",
              "1970-01-01T05:30:00+05:30 1969-12-31T23:59:59Z",
              "4 Thu", "false true false", "12",
              "Sun 20 Dec 2026 18:59", "2027-01-01 true false"],
          r.stdout + r.stderr)

    r = prog(cmd, td, "fmt.ksh",
             '&"stdlib/kcsv.ksh"\n&"stdlib/kxml.ksh"\n'
             '&"stdlib/kconf.ksh"\n'
             'rows:=kcsvparse("name,note\\n\\"Kr, K\\",\\"a\\n'
             'b\\"\\nplain,simple\\r\\n")\n'
             '!|rows|,rows[1][0],rep(rows[1][1],"\\n","|")\n'
             '!kcsvparse(kcsvwrite(rows))==rows\n'
             '!kcsvmaps("a,b\\n1,2\\n3\\n")\n'
             'x:=kxparse("<root a=\\"1&amp;2\\"><item id=\\"7\\">'
             'hi &lt;x&gt;</item><item>two</item><e/></root>")\n'
             '!x.name,kxattr(x,"a"),|kxfind(x,"item")|,'
             'kxfind(x,"item")[0].text,kxtext(x)\n'
             '!kxstringify(x)\n'
             '!kxvalid("<a><b></a>"),kxvalid("<a/>")\n'
             '!ktoml("# c\\ntitle=\\"x # y\\"\\n[server]\\nport=8080\\n'
             '[server.tls]\\nenabled=true\\n")\n'
             '!kyaml("server:\\n  port: 8080\\ntags:\\n  - a\\n  - b\\n'
             'users:\\n  - name: kr\\n    age: 20\\n")\n')
    check(f"{label} csv/xml/toml/yaml",
          r.stdout.strip().splitlines() == [
              '3 Kr, K a|b',
              "true",
              '[{"a": "1", "b": "2"}, {"a": "3", "b": ""}]',
              "root 1&2 2 hi <x> hi <x> two",
              '<root a="1&amp;2"><item id="7">hi &lt;x&gt;</item>'
              '<item>two</item><e/></root>',
              "false true",
              '{"title": "x # y", "server.port": "8080", '
              '"server.tls.enabled": "true"}',
              '{"server.port": "8080", "tags.0": "a", "tags.1": "b", '
              '"users.0.name": "kr", "users.0.age": "20"}'],
          r.stdout + r.stderr)

    r = prog(cmd, td, "web.ksh",
             '&"stdlib/kweb.ksh"\n&"stdlib/korm.ksh"\n'
             '%User{tag:s}\n'
             '$User.handle(req:ms):s{^krjson("{\\"id\\":\\""+req["id"]+'
             '"\\",\\"q\\":\\""+mget(req,"q:tab","")+"\\"}")}\n'
             '%Auth{tag:s}\n'
             '$Auth.before(req:ms):s{?req["path"]=="/admin"&&'
             'mget(req,"header:x-key","")!="secret"'
             '{^krresp(401,"text/plain","no")}^""}\n'
             'krget("/users/:id",User{"u"})\n'
             'krget("/admin",User{"a"})\n'
             'kruse(Auth{"a"})\n'
             'r1:=krhandle("GET","/users/42","tab=posts",{},"")\n'
             '!sp(r1,"\\r\\n")[0],sp(r1,"\\r\\n\\r\\n")[1]\n'
             '!sp(krhandle("GET","/nope","",{},"") ,"\\r\\n")[0]\n'
             '!sp(krhandle("DELETE","/users/42","",{},"") ,"\\r\\n")[0]\n'
             '!sp(krhandle("GET","/admin","",{},"") ,"\\r\\n")[0]\n'
             'db:=sqlopen(":memory:")\n'
             'kormtable(db,"users",["name","age"])\n'
             'id1:=korminsert(db,"users",'
             '{"name":"kr\'); drop table users;--","age":"20"})\n'
             'id2:=korminsert(db,"users",{"name":"shiv","age":"21"})\n'
             '!id1,id2,kormcount(db,"users"),kormfind(db,"users",id1)\n'
             'q:=kqlimit(kqorder(kqwhere(kqselect("users",["name"]),'
             '"age",">","20"),"age",true),10)\n'
             '!q.sql,q.params,kqrun(db,q)\n'
             '!kormupdate(db,"users",id2,{"age":"22"}),'
             'kormdelete(db,"users",id1),kormcount(db,"users")\n'
             '??{kqselect("users;drop",["id"])}:{!ex()}\n')
    check(f"{label} router dispatch + orm/query-builder",
          r.stdout.strip().splitlines() == [
              'HTTP/1.1 200 OK {"id":"42","q":"posts"}',
              "HTTP/1.1 404 Not Found",
              "HTTP/1.1 405 Method Not Allowed",
              "HTTP/1.1 401 Unauthorized",
              '1 2 2 {"id": "1", "name": "kr\'); drop table users;--", '
              '"age": "20"}',
              'select "name" from "users" where "age" > ? order by "age" desc '
              'limit 10 ["20"] ["shiv"]',
              "true true 1",
              "korm: bad identifier 'users;drop'"],
          r.stdout + r.stderr)

    # real socket server: examples/router.ksh, 3 requests
    proc = subprocess.Popen(
        cmd + ["run", str(ROOT / "examples" / "router.ksh"), "--", "0", "3"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=ROOT)
    try:
        line = proc.stdout.readline().strip()
        port = int(line.split()[-1])
        with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/users/42", timeout=10) as resp:
            body1 = resp.read().decode()
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/echo", data=b"hello",
            method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            body2 = resp.read().decode()
        try:
            urllib.request.urlopen(
                f"http://127.0.0.1:{port}/admin", timeout=10)
            code3 = 200
        except urllib.error.HTTPError as e:
            code3 = e.code
        out, _ = proc.communicate(timeout=30)
        check(f"{label} router socket server (3 req)",
              body1 == '{"id":"42"}' and body2 == "echo: hello"
              and code3 == 401 and "served 3" in out,
              f"{body1!r} {body2!r} {code3} {out!r}")
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        check(f"{label} router socket server (3 req)", False, str(exc))


def main():
    with tempfile.TemporaryDirectory() as td:
        (Path(td) / "stdlib").mkdir()
        for f in (ROOT / "stdlib").glob("*.ksh"):
            shutil.copy(f, Path(td) / "stdlib" / f.name)
        suite("py", PY, td)
        if BIN:
            suite("self", [BIN], td)
    print(f"\n{passed}/{passed + failed} v7.1 tests pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
