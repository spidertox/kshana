#!/usr/bin/env python3
"""v8.48 tests: pure-KSHANA kpass (PBKDF2-HMAC-SHA256).

Oracle: Python hashlib.pbkdf2_hmac (independent of the
KSHANA implementation, which reuses kjwt's byte-array
SHA-256/HMAC plus HMAC-midstate + byte-XOR-table fast
path). Covers: published PBKDF2-HMAC-SHA256 vectors
(c=1/2/4096, long password/salt dkLen=40), oracle fuzz
(unicode / >64-byte / 0x36-0x5c-filled passwords, NUL
salt bytes, dkLen 16..64 multi-block), PHC-style encoded
format exact shape + parse round-trip, verify matrix
(tampered salt/hash/iters, ~20 malformed records, DoS
iteration cap, never throws), needs-rehash, strict
no-padding base64, calibration helper + measure floor,
programmer-error throws. Both compilers.
"""
import base64
import hashlib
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


def b64(b):
    return base64.b64encode(b).decode().rstrip("=")


def kstr(s):
    return ('"' + s.replace("\\", "\\\\").replace('"', '\\"')
            .replace("\n", "\\n").replace("\t", "\\t") + '"')


def karr(b):
    return "[" + ",".join(str(x) for x in b) + "]"


def run_prog(cmd, src, td):
    prog = Path(td) / "t.ksh"
    prog.write_text(src, encoding="utf-8")
    return subprocess.run(cmd + ["run", str(prog)], capture_output=True,
                          text=True, timeout=300)


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    imp = f'&"{ROOT}/stdlib/kpass.ksh"\n'
    # Published PBKDF2-HMAC-SHA256 vectors (RFC 7914 s11 /
    # draft-josefsson-scrypt-kdf); oracle must reproduce them.
    vectors = [
        (b"password", b"salt", 1, 32,
         "120fb6cffcf8b32c43e7225256c4f837a86548c92ccc35480805987cb70be17b"),
        (b"password", b"salt", 2, 32,
         "ae4d0c95af6b46d32d0adff928f06dd02a303f8ef3c251dfd6e2d85a95474c43"),
        (b"password", b"salt", 4096, 32,
         "c5e478d59288c841aa530db6845c4c8d962893a001ce4e11a4963873aa98134a"),
        (b"passwordPASSWORDpassword",
         b"saltSALTsaltSALTsaltSALTsaltSALTsalt", 4096, 40,
         "348c89dbcbd32b2f32d814b8116e84cf2b17347ebc1800181c4e2a1"
         "fb8dd53e1c635518c7dac47e9"),
    ]
    for pw, salt, c, dk, hexwant in vectors:
        got = hashlib.pbkdf2_hmac("sha256", pw, salt, c, dk).hex()
        assert got == hexwant, (pw, c, got)
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            # --- published vectors via raw derive
            lines = [imp]
            for pw, salt, c, dk, _ in vectors:
                lines.append(
                    f"!kpassb64enc(kpassderive({kstr(pw.decode())},"
                    f"{karr(salt)},{c},{dk}))")
            r = run_prog(cmd, "\n".join(lines), td)
            got = r.stdout.split()
            want = [b64(bytes.fromhex(v[4])) for v in vectors]
            check(f"{label} published PBKDF2 vectors (c=1/2/4096, dk40)",
                  got == want, f"got={got} err={r.stderr[:200]}")
            # --- oracle fuzz
            rng = random.Random(848)
            cases = []
            # hostile passwords: ipad/opad bytes, >block, unicode
            cases.append(("6" * 64, bytes(range(16)), 50, 32))
            cases.append(("\\" * 65, b"\x00" * 16, 50, 32))
            cases.append(("p" * 200, bytes(rng.randrange(256)
                                           for _ in range(64)), 30, 64))
            cases.append(("पासवर्ड-🔑", bytes(range(32)), 40, 32))
            for _ in range(20):
                pw = "".join(rng.choice("abcXYZ019 !@#$%^&*")
                             for _ in range(rng.choice([1, 8, 20, 70])))
                salt = bytes(rng.randrange(256)
                             for _ in range(rng.choice([8, 16, 24, 32])))
                cases.append((pw, salt, rng.choice([1, 2, 7, 100, 300]),
                              rng.choice([16, 20, 32, 40, 64])))
            lines = [imp] + [
                f"!kpassb64enc(kpassderive({kstr(pw)},{karr(salt)},"
                f"{c},{dk}))" for pw, salt, c, dk in cases]
            r = run_prog(cmd, "\n".join(lines), td)
            got = r.stdout.split()
            want = [b64(hashlib.pbkdf2_hmac("sha256", pw.encode(),
                                            salt, c, dk))
                    for pw, salt, c, dk in cases]
            check(f"{label} oracle fuzz {len(cases)} derive cases",
                  got == want, f"got={got} want={want} err={r.stderr[:200]}")
            # --- encoded format exact + parse round-trip
            salt = b"0123456789abcdef"
            dk = hashlib.pbkdf2_hmac(
                "sha256", b"correct horse battery staple", salt, 1000, 32)
            enc = f"$pbkdf2-sha256$i=1000${b64(salt)}${b64(dk)}"
            src = imp + f"""
e:=kpasshash("correct horse battery staple",{karr(salt)},1000)
!e
rec:=kpassparse(e)
!rec.ok,rec.iters,rec.salt,rec.hash,rec.err
!kpassverify("correct horse battery staple",e)
!kpassverify("correct horse battery staple ",e)
!kpasshashx("pw",{karr(salt)},10,16)
!kpassverify("pw",kpasshashx("pw",{karr(salt)},10,16))
!kpassverify("pw",kpasshashx("pw",{karr(salt)},10,64))
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            dk16 = hashlib.pbkdf2_hmac("sha256", b"pw", salt, 10, 16)
            want = [enc,
                    f"true 1000 [{', '.join(str(x) for x in salt)}] "
                    f"[{', '.join(str(x) for x in dk)}] ",
                    "true", "false",
                    f"$pbkdf2-sha256$i=10${b64(salt)}${b64(dk16)}",
                    "true", "true"]
            check(f"{label} encoded format/parse/verify round-trip",
                  got == want, f"got={got} want={want} err={r.stderr[:200]}")
            # --- verify matrix: tampered + malformed, never throws
            good = enc
            parts = good.split("$")
            tampered_hash = "$".join(
                parts[:4] + [("A" if parts[4][0] != "A" else "B")
                             + parts[4][1:]])
            tampered_salt = "$".join(
                parts[:3] + [("A" if parts[3][0] != "A" else "B")
                             + parts[3][1:], parts[4]])
            malformed = [
                "", "hunter2", good[1:], good + "$extra",
                good.replace("pbkdf2-sha256", "pbkdf2-sha512"),
                good.replace("pbkdf2-sha256", "argon2id"),
                good.replace("i=1000", "i=0"),
                good.replace("i=1000", "i=01000"),
                good.replace("i=1000", "i=5000001"),
                good.replace("i=1000", "i=999999999999"),
                good.replace("i=1000", "i=abc"),
                good.replace("i=1000", "i=-5"),
                good.replace("i=1000", "i="),
                good.replace("i=1000", "1000"),
                good.replace(parts[3], parts[3] + "="),
                good.replace(parts[3], parts[3][:4] + "-" + parts[3][5:]),
                good.replace(parts[3], "AB"),          # non-canonical
                good.replace(parts[3], b64(b"short")),  # salt < 8
                good.replace(parts[4], b64(b"tinyhash1234")),  # hash < 16
                good.replace(parts[4], ""),
                "$pbkdf2-sha256$i=1000$" + parts[3],
            ]
            cases = [(f'kpassverify("correct horse battery staple",'
                      f'{kstr(tampered_hash)})', "false"),
                     (f'kpassverify("correct horse battery staple",'
                      f'{kstr(tampered_salt)})', "false"),
                     (f'kpassverify("correct horse battery staple",'
                      f'{kstr(good.replace("i=1000", "i=1001"))})', "false"),
                     (f'kpassverify("",{kstr(good)})', "false"),
                     (f'kpassverify("wrong",{kstr(good)})', "false")]
            cases += [(f'kpassverify("correct horse battery staple",'
                       f'{kstr(m)})', "false") for m in malformed]
            # needs-rehash: malformed / low iters / odd dklen
            cases += [
                (f"kpassneedsrehash({kstr(good)},1000)", "false"),
                (f"kpassneedsrehash({kstr(good)},1001)", "true"),
                (f"kpassneedsrehash({kstr(good)},1)", "false"),
                (f"kpassneedsrehash({kstr(malformed[4])},1)", "true"),
                (f"kpassneedsrehash(kpasshashx(\"pw\",{karr(salt)},"
                 f"5000,16),1000)", "true"),
                (f"kpassparse({kstr(malformed[8])}).ok", "false"),
            ]
            lines = [imp] + [f"!{e}" for e, _ in cases]
            r = run_prog(cmd, "\n".join(lines), td)
            got = r.stdout.strip().split("\n")
            want = [w for _, w in cases]
            check(f"{label} verify tamper/malformed/needs-rehash "
                  f"{len(cases)} cases",
                  got == want, f"got={got} want={want} err={r.stderr[:200]}")
            # --- base64 strict vectors
            vec = [b"f", b"fo", b"foo", b"foob", b"fooba", b"foobar",
                   bytes(range(32)), b"\x00\xff\x00\x01", b"\xfb\xff"]
            lines = [imp]
            for b in vec:
                lines.append(f"!kpassb64enc({karr(b)})")
                lines.append(f"!kpassb64dec({kstr(b64(b))})")
            for bad in ["", "A", "AB", "Zg==", "Zg=", "Zm9v Yg",
                        "Zm9v\n", "-_8", "Zm9v!"]:
                lines.append(f"!kpassb64valid({kstr(bad)})")
            lines.append(f"!kpassb64valid({kstr(b64(b'foobar'))})")
            r = run_prog(cmd, "\n".join(lines), td)
            got = r.stdout.strip().split("\n")
            want = []
            for b in vec:
                want.append(b64(b))
                want.append("[" + ", ".join(str(x) for x in b) + "]")
            want += ["false"] * 9 + ["true"]
            check(f"{label} base64 vectors/strict-invalid",
                  got == want, f"got={got} want={want} err={r.stderr[:200]}")
            # --- calibration pure + measure floor + throws
            src = imp + f"""
!kpasscalibrate(100,50.0,250.0)
!kpasscalibrate(100,50.0,1.0)
!kpasscalibrate(100000,1.0,100000.0)
!kpasscalibrate(3,1000.0,1.0)
!kpassowaspiters(),kpassmaxiters()
m:=kpassmeasure(250)
!m>=1000&&m<=100000
!kpassmeasure(1)>=1000
??{{kpasshash("",{karr(salt)},100)}}:{{!ex()}}
??{{kpasshash("pw",[1,2,3],100)}}:{{!ex()}}
??{{kpasshash("pw",[0,1,2,3,4,5,6,256],100)}}:{{!ex()}}
??{{kpasshash("pw",{karr(salt)},0)}}:{{!ex()}}
??{{kpasshash("pw",{karr(salt)},5000001)}}:{{!ex()}}
??{{kpasshashx("pw",{karr(salt)},100,15)}}:{{!ex()}}
??{{kpassderive("pw",{karr(salt)},100,65)}}:{{!ex()}}
??{{kpassb64dec("AB")}}:{{!ex()}}
??{{kpasscalibrate(0,50.0,250.0)}}:{{!ex()}}
??{{kpasscalibrate(100,0.0,250.0)}}:{{!ex()}}
??{{kpassmeasure(0)}}:{{!ex()}}
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            want = ["500", "2", "5000000", "1", "600000 5000000",
                    "true", "true",
                    "kpass: empty password",
                    "kpass: salt must be 8..64 bytes (16+ recommended, "
                    "from a CSPRNG)",
                    "kpass: salt bytes must be 0..255",
                    "kpass: iters must be 1..5000000",
                    "kpass: iters must be 1..5000000",
                    "kpass: dklen must be 16..64",
                    "kpass: dklen must be 1..64",
                    "kpass: invalid base64",
                    "kpass: sampleiters must be >= 1",
                    "kpass: elapsedms/targetms must be > 0",
                    "kpass: targetms must be >= 1"]
            check(f"{label} calibrate/measure/throws",
                  got == want, f"got={got} want={want} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v848.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v848 example",
              "verify ok: true" in r.stdout
              and "wrong password: false" in r.stdout
              and "$pbkdf2-sha256$i=1000$" in r.stdout,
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
