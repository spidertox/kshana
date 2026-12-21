#!/usr/bin/env python3
"""v8.41 tests: pure-KSHANA MessagePack stdlib (kmsgpack).

Oracle: Python struct-based manual MessagePack encoder (the msgpack
package is not installed); every encoded byte string from KSHANA is
compared against spec bytes built here, and oracle-encoded values of
every format family are decoded + canonically re-encoded by KSHANA
under both compilers.

Design note verified here: encoded form is a byte array (ai), not a
string, because KSHANA strings are C strings and cannot hold NUL
(chr(0) == ""), while MessagePack payloads contain 0x00 routinely.
"""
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


def check(name, cond, detail=""):
    global passed, failed
    print(f"{'PASS' if cond else 'FAIL'} {name}"
          + (f" {detail}" if not cond else ""))
    passed, failed = passed + bool(cond), failed + (not cond)


# ---- oracle encoder (canonical smallest representation) ----
def o_int(v):
    if v >= 0:
        if v < 128:
            return bytes([v])
        if v <= 0xFF:
            return b"\xcc" + struct.pack(">B", v)
        if v <= 0xFFFF:
            return b"\xcd" + struct.pack(">H", v)
        if v <= 0xFFFFFFFF:
            return b"\xce" + struct.pack(">I", v)
        return b"\xcf" + struct.pack(">Q", v)
    if v >= -32:
        return bytes([256 + v])
    if v >= -128:
        return b"\xd0" + struct.pack(">b", v)
    if v >= -32768:
        return b"\xd1" + struct.pack(">h", v)
    if v >= -2147483648:
        return b"\xd2" + struct.pack(">i", v)
    return b"\xd3" + struct.pack(">q", v)


def o_str(s):
    b = s.encode()
    n = len(b)
    if n < 32:
        return bytes([0xA0 + n]) + b
    if n <= 0xFF:
        return b"\xd9" + struct.pack(">B", n) + b
    if n <= 0xFFFF:
        return b"\xda" + struct.pack(">H", n) + b
    return b"\xdb" + struct.pack(">I", n) + b


def o_bin(b):
    n = len(b)
    if n <= 0xFF:
        return b"\xc4" + struct.pack(">B", n) + b
    if n <= 0xFFFF:
        return b"\xc5" + struct.pack(">H", n) + b
    return b"\xc6" + struct.pack(">I", n) + b


def o_arr(items):
    n = len(items)
    if n < 16:
        hdr = bytes([0x90 + n])
    elif n <= 0xFFFF:
        hdr = b"\xdc" + struct.pack(">H", n)
    else:
        hdr = b"\xdd" + struct.pack(">I", n)
    return hdr + b"".join(items)


def o_map(pairs):
    n = len(pairs)
    if n < 16:
        hdr = bytes([0x80 + n])
    elif n <= 0xFFFF:
        hdr = b"\xde" + struct.pack(">H", n)
    else:
        hdr = b"\xdf" + struct.pack(">I", n)
    return hdr + b"".join(o_str(k) + v for k, v in pairs)


def o_ext(t, b):
    n = len(b)
    fixed = {1: 0xD4, 2: 0xD5, 4: 0xD6, 8: 0xD7, 16: 0xD8}
    if n in fixed:
        hdr = bytes([fixed[n]])
    elif n <= 0xFF:
        hdr = b"\xc7" + struct.pack(">B", n)
    elif n <= 0xFFFF:
        hdr = b"\xc8" + struct.pack(">H", n)
    else:
        hdr = b"\xc9" + struct.pack(">I", n)
    return hdr + struct.pack(">b", t) + b


def o_f64(v):
    return b"\xcb" + struct.pack(">d", v)


def o_f32(v):
    try:
        return b"\xca" + struct.pack(">f", v)
    except OverflowError:
        return b"\xca" + struct.pack(">f", float("inf")
                                     if v > 0 else float("-inf"))


INTS = [0, 1, 127, 128, 255, 256, 65535, 65536, 4294967295,
        4294967296, 9223372036854775807, -1, -32, -33, -128, -129,
        -32768, -32769, -2147483648, -2147483649,
        -9223372036854775808, 42, -1000000]
rng = random.Random(841)
INTS += [rng.randint(-2**63, 2**63 - 1) for _ in range(60)]
INTS += [rng.randint(-100000, 100000) for _ in range(40)]

# (kshana expr, python value) float64 + float32 encode cases
FLOATS = [
    ("0.0", 0.0), ("-0.0", -0.0), ("1.5", 1.5), ("-2.25", -2.25),
    ("0.1", 0.1), ("1.0/3.0", 1.0 / 3.0), ("22.0/7.0", 22.0 / 7.0),
    ("pow(2.0,1023.0)", 2.0**1023), ("-pow(2.0,1023.0)", -(2.0**1023)),
    ("pow(2.0,-1074.0)", 5e-324), ("pow(2.0,-1022.0)", 2.0**-1022),
    ("(2.0-pow(2.0,-52.0))*pow(2.0,1023.0)",
     (2.0 - 2.0**-52) * 2.0**1023),
    ("1.0/0.0", float("inf")), ("-1.0/0.0", float("-inf")),
    ("0.0/0.0", float("nan")), ("123456.0+0.789", 123456.789),
    ("pow(2.0,53.0)-1.0", float(2**53 - 1)),
]
FLOATS32 = FLOATS + [
    ("1.0+pow(2.0,-24.0)", 1.0 + 2.0**-24),      # tie -> even (1.0)
    ("1.0+3.0*pow(2.0,-24.0)", 1.0 + 3 * 2.0**-24),  # tie -> up
    ("pow(2.0,-149.0)", 2.0**-149),               # min subnormal f32
    ("pow(2.0,-150.0)", 2.0**-150),               # tie -> 0
    ("3.0*pow(2.0,-150.0)", 3 * 2.0**-150),       # tie -> 2 ulp
    ("pow(2.0,128.0)", 2.0**128),                 # overflow -> inf
    ("(2.0-pow(2.0,-23.0))*pow(2.0,127.0)",
     (2.0 - 2.0**-23) * 2.0**127),                # max finite f32
    ("pow(2.0,-126.0)", 2.0**-126),               # min normal f32
    ("(1.0-pow(2.0,-24.0))*pow(2.0,-125.0)",
     (1.0 - 2.0**-24) * 2.0**-125),               # rounds to min normal
]

# decode cases: (oracle bytes possibly non-canonical, canonical bytes)
DECODE = [
    (b"\xc0", b"\xc0"), (b"\xc2", b"\xc2"), (b"\xc3", b"\xc3"),
    (b"\x00", b"\x00"), (b"\x7f", b"\x7f"), (b"\xff", b"\xff"),
    (b"\xe0", b"\xe0"),
    (b"\xcc\x05", o_int(5)), (b"\xcc\xff", o_int(255)),
    (b"\xcd\x01\x00", o_int(256)),
    (b"\xce\xff\xff\xff\xff", o_int(4294967295)),
    (b"\xcf\x7f\xff\xff\xff\xff\xff\xff\xff",
     o_int(9223372036854775807)),
    (b"\xd0\x80", o_int(-128)), (b"\xd0\xdf", o_int(-33)),
    (b"\xd1\x80\x00", o_int(-32768)),
    (b"\xd2\x80\x00\x00\x00", o_int(-2147483648)),
    (b"\xd3\x80\x00\x00\x00\x00\x00\x00\x00",
     o_int(-9223372036854775808)),
    (o_f64(1.5), o_f64(1.5)), (o_f64(-0.0), o_f64(-0.0)),
    (o_f64(float("inf")), o_f64(float("inf"))),
    (b"\xcb\x00\x00\x00\x00\x00\x00\x00\x01", o_f64(5e-324)),
    (o_f32(1.5), o_f32(1.5)), (o_f32(0.1), o_f32(0.1)),
    (b"\xca\x00\x00\x00\x01", o_f32(2.0**-149)),
    (o_str(""), o_str("")), (o_str("क्षण"), o_str("क्षण")),
    (b"\xd9\x03abc", o_str("abc")),
    (b"\xda\x00\x03abc", o_str("abc")),
    (b"\xdb\x00\x00\x00\x03abc", o_str("abc")),
    (o_bin(b""), o_bin(b"")), (o_bin(b"\x00\xff\x00"),
                               o_bin(b"\x00\xff\x00")),
    (b"\xc5\x00\x02\x01\x02", o_bin(b"\x01\x02")),
    (b"\xc6\x00\x00\x00\x02\x01\x02", o_bin(b"\x01\x02")),
    (o_arr([]), o_arr([])),
    (o_arr([o_int(1), o_str("x"), b"\xc0"]),
     o_arr([o_int(1), o_str("x"), b"\xc0"])),
    (b"\xdc\x00\x02\x01\x02", o_arr([o_int(1), o_int(2)])),
    (b"\xdd\x00\x00\x00\x02\x01\x02", o_arr([o_int(1), o_int(2)])),
    (o_map([]), o_map([])),
    (o_map([("a", o_int(1)), ("b", o_arr([b"\xc3"]))]),
     o_map([("a", o_int(1)), ("b", o_arr([b"\xc3"]))])),
    (b"\xde\x00\x01\xa1a\x01", o_map([("a", o_int(1))])),
    (b"\xdf\x00\x00\x00\x01\xa1a\x01", o_map([("a", o_int(1))])),
    (o_ext(-1, b"\x00\x00\x00\x01"), o_ext(-1, b"\x00\x00\x00\x01")),
    (o_ext(5, b"abc"), o_ext(5, b"abc")),
    (b"\xc7\x03\x05abc", o_ext(5, b"abc")),
    (b"\xc8\x00\x03\x05abc", o_ext(5, b"abc")),
    (b"\xc9\x00\x00\x00\x03\x05abc", o_ext(5, b"abc")),
    (o_ext(127, bytes(16)), o_ext(127, bytes(16))),
    (o_ext(-128, b"\x07"), o_ext(-128, b"\x07")),
    # duplicate keys: last wins
    (b"\x82\xa1a\x01\xa1a\x02", o_map([("a", o_int(2))])),
]

ERRORS = [
    ("", "empty input"),
    ("c1", "reserved byte 0xc1"),
    ("cc", "truncated uint8"), ("cd01", "truncated uint16"),
    ("ce0102", "truncated uint32"), ("cf0102", "truncated uint64"),
    ("d0", "truncated int8"), ("d1ff", "truncated int16"),
    ("d2ffffff", "truncated int32"),
    ("d3ffffffffffffff", "truncated int64"),
    ("ca0000", "truncated float32"),
    ("cb00000000000000", "truncated float64"),
    ("a36162", "truncated str"), ("d9", "truncated str8"),
    ("da0005ab", "truncated str"),
    ("dbffffffff", "truncated str"),
    ("c4", "truncated bin8"), ("c4030102", "truncated bin"),
    ("c5", "truncated bin16"), ("c6ffffffff", "truncated bin"),
    ("9201", "truncated array"), ("dc", "truncated array16"),
    ("ddffffffff", "truncated array"),
    ("810102", "map key must be a string"),
    ("81a161", "truncated map"),
    ("de", "truncated map16"), ("dfffffffff", "truncated map"),
    ("d4", "truncated ext"), ("c7", "truncated ext8"),
    ("c70305ab", "truncated ext"),
    ("cfffffffffffffffff", "uint64 exceeds int64 range"),
    ("cf8000000000000000", "uint64 exceeds int64 range"),
    ("a3610062", "str contains NUL byte (use bin)"),
    ("a2fffe", "str is not valid UTF-8"),
    ("0102", "trailing bytes"),
    ("91c1", "reserved byte 0xc1"),
]


def prog():
    lines = [f'&"{ROOT}/stdlib/kmsgpack.ksh"']
    for v in INTS:
        expr = "-9223372036854775807-1" if v == -2**63 else str(v)
        lines.append(f'!kmhex(kmenc(kmint({expr})))')
    for expr, _ in FLOATS:
        lines.append(f'!kmhex(kmenc(kmfloat({expr})))')
    for expr, _ in FLOATS32:
        lines.append(f'!kmhex(kmenc(kmfloat32({expr})))')
    for raw, _ in DECODE:
        lines.append(f'd:=kmdec(kmunhex("{raw.hex()}"))')
        lines.append('!d.kind,kmhex(kmenc(d))')
    for hx, _ in ERRORS:
        lines.append(f'e:=kmdec(kmunhex("{hx}"))')
        lines.append('!e.kind,e.str')
    lines.append(r'''
# nested round-trip + accessors + methods
m:=kmmap({"name":kmstr("क्षण"),"n":kmint(-300),"f":kmfloat(2.5),"ok":kmbool(true),"nil":kmnil(),"bin":kmbin([0,255,0,65]),"ext":kmext(-1,[0,0,0,1]),"arr":kmarr([kmint(1),kmarr([kmstr("deep")]),kmmap({"x":kmfloat32(0.5)})])})
b:=m.enc()
d:=kmdec(b)
!d.isok(),kmhex(kmenc(d))==kmhex(b)
!d.get("name").str,d.get("n").ival,d.get("f").fval,d.get("ok").ival,d.get("nil").kind
!kmhex(d.get("bin").bytes),d.get("ext").ival,kmhex(d.get("ext").bytes)
!d.get("arr.1.0").str,d.get("arr.2.x").fval,d.get("arr.2.x").ival
!d.keys(),d.get("missing").kind,d.get("arr.9").kind,d.get("n.x").kind
# streaming declen
two:=kmenc(kmint(256))
@x:kmenc(kmstr("next")){two<<x}
!kmdeclen(two),kmdeclen(kmunhex("c1")),kmdeclen([])
rest:ai:=[]
@i:kmdeclen(two)..|two|-1{rest<<two[i]}
!kmdec(rest).str
# hex helpers
!kmhex([0,15,255]),kmunhex("00FF0f"),kmhexok("00ff"),kmhexok("0"),kmhexok("zz"),kmunhex("zz"),kmhex([256])
# encode errors -> []
!kmenc(kmdec(kmunhex("c1"))),kmenc(kmarr([kmint(1),kmdec(kmunhex("c1"))]))
!kmenc(kmbin([0,256])),kmenc(kmext(128,[1])),kmenc(kmext(-129,[1]))
!kmdec([0,256]).kind,kmdec([0,256]).str,kmdec([-1]).kind
# length-header boundaries (encode header + total, decode big bin)
s31:=rpt("a",31)
s32:=rpt("a",32)
s255:=rpt("b",255)
s256:=rpt("b",256)
!kmhex(kmenc(kmstr(s31))[0:1]),|kmenc(kmstr(s31))|
e32:=kmenc(kmstr(s32))
!kmhex(e32[0:2]),|e32|,kmdec(e32).str==s32
!kmhex(kmenc(kmstr(s255))[0:2]),|kmenc(kmstr(s255))|
e256:=kmenc(kmstr(s256))
!kmhex(e256[0:3]),|e256|,kmdec(e256).str==s256
s64k:=rpt("c",65536)
e64k:=kmenc(kmstr(s64k))
!kmhex(e64k[0:5]),|e64k|
bin255:ai:=[]
@i:0..254{bin255<<i%256}
bin256:ai:=[]
@i:0..255{bin256<<i}
bin64k:ai:=[]
@i:0..65535{bin64k<<i%251}
!kmhex(kmenc(kmbin(bin255))[0:2]),kmhex(kmenc(kmbin(bin256))[0:3])
eb:=kmenc(kmbin(bin64k))
!kmhex(eb[0:5]),|eb|,kmdec(eb).bytes==bin64k
arr15:aKMsg:=[]
@i:0..14{arr15<<kmint(i)}
arr16:aKMsg:=[]
@i:0..15{arr16<<kmint(i)}
!kmhex(kmenc(kmarr(arr15))[0:1]),kmhex(kmenc(kmarr(arr16))[0:3]),|kmdec(kmenc(kmarr(arr16))).arr|
map15:mKMsg:={}
@i:0..14{map15["k"+ts(i)]:=kmint(i)}
map16:mKMsg:={}
@i:0..15{map16["k"+ts(i)]:=kmint(i)}
!kmhex(kmenc(kmmap(map15))[0:1]),kmhex(kmenc(kmmap(map16))[0:3]),|kmkeys(kmdec(kmenc(kmmap(map16))))|
# depth cap: 200 ok, 201 error
deep:ai:=[]
@i:0..199{deep<<145}
deep<<192
!kmdec(deep).kind
deep2:ai:=[]
@i:0..200{deep2<<145}
deep2<<192
!kmdec(deep2).kind,kmdec(deep2).str
''')
    return "\n".join(lines) + "\n"


# kind per DECODE entry, derived from the marker byte
def kind_of(raw):
    b = raw[0]
    if b < 128 or b >= 224 or 0xCC <= b <= 0xD3 and b not in (0xCA, 0xCB):
        return 2
    if b < 144 or b in (0xDE, 0xDF):
        return 7
    if b < 160 or b in (0xDC, 0xDD):
        return 6
    if b < 192 or b in (0xD9, 0xDA, 0xDB):
        return 4
    return {0xC0: 0, 0xC2: 1, 0xC3: 1, 0xC4: 5, 0xC5: 5, 0xC6: 5,
            0xC7: 8, 0xC8: 8, 0xC9: 8, 0xCA: 3, 0xCB: 3,
            0xD4: 8, 0xD5: 8, 0xD6: 8, 0xD7: 8, 0xD8: 8}[b]


KINDS = [kind_of(raw) for raw, _ in DECODE]

TAIL = [
    "true true",
    "क्षण -300 2.5 1 0",
    "00ff0041 -1 00000001",
    "deep 0.5 32",
    '["name", "n", "f", "ok", "nil", "bin", "ext", "arr"] -1 -1 -1',
    "3 -1 -1",
    "next",
    "000fff [0, 255, 15] true false false [] ",
    "[] []",
    "[] [] []",
    "-1 byte value out of range 0-255 -1",
    "bf 32",
    "d920 34 true",
    "d9ff 257",
    "da0100 259 true",
    "db00010000 65541",
    "c4ff c50100",
    "c600010000 65541 true",
    "9f dc0010 16",
    "8f de0010 16",
    "6",
    "-1 nesting too deep",
]


def run_prog(cmd, td, name, src):
    p = Path(td) / name
    p.write_text(src, encoding="utf-8")
    return subprocess.run(cmd + ["run", str(p)], capture_output=True,
                          text=True, timeout=300)


def main():
    exp = [o_int(v).hex() for v in INTS]
    exp += [o_f64(v).hex() for _, v in FLOATS]
    exp += [o_f32(v).hex() for _, v in FLOATS32]
    exp += [f"{k} {canon.hex()}" for k, (_, canon)
            in zip(KINDS, DECODE)]
    exp += [f"-1 {msg}" for _, msg in ERRORS]
    exp += TAIL
    src = prog()
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            r = run_prog(cmd, td, "km.ksh", src)
            got = r.stdout.rstrip("\n").splitlines()
            if got == exp:
                check(f"{label} kmsgpack oracle corpus "
                      f"({len(exp)} lines)", True)
            else:
                detail = f"rc={r.returncode} err={r.stderr[:300]}"
                for i, (g, e) in enumerate(zip(got, exp)):
                    if g != e:
                        detail += f" line{i}: got {g!r} want {e!r}"
                        break
                if len(got) != len(exp):
                    detail += f" lines got={len(got)} want={len(exp)}"
                check(f"{label} kmsgpack oracle corpus", False, detail)
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v841.ksh")],
                           capture_output=True, text=True, timeout=180)
        check(f"{label} v841 example",
              "round-trip: true" in r.stdout
              and "name: क्षण" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.42.0",
              '"version":"8.42.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
