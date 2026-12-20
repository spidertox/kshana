#!/usr/bin/env python3
"""v7.0 behaviour tests: multi-error reporting (text + JSON list),
SQLite ? param binding, TLS verify-by-default surface, sortcmp merge
sort (stable, fast on reversed input), bigint stdlib -- python
compiler aur (KSHANA_BIN set ho to) self-hosted binary dono par."""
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


def run(cmd, args, cwd=None):
    return subprocess.run(cmd + args, capture_output=True, text=True,
                          cwd=cwd, timeout=180)


def prog(cmd, td, name, src, args=("run",)):
    f = Path(td) / name
    f.write_text(src)
    return run(cmd, list(args) + [str(f)], cwd=td)


MULTI = ('x:i:="hello"\ny:s:=42\n$f(a:i):i{^a+"s"}\n'
         '!nosuchfn(1)\nz:=[1,2]\n!z+"s"\n')


def suite(label, cmd, td):
    r = prog(cmd, td, "multi.ksh", MULTI, args=("check",))
    lines = [l for l in r.stderr.splitlines() if "error[" in l]
    check(f"{label} multi-error text >=4", r.returncode != 0 and len(lines) >= 4,
          r.stderr)
    r = prog(cmd, td, "multi.ksh", MULTI, args=("check", "--json-errors"))
    try:
        d = json.loads(r.stderr.strip().splitlines()[-1])
        ok = (d["ok"] is False and len(d["errors"]) >= 4
              and d["error"] == d["errors"][0]
              and {1, 2, 4} <= {e["line"] for e in d["errors"]})
    except Exception as exc:  # noqa: BLE001
        ok, d = False, str(exc)
    check(f"{label} multi-error json list", ok, str(d)[:300])
    r = prog(cmd, td, "one.ksh", 'x:i:="s"\n', args=("check", "--json-errors"))
    try:
        d = json.loads(r.stderr.strip().splitlines()[-1])
        ok = len(d["errors"]) == 1
    except Exception:  # noqa: BLE001
        ok = False
    check(f"{label} single error json list of 1", ok, r.stderr[:200])

    r = prog(cmd, td, "sql.ksh",
             'db:=sqlopen(":memory:")\n'
             '!sqlexec(db,"create table t(a text,b text)")\n'
             '!sqlexecp(db,"insert into t values(?,?)",'
             '["x\'); drop table t;--","42"])\n'
             '!sqlqueryp(db,"select a,b from t where b=?",["42"])\n'
             'p:as:=[]\n'
             '!sqlqueryp(db,"select a from t where b=?",p)\n'
             '!sqlerr()\n'
             '!sqlexecp(db,"insert into t values(?,?)",["only"])\n'
             '!sqlerr()\n')
    out = r.stdout.strip().splitlines()
    check(f"{label} sqlite param binding + injection-safe",
          out[:3] == ["true", "true",
                      '["x\'); drop table t;--\t42"]']
          and out[3] == "[]"
          and "count mismatch" in out[4]
          and out[5] == "false" and "count mismatch" in out[6],
          r.stdout + r.stderr)

    # TLS surface: connect to a closed port fails cleanly for all three
    # variants (verify default cannot be tested without a TLS server;
    # tlsconnect==tlsconnectv and tlsconnecti explicit insecure).
    r = prog(cmd, td, "tls.ksh",
             '!tlsconnect("127.0.0.1",1)\n!tlsconnectv("127.0.0.1",1)\n'
             '!tlsconnecti("127.0.0.1",1)\n')
    check(f"{label} tls variants fail clean on closed port",
          r.stdout.strip().splitlines() == ["-1", "-1", "-1"],
          r.stdout + r.stderr)

    r = prog(cmd, td, "fmt.ksh",
             "a:=[1,2]\nb:=[1]\nk:=0\n~k<|a| || k<|b|{k+=1}\n!k\n",
             args=("fmt",))
    check(f"{label} fmt || spacing re-lexes",
          "|a| || k<|b|" in r.stdout, r.stdout + r.stderr)
    if shutil.which("openssl"):
        cert, key = str(Path(td) / "cert.pem"), str(Path(td) / "key.pem")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048",
                        "-keyout", key, "-out", cert, "-days", "1",
                        "-nodes", "-subj", "/CN=localhost"],
                       capture_output=True, timeout=60)
        r = prog(cmd, td, "tlsv.ksh",
                 f"srv:=tlslisten(0,\"{cert}\",\"{key}\")\n"
                 "port:=tlsport(srv)\n"
                 "$serve(h:i):i{total:=0;@n:1..2{c:=tlsacceptt(h,5000);"
                 "?c>=0{req:=tlsrecv(c,4096);"
                 "?|req|>0{tlssend(c,\"echo:\"+req);total+=|req|}"
                 "tlsclose(c)}}^total}\n"
                 "sf:=fut(serve,srv)\n"
                 "bad:=tlsconnect(\"127.0.0.1\",port)\n!bad<0\n"
                 "cli:=tlsconnecti(\"127.0.0.1\",port)\n"
                 "tlssend(cli,\"namaste\")\n!tlsrecv(cli,4096)\n"
                 "tlsclose(cli)\n!await(sf)>0,tlsclose(srv)\n")
        if "libssl not found" in r.stdout + r.stderr:
            print(f"SKIP {label} tls verify (libssl missing)")
        else:
            check(f"{label} tlsconnect verifies, tlsconnecti insecure",
                  r.stdout.strip().splitlines()
                  == ["true", "echo:namaste", "true true"],
                  r.stdout + r.stderr)

    r = prog(cmd, td, "sort.ksh",
             '$desc(a:i,b:i):i{^b-a}\n'
             '$bylen(a:s,b:s):i{^|a|-|b|}\n'
             'a:=[5,1,4,1,5,9,2,6]\n!sortcmp(a,desc)\n'
             'w:=["ccc","a","bb","dd","e"]\n!sortcmp(w,bylen)\n'
             'b:ai:=[]\n@i:0..99999{b<<100000-i}\n'
             't0:=clock()\nsortcmp(b,desc)\n'
             '!b[0],b[99999]\n!(clock()-t0)<2.0\n')
    out = r.stdout.strip().splitlines()
    check(f"{label} sortcmp merge stable+fast",
          out == ["[9, 6, 5, 5, 4, 2, 1, 1]",
                  '["a", "e", "bb", "dd", "ccc"]',
                  "100000 1", "true"],
          r.stdout + r.stderr)

    (Path(td) / "stdlib").mkdir(exist_ok=True)
    (Path(td) / "stdlib" / "kbig.ksh").write_text(
        (ROOT / "stdlib" / "kbig.ksh").read_text())
    big = Path(td) / "big.ksh"
    big.write_text(
        '&"stdlib/kbig.ksh"\n'
        '!kbadd("999999999999999999999","1")\n'
        '!kbsub("1000000000000000000000","1")\n'
        '!kbmul("123456789","987654321")\n'
        '!kbpow("2",200)\n!kbfact(50)\n'
        '!kbcmp("-10","2"),kbvalid("-123"),kbvalid("12a")\n')
    r = run(cmd, ["run", str(big)], cwd=td)
    check(f"{label} bigint stdlib",
          r.stdout.strip().splitlines() == [
              "1000000000000000000000",
              "999999999999999999999",
              "121932631112635269",
              "1606938044258990275541962092341162602522202993782792835301376",
              "30414093201713378043612608166064768844377641568960512000000000000",
              "-1 true false"],
          r.stdout + r.stderr)


def main():
    with tempfile.TemporaryDirectory() as td:
        suite("py", PY, td)
        if BIN:
            suite("self", [BIN], td)
    print(f"\n{passed}/{passed + failed} v7.0 tests pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
