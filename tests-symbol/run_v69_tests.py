#!/usr/bin/env python3
"""v6.9 behaviour tests (external AI report fixes): temp cleanup,
owned string builder + alias safety, array buffer growth, bool
true/false, builtin-name shadowing, W201 line/_ discard, W205 loop
vars, absp hint, --check-overflow, --release, sorted/sortcmp,
JSON handle, hpost body via stdin, redundant return, gcc noise --
python compiler aur (KSHANA_BIN set ho to) self-hosted binary dono par."""
import os, subprocess, sys, tempfile, time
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


def run(cmd, args, cwd=None, env=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    return subprocess.run(cmd + args, capture_output=True, text=True,
                          cwd=cwd, env=e, timeout=180)


def prog(cmd, td, name, src, args=("run",), env=None):
    f = Path(td) / name
    f.write_text(src)
    return run(cmd, list(args) + [str(f)], cwd=td, env=env)


def suite(label, cmd, td):
    # P0.2 temp cleanup: custom TMPDIR mein sirf cache bache
    tmpd = Path(td) / f"tmp-{label}"
    tmpd.mkdir(exist_ok=True)
    r = prog(cmd, td, "one.ksh", "!42\n", env={"TMPDIR": str(tmpd)})
    leftovers = [p.name for p in tmpd.iterdir()
                 if p.name != "kshana-cache"]
    check(f"{label} temp cleanup run",
          r.stdout.strip() == "42" and leftovers == [],
          f"{r.stdout} {r.stderr} leftovers={leftovers}")
    r = prog(cmd, td, "one2.ksh", "!43\n",
             args=("build", "-o", str(Path(td) / f"bin-{label}")),
             env={"TMPDIR": str(tmpd)})
    leftovers = [p.name for p in tmpd.iterdir()
                 if p.name != "kshana-cache"]
    check(f"{label} temp cleanup build",
          r.returncode == 0 and leftovers == [],
          f"{r.stdout} {r.stderr} leftovers={leftovers}")
    # P0.3 owned builder + alias safety + speed sanity
    r = prog(cmd, td, "cat.ksh",
             's:="a"\nt:=s\ns+="b"\n!s,t\n'
             'u:=""\n@i:1..20000{u+="x"}\n!|u|\n'
             '$build(n:i):s{r:="";@i:1..n{r+="y"};^r}\n!|build(5000)|\n')
    check(f"{label} string builder alias-safe",
          r.stdout.strip().splitlines() == ["ab a", "20000", "5000"],
          r.stdout + r.stderr)
    r = prog(cmd, td, "cat2.ksh",
             's:=""\n@i:1..100000{s+="x"}\n!|s|\n')
    check(f"{label} string concat 100k fast",
          r.stdout.strip() == "100000", r.stdout + r.stderr)
    # P0.4 array growth correctness (malloc/realloc buffers)
    r = prog(cmd, td, "arr.ksh",
             "a:ai:=[]\n@i:1..50000{a<<i}\n!|a|,a[49999],sum(a)\n"
             "b:=sp(\"x,y,z\",\",\")\nb<<\"w\"\n!b\n")
    check(f"{label} array growth",
          r.stdout.strip().splitlines()
          == ["50000 50000 1250025000", '["x", "y", "z", "w"]'],
          r.stdout + r.stderr)
    # P1.3 bool true/false (+ sach input still works)
    r = prog(cmd, td, "bool.ksh",
             "!true,false,sach,jhooth,ts(false),[true,false]\n")
    check(f"{label} bool true/false",
          r.stdout.strip() == "true false true false false [true, false]",
          r.stdout + r.stderr)
    # P1.2 builtin shadow
    r = prog(cmd, td, "shadow.ksh",
             'mv:=5\ndir:="x"\nabs:=3\n!mv,dir,abs\n'
             "$f(mv:i):i{^mv+1}\n!f(1)\n")
    check(f"{label} builtin shadow vars",
          r.stdout.strip().splitlines() == ["5 x 3", "2"],
          r.stdout + r.stderr)
    # P1.4 W201 real line + _ discard
    r = prog(cmd, td, "w201.ksh", "x:=1\n@g:1..3{!x}\n", args=("check",))
    check(f"{label} W201 line", ":2:1: warning[W201]" in r.stderr
          and "'g'" in r.stderr, r.stdout + r.stderr)
    r = prog(cmd, td, "discard.ksh", "@_:1..3{!1}\n", args=("check",))
    check(f"{label} _ discard no W201", "W201" not in r.stderr,
          r.stdout + r.stderr)
    # P1.5 W205 top-level loop var
    r = prog(cmd, td, "w205.ksh",
             "@it:1..3{!it}\n$f(it:i):i{^it*2}\n!f(2)\n",
             args=("check",))
    check(f"{label} W205 loop var excluded", "W205" not in r.stderr,
          r.stdout + r.stderr)
    # P1.6 absp hint fixed
    r = prog(cmd, td, "hint.ksh", "$mv(a:i,b:i):i{^a}\n!mv(1,2)\n")
    check(f"{label} hint abs not absp",
          r.returncode != 0 and "absp" not in r.stderr
          and "abs/min/max" in r.stderr, r.stdout + r.stderr)
    # P1.1 check-overflow
    src = "x:=9223372036854775807\n!x+1\n"
    r = prog(cmd, td, "ovf.ksh", src)
    check(f"{label} overflow wraps default",
          r.stdout.strip() == "-9223372036854775808", r.stdout + r.stderr)
    r = prog(cmd, td, "ovf2.ksh", src, args=("run", "--check-overflow"))
    check(f"{label} check-overflow R113",
          r.returncode != 0 and "R113" in r.stderr, r.stdout + r.stderr)
    r = prog(cmd, td, "ovf3.ksh",
             "x:=3037000500\n!x*x\n", args=("run", "--check-overflow"))
    check(f"{label} check-overflow mul",
          r.returncode != 0 and "R113" in r.stderr, r.stdout + r.stderr)
    r = prog(cmd, td, "ovf4.ksh",
             "??{x:=9223372036854775807;!x+1}:{!ex()}\n",
             args=("run", "--check-overflow"))
    check(f"{label} overflow catchable",
          r.stdout.strip() == "integer overflow", r.stdout + r.stderr)
    # P2.1 release unchecked (negative index still works)
    r = prog(cmd, td, "rel.ksh", "a:=[10,20,30]\n!a[-1],a[0]\n",
             args=("run", "--release"))
    check(f"{label} release mode", r.stdout.strip() == "30 10",
          r.stdout + r.stderr)
    r = prog(cmd, td, "oob.ksh", "a:=[1]\n!a[5]\n")
    check(f"{label} bounds checked default",
          r.returncode != 0 and "R101" in r.stderr, r.stdout + r.stderr)
    # P2.3 redundant return skipped
    r = prog(cmd, td, "ret.ksh", "$f():i{^42}\n!f()\n",
             args=("emit-c",))
    check(f"{label} no redundant return",
          "return 42LL;\n    return 0;" not in r.stdout
          and "return 0;" not in r.stdout.split("kf_f")[1].split("}")[0],
          r.stdout[-400:])
    # P3.1 sorted/sortcmp
    r = prog(cmd, td, "sorted.ksh",
             "a:=[3,1,2]\n!sorted(a),a\n"
             "$desc(x:i,y:i):i{^y-x}\n!sortcmp(a,desc)\n"
             "w:=[\"pear\",\"apple\"]\n!sorted(w)\n"
             "$bylen(x:s,y:s):i{^|x|-|y|}\n"
             "v:=[\"ccc\",\"a\",\"bb\"]\n!sortcmp(v,bylen)\n")
    check(f"{label} sorted/sortcmp",
          r.stdout.strip().splitlines()
          == ["[1, 2, 3] [3, 1, 2]", "[3, 2, 1]",
              '["apple", "pear"]', '["a", "bb", "ccc"]'],
          r.stdout + r.stderr)
    # P3.4 JSON handle
    r = prog(cmd, td, "jh.ksh",
             'h:=jparse("{\\"a\\":{\\"b\\":42}}")\n'
             '!h>=0,jgeth(h,"a.b"),jfree(h),jgeth(h,"a.b")==""\n'
             '!jparse("{bad")<0,fe()!=""\n')
    check(f"{label} json handle",
          r.stdout.strip().splitlines() == ["true 42 true true",
                                            "true true"],
          r.stdout + r.stderr)
    # P3.4 hpost body via stdin (large body, local server)
    r = prog(cmd, td, "hpost.ksh",
             "srv:=tcplisten(0)\nport:=tcpport(srv)\n"
             "$serve(fd:i):i{c:=tcpacceptt(fd,5000);req:=\"\";"
             "~!has(req,\"ENDMARK\"){chunk:=tcprecv(c,65536);"
             "?chunk==\"\"{!!};req+=chunk};"
             "tcpsend(c,\"HTTP/1.1 200 OK\\r\\nContent-Length: \"+ts(|req|)+"
             "\"\\r\\nConnection: close\\r\\n\\r\\n\"+ts(|req|));"
             "tcpclose(c);^1}\n"
             "sf:=fut(serve,srv)\n"
             "body:=rpt(\"x\",200000)+\"ENDMARK\"\n"
             "resp:=hpost(\"http://127.0.0.1:\"+ts(port)+\"/\",body)\n"
             "!ti(resp)>200000,await(sf),tcpclose(srv)\n")
    check(f"{label} hpost large body stdin",
          r.stdout.strip() == "true 1 true", r.stdout + r.stderr)
    # P2.2 gcc noise: build stderr clean
    r = prog(cmd, td, "noise.ksh", "!1\n",
             args=("build", "-o", str(Path(td) / f"noise-{label}"),
                   "--no-cache"))
    check(f"{label} build stderr clean", r.stderr.strip() == "",
          r.stdout + r.stderr)


def main():
    with tempfile.TemporaryDirectory() as td:
        for label, cmd in [("py", PY)] + ([("self", [BIN])] if BIN else []):
            suite(label, cmd, td)
    print(f"\n{passed}/{passed + failed} pass")
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
