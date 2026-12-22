#!/usr/bin/env python3
"""v8.40 tests: ORM exact round-trip completion (korm).

Investigation: kormfind/kormall/kormwhere tab/newline round-trip
was already fixed in v7.6 (hex-encoded reads). The remaining gaps
in the same limitation were:
  1. query-builder kqrun returned raw tab-joined rows, so tab /
     newline values corrupted column/row structure;
  2. SQLite keyword table/column names ("order", "select",
     "from", ...) failed entirely because generated SQL did not
     quote identifiers.
v8.40 adds kqrunm (exact-value builder run returning maps) and
double-quotes every generated identifier. These tests verify the
full value matrix on a real temp SQLite file (Python sqlite3
oracle read-back), both compilers, plus keyword CRUD, external
tables with weird column names, and documented NULL/affinity
behaviour.
"""
import json
import os
import sqlite3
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


VALUES = [
    "a\tb", "l1\nl2", "cr\rhere", "crlf\r\nx", 'quo"te',
    "apos'rophe", "", "V", "N", "V4142", "deadbeef", "\tlead",
    "trail\n", "  spaces  ", "back\\slash", "100%",
    "हिंदी क्षण", "tab\tand\nnewline\rmix", "select * from t; --",
    "?", "null", "NULL", "\t", "\n", "\r\n", "a,b", "a|b",
    "emoji 🙂", "V\tN\n", "'single'",
]


def ksh_str(v):
    return json.dumps(v, ensure_ascii=False)


def matrix_prog(db_path):
    vals = ",".join(ksh_str(v) for v in VALUES)
    return f'''&"{ROOT}/stdlib/korm.ksh"
db:=sqlopen({ksh_str(db_path)})
!kormtable(db,"notes",["title","body"])
vals:as:=[{vals}]
ids:ai:=[]
@v:vals{{ids<<korminsert(db,"notes",{{"title":v,"body":v}})}}
ctl:=chr(1)+chr(31)+chr(127)
cid:=korminsert(db,"notes",{{"title":ctl,"body":ctl}})
bad:=0
@i:0..|vals|-1{{
row:=kormfind(db,"notes",ids[i])
?row["title"]!=vals[i]||row["body"]!=vals[i]{{bad+=1}}
}}
!"findbad",bad
all:=kormall(db,"notes")
bad2:=0
@i:0..|vals|-1{{?all[i]["title"]!=vals[i]{{bad2+=1}}}}
!"allbad",bad2,"count",|all|
!"ctlrt",kormfind(db,"notes",cid)["title"]==ctl
!"wheretab",|kormwhere(db,"notes","title","a\\tb")|
!"wherehindi",|kormwhere(db,"notes","title","हिंदी क्षण")|
!kormupdate(db,"notes",ids[0],{{"title":"up\\tdated\\n"}})
!"updatert",kormfind(db,"notes",ids[0])["title"]=="up\\tdated\\n"
big:=""
@i:0..999{{big+="ab\\tcd\\n"}}
bid:=korminsert(db,"notes",{{"title":big,"body":"x"}})
!"bigrt",|big|,kormfind(db,"notes",bid)["title"]==big
sqlclose(db)
'''


KEYWORD_PROG = f'''&"{ROOT}/stdlib/korm.ksh"
db:=sqlopen(":memory:")
!kormtable(db,"order",["select","from","where","group"])
kid:=korminsert(db,"order",{{"select":"a\\tb","from":"x\\ny","where":"","group":"हिंदी"}})
!"kw",kid,kormfind(db,"order",kid)["select"]=="a\\tb",kormfind(db,"order",kid)["from"]=="x\\ny"
!kormtable(db,"table",["index","key","value"])
kid2:=korminsert(db,"table",{{"index":"1","key":"k\\t","value":"v\\n"}})
!"kw2",kid2,kormfind(db,"table",kid2)["value"]=="v\\n",kormcount(db,"table")
!kormupdate(db,"order",kid,{{"select":"up\\td\\n"}})
!"kwupd",kormfind(db,"order",kid)["select"]=="up\\td\\n",|kormwhere(db,"order","from","x\\ny")|,|kormall(db,"order")|
!kormtable2(db,"group",{{"order":"text!","select":"int"}})
tid:=korminsert(db,"group",{{"order":"a\\tb","select":"42"}})
!"typedkw",tid,kormfind(db,"group",tid)["order"]=="a\\tb",kormtypes(db,"group")["select"]
!kormdelete(db,"order",kid),kormcount(db,"order")
q:=kqselect("table",["key","value"])
!"qsql",q.sql
rows:=kqrunm(db,q)
!"kqrunmkw",|rows|,rows[0]["key"]=="k\\t",rows[0]["value"]=="v\\n"
'''

KQRUNM_PROG = f'''&"{ROOT}/stdlib/korm.ksh"
db:=sqlopen(":memory:")
kormtable(db,"notes",["title","body"])
korminsert(db,"notes",{{"title":"a\\tb","body":"l1\\nl2"}})
korminsert(db,"notes",{{"title":"plain","body":""}})
korminsert(db,"notes",{{"title":"हिंदी","body":"V\\tN\\n"}})
q:=kqlimit(kqorder(kqwhere(kqselect("notes",["title","body"]),"title","!=","plain"),"id",false),10)
rows:=kqrunm(db,q)
!"rows",|rows|
!"r0",rows[0]["title"]=="a\\tb",rows[0]["body"]=="l1\\nl2"
!"r1",rows[1]["title"]=="हिंदी",rows[1]["body"]=="V\\tN\\n"
raw:=kqrun(db,kqselect("notes",["title","body"]))
!"rawparts",|sp(raw[0],"\\t")|
q2:=KQ{{"select \\"title\\",\\"body\\" from \\"notes\\" where \\"title\\"=?",["a\\tb"]}}
r2:=kqrunm(db,q2)
!"handbuilt",|r2|,r2[0]["body"]=="l1\\nl2"
??{{kqrunm(db,KQ{{"delete from notes",[]}})}}:{{!ex()}}
??{{kqrunm(db,KQ{{"select count(*) from notes",[]}})}}:{{!ex()}}
sqlexec(db,"create table ext (id integer primary key, \\"my col\\" text, \\"quo\\"\\"te\\" text)")
sqlexec(db,"insert into ext (\\"my col\\",\\"quo\\"\\"te\\") values ('a\\tb','c\\nd')")
erow:=kormfind(db,"ext",1)
!"ext",erow["my col"]=="a\\tb",erow["quo\\"te"]=="c\\nd",kormall(db,"ext")[0]["my col"]=="a\\tb"
!kormtable2(db,"tt",{{"name":"text!","age":"int"}})
tid:=korminsert(db,"tt",{{"name":"a\\tb\\nc","age":"007"}})
trow:=kormfind(db,"tt",tid)
!"affinity",trow["name"]=="a\\tb\\nc",trow["age"]
sqlexec(db,"insert into notes (title,body) values (null,'')")
all:=kormall(db,"notes")
!"nullrow",hex(all[|all|-1]["title"]),hex(all[|all|-1]["body"])
'''


def run_prog(cmd, td, name, src):
    prog = Path(td) / name
    prog.write_text(src, encoding="utf-8")
    return subprocess.run(cmd + ["run", str(prog)],
                          capture_output=True, text=True, timeout=180)


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            db_path = str(Path(td) / "orm.db")
            r = run_prog(cmd, td, "matrix.ksh", matrix_prog(db_path))
            exp = ["true", "findbad 0",
                   f"allbad 0 count {len(VALUES) + 1}",
                   "ctlrt true", "wheretab 1", "wherehindi 1",
                   "true", "updatert true", "bigrt 6000 true"]
            check(f"{label} orm value matrix find/all/where/update",
                  r.stdout.strip().splitlines() == exp,
                  f"out={r.stdout!r} err={r.stderr[:300]}")
            # Python sqlite3 oracle: exact stored bytes in the file.
            try:
                con = sqlite3.connect(db_path)
                stored = [row[0] for row in con.execute(
                    "select title from notes order by id")]
                con.close()
                # first row was updated, then ctl + big appended
                exp_stored = (["up\tdated\n"] + VALUES[1:]
                              + ["\x01\x1f\x7f", "ab\tcd\n" * 1000])
                ok = stored == exp_stored
                detail = f"stored mismatch len={len(stored)}"
            except Exception as exc:  # noqa: BLE001
                ok, detail = False, str(exc)
            check(f"{label} sqlite3 oracle exact stored values",
                  ok, detail)

            r = run_prog(cmd, td, "kw.ksh", KEYWORD_PROG)
            exp = ["true", "kw 1 true true", "true",
                   "kw2 1 true 1", "true", "kwupd true 1 1",
                   "true", "typedkw 1 true integer",
                   "true 0",
                   'qsql select "key","value" from "table"',
                   "kqrunmkw 1 true true"]
            check(f"{label} keyword table/column CRUD + kqrunm",
                  r.stdout.strip().splitlines() == exp,
                  f"out={r.stdout!r} err={r.stderr[:300]}")

            r = run_prog(cmd, td, "kqrunm.ksh", KQRUNM_PROG)
            exp = ["rows 2", "r0 true true", "r1 true true",
                   "rawparts 3", "handbuilt 1 true",
                   "korm: kqrunm needs a kqselect query",
                   "korm: bad identifier 'count(*)'",
                   "ext true true true",
                   "true", "affinity true 7", "nullrow  "]
            check(f"{label} kqrunm exact + ext cols + null/affinity",
                  r.stdout.rstrip("\n").splitlines() == exp,
                  f"out={r.stdout!r} err={r.stderr[:300]}")

        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v840.ksh")],
                           capture_output=True, text=True, timeout=180)
        check(f"{label} v840 example",
              "kqrunm exact: true" in r.stdout
              and "keyword table round-trip: true" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.64.0",
              '"version":"8.64.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
