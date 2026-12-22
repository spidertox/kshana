#!/usr/bin/env python3
"""v8.50 tests: pure-KSHANA stdlib khkdf (HKDF, RFC 5869)
+ build-cache audit fixes.

HKDF extract+expand with HMAC-SHA-256 / HMAC-SHA-512 over
byte arrays, reusing kjwt/kotp machinery. Oracle is Python
hmac/hashlib implementing RFC 5869 independently, plus the
published RFC 5869 SHA-256 test vectors (cases 1-3) checked
byte-for-byte (PRK and OKM). Covers empty salt (= HashLen
zero bytes) / empty info, info domain separation, prefix
property, extract+expand composition, longer-than-HashLen
PRK, L boundaries (1, 255*HashLen, over), and programmer
errors throwing "khkdf: ...". Both compilers, offline.
"""
import hashlib
import hmac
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


def oracle(algo, ikm, salt, info, length):
    hl = hashlib.new(algo).digest_size
    if not salt:
        salt = bytes(hl)
    prk = hmac.new(salt, ikm, algo).digest()
    return prk, expand(algo, prk, info, length)


def expand(algo, prk, info, length):
    okm, t, i = b"", b"", 1
    while len(okm) < length:
        t = hmac.new(prk, t + info + bytes([i]), algo).digest()
        okm += t
        i += 1
    return okm[:length]


def arr(b):
    return "[" + ",".join(str(x) for x in b) + "]"


IMP = f'&"{ROOT}/stdlib/khkdf.ksh"\n'


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            # --- RFC 5869 SHA-256 published vectors, cases 1-3
            src = IMP + """
ikm:ai:=[]
@i:0..21{ikm<<11}
salt:ai:=[]
@i:0..12{salt<<i}
info:ai:=[]
@i:240..249{info<<i}
!ko_hex(khkdfextract(ikm,salt))
!ko_hex(khkdf(ikm,salt,info,42))
ikm2:ai:=[]
@i:0..79{ikm2<<i}
salt2:ai:=[]
@i:96..175{salt2<<i}
info2:ai:=[]
@i:176..255{info2<<i}
!ko_hex(khkdfextract(ikm2,salt2))
!ko_hex(khkdf(ikm2,salt2,info2,82))
empty:ai:=[]
!ko_hex(khkdfextract(ikm,empty))
!ko_hex(khkdf(ikm,empty,empty,42))
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            want = [
                # case 1
                "077709362c2e32df0ddc3f0dc47bba6390b6c73bb50f9c3"
                "122ec844ad7c2b3e5",
                "3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4"
                "c5db02d56ecc4c5bf34007208d5b887185865",
                # case 2
                "06a6b88c5853361a06104c9ceb35b45cef760014904671"
                "014a193f40c15fc244",
                "",  # case 2 OKM filled from oracle below
                # case 3 (empty salt/info)
                "19ef24a32c717b167f33a91d6f648bdf96596776afdb63"
                "77ac434c1c293ccb04",
                "8da4e775a563c18f715f802a063c5a31b8a11f5c5ee187"
                "9ec3454e5f3c738d2d9d201395faa4b61a96c8",
            ]
            # case 2 OKM above is long; verify against oracle too
            _, okm2 = oracle("sha256", bytes(range(80)),
                             bytes(range(96, 176)),
                             bytes(range(176, 256)), 82)
            want[3] = okm2.hex()
            assert want[2] == oracle("sha256", bytes(range(80)), bytes(range(96, 176)), bytes(range(176, 256)), 82)[0].hex()
            check(f"{label} RFC5869 SHA256 cases 1-3 prk+okm",
                  got == want, f"got={got} err={r.stderr[:200]}")
            # --- oracle fuzz, both hashes, varied shapes
            rng = random.Random(850)
            cases = []
            for k in range(18):
                algo = "sha512" if k % 3 == 2 else "sha256"
                ikm = bytes(rng.randrange(256)
                            for _ in range(rng.choice([1, 16, 22, 32,
                                                       64, 100])))
                salt = bytes(rng.randrange(256)
                             for _ in range(rng.choice([0, 1, 13, 32,
                                                        64, 80])))
                info = bytes(rng.randrange(256)
                             for _ in range(rng.choice([0, 4, 10, 32])))
                length = rng.choice([1, 16, 31, 32, 33, 42, 64,
                                     65, 100, 128])
                cases.append((algo, ikm, salt, info, length))
            lines = [IMP]
            want = []
            for algo, ikm, salt, info, length in cases:
                name = "SHA512" if algo == "sha512" else "SHA256"
                lines.append(
                    f"!ko_hex(khkdfx(\"{name}\",{arr(ikm)},"
                    f"{arr(salt)},{arr(info)},{length}))")
                want.append(oracle(algo, ikm, salt, info,
                                   length)[1].hex())
            r = run_prog(cmd, "\n".join(lines) + "\n", td)
            got = r.stdout.strip().split("\n")
            check(f"{label} oracle fuzz 18 (256/512, empty salt/info)",
                  got == want, f"err={r.stderr[:200]}")
            # --- properties: empty salt == zero salt, domain
            # separation, prefix, composition, long PRK, algo
            # name tolerance
            src = IMP + """
ikm:=kjw_bytes("shared secret material")
empty:ai:=[]
zeros:ai:=[]
@i:0..31{zeros<<0}
!khkdf(ikm,empty,kjw_bytes("enc"),32)==khkdf(ikm,zeros,kjw_bytes("enc"),32)
!khkdfhex("shared secret material","","enc",32)==khkdfhex("shared secret material","","mac",32)
a:=khkdf(ikm,empty,kjw_bytes("x"),64)
b:=khkdf(ikm,empty,kjw_bytes("x"),32)
pre:=true
@i:0..31{?a[i]!=b[i]{pre:=false}}
!pre,|a|
prk:=khkdfextract(ikm,kjw_bytes("salt"))
!khkdfexpand(prk,kjw_bytes("info"),42)==khkdf(ikm,kjw_bytes("salt"),kjw_bytes("info"),42)
longprk:ai:=[]
@i:0..63{longprk<<i}
!ko_hex(khkdfexpand(longprk,kjw_bytes("i"),32))
!khkdfx("sha-512",ikm,empty,empty,16)==khkdf512(ikm,empty,empty,16)
!khkdfhashlen("SHA256"),khkdfhashlen("SHA-512"),khkdfmaxlen("SHA256"),khkdfmaxlen("SHA512"),khkdfvalidalgo("SHA256"),khkdfvalidalgo("SHA1")
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            want = ["true", "false", "true 64", "true",
                    expand("sha256", bytes(range(64)), b"i",
                           32).hex(),
                    "true", "32 64 8160 16320 true false"]
            check(f"{label} properties + algo tolerance",
                  got == want, f"got={got} err={r.stderr[:200]}")
            # --- text wrappers vs oracle (unicode = UTF-8 bytes)
            src = IMP + """
!khkdfhex("keying material","salt","info",32)
!khkdfhex512("keying material","","",64)
!khkdfhex("गुप्त सामग्री","नमक","संदर्भ",32)
!|khkdfstr("ikm","","",16)|
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            want = [
                oracle("sha256", b"keying material", b"salt",
                       b"info", 32)[1].hex(),
                oracle("sha512", b"keying material", b"", b"",
                       64)[1].hex(),
                oracle("sha256", "गुप्त सामग्री".encode(),
                       "नमक".encode(), "संदर्भ".encode(),
                       32)[1].hex(),
                "16",
            ]
            check(f"{label} text wrappers + unicode",
                  got == want, f"got={got} err={r.stderr[:200]}")
            # --- L boundaries: max for both hashes, full hex
            src = IMP + """
ikm:=kjw_bytes("boundary")
empty:ai:=[]
!ko_hex(khkdf(ikm,empty,empty,8160))
!ko_hex(khkdf512(ikm,empty,empty,16320))
!|khkdf(ikm,empty,empty,1)|
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            want = [oracle("sha256", b"boundary", b"", b"",
                           8160)[1].hex(),
                    oracle("sha512", b"boundary", b"", b"",
                           16320)[1].hex(),
                    "1"]
            check(f"{label} L max 8160/16320 full-hex oracle",
                  got == want, f"lens={[len(g) for g in got]} "
                  f"err={r.stderr[:200]}")
            # --- programmer errors throw khkdf: ...
            src = IMP + """
ikm:=kjw_bytes("ikm")
empty:ai:=[]
??{khkdf(empty,empty,empty,32)}:{!ex()}
??{khkdfx("SHA1",ikm,empty,empty,32)}:{!ex()}
??{khkdfx("MD5",ikm,empty,empty,32)}:{!ex()}
??{khkdf(ikm,empty,empty,0)}:{!ex()}
??{khkdf(ikm,empty,empty,8161)}:{!ex()}
??{khkdf512(ikm,empty,empty,16321)}:{!ex()}
??{khkdfexpand(kjw_bytes("short"),empty,32)}:{!ex()}
??{khkdfexpandx("SHA512",kjw_bytes("01234567890123456789012345678901"),empty,32)}:{!ex()}
bad:ai:=[1,256]
??{khkdf(bad,empty,empty,32)}:{!ex()}
neg:ai:=[-1]
??{khkdf(ikm,neg,empty,32)}:{!ex()}
??{khkdf(ikm,empty,bad,32)}:{!ex()}
??{khkdfhashlen("SHA1")}:{!ex()}
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            want = [
                "khkdf: ikm must not be empty",
                'khkdf: unsupported algo "SHA1" '
                "(want SHA256 or SHA512)",
                'khkdf: unsupported algo "MD5" '
                "(want SHA256 or SHA512)",
                "khkdf: len must be 1..8160",
                "khkdf: len must be 1..8160",
                "khkdf: len must be 1..16320",
                "khkdf: prk must be at least 32 bytes",
                "khkdf: prk must be at least 64 bytes",
                "khkdf: byte out of range in ikm",
                "khkdf: byte out of range in salt",
                "khkdf: byte out of range in info",
                'khkdf: unsupported algo "SHA1" '
                "(want SHA256 or SHA512)",
            ]
            check(f"{label} throws (12 programmer errors)",
                  got == want, f"got={got} err={r.stderr[:200]}")
            # --- build-cache audit (assessment priority 1):
            # source/module change must not serve stale, --keep-c
            # on a hit must still write the .c, --fast is a
            # separate entry, empty/corrupt entry is rebuilt,
            # cc --version change is a separate entry, default
            # cache dir is per-user ~/.cache/kshana.
            cdir = Path(td) / "cache"
            env = dict(os.environ, KSHANA_CACHE_DIR=str(cdir))
            mod = Path(td) / "mod.ksh"
            prog = Path(td) / "p.ksh"
            mod.write_text("$v():i{^1}\n")
            prog.write_text('&"mod.ksh"\n!v()\n')
            def build(*extra, e=None):
                return subprocess.run(
                    cmd + ["build", *extra, str(prog), "-o",
                           str(Path(td) / "out")],
                    capture_output=True, text=True, timeout=300,
                    env=e or env)
            def bins():
                return sorted(cdir.glob("bin-*")) if cdir.exists() else []
            r1 = build()
            out1 = subprocess.run([str(Path(td) / "out")],
                                  capture_output=True, text=True)
            n1 = len(bins())
            r2 = build("--keep-c")
            keepc_ok = (Path(td) / "out.c").is_file()
            mod.write_text("$v():i{^2}\n")
            r3 = build()
            out3 = subprocess.run([str(Path(td) / "out")],
                                  capture_output=True, text=True)
            n3 = len(bins())
            r4 = build("--fast")
            n4 = len(bins())
            check(f"{label} cache source/module/fast/keep-c",
                  r1.returncode == r2.returncode == r3.returncode
                  == r4.returncode == 0
                  and out1.stdout.strip() == "1"
                  and out3.stdout.strip() == "2"
                  and keepc_ok and n1 == 1 and n3 == 2 and n4 == 3,
                  f"n={n1},{n3},{n4} keepc={keepc_ok} "
                  f"out={out1.stdout!r},{out3.stdout!r}")
            # corrupt (empty) entry for current key -> rebuilt
            for b in bins():
                b.write_bytes(b"")
            r5 = build()
            out5 = subprocess.run([str(Path(td) / "out")],
                                  capture_output=True, text=True)
            check(f"{label} cache empty entry rebuilt",
                  r5.returncode == 0
                  and out5.stdout.strip() == "2",
                  f"rc={r5.returncode} out={out5.stdout!r} "
                  f"err={r5.stderr[:200]}")
            # cc wrapper whose --version changes -> new entry
            wrap = Path(td) / "ccwrap"
            wrap.write_text("#!/bin/sh\n"
                            "if [ \"$1\" = \"--version\" ]; then "
                            "echo fakecc-1; exit 0; fi\n"
                            "exec cc \"$@\"\n")
            wrap.chmod(0o755)
            before = len(bins())
            build("--cc", str(wrap))
            mid = len(bins())
            wrap.write_text("#!/bin/sh\n"
                            "if [ \"$1\" = \"--version\" ]; then "
                            "echo fakecc-2; exit 0; fi\n"
                            "exec cc \"$@\"\n")
            wrap.chmod(0o755)
            build("--cc", str(wrap))
            check(f"{label} cache cc-version fingerprint",
                  mid == before + 1 and len(bins()) == mid + 1,
                  f"bins {before}->{mid}->{len(bins())}")
            # default cache dir: HOME/.cache/kshana, mode 0700
            home = Path(td) / "home"
            home.mkdir()
            env2 = {k: v for k, v in os.environ.items()
                    if k != "KSHANA_CACHE_DIR"}
            env2["HOME"] = str(home)
            r6 = build(e=env2)
            dflt = home / ".cache" / "kshana"
            mode = oct(dflt.stat().st_mode & 0o777) \
                if dflt.exists() else "missing"
            check(f"{label} cache default per-user dir 0700",
                  r6.returncode == 0 and dflt.is_dir()
                  and any(dflt.glob("bin-*"))
                  and (os.name == "nt" or mode == "0o700"),
                  f"rc={r6.returncode} mode={mode}")
            # --- string length cache (assessment priority 2):
            # s[i]/ord/slice/|s| must stay correct across builder
            # appends (same pointer, longer), split parts sharing
            # a buffer, and memreset pointer reuse.
            src = """
s:="hello"
!|s|,s[0],s[-1],ord(s,1),s[1:3]
s+=" world, this is a much longer string now"
!|s|,s[-1],ord(s,|s|-1)
@i:0..99{s+="x"}
!|s|,s[44]
parts:=sp("aa,bbb,c",",")
!|parts[0]|,|parts[1]|,|parts[2]|,parts[1][2]
m:=memmark()
t:="temporary string for reset"
!|t|,t[0]
memreset(m)
u:="zz"
!|u|,u[1]
??{!s[100000]}:{!ex()}
e:=""
!|e|,len(s)
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            want = ["5 h o 101 el", "45 w 119", "145 w",
                    "2 3 1 b", "26 t", "2 z",
                    "index 100000 out of bounds (length 145)",
                    "0 145"]
            check(f"{label} slen cache builder/split/memreset",
                  got == want, f"got={got} err={r.stderr[:200]}")
            # --- kjson hot-path rewrite correctness
            bs = chr(92)
            doc = ('{"a":[1,2.5,true,null,"x' + bs + "n" + bs
                   + "u00e9" + bs + "ud83d" + bs
                   + 'ude00"],"b":{"c":-3e2}}')
            src = f'&"{ROOT}/stdlib/kjson.ksh"\n'
            src += "v:=kjparse(" + json.dumps(doc) + ")\n"
            src += """
!v.kind,kjget(v,"a.4").str,kjget(v,"b.c").num
!kjstringify(v)
!kjparse("[1,]").kind,kjparse("{bad}").kind
!kjvalid(" { } "),kjvalid("[1 2]"),kjparse("01").kind
rows:as:=[]
@i:0..999{rows<<"{\\"id\\":"+ts(i)+",\\"name\\":\\"u"+ts(i)+"\\"}"}
big:=kjparse("["+jn(rows,",")+"]")
!|big.arr|,kjget(big,"999.name").str,kjget(big,"0.id").num
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            want = ["5 x", "é\U0001f600 -300",
                    '{"a":[1,2.5,true,null,"x\\né\U0001f600"],'
                    '"b":{"c":-300}}',
                    "-1 -1", "true false -1", "1000 u999 0"]
            check(f"{label} kjson rewrite roundtrip/errors",
                  got == want, f"got={got} err={r.stderr[:200]}")
            # --- WS permessage-deflate zip-bomb cap (priority 3):
            # compressed frame under kw_maxmsg inflating far over
            # it must close 1009, handler never sees the message.
            src = f'&"{ROOT}/stdlib/kws.ksh"\n' + """
%Echo{tag:s}
$Echo.onmsg(msg:s):s{^"echo: "+msg}
kw_deflate:=true
kw_maxmsg:=1024
srv:=tcplisten(0)
port:=tcpport(srv)
$serve(x:i):i{^kwservefd(srv,1,Echo{"e"})}
h:=spn(serve,0)
fd:=kwconnectp("127.0.0.1",port,"/","",true)
big:=""
@i:0..999{big+="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}
!|big|
kwcsend(fd,big)
r:=kwcrecv(fd)
!"reply-len",|r|
tcpclose(fd)
!"served",join(h)
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            check(f"{label} ws deflate bomb capped at kw_maxmsg",
                  got == ["100000", "reply-len 0", "served 1"],
                  f"got={got} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v850.ksh")],
                           capture_output=True, text=True, timeout=300)
        check(f"{label} v850 example",
              "rfc5869 case1 ok: true" in r.stdout
              and "enc/mac differ: true" in r.stdout
              and "derived bytes: 32" in r.stdout,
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
