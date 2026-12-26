#!/usr/bin/env python3
"""v8.65 tests: string/JSON/sort performance round (Phases 1-3).

Measured before (v8.64.0, big benchmark median): string10k
0.054s vs Python 0.038s, json20k 0.079s vs 0.072s, sort300k
0.066s. Root causes found by profiling, all fixed in both
compilers with identical emitted C:

1. |expr| / len(expr) emitted (expr ? expr->len : 0), so
   |sp(s,",")| and |jkeys(j)| ran the call TWICE (a side-effect
   counter proved it: 2,4,6 calls instead of 1,2,3).
2. JSON key lookup decoded every key through a per-char string
   builder; now the raw key slice is compared directly and
   decode has a no-escape memcpy fast path. Duplicate keys
   still resolve last-wins, escaped keys still match decoded.
3. sort(ai) was qsort with an indirect comparator whose
   subtraction overflowed on extreme values (sorting
   [.., LLONG_MAX, -LLONG_MAX, ..] gave a wrong order); now a
   4x16-bit LSD radix sort (insertion sort under 128, qsort
   fallback if malloc fails). sort(af/as/ab) is an inline
   introsort (median-of-3 Hoare, insertion under 25, qsort
   past the depth limit); comparators no longer subtract.
4. Nonzero literal divisors emit the C / and % operators
   directly (no div-by-zero or LLONG_MIN/-1 possible), and
   the bounds-check fast path no longer loads the unchecked
   flag on in-range access (out-of-bounds still errors).

After (same benchmark, median): string10k 0.024s, json20k
0.028s, sort300k 0.009s -- all ahead of Python. Semantics
programs below run under both compilers; a sort fuzz program
crosses the 24/128 thresholds for every element type.
"""
import json
import os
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


def run(cmd, cwd=None, env=None, timeout=300):
    r = subprocess.run(cmd, capture_output=True, text=True,
                       cwd=cwd, env=env, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def prog_suite(label, cmd, td, prog, expected, name):
    f = Path(td) / "prog.ksh"
    f.write_text(prog)
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(f)], cwd=td, env=env)
    check(f"{label} {name}", rc == 0 and out == expected,
          f"rc={rc} out={out!r} err={err[:300]}")


def suite(label, cmd, td):
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(ROOT / "examples" / "v865.ksh")],
                       cwd=td, env=env)
    rc2, out2, err2 = run(
        cmd + ["run", str(ROOT / "tests-symbol" / "118_v865.ksh")],
        cwd=td, env=env)
    rc3, out3, err3 = run(cmd + ["doctor", "--json"], cwd=td, env=env)
    try:
        doc = json.loads(out3)
        version_ok = (doc["version"] == "8.65.0"
                      and doc["stdlib_modules"] >= 60)
    except Exception:
        version_ok = False
    rc4, out4, err4 = run(cmd + ["--version"], cwd=td, env=env)
    check(f"{label} v865 example + canonical + version + doctor",
          rc == 0 and "len evaluates once: 3 1" in out
          and "sorted extremes:" in out
          and rc2 == 0
          and out2 == (ROOT / "tests-symbol"
                       / "118_v865.expected").read_text()
          and version_ok and out4.strip() == "Kshana 8.65.0",
          out + err + out2 + err2 + out3 + err3 + out4 + err4)


SEMANTICS_PROG = """\
calls:=0
$mk():ai{*calls;calls+=1;^[3,1,2]}
!"len-call",|mk()|,calls
!"len-builtin",len(mk()),calls
m:mi:={"a":1,"b":2}
$mkmap():mi{*calls,m;calls+=1;^m}
!"len-map",|mkmap()|,calls
!"len-nested",|[[1,2],[3]]|,|sp("a,b,c",",")|,len(jkeys("{\\"x\\":1,\\"y\\":2}"))
a:ai:=[5,-1,0,5,9223372036854775807,-9223372036854775807,3,-1]
sort(a);!a
d:af:=[3.5,-1.25,0.0,2.75,-1.25,100.5]
sort(d);!d
w:as:=["pear","apple","fig","apple",""]
sort(w);!w
e:ab:=[true,false,true,false,false]
sort(e);!e
!"sorted-copy",sorted([3,1,2])
!"divmod",17/5,17%5,-17/5,-17%5,17/-5,17%-5
z:=0-5
!"divmod-var",17/z,17%z
big:=0-9223372036854775807-1
!"llmin",big/-1,big%-1,big/1,big%2
js:="{\\"a\\\\u0062c\\":1,\\"abc\\":2,\\"s\\":\\"x\\\\ny\\\\u00e9\\",\\"plain\\":\\"hello\\",\\"n\\":[10,20]}"
!"jget-dup-esc",jget(js,"abc"),jget(js,"plain"),jget(js,"n.1")
!"jkeys",jkeys(js)
!"jget-missing",jget(js,"nope"),fe()
!"jget-invalid",jget("{bad","a"),jget("{\\"a\\":1} trailing","a"),jget("{\\"a\\":}","a")
!"jkeys-esc",jkeys("{\\"a\\\\nb\\":1,\\"c\\":2}")
!"jarr",jarr(js,"n")
!"split",sp("a,,b,",","),sp("",","),sp("abc",""),sp("aXXbXXc","XX")
!"cnt",cnt("aaaa","aa"),cnt("ababab","aba"),cnt("hello",""),cnt("hello","l"),cnt("","x")
empty:as:=[]
!"join",jn(["a","b","c"],"-"),jn(empty,"-")
??{!a[100]}:{!"oob-caught",ex()}
??{!a[0-100]}:{!"oob-neg-caught"}
"""
SEMANTICS_EXPECTED = """\
len-call 3 1
len-builtin 3 2
len-map 2 3
len-nested 2 3 2
[-9223372036854775807, -1, -1, 0, 3, 5, 5, 9223372036854775807]
[-1.25, -1.25, 0, 2.75, 3.5, 100.5]
["", "apple", "apple", "fig", "pear"]
[false, false, false, true, true]
sorted-copy [1, 2, 3]
divmod 3 2 -3 -2 -3 2
divmod-var -3 2
llmin -9223372036854775808 0 -9223372036854775808 0
jget-dup-esc 2 hello 20
jkeys ["abc", "abc", "s", "plain", "n"]
jget-missing  json key not found or invalid json
jget-invalid   
jkeys-esc ["a
b", "c"]
jarr ["10", "20"]
split ["a", "", "b", ""] [""] ["abc"] ["a", "b", "c"]
cnt 2 1 0 2 0
join a-b-c 
oob-caught index 100 out of bounds (length 8)
oob-neg-caught
"""

SORT_FUZZ_PROG = """\
bad:=0
seed:=12345
$nextr(n:i):i{*seed;seed=(seed*1103515245+12345)%2147483648;^seed%n}
sizes:ai:=[0,1,2,3,23,24,25,26,63,64,127,128,129,255,1000,5000]
@si:0..|sizes|-1{
 n:=sizes[si]
 @trial:0..19{
  a:ai:=[];s0:=0
  @k:0..n-1{v:=nextr(2001)-1000;?trial%4==1{v=k}?trial%4==2{v=n-k}?trial%4==3{v=42}a<<v;s0+=v}
  sort(a)
  s1:=0
  @k:0..n-1{s1+=a[k];?k>0&&a[k]<a[k-1]{bad+=1}}
  ?s0!=s1{bad+=1}
  f:af:=[]
  @k:0..n-1{f<<(nextr(2001)-1000)/7.0}
  sort(f)
  @k:1..n-1{?f[k]<f[k-1]{bad+=1}}
  w:as:=[]
  @k:0..n-1{w<<"k"+ts(nextr(50))}
  sort(w)
  @k:1..n-1{?w[k]<w[k-1]{bad+=1}}
  e:ab:=[]
  @k:0..n-1{e<<nextr(2)==1}
  sort(e)
  @k:1..n-1{?e[k-1]&&!e[k]{bad+=1}}
 }
}
!"sortfuzz bad",bad
"""

BIG_PROG = """\
parts:as:=[]
@k:0..9999{parts<<("item-"+ts(k))}
st:=jn(parts,",")
t:=0
@k:0..99{t+=|sp(st,",")|;t+=cnt(st,"item-")}
!"string10k",|st|,t
js:="{\\"name\\":\\"krishna\\",\\"age\\":21,\\"score\\":9.5,\\"tags\\":[\\"ai\\",\\"code\\"],\\"addr\\":{\\"city\\":\\"Patna\\"},\\"ok\\":true}"
t=0
@k:0..19999{t+=ti(jget(js,"age"));t+=|jget(js,"addr.city")|;t+=|jkeys(js)|}
!"json20k",t
a:ai:=[]
x:=42
@k:0..299999{x=(x*1103515245+12345)%2147483648;a<<x%1000000000}
sort(a)
!"sort300k",a[0],a[150000],a[299999],sum(a)%1000000007
"""
BIG_EXPECTED = """\
string10k 98889 2000000
json20k 640000
sort300k 863 462081406 999996259 927372516
"""


def static_suite():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    check("CI runs v8.65 suite", "run_v865_tests.py" in ci)
    notes = ROOT / "docs" / "releases" / "v8.65.0.md"
    check("release notes v8.65.0 present",
          notes.is_file() and "radix" in notes.read_text().lower())
    spec = (ROOT / "SPEC.md").read_text()
    check("SPEC documents v8.65 sort/length",
          "v8.65" in spec and "radix" in spec)


def main():
    with tempfile.TemporaryDirectory() as td:
        for label, cmd in (("py", PY), ("self", [BIN] if BIN else None)):
            if cmd is None:
                print("SKIP self (KSHANA_BIN not set)")
                continue
            suite(label, cmd, td)
            prog_suite(label, cmd, td, SEMANTICS_PROG,
                       SEMANTICS_EXPECTED,
                       "single-eval/sort/json/divmod semantics")
            prog_suite(label, cmd, td, SORT_FUZZ_PROG,
                       "sortfuzz bad 0\n",
                       "sort fuzz all types/sizes")
            prog_suite(label, cmd, td, BIG_PROG, BIG_EXPECTED,
                       "string/json/sort big checksums")
    static_suite()
    print(f"v865: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
