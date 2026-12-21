#!/usr/bin/env python3
"""v8.46 tests: pure-KSHANA kjwt (JWT HS256 sign/verify).

Oracle: Python hashlib/hmac/base64 (independent of the KSHANA
implementation, which does SHA-256 arithmetically over byte
arrays because KSHANA strings cannot carry the NUL bytes HMAC
feeds back into the hash). Covers: SHA-256 padding boundaries,
RFC 4231 HMAC cases, the jwt.io classic HS256 token, secrets
containing 0x36/0x5c bytes and >64-byte secrets, unicode,
exp/nbf/iat + leeway, alg confusion (none/RS256/lowercase/
missing), typ/crit rejection, string-exp rejection, tampered
payload/signature, malformed tokens, strict base64url, peek,
kid, sign-time throws. Both compilers.
"""
import base64
import hashlib
import hmac as hmac_mod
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
NOW = 1767225600  # 2026-01-01T00:00:00Z


def check(name, cond, detail=""):
    global passed, failed
    print(f"{'PASS' if cond else 'FAIL'} {name}"
          + (f" {detail}" if not cond else ""))
    passed, failed = passed + bool(cond), failed + (not cond)


def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def pytok(header, payload, secret):
    h = b64u(json.dumps(header, separators=(",", ":")).encode())
    p = b64u(json.dumps(payload, separators=(",", ":")).encode()
             if not isinstance(payload, str) else payload.encode())
    sig = hmac_mod.new(secret.encode(), f"{h}.{p}".encode(),
                       hashlib.sha256).digest()
    return f"{h}.{p}.{b64u(sig)}"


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
    imp = f'&"{ROOT}/stdlib/kjwt.ksh"\n'
    secret = "your-256-bit-secret"
    classic_payload = ('{"sub":"1234567890","name":"John Doe",'
                       '"iat":1516239022}')
    classic = ("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
               "eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4gRG9lIiwiaWF0"
               "IjoxNTE2MjM5MDIyfQ."
               "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c")
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            # --- SHA-256 vs hashlib, padding boundaries included
            msgs = ["", "abc", "a" * 55, "a" * 56, "a" * 64, "a" * 65,
                    "a" * 119, "a" * 120, "x" * 1000,
                    "The quick brown fox jumps over the lazy dog"]
            lines = [imp] + [f"!kjwtsha256hex({kstr(m)})" for m in msgs]
            lines += [f"!kjwtsha256hex({kstr(m)})==sha256({kstr(m)})"
                      for m in msgs[:4]]
            r = run_prog(cmd, "\n".join(lines), td)
            got = r.stdout.split()
            want = [hashlib.sha256(m.encode()).hexdigest() for m in msgs]
            check(f"{label} sha256 {len(msgs)} hashlib vectors",
                  got[:len(msgs)] == want,
                  f"got={got} err={r.stderr[:200]}")
            check(f"{label} sha256 == builtin sha256() on text",
                  got[len(msgs):] == ["true"] * 4, f"got={got}")
            # --- HMAC RFC 4231 + hostile secrets
            hcases = [
                ("Jefe", "what do ya want for nothing?"),
                ("6" * 32, "ipad NUL bytes"),       # 0x36 secret bytes
                ("\\" * 32, "opad NUL bytes"),      # 0x5c secret bytes
                ("k" * 131, "long key hashed first"),
                ("k" * 64, "exactly block size"),
                ("k" * 65, "one over block size"),
                ("gupt-रहस्य", "unicode secret and message ✓"),
            ]
            lines = [imp]
            for sec, msg in hcases:
                lines.append(
                    f"!kjwthmacsha256({kstr(sec)},{kstr(msg)})")
            # RFC 4231 case 1: key 0x0b*20, data "Hi There"
            lines.append('!kjwthmacsha256(rpt(chr(11),20),"Hi There")')
            # RFC 4231 case 6: key 0xaa*131
            lines.append(
                '!kjwthmacsha256(rpt(chr(170),131),'
                '"Test Using Larger Than Block-Size Key - Hash Key First")')
            r = run_prog(cmd, "\n".join(lines), td)
            got = [ln.strip() for ln in r.stdout.strip().split("\n")]
            want = []
            for sec, msg in hcases:
                d = hmac_mod.new(sec.encode(), msg.encode(),
                                 hashlib.sha256).digest()
                want.append("[" + ", ".join(str(x) for x in d) + "]")
            want.append("[" + ", ".join(str(x) for x in hmac_mod.new(
                b"\x0b" * 20, b"Hi There", hashlib.sha256).digest()) + "]")
            want.append("[" + ", ".join(str(x) for x in hmac_mod.new(
                b"\xaa" * 131,
                b"Test Using Larger Than Block-Size Key - Hash Key First",
                hashlib.sha256).digest()) + "]")
            check(f"{label} hmac {len(want)} oracle cases (RFC4231+NUL)",
                  got == want, f"got={got} want={want} err={r.stderr[:200]}")
            # --- sign == Python oracle, incl. jwt.io classic
            sign_cases = [
                (classic_payload, secret),
                ('{"sub":"u1","exp":%d,"role":"admin"}' % (NOW + 3600),
                 "s3cr3t-6\\6"),
                ('{"name":"कृष्ण","iat":%d}' % NOW, "gupt"),
                ('{}', "x"),
                ('{"exp":%d.5}' % NOW, "y" * 100),
            ]
            lines = [imp] + [f"!kjwtsign({kstr(p)},{kstr(s)})"
                             for p, s in sign_cases]
            lines.append(f'!kjwtsignkid({kstr(sign_cases[1][0])},'
                         f'{kstr("s3cr3t")},"key-2026")')
            r = run_prog(cmd, "\n".join(lines), td)
            got = r.stdout.split()
            want = []
            for p, s in sign_cases:
                h = b64u(b'{"alg":"HS256","typ":"JWT"}')
                pp = b64u(p.encode())
                sig = hmac_mod.new(s.encode(), f"{h}.{pp}".encode(),
                                   hashlib.sha256).digest()
                want.append(f"{h}.{pp}.{b64u(sig)}")
            h = b64u(b'{"alg":"HS256","typ":"JWT","kid":"key-2026"}')
            pp = b64u(sign_cases[1][0].encode())
            sig = hmac_mod.new(b"s3cr3t", f"{h}.{pp}".encode(),
                               hashlib.sha256).digest()
            want.append(f"{h}.{pp}.{b64u(sig)}")
            check(f"{label} sign {len(want)} oracle tokens",
                  got == want, f"got={got} want={want} err={r.stderr[:200]}")
            check(f"{label} sign == jwt.io classic token",
                  bool(got) and got[0] == classic, f"got={got[:1]}")
            # --- verify matrix (tokens minted by Python oracle)
            good = pytok({"alg": "HS256", "typ": "JWT"},
                         {"sub": "u1", "exp": NOW + 3600,
                          "nbf": NOW - 10, "iat": NOW - 20}, secret)
            cases = [
                # (token, secret, now, leeway, ok, err-substr)
                (classic, secret, 1516239022, 0, True, ""),
                (good, secret, NOW, 0, True, ""),
                (good, "wrong", NOW, 0, False, "bad signature"),
                (good, secret, NOW + 3600, 0, False, "expired"),
                (good, secret, NOW + 3599, 0, True, ""),
                (good, secret, NOW + 3630, 60, True, ""),
                (pytok({"alg": "HS256"}, {"nbf": NOW + 100}, secret),
                 secret, NOW, 0, False, "not yet valid"),
                (pytok({"alg": "HS256"}, {"nbf": NOW + 100}, secret),
                 secret, NOW, 100, True, ""),
                (pytok({"alg": "HS256"}, {"iat": NOW + 100}, secret),
                 secret, NOW, 0, False, "iat in future"),
                (pytok({"alg": "HS256"}, {"iat": NOW + 100}, secret),
                 secret, NOW, 100, True, ""),
                (pytok({"alg": "HS256"}, {"exp": str(NOW + 99)}, secret),
                 secret, NOW, 0, False, "exp is not a number"),
                (pytok({"alg": "HS256"}, {"exp": True}, secret),
                 secret, NOW, 0, False, "exp is not a number"),
                (pytok({"alg": "HS256"}, {"nbf": None}, secret),
                 secret, NOW, 0, False, "nbf is not a number"),
                (pytok({"alg": "HS256", "typ": 7}, {"sub": "u1"}, secret),
                 secret, NOW, 0, False, "unsupported typ"),
                (pytok({"alg": "HS256"}, {"exp": NOW + 0.5}, secret),
                 secret, NOW, 0, True, ""),
                (pytok({"alg": "HS256"}, {"exp": NOW - 0.5}, secret),
                 secret, NOW, 0, False, "expired"),
                # alg confusion: correctly HMAC-signed, still rejected
                (pytok({"alg": "none"}, {"sub": "u1"}, secret),
                 secret, NOW, 0, False, 'unsupported alg "none"'),
                (pytok({"alg": "RS256", "typ": "JWT"}, {"sub": "u1"},
                       secret), secret, NOW, 0, False,
                 'unsupported alg "RS256"'),
                (pytok({"alg": "hs256"}, {"sub": "u1"}, secret),
                 secret, NOW, 0, False, "unsupported alg"),
                (pytok({"typ": "JWT"}, {"sub": "u1"}, secret),
                 secret, NOW, 0, False, "missing alg"),
                (pytok({"alg": 256}, {"sub": "u1"}, secret),
                 secret, NOW, 0, False, "unsupported alg"),
                (pytok({"alg": "HS256", "typ": "at+jwt"}, {"sub": "u1"},
                       secret), secret, NOW, 0, False, "unsupported typ"),
                (pytok({"alg": "HS256", "typ": "jwt"}, {"sub": "u1"},
                       secret), secret, NOW, 0, True, ""),
                (pytok({"alg": "HS256", "crit": ["exp"]}, {"sub": "u1"},
                       secret), secret, NOW, 0, False, "crit"),
                (good, "", NOW, 0, False, "empty secret"),
                (good, secret, NOW, -1, False, "negative leeway"),
            ]
            # tampered payload (valid b64url, original signature)
            h, p, s = good.split(".")
            evil_p = b64u(b'{"sub":"admin","exp":9999999999}')
            cases.append((f"{h}.{evil_p}.{s}", secret, NOW, 0,
                          False, "bad signature"))
            # tampered signature byte
            sig = bytearray(base64.urlsafe_b64decode(s + "=="))
            sig[0] ^= 1
            cases.append((f"{h}.{p}.{b64u(bytes(sig))}", secret, NOW, 0,
                          False, "bad signature"))
            # alg=none classic: empty signature segment
            none_h = b64u(b'{"alg":"none","typ":"JWT"}')
            cases.append((f"{none_h}.{p}.", secret, NOW, 0,
                          False, "malformed"))
            # malformed shapes
            for bad in ["", "abc", "a.b", "a.b.c.d", "..", f"{h}..{s}",
                        f"{h}.{p}=", f"{h}.{p}.{s}=",
                        f"{h}.{p}.!!!", f"{h}.{p}.abcde",
                        b64u(b"not json") + f".{p}.{s}",
                        f"{h}." + b64u(b"[1,2]") + f".{s}",
                        f"{h}." + b64u(b'"str"') + f".{s}",
                        f"{h}.{p}." + b64u(b"short")]:
                cases.append((bad, secret, NOW, 0, False, "kjwt:"))
            lines = [imp]
            for tok, sec, now, lee, _, _ in cases:
                lines.append(
                    f"r:=kjwtverifyl({kstr(tok)},{kstr(sec)},{now},{lee})"
                    f"\n!r.ok,r.err")
            r = run_prog(cmd, "\n".join(lines), td)
            got = r.stdout.strip().split("\n")
            ok_all = len(got) == len(cases)
            detail = ""
            if ok_all:
                for (tok, sec, now, lee, want_ok, want_err), line in \
                        zip(cases, got):
                    ok_s, _, err_s = line.partition(" ")
                    if (ok_s == "true") != want_ok or \
                            want_err not in err_s or \
                            (want_ok and err_s != ""):
                        ok_all = False
                        detail = f"case tok={tok[:40]} line={line!r}"
                        break
            check(f"{label} verify matrix {len(cases)} cases",
                  ok_all, detail or f"got={got} err={r.stderr[:200]}")
            # payload handed out only on success; peek; b64url; throws
            src = imp + f"""
r:=kjwtverify({kstr(good)},{kstr(secret)},{NOW})
!r.ok,r.payload
r2:=kjwtverify({kstr(good)},"wrong",{NOW})
!r2.ok,"["+r2.payload+"]","["+r2.header+"]"
pk:=kjwtpeek({kstr(good)})
!pk.ok,pk.payload,pk.err
!kjwtpeek("junk").ok,kjwtpeek("junk").err
!kjwtb64url("hello?"),kjwtb64urldec("aGVsbG8_"),kjwtb64urldec("aGVsbG8="),kjwtb64urlvalid("abcde"),kjwtb64urlvalid("ab-c_d")
??{{kjwtsign("[1,2]","s")}}:{{!ex()}}
??{{kjwtsign("{{}}","")}}:{{!ex()}}
??{{kjwtsign("not json","s")}}:{{!ex()}}
"""
            r = run_prog(cmd, src, td)
            got = r.stdout.strip().split("\n")
            want = [
                'true {"sub":"u1","exp":%d,"nbf":%d,"iat":%d}'
                % (NOW + 3600, NOW - 10, NOW - 20),
                "false [] []",
                'true {"sub":"u1","exp":%d,"nbf":%d,"iat":%d} '
                "kjwt: UNVERIFIED decode - do not trust"
                % (NOW + 3600, NOW - 10, NOW - 20),
                "false kjwt: malformed token "
                "(want header.payload.signature)",
                "aGVsbG8_ hello?  false true",
                "kjwt: payload must be a JSON object",
                "kjwt: empty secret",
                "kjwt: payload must be a JSON object",
            ]
            check(f"{label} payload-gating/peek/b64url/throws",
                  got == want, f"got={got} want={want} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v846.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v846 example",
              "verify ok: true" in r.stdout
              and "tampered: false kjwt: bad signature" in r.stdout
              and "expired: false kjwt: token expired" in r.stdout,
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
