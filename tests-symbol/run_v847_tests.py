#!/usr/bin/env python3
"""v8.47 tests: pure-KSHANA kotp (HOTP/TOTP, RFC 4226/6238).

Oracle: Python hashlib/hmac/base64 (independent of the KSHANA
implementation, which does SHA-1/SHA-512 arithmetically over
byte arrays -- SHA-512 as hi/lo 32-bit pairs -- and reuses
kjwt's pure-KSHANA SHA-256). Covers: RFC 4226 Appendix D,
RFC 6238 Appendix B (all 6 times x SHA1/SHA256/SHA512),
SHA-1/SHA-512 padding boundaries, RFC 4648 base32 vectors +
secret normalization (lowercase/spaces/hyphens/no padding),
windowed verify + matched-step/counter resync, malformed
codes, otpauth:// URLs, programmer-error throws vs
verify-never-throws. Both compilers.
"""
import base64
import hashlib
import hmac as hmac_mod
import json
import os
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = [sys.executable, str(ROOT / "bootstrap" / "compiler.py")]
BIN = os.environ.get("KSHANA_BIN", "")
passed = failed = 0
NOW = 1767225600  # 2026-01-01T00:00:00Z
ALGOS = {"SHA1": hashlib.sha1, "SHA256": hashlib.sha256,
         "SHA512": hashlib.sha512}


def check(name, cond, detail=""):
    global passed, failed
    print(f"{'PASS' if cond else 'FAIL'} {name}"
          + (f" {detail}" if not cond else ""))
    passed, failed = passed + bool(cond), failed + (not cond)


def b32(b):
    return base64.b32encode(b).decode()


def pycode(secret_bytes, counter, digits, algo):
    d = hmac_mod.new(secret_bytes, struct.pack(">Q", counter),
                     ALGOS[algo]).digest()
    o = d[-1] & 0x0F
    v = struct.unpack(">I", d[o:o + 4])[0] & 0x7FFFFFFF
    return str(v % 10 ** digits).zfill(digits)


def kstr(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def run_prog(cmd, src, td):
    prog = Path(td) / "t.ksh"
    prog.write_text(src, encoding="utf-8")
    return subprocess.run(cmd + ["run", str(prog)], capture_output=True,
                          text=True, timeout=300)


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    imp = f'&"{ROOT}/stdlib/kotp.ksh"\n'
    # RFC 6238 Appendix B seeds + published 8-digit values
    seeds = {"SHA1": b"12345678901234567890",
             "SHA256": b"12345678901234567890123456789012",
             "SHA512": b"1234567890123456789012345678901234567890"
                       b"123456789012345678901234"}
    times = [59, 1111111109, 1111111111, 1234567890, 2000000000,
             20000000000]
    rfc6238 = {
        "SHA1": "94287082 07081804 14050471 89005924 69279037 65353130",
        "SHA256": "46119246 68084774 67062674 91819424 90698825 77737706",
        "SHA512": "90693936 25091201 99943326 93441116 38618901 47863826",
    }
    for algo in ALGOS:  # oracle sanity: hashlib reproduces the RFC
        got = " ".join(pycode(seeds[algo], t // 30, 8, algo)
                       for t in times)
        assert got == rfc6238[algo], (algo, got)
    rfc4226 = ("755224 287082 359152 969429 338314 254676 "
               "287922 162583 399871 520489")
    assert " ".join(pycode(seeds["SHA1"], i, 6, "SHA1")
                    for i in range(10)) == rfc4226
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            # --- SHA-1 / SHA-512 vs hashlib, padding boundaries
            msgs = ["", "abc", "a" * 55, "a" * 56, "a" * 64,
                    "a" * 65, "a" * 111, "a" * 112, "a" * 119,
                    "a" * 120, "a" * 127, "a" * 128, "a" * 129,
                    "x" * 1000]
            lines = [imp] + [f"!kotpsha1hex({kstr(m)})" for m in msgs]
            lines += [f"!kotpsha512hex({kstr(m)})" for m in msgs]
            lines.append('!kotpsha1hex("abc")==sha1("abc")')
            r = run_prog(cmd, "\n".join(lines), td)
            got = r.stdout.split()
            want = [hashlib.sha1(m.encode()).hexdigest() for m in msgs]
            want += [hashlib.sha512(m.encode()).hexdigest()
                     for m in msgs]
            check(f"{label} sha1+sha512 {2 * len(msgs)} hashlib vectors",
                  got[:2 * len(msgs)] == want,
                  f"got={got} err={r.stderr[:200]}")
            check(f"{label} sha1 == builtin sha1() on text",
                  got[2 * len(msgs):] == ["true"], f"got={got}")
            # --- base32 RFC 4648 + normalization + invalid
            vec = [b"", b"f", b"fo", b"foo", b"foob", b"fooba",
                   b"foobar", bytes(range(32)), b"\x00\xff\x00\x01"]
            lines = [imp]
            for b in vec[1:]:
                arr = "[" + ",".join(str(x) for x in b) + "]"
                lines.append(f"!kotpb32enc({arr})")
                lines.append(f"!kotpb32dec({kstr(b32(b))})")
            # lowercase / spaces / hyphens / padding stripped
            sec = b32(seeds["SHA1"])
            lines.append(f"!kotphotp({kstr(sec.lower())},0)")
            lines.append(f"!kotphotp({kstr(sec[:8] + ' ' + sec[8:])},0)")
            lines.append(f"!kotphotp({kstr(sec[:8] + '-' + sec[8:])},0)")
            lines.append(f"!kotpb32dec({kstr(b32(b'foobar').rstrip('='))})")
            for bad in ["", "A", "ABC", "ABCDEF", "MY======X",
                        "MZXW6YTBOI!", "0189", "====", "MY=X"]:
                lines.append(f"!kotpb32valid({kstr(bad)})")
            lines.append(f"!kotpb32valid({kstr(sec)})")
            r = run_prog(cmd, "\n".join(lines), td)
            got = r.stdout.strip().split("\n")
            want = []
            for b in vec[1:]:
                want.append(b32(b))
                want.append("[" + ", ".join(str(x) for x in b) + "]")
            want += ["755224"] * 3
            want.append("[" + ", ".join(str(x) for x in b"foobar") + "]")
            want += ["false"] * 9 + ["true"]
            check(f"{label} base32 vectors/normalize/invalid",
                  got == want, f"got={got} want={want} err={r.stderr[:200]}")
            # --- RFC 4226 HOTP + RFC 6238 TOTP published values
            lines = [imp]
            lines += [f"!kotphotp({kstr(sec)},{i})" for i in range(10)]
            for algo in ALGOS:
                s = b32(seeds[algo])
                lines += [f"!kotptotpx({kstr(s)},{t},30,8,{kstr(algo)})"
                          for t in times]
            r = run_prog(cmd, "\n".join(lines), td)
            got = r.stdout.split()
            want = rfc4226.split()
            for algo in ALGOS:
                want += rfc6238[algo].split()
            check(f"{label} RFC4226 AppD + RFC6238 AppB (28 codes)",
                  got == want, f"got={got} want={want} err={r.stderr[:200]}")
            # --- oracle fuzz: random secrets/counters/periods/algos
            rng = random.Random(847)
            lines = [imp]
            want = []
            for _ in range(24):
                n = rng.choice([10, 16, 20, 32, 64, 100])
                sb = bytes(rng.randrange(256) for _ in range(n))
                algo = rng.choice(list(ALGOS))
                digits = rng.choice([6, 8])
                counter = rng.choice([0, 1, rng.randrange(10 ** 6),
                                      rng.randrange(2 ** 40)])
                lines.append(
                    f"!kotphotpx({kstr(b32(sb))},{counter},{digits},"
                    f"{kstr(algo.lower())})")
                want.append(pycode(sb, counter, digits, algo))
            for _ in range(12):
                sb = bytes(rng.randrange(256) for _ in range(20))
                algo = rng.choice(list(ALGOS))
                period = rng.choice([15, 30, 60, 300])
                now = rng.randrange(0, 2_000_000_000)
                lines.append(
                    f"!kotptotpx({kstr(b32(sb))},{now},{period},6,"
                    f"{kstr(algo)})")
                want.append(pycode(sb, now // period, 6, algo))
            r = run_prog(cmd, "\n".join(lines), td)
            got = r.stdout.split()
            check(f"{label} oracle fuzz 36 hotp/totp cases",
                  got == want, f"got={got} want={want} err={r.stderr[:200]}")
            # --- verify window / match / malformed (never throws)
            sb = seeds["SHA1"]
            step = NOW // 30
            codes = {d: pycode(sb, step + d, 6, "SHA1")
                     for d in (-2, -1, 0, 1, 2)}
            wrong = "000000" if codes[0] != "000000" else "111111"
            cases = [
                # (expr, expected line)
                (f"kotpverify({kstr(sec)},{kstr(codes[0])},{NOW})", "true"),
                (f"kotpverify({kstr(sec)},{kstr(codes[-1])},{NOW})", "true"),
                (f"kotpverify({kstr(sec)},{kstr(codes[1])},{NOW})", "true"),
                (f"kotpverify({kstr(sec)},{kstr(codes[-2])},{NOW})", "false"),
                (f"kotpverify({kstr(sec)},{kstr(codes[2])},{NOW})", "false"),
                (f"kotpverifyx({kstr(sec)},{kstr(codes[-1])},{NOW},30,6,"
                 f'"SHA1",0)', "false"),
                (f"kotpverifyx({kstr(sec)},{kstr(codes[2])},{NOW},30,6,"
                 f'"SHA1",2)', "true"),
                (f"kotpverify({kstr(sec)},{kstr(wrong)},{NOW})", "false"),
                # spaces in typed code are tolerated
                (f"kotpverify({kstr(sec)},"
                 f"{kstr(codes[0][:3] + ' ' + codes[0][3:])},{NOW})",
                 "true"),
                (f"kotpmatchtotp({kstr(sec)},{kstr(codes[-1])},{NOW},30,6,"
                 f'"SHA1",1)', str(step - 1)),
                (f"kotpmatchtotp({kstr(sec)},{kstr(wrong)},{NOW},30,6,"
                 f'"SHA1",1)', "-1"),
                # malformed everything -> false/-1, no throw
                (f"kotpverify({kstr(sec)},\"abcdef\",{NOW})", "false"),
                (f"kotpverify({kstr(sec)},\"12345\",{NOW})", "false"),
                (f"kotpverify({kstr(sec)},\"1234567\",{NOW})", "false"),
                (f"kotpverify({kstr(sec)},\"\",{NOW})", "false"),
                (f"kotpverify(\"not!base32\",{kstr(codes[0])},{NOW})",
                 "false"),
                (f"kotpverifyx({kstr(sec)},{kstr(codes[0])},{NOW},30,7,"
                 f'"SHA1",1)', "false"),
                (f"kotpverifyx({kstr(sec)},{kstr(codes[0])},{NOW},30,6,"
                 f'"MD5",1)', "false"),
                (f"kotpverifyx({kstr(sec)},{kstr(codes[0])},{NOW},0,6,"
                 f'"SHA1",1)', "false"),
                (f"kotpverifyx({kstr(sec)},{kstr(codes[0])},{NOW},30,6,"
                 f'"SHA1",11)', "false"),
                (f"kotpverifyx({kstr(sec)},{kstr(codes[0])},-5,30,6,"
                 f'"SHA1",1)', "false"),
                # HOTP resync look-ahead
                (f"kotpmatchhotp({kstr(sec)},"
                 f"{kstr(pycode(sb, 105, 6, 'SHA1'))},100,6,\"SHA1\",10)",
                 "105"),
                (f"kotpmatchhotp({kstr(sec)},"
                 f"{kstr(pycode(sb, 99, 6, 'SHA1'))},100,6,\"SHA1\",10)",
                 "-1"),
                (f"kotpmatchhotp({kstr(sec)},"
                 f"{kstr(pycode(sb, 111, 6, 'SHA1'))},100,6,\"SHA1\",10)",
                 "-1"),
            ]
            lines = [imp] + [f"!{e}" for e, _ in cases]
            r = run_prog(cmd, "\n".join(lines), td)
            got = r.stdout.strip().split("\n")
            want = [w for _, w in cases]
            check(f"{label} verify window/match/malformed {len(cases)} cases",
                  got == want, f"got={got} want={want} err={r.stderr[:200]}")
            # --- otpauth URLs + throws
            src = imp + f"""
!kotpurl("KSHANA","krishna@example.com",{kstr(sec.lower())},6,30,"SHA1")
!kotpurl("My App","a b:c",{kstr(sec)},8,60,"sha-256")
!kotpurl("","krishna",{kstr(sec)},6,30,"SHA512")
!kotpurlhotp("KSHANA","krishna",{kstr(sec)},42,6,"SHA1")
??{{kotphotpx({kstr(sec)},0,7,"SHA1")}}:{{!ex()}}
??{{kotphotpx({kstr(sec)},0,6,"MD5")}}:{{!ex()}}
??{{kotphotp({kstr(sec)},-1)}}:{{!ex()}}
??{{kotptotpx({kstr(sec)},{NOW},0,6,"SHA1")}}:{{!ex()}}
??{{kotptotp({kstr(sec)},-1)}}:{{!ex()}}
??{{kotphotp("not!base32",0)}}:{{!ex()}}
??{{kotpurl("KSHANA","",{kstr(sec)},6,30,"SHA1")}}:{{!ex()}}
??{{kotpb32dec("ABC")}}:{{!ex()}}
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            want = [
                f"otpauth://totp/KSHANA:krishna%40example.com"
                f"?secret={sec}&issuer=KSHANA&algorithm=SHA1"
                f"&digits=6&period=30",
                f"otpauth://totp/My%20App:a%20b%3Ac?secret={sec}"
                f"&issuer=My%20App&algorithm=SHA256&digits=8&period=60",
                f"otpauth://totp/krishna?secret={sec}"
                f"&algorithm=SHA512&digits=6&period=30",
                f"otpauth://hotp/KSHANA:krishna?secret={sec}"
                f"&issuer=KSHANA&algorithm=SHA1&digits=6&counter=42",
                "kotp: digits must be 6 or 8",
                'kotp: unsupported algo "MD5" '
                "(want SHA1, SHA256 or SHA512)",
                "kotp: counter must be >= 0",
                "kotp: period must be > 0",
                "kotp: now must be >= 0",
                "kotp: invalid base32 secret",
                "kotp: account must not be empty",
                "kotp: invalid base32 secret",
            ]
            check(f"{label} otpauth url/throws",
                  got == want, f"got={got} want={want} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v847.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v847 example",
              "verify ok: true" in r.stdout
              and "wrong code: false" in r.stdout
              and "otpauth://totp/KSHANA:" in r.stdout,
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
