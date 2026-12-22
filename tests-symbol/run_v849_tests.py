#!/usr/bin/env python3
"""v8.49 tests: CSPRNG builtin (csprng/csprnghex/csprngb64).

OS secure random: getrandom(2) on Linux/Android,
getentropy on macOS/BSD, /dev/urandom other POSIX,
BCryptGenRandom on Windows, WASI random_get. These tests
check SHAPE and contract only -- lengths, byte range, hex/
base64 alphabets and padding, invalid-n error-as-value,
hush suppression, stdlib helpers (kpassnewsalt/kpasshashnew,
kotpnewsecret(x), kjwtnewsecret) -- plus a statistical sanity
check that repeated calls differ. They do NOT assert exact
values and do NOT measure entropy quality; that is the OS
CSPRNG's job, and there is deliberately no weak fallback to
compare against. Both compilers.
"""
import base64
import json
import os
import re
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
                          text=True, timeout=300)


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            # --- shape: lengths, range, alphabets, padding
            src = """
a:=csprng(1)
!|a|,a[0]>=0&&a[0]<=255,fe()==""
b:=csprng(32)
ok:=true
@x:b{?x<0||x>255{ok:=false}}
!|b|,ok
!|csprng(1024)|,|csprng(65536)|,|csprng(1048576)|,fe()==""
h:=csprnghex(16)
!|h|,|csprnghex(1)|,|csprnghex(32)|
g:=csprngb64(16)
!|g|,|csprngb64(1)|,|csprngb64(2)|,|csprngb64(3)|,|csprngb64(32)|
g1:=csprngb64(1)
g2:=csprngb64(2)
!suf(g1,"=="),suf(g2,"=")&&!suf(g2,"=="),fe()==""
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            want = ["1 true true", "32 true",
                    "1024 65536 1048576 true", "32 2 64",
                    "24 4 4 4 44", "true true true"]
            check(f"{label} shape lengths/range/padding", got == want,
                  f"got={got} err={r.stderr[:200]}")
            # hex/b64 alphabets from real output values
            src = "!csprnghex(64)\n!csprngb64(64)\n!csprng(8)\n"
            r = run_prog(cmd, src, td)
            lines = r.stdout.strip().split("\n")
            ok = (len(lines) == 3
                  and re.fullmatch(r"[0-9a-f]{128}", lines[0] or "")
                  and re.fullmatch(r"[A-Za-z0-9+/]{86}==", lines[1] or "")
                  and len(base64.b64decode(lines[1])) == 64)
            check(f"{label} hex/b64 alphabets", bool(ok),
                  f"got={lines} err={r.stderr[:200]}")
            # --- distinctness sanity (not an entropy measurement):
            # 64 independent 16-byte draws, all pairwise distinct;
            # a stuck/seeded source would collide immediately.
            src = """
seen:as:=[]
dup:=0
@k:0..63{
h:=csprnghex(16)
?idx(seen,h)>=0{dup+=1}
seen<<h
}
!dup,|seen|
x:=csprng(32)
y:=csprng(32)
same:=0
@k:0..31{?x[k]==y[k]{same+=1}}
!same<32
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            check(f"{label} 64 draws distinct + pair differs",
                  got == ["0 64", "true"],
                  f"got={got} err={r.stderr[:200]}")
            # --- invalid n: error-as-value, fe() set, then cleared
            src = """
!csprng(0),fe()
!csprng(-1),fe()
!csprng(1048577),fe()
!csprnghex(0),fe()
!csprngb64(-100),fe()
a:=csprng(4)
!|a|,fe()==""
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            e = "csprng: n must be 1..1048576"
            want = [f"[] {e}", f"[] {e}", f"[] {e}",
                    f" {e}", f" {e}", "4 true"]
            check(f"{label} invalid n error-as-value", got == want,
                  f"got={got} err={r.stderr[:200]}")
            # --- hush: suppressed dry-run, fe() explains, resumes
            src = """
hush(true)
a:=csprng(16)
e1:=fe()
h:=csprnghex(16)
e2:=fe()
g:=csprngb64(16)
e3:=fe()
hush(false)
b:=csprng(16)
!|a|,e1
!|h|,e2
!|g|,e3
!|b|,fe()==""
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            e = "hush: csprng suppressed (dry-run)"
            want = [f"0 {e}", f"0 {e}", f"0 {e}", "16 true"]
            check(f"{label} hush suppresses + resumes", got == want,
                  f"got={got} err={r.stderr[:200]}")
            # --- type errors are compile errors, both compilers
            for bad in ('!csprng("x")', "!csprng(1,2)", "!csprng()",
                        "!csprnghex(1.5)"):
                r = run_prog(cmd, bad + "\n", td)
                check(f"{label} rejects {bad}", r.returncode != 0,
                      f"rc={r.returncode} out={r.stdout[:100]}")
            # --- stdlib helpers close the old limitation
            imp = (f'&"{ROOT}/stdlib/kpass.ksh"\n'
                   f'&"{ROOT}/stdlib/kotp.ksh"\n'
                   f'&"{ROOT}/stdlib/kjwt.ksh"\n')
            src = imp + """
!|kpassnewsalt()|
s1:=kpassnewsalt()
s2:=kpassnewsalt()
!s1==s2
enc:=kpasshashnew("correct horse",100)
!kpassverify("correct horse",enc),kpassverify("wrong",enc)
!kpassparse(enc).ok,|kpassparse(enc).salt|
sec:=kotpnewsecret()
!|sec|,kotpb32valid(sec),|kotpb32dec(sec)|
!|kotpnewsecretx(16)|,|kotpnewsecretx(64)|
!kotpverify(sec,kotptotp(sec,1700000000),1700000000)
!kotpnewsecret()==kotpnewsecret()
js:=kjwtnewsecret()
!|js|
tok:=kjwtsign("{\\"sub\\":\\"1\\"}",js)
!kjwtverify(tok,js,1700000000).ok
!kjwtverify(tok,kjwtnewsecret(),1700000000).ok
??{kotpnewsecretx(15)}:{!ex()}
??{kotpnewsecretx(65)}:{!ex()}
hush(true)
msg:=""
??{kpassnewsalt()}:{msg:=ex()}
hush(false)
!msg
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            want = ["16", "false", "true false", "true 16",
                    "32 true 20", "32 104", "true", "false",
                    "64", "true", "false",
                    "kotp: secret size must be 16..64 bytes",
                    "kotp: secret size must be 16..64 bytes",
                    "kpass: CSPRNG unavailable: "
                    "hush: csprng suppressed (dry-run)"]
            check(f"{label} stdlib helpers kpass/kotp/kjwt",
                  got == want, f"got={got} err={r.stderr[:300]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v849.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v849 example",
              "salt bytes: 16" in r.stdout
              and "verify ok: true" in r.stdout
              and "totp verify: true" in r.stdout
              and "jwt verify: true" in r.stdout,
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
