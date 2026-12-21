#!/usr/bin/env python3
"""v7.7 tests: own regex engine (Windows path, forced on Linux via
KSHANA_OWN_REGEX) matches POSIX regcomp output on a corpus program,
arena chunk cache + debug registry compaction, kbpow negative throws,
LSP initialize version.
Python compiler aur (KSHANA_BIN set ho to) self binary."""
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


def run(cmd, args, cwd=None, timeout=180, env=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    return subprocess.run(cmd + args, capture_output=True, text=True,
                          cwd=cwd, timeout=timeout, env=e)


REGEX_PROG = r'''
!rxm("hello","h.llo"),rxf("abc123def","[0-9]+"),rxr("hello world hello","hello","[&]")
!rxf("foobar","foo|foobar"),rxf("foobar","foobar|foo"),rxm("ababab","(ab)+")
!rxm("aab","a{2}b"),rxm("aaab","a{2,3}b"),rxm("ab","a{2,3}b"),rxm("color","colou?r")
!rxm("a\nb","^b"),rxm("a\nb","a$"),rxm("\n","."),rxf("key=value","[^=]*")
!rxm("xyz","[[:alpha:]]+"),rxm("a1","[[:digit:]]"),rxm("  hi","[[:space:]]+")
!rxm("a.c","a\\.c"),rxm("a*c","a\\*c"),rxm("","a*"),rxr("abc","x*","-")
!rxm("a word b","\\bword\\b"),rxm("hi_1","\\w+"),rxm("a b","\\s"),rxm("!","\\W")
!rxm("2026-12-20","[0-9]{4}-[0-9]{2}-[0-9]{2}"),rxf("<tag>","<[^>]*>")
!rxm("abc","("),fe()!=""
!rxm("abc","*a"),fe()!=""
!rxm("a)","a)"),rxm("aaa","a**"),rxm("ab","(a|)b"),rxm("","()")
!rxr("a1b22c333","[0-9]+","#"),rxr("abc","b","\\&")
'''

ARENA_PROG = r'''
base:=memstat()
@i:0..29{
m:=memmark()
s:=""
@j:0..199{s+="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"}
memreset(m)
}
!jnum(memstat(),"resets")>=30
!jnum(memstat(),"live_bytes")-jnum(base,"live_bytes")<65536
!memcheck()
'''

BIG_PROG = '&"STDLIB/kbig.ksh"\n!kbpow("2",64)\n??{!kbpow("2",-1)}:{!"caught",ex()}\n'


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    with tempfile.TemporaryDirectory() as td:
        wrapper = Path(td) / "cc-ownrx"
        wrapper.write_text("#!/bin/sh\nexec gcc -DKSHANA_OWN_REGEX \"$@\"\n")
        wrapper.chmod(0o755)
        for label, cmd in cmds:
            f = Path(td) / "rx.ksh"
            f.write_text(REGEX_PROG)
            posix = run(cmd, ["run", str(f)], cwd=td,
                        env={"KSHANA_CACHE_DIR": str(Path(td) / "c1")})
            own = run(cmd, ["run", str(f)], cwd=td,
                      env={"CC": str(wrapper),
                           "KSHANA_CACHE_DIR": str(Path(td) / "c2")})
            check(f"{label} own regex == POSIX output",
                  posix.returncode == 0 and own.returncode == 0
                  and posix.stdout == own.stdout and "foobar" in own.stdout,
                  f"posix rc={posix.returncode} own rc={own.returncode}\n"
                  f"posix={posix.stdout!r} own={own.stdout!r} "
                  f"err={own.stderr[:200]}")
            f = Path(td) / "mem.ksh"
            f.write_text(ARENA_PROG)
            r = run(cmd, ["run", str(f)], cwd=td,
                    env={"KSHANA_MEM_DEBUG": "1"})
            lines = r.stdout.strip().splitlines()
            mc = json.loads(lines[-1]) if lines else {}
            check(f"{label} arena cache reset loop + registry compaction",
                  r.returncode == 0 and lines[:2] == ["true", "true"]
                  and mc.get("violations") == 0
                  and mc.get("registered", 10**9) < 1000,
                  f"rc={r.returncode} out={r.stdout!r} err={r.stderr[:200]}")
            f = Path(td) / "big.ksh"
            f.write_text(BIG_PROG.replace("STDLIB", os.path.relpath(ROOT / "stdlib", td)))
            r = run(cmd, ["run", str(f)], cwd=td)
            check(f"{label} kbpow negative exponent throws",
                  "18446744073709551616" in r.stdout
                  and "caught kbpow: negative exponent" in r.stdout,
                  f"rc={r.returncode} out={r.stdout!r} err={r.stderr[:200]}")
            # LSP initialize version
            msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                              "method": "initialize", "params": {}})
            inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
            r = subprocess.run(cmd + ["lsp"], input=inp,
                               capture_output=True, text=True, timeout=60)
            check(f"{label} lsp initialize v8.37.0",
                  '"version":"8.37.0"' in r.stdout.replace(" ", ""),
                  f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
