#!/usr/bin/env python3
"""v8.51 tests: string/stdlib performance round 2.

Fixes under test (all measured before/after on the dev machine,
see docs/releases/v8.53.0.md):
1. Returned string accumulators (`out+=...; ^out`) use the
   capacity-doubling builder, sealed on return so a caller can
   never mutate the result through an alias. Was quadratic
   (20k rows: 2699ms -> 3ms; kcsvwrite 20k rows OOM-killed).
2. Builder table is hash-indexed with tombstone compaction
   (was a 1024-entry linear scan per append/seal).
3. String length cache 8 -> 64 slots with mixed hash (parser
   workloads evicted the big input every ord() and re-strlened
   megabytes per char: kxml 1MB parse 2767ms -> ~50ms).
4. kcsvparse segment/ord hot path (40k-char quoted field was
   quadratic: 1201ms -> ~0ms; 200k field OOM -> 1ms),
   kcsvwrite joins parts once.
5. kxml ord()+cached-length hot path, kxstringify/kxtext join
   parts once.

Correctness oracles: Python csv module for kcsv, generated
documents with known structure for kxml, alias-safety probes
for the builder. Perf smoke thresholds are deliberately loose
(10-40x above measured) so they catch quadratic regressions
without flaking on a slow machine. Both compilers, offline.
"""
import csv
import io
import json
import os
import random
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


def run_prog(cmd, src, td):
    prog = Path(td) / "t.ksh"
    prog.write_text(src, encoding="utf-8")
    return subprocess.run(cmd + ["run", str(prog)], capture_output=True,
                          text=True, timeout=600)


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            # --- accumulator builder: correctness + alias safety
            src = """
$report(n:i):s{
out:=""
@i:0..n-1{out+="row"+ts(i)+"\\n"}
^out
}
$wrap(s:s):s{
out:="["+s
out+="]"
^out
}
r:=report(3)
!r
y:=r
r+="ZZZ"
!y==report(3),r==report(3)+"ZZZ"
m:ms:={}
m["k"]:=report(2)
z:=m["k"]
z+="ZZZ"
!m["k"]==report(2),z==report(2)+"ZZZ"
a:as:=[report(2)]
w:=a[0]
w+="ZZZ"
!a[0]==report(2)
!wrap(report(2))=="["+report(2)+"]"
# many builder returns: table slots must recycle (seal+compact)
t:=0
@i:0..4999{t+=|report(10)|}
!t
# accumulator reassigned mid-build, early return in branch
$f(n:i):s{
out:="start"
@i:0..n-1{
?i==50{out:="reset"}
out+="x"
?i==80{^out}
}
^out
}
!|f(200)|,f(200)==f(200)
# returned via try, and read-only uses before return
$g():s{
out:=""
@i:0..99{out+="ab"}
!|out|,has(out,"abab")
??{^out}:{^"err"}
^"unreached"
}
!|g()|
# non-string accumulators named like string ones must not seal
$mean(a:af):f{
s:=0.0
@v:a{s+=v}
^s/|a|
}
$tot(n:i):i{
s:=0
@i:0..n-1{s+=i}
^s
}
!mean([1.0,2.0,3.0]),tot(101)
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            want = ["row0", "row1", "row2", "", "true true", "true true",
                    "true", "true", "250000", "36 true", "200 true",
                    "200", "2 5050"]
            check(f"{label} accumulator builder + alias safety",
                  got == want, f"got={got} err={r.stderr[:300]}")
            # --- kcsv oracle: Python csv module roundtrip
            rng = random.Random(851)
            alphabet = ["a", "b,c", 'q"q', "", "x\ny", "héllo",
                        " lead", "trail ", "1.5", "tab\tt"]  # no bare \r: fr() normalizes it
            rows = [[rng.choice(alphabet) for _ in range(4)]
                    for _ in range(60)]
            buf = io.StringIO()
            csv.writer(buf, lineterminator="\n").writerows(rows)
            doc = buf.getvalue()
            src = (f'&"{ROOT}/stdlib/kcsv.ksh"\n'
                   f"doc:=fr(\"{td}/in.csv\")\n"
                   "rows:=kcsvparse(doc)\n"
                   "tot:=0\n"
                   "@r:rows{@f:r{tot+=|f|}}\n"
                   "!|rows|,tot\n"
                   "fw(\"" + td + "/out.csv\",kcsvwrite(rows))\n"
                   "??{kcsvparse(\"\\\"unterminated\")} :{!ex()}\n")
            src = src.replace("} :", "}:")
            Path(td, "in.csv").write_text(doc, encoding="utf-8")
            r = run_prog(cmd, src, td)
            lines = r.stdout.strip().split("\n")
            want = [f"60 {sum(len(f.encode()) for row in rows for f in row)}",
                    "kcsv: unterminated quoted field"]
            ok = lines == want
            if ok:
                out_doc = Path(td, "out.csv").read_text(
                    encoding="utf-8")
                ok = list(csv.reader(io.StringIO(out_doc))) == rows
            check(f"{label} kcsv vs python csv oracle (60x4)",
                  ok, f"err={r.stderr[:300]}")
            # --- kxml oracle: generated doc, entities, errors
            src = f'&"{ROOT}/stdlib/kxml.ksh"\n' + """
parts:as:=["<?xml version=\\"1.0\\"?>\\n<!-- top -->\\n<root>"]
@i:0..999{
parts<<"<item id=\\""+ts(i)+"\\" k='v"+ts(i%7)+"'><name>n"+ts(i)+"</name><v>"+ts(i*3)+"</v></item>"
}
parts<<"</root>"
x:=kxparse(jn(parts,""))
!x.name,|x.kids|,x.kids[999].attrs["id"],x.kids[999].kids[0].text,x.kids[999].kids[1].text
y:=kxparse(kxstringify(x))
!|y.kids|,y.kids[123].kids[0].text,kxattr(y.kids[5],"k")
e:=kxparse("<a t=\\"&#65;&#x42;&amp;&lt;&gt;&quot;&apos;\\">x&#233;y</a>")
!e.attrs["t"],e.text
c:=kxparse("<a><![CDATA[raw <not> & stuff]]></a>")
!c.text
!kxtext(kxparse("<a>one<b>two</b>three</a>"))
!kxvalid("<a/>"),kxvalid("<a></b>"),kxvalid(""),kxvalid("<a b=c/>")
??{kxparse("<a>&nosuch;</a>")} :{!ex()}
??{kxparse("<a>")} :{!ex()}
??{kxparse("<a></a>junk")} :{!ex()}
""".replace("} :", "}:")
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            want = ["root 1000 999 n999 2997", "1000 n123 v5",
                    "AB&<>\"' xéy", "raw <not> & stuff",
                    "onethree two", "true false false false",
                    "kxml: unknown entity &nosuch;",
                    "kxml: unterminated element <a> at 3",
                    "kxml: trailing content after root element at 7"]
            check(f"{label} kxml oracle/entities/errors",
                  got == want, f"got={got} err={r.stderr[:300]}")
            # --- perf smoke (loose thresholds, quadratic guard)
            src = (f'&"{ROOT}/stdlib/kcsv.ksh"\n'
                   f'&"{ROOT}/stdlib/kxml.ksh"\n') + """
$report(n:i):s{
out:=""
@i:0..n-1{out+="row"+ts(i)+"\\n"}
^out
}
t0:=clock();r:=report(20000);t1:=clock()
!"acc",ti((t1-t0)*1000.0),|r|
rows:aas:=[]
@i:0..19999{rows<<["id"+ts(i),"name"+ts(i),"note, x"]}
t0:=clock();doc:=kcsvwrite(rows);t1:=clock()
!"csvwrite",ti((t1-t0)*1000.0),|doc|
t0:=clock();back:=kcsvparse(doc);t1:=clock()
!"csvparse",ti((t1-t0)*1000.0),|back|
parts:as:=[]
@i:0..19999{parts<<"abcdefghij"}
big:="\\""+jn(parts,"")+"\\",x\\n"
t0:=clock();lf:=kcsvparse(big);t1:=clock()
!"longfield",ti((t1-t0)*1000.0),|lf[0][0]|
xp:as:=["<root>"]
@i:0..19999{xp<<"<item id=\\""+ts(i)+"\\"><name>n"+ts(i)+"</name><desc>text &amp; more</desc></item>"}
xp<<"</root>"
xs:=jn(xp,"")
t0:=clock();x:=kxparse(xs);t1:=clock()
!"xmlparse",ti((t1-t0)*1000.0),|x.kids|
t0:=clock();xw:=kxstringify(x);t1:=clock()
!"xmlwrite",ti((t1-t0)*1000.0),|xw|
"""
            r = run_prog(cmd, src, td)
            perf = {}
            sizes = {}
            for line in r.stdout.strip().split("\n"):
                f = line.split()
                if len(f) == 3:
                    perf[f[0]] = int(f[1])
                    sizes[f[0]] = int(f[2])
            # measured dev machine: acc 3, csvwrite 13,
            # csvparse 31, longfield 1, xmlparse ~100 (20k),
            # xmlwrite ~90. Thresholds ~15-30x above measured,
            # still far below the old quadratic numbers
            # (acc 2699, csvwrite OOM, longfield OOM, xml 5500+).
            limits = {"acc": 1000, "csvwrite": 1000,
                      "csvparse": 1000, "longfield": 1000,
                      "xmlparse": 2000, "xmlwrite": 2000}
            ok = all(k in perf and perf[k] < v
                     for k, v in limits.items())
            ok = ok and sizes.get("acc") == 168890 \
                and sizes.get("csvparse") == 20000 \
                and sizes.get("longfield") == 200000 \
                and sizes.get("xmlparse") == 20000
            check(f"{label} perf smoke {perf}", ok,
                  f"perf={perf} sizes={sizes} err={r.stderr[:300]}")
        r = subprocess.run(cmd + ["run",
                                  str(ROOT / "examples/v851.ksh")],
                           capture_output=True, text=True, timeout=300)
        check(f"{label} v851 example",
              "accumulator bytes: 168890" in r.stdout
              and "alias untouched: true" in r.stdout
              and "csv roundtrip: 20000 note, with comma" in r.stdout
              and "xml items: 10000 n9999" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.53.0",
              '"version":"8.53.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
