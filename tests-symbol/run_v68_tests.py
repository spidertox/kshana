#!/usr/bin/env python3
"""v6.8 behaviour tests: generic structs/methods + return-context
inference, string futures (us/aus), assert + `kshana test` discovery,
TLS server/client (self-signed cert, dlopen libssl), SQLite (dlopen
libsqlite3) + KV stdlib, hreq generic HTTP, `kshana prof`/`--coverage`
-- python compiler aur (KSHANA_BIN set ho to) self-hosted binary dono par.
TLS/SQLite checks skip hote hain agar library/openssl missing ho."""
import json, os, shutil, subprocess, sys, tempfile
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


def run(cmd, args, inp=None, cwd=None):
    return subprocess.run(cmd + args, input=inp, capture_output=True,
                          text=True, cwd=cwd, timeout=180)


def prog(cmd, td, name, src, args=("run",)):
    f = Path(td) / name
    f.write_text(src)
    return run(cmd, list(args) + [str(f)], cwd=td)


def suite(label, cmd, td):
    # --- generics: return-context inference ---
    r = prog(cmd, td, "g1.ksh",
             "$empty<T>():aT{^[]}\n$id<T>(x:T):T{^x}\n"
             "xs:as:=empty()\nxs<<\"a\"\n!xs\n"
             "$mk():ai{^empty()}\n!mk()\n"
             "$take(a:ai):i{^|a|}\n!take(empty())\n"
             "ys:as:=id(empty())\n!ys\n")
    check(f"{label} generics return-context",
          r.stdout.strip().splitlines() == ['["a"]', "[]", "0", "[]"],
          r.stdout + r.stderr)
    r = prog(cmd, td, "g2.ksh", "$empty<T>():aT{^[]}\n!empty()\n")
    check(f"{label} generics no-context error", r.returncode != 0
          and "infer nahi hua" in r.stderr, r.stderr)
    # --- generics: generic method + generic struct ---
    r = prog(cmd, td, "g3.ksh",
             "%Point{x:i,y:i}\n$Point.pick<T>(v:T):T{^v}\n"
             "p:=Point{3,4}\n!p.pick(\"x\"),p.pick(9)\n"
             "%Box<T>{v:T}\n$Box<T>.get():T{^self.v}\n"
             "$Box<T>.pick<U>(v:U):U{^v}\n"
             "b:=Box{42}\nc:Box<s>:=Box{\"hi\"}\n"
             "!b.get(),c.get(),b.pick(1.5)\n"
             "$unwrap<T>(x:Box<T>):T{^x.v}\n!unwrap(b),unwrap(c)\n"
             "$wrap<T>(x:T):Box<T>{^Box{x}}\nw:=wrap(\"z\")\n!w.get()\n"
             "boxes:aBox<i>:=[Box{1},Box{2}]\n!boxes[1].get()\n")
    check(f"{label} generics method+struct",
          r.stdout.strip().splitlines()
          == ["x 9", "42 hi 1.5", "42 hi", "z", "2"],
          r.stdout + r.stderr)
    src = ("%Box<T>{v:T}\n$Box<T>.get():T{^self.v}\n"
           "b:Box<i>:=Box{1}\n!b.get()\n")
    r = prog(cmd, td, "g4.ksh", src, args=("fmt",))
    check(f"{label} generics fmt stable", r.stdout == src, r.stdout)
    r = prog(cmd, td, "g5.ksh", "%Box<T>{v:T}\nb:Box:=Box{1}\n!b.v\n")
    check(f"{label} generic struct bare ann ok or error",
          r.returncode == 0 and r.stdout.strip() == "1",
          r.stdout + r.stderr)
    # --- string futures ---
    r = prog(cmd, td, "f.ksh",
             "$fetch(u:s):s{slp(30);^\"body:\"+u}\n"
             "f:=futs(fetch,\"x\")\n!futdone(f),awaitts(f,0),awaits(f)\n"
             "fs:aus:=[futs(fetch,\"a\"),futs(fetch,\"b\")]\n"
             "!futsall(fs)\n"
             "$slow(u:s):s{slp(200);^u}\n"
             "rs:aus:=[futs(slow,\"slow\"),futs(fetch,\"fast\")]\n"
             "!futsrace(rs)\n")
    check(f"{label} string futures",
          r.stdout.strip().splitlines()
          == ['jhooth ["0", ""] body:x', '["body:a", "body:b"]',
              "body:fast"], r.stdout + r.stderr)
    r = prog(cmd, td, "f2.ksh", "$w(u:s):s{^u}\nf:=futs(w,\"a\")\n"
             "!awaits(f),awaits(f)==\"\"\n")
    check(f"{label} string future single-await",
          r.stdout.strip() == "a sach", r.stdout + r.stderr)
    # --- assert ---
    r = prog(cmd, td, "a.ksh",
             "assert(1<2)\n??{assertm(1==2,\"ek do nahi\")}:{!ex()}\n")
    check(f"{label} assert catchable",
          r.stdout.strip() == "ek do nahi", r.stdout + r.stderr)
    r = prog(cmd, td, "a2.ksh", "assertm(false,\"boom\")\n")
    check(f"{label} assert uncaught exit", r.returncode != 0
          and "boom" in r.stderr, r.stdout + r.stderr)
    # --- SQLite (dlopen) + KV stdlib ---
    r = prog(cmd, td, "sql.ksh",
             "db:=sqlopen(\":memory:\")\n"
             "!db>=0,sqlexec(db,\"create table t(a,b)\"),"
             "sqlexec(db,\"insert into t values(1,'x'),(2,NULL)\")\n"
             "!sqlquery(db,\"select a,b from t order by a\")\n"
             "!sqlexec(db,\"bad sql\"),sqlerr()!=\"\",sqlclose(db)\n")
    if "libsqlite3 not found" in r.stdout + r.stderr:
        print(f"SKIP {label} sqlite (lib missing)")
    else:
        check(f"{label} sqlite memory",
              r.stdout.strip().splitlines()
              == ["sach sach sach", '["1\tx", "2\t"]',
                  "jhooth sach sach"], r.stdout + r.stderr)
        dbfile = str(Path(td) / f"t-{label}.db")
        r = prog(cmd, td, "sql2.ksh",
                 f"db:=sqlopen(\"{dbfile}\")\n"
                 "sqlexec(db,\"create table t(v)\")\n"
                 "sqlexec(db,\"insert into t values('persist')\")\n"
                 "sqlclose(db)\n"
                 f"db2:=sqlopen(\"{dbfile}\")\n"
                 "!sqlquery(db2,\"select v from t\")\n")
        check(f"{label} sqlite file persistence",
              r.stdout.strip() == '["persist"]', r.stdout + r.stderr)
    kv = Path(td) / "kv_test.ksh"
    kv.write_text(
        f'&"{os.path.relpath(ROOT / "stdlib/kkv.ksh", td)}"\n'
        'm:ms:={}\nkvset(m,"naam","krishna")\nkvset(m,"lang","kshana")\n'
        f'!kvsave("{td}/kv.txt",m)\n'
        f'm2:=kvload("{td}/kv.txt")\n'
        '!kvget(m2,"naam","?"),kvget(m2,"missing","default"),kvdel(m2,"lang"),|m2|\n')
    r = run(cmd, ["run", str(kv)], cwd=td)
    check(f"{label} kv stdlib",
          r.stdout.strip().splitlines() == ["sach", "krishna default sach 1"],
          r.stdout + r.stderr)
    # --- hreq against a local TCP server future ---
    r = prog(cmd, td, "hreq.ksh",
             "srv:=tcplisten(0)\nport:=tcpport(srv)\n"
             "$serve(fd:i):i{c:=tcpacceptt(fd,5000);req:=tcprecv(c,4096);"
             "tcpsend(c,\"HTTP/1.1 200 OK\\r\\nContent-Length: \"+ts(|req|)+"
             "\"\\r\\nConnection: close\\r\\n\\r\\n\"+req);tcpclose(c);^1}\n"
             "sf:=fut(serve,srv)\n"
             "body:=hreq(\"PUT\",\"http://127.0.0.1:\"+ts(port)+\"/x\","
             "\"payload\",[\"X-Test: 1\"])\n"
             "!has(body,\"PUT /x\"),has(body,\"X-Test: 1\"),"
             "has(body,\"payload\")\n"
             "!await(sf),tcpclose(srv)\n")
    check(f"{label} hreq method+headers",
          r.stdout.strip().splitlines() == ["sach sach sach", "1 sach"],
          r.stdout + r.stderr)
    # --- TLS server+client (self-signed) ---
    if shutil.which("openssl"):
        cert, key = str(Path(td) / "cert.pem"), str(Path(td) / "key.pem")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048",
                        "-keyout", key, "-out", cert, "-days", "1",
                        "-nodes", "-subj", "/CN=localhost"],
                       capture_output=True, timeout=60)
        r = prog(cmd, td, "tls.ksh",
                 f"srv:=tlslisten(0,\"{cert}\",\"{key}\")\n"
                 "port:=tlsport(srv)\n!srv>=0,port>0\n"
                 "$serve(h:i):i{c:=tlsacceptt(h,5000);"
                 "req:=tlsrecv(c,4096);tlssend(c,\"echo:\"+req);"
                 "tlsclose(c);^|req|}\n"
                 "sf:=fut(serve,srv)\n"
                 "cli:=tlsconnect(\"127.0.0.1\",port)\n"
                 "tlssend(cli,\"namaste\")\n!tlsrecv(cli,4096)\n"
                 "tlsclose(cli)\n!await(sf)>0,tlsclose(srv)\n"
                 f"badx:=tlslisten(0,\"{td}/nope.pem\",\"{key}\")\n"
                 "!badx<0,tlserr()!=\"\"\n")
        if "libssl not found" in r.stdout + r.stderr:
            print(f"SKIP {label} tls (libssl missing)")
        else:
            check(f"{label} tls echo",
                  r.stdout.strip().splitlines()
                  == ["sach sach", "echo:namaste", "sach sach",
                      "sach sach"], r.stdout + r.stderr)
    else:
        print(f"SKIP {label} tls (openssl missing)")
    # --- test framework discovery ---
    tdir = Path(td) / "ktests"
    (tdir / "sub").mkdir(parents=True, exist_ok=True)
    (tdir / "math_test.ksh").write_text(
        "$add(a:i,b:i):i{^a+b}\n"
        "$test_add(){assert(add(2,3)==5)}\n"
        "$test_fail(){assertm(1==2,\"ek do nahi\")}\n")
    (tdir / "sub" / "str_test.ksh").write_text(
        "$test_str(){assert(\"a\"==\"a\")}\n")
    (tdir / "plain_test.ksh").write_text("assert(3>2)\n")
    r = run(cmd, ["test", str(tdir)], cwd=td)
    check(f"{label} kshana test discovery",
          r.returncode == 1 and "PASS test_add" in r.stdout
          and "FAIL test_fail" in r.stdout and "PASS test_str" in r.stdout
          and "PASS plain_test.ksh" in r.stdout
          and "test: 3 passed, 1 failed" in r.stdout,
          r.stdout + r.stderr)
    r = run(cmd, ["test", str(tdir / "sub")], cwd=td)
    check(f"{label} kshana test all pass",
          r.returncode == 0 and "test: 1 passed, 0 failed" in r.stdout,
          r.stdout + r.stderr)
    r = run(cmd, ["test", "--json", str(tdir / "sub")], cwd=td)
    try:
        data = json.loads(r.stdout.strip().splitlines()[-1])
        ok = data["ok"] and data["passed"] == 1
    except Exception:
        ok = False
    check(f"{label} kshana test json", ok, r.stdout + r.stderr)
    # --- profiling + coverage ---
    r = prog(cmd, td, "prof.ksh",
             "$fib(n:i):i{?n<2{^n}^fib(n-1)+fib(n-2)}\n!fib(15)\n"
             "?false{!\"kabhi\"}\n",
             args=("prof", "--coverage"))
    check(f"{label} prof+coverage",
          r.stdout.strip() == "610"
          and "prof: fib calls=1973" in r.stderr
          and "prof: main calls=1" in r.stderr
          and "coverage: 3/3 lines (100.0%)" in r.stderr,
          r.stdout + r.stderr)
    r = prog(cmd, td, "cov.ksh",
             "x:=1\n?x>5{\n!\"bada\"\n}\n!x\n",
             args=("run", "--coverage"))
    check(f"{label} coverage uncovered",
          "coverage: 3/4 lines (75.0%)" in r.stderr
          and "uncovered lines: 3" in r.stderr, r.stdout + r.stderr)
    # --- examples ---
    r = run(cmd, ["run", str(ROOT / "examples" / "v68.ksh")], cwd=td)
    check(f"{label} v68 example", "v6.8 ok" in r.stdout,
          r.stdout + r.stderr)
    r = run(cmd, ["test", str(ROOT / "examples" / "math_test.ksh")], cwd=td)
    check(f"{label} math_test example",
          r.returncode == 0 and "2 passed" in r.stdout,
          r.stdout + r.stderr)


def main():
    with tempfile.TemporaryDirectory() as td:
        for label, cmd in [("py", PY)] + ([("self", [BIN])] if BIN else []):
            suite(label, cmd, td)
    print(f"\n{passed}/{passed + failed} pass")
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
