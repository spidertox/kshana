#!/usr/bin/env python3
"""Token-cost comparison: same program (fib + loop sum + print) in
KSHANA canonical ASCII symbols, KSHANA Unicode aliases, legacy Hinglish
KSHANA, and Python.

Honest method (no tiktoken in this environment, so NO real BPE count):
- chars: Unicode code points
- bytes: UTF-8 bytes (what a byte-level BPE tokenizer starts from)
- lexical: names/numbers/strings/operators each count 1
- approx BPE estimate: ASCII operator = 1 (common ASCII operators
  like := == -> && are single tokens in mainstream BPE vocabularies),
  short/common identifier or number = 1, uncommon word (e.g. Hinglish
  keywords a mainstream tokenizer rarely saw) = ceil(len/3),
  string content = ceil(len/4), each newline+indent run = 1, and each
  non-ASCII glyph = its UTF-8 byte length (rare glyphs have no learned
  BPE merge, so they fragment toward byte-level pieces; APL/BQN glyphs
  are documented to split into multiple tokens each).
This is an estimate with stated assumptions, not a measured BPE count.
"""
import math
import re

PROGRAMS = {
    "kshana-ascii (canonical)": "$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}t:=0;@i:1..10{t+=fib(i)}!t",
    "kshana-unicode (alias)": "ƒfib(n){?n<2{→n}→fib(n-1)+fib(n-2)}t≔0;↻i∈1…10{t+=fib(i)}!t",
    "kshana-hinglish (legacy)": (
        "kaam fib(n):\n    agar n < 2:\n        wapas n\n"
        "    wapas fib(n - 1) + fib(n - 2)\n"
        "total = 0\ndohrao i in 1..10:\n    total += fib(i)\nbolo total\n"),
    "python": (
        "def fib(n):\n    if n < 2:\n        return n\n"
        "    return fib(n - 1) + fib(n - 2)\n"
        "total = 0\nfor i in range(1, 11):\n    total += fib(i)\nprint(total)\n"),
}

COMMON_WORDS = {"def", "if", "else", "return", "for", "in", "range", "print",
                "while", "true", "false", "total", "import", "sys", "sort",
                "sum", "len", "float", "read", "split"}

# v3 data demo: read numbers from stdin, sort, print stats (examples/data.ksh)
DEMO_PROGRAMS = {
    "kshana-ascii (canonical)": (
        'a:af:=[];~!eof(){a<<rdf()}sort(a);!a;!"count",|a|;'
        '!"avg",sum(a)/|a|;!"min",a[0];!"max",a[-1];!"median",a[|a|/2]'),
    "python": (
        "import sys\n"
        "a = [float(x) for x in sys.stdin.read().split()]\n"
        "a.sort()\n"
        "print(a)\n"
        "print('count', len(a))\n"
        "print('avg', sum(a) / len(a))\n"
        "print('min', a[0])\n"
        "print('max', a[-1])\n"
        "print('median', a[len(a) // 2])\n"),
}
TOKEN_RE = re.compile(r'"[^"]*"|\'[^\']*\'|[A-Za-z_][A-Za-z0-9_]*|\d+\.?\d*'
                      r'|:=|==|!=|<=|>=|&&|\|\||\.\.|->|\+=|-=|\*\*|\S')


def measure(src: str) -> dict:
    toks = TOKEN_RE.findall(src)
    approx = 0
    for tok in toks:
        if tok[0] in "\"'":
            approx += 2 + math.ceil(max(0, len(tok) - 2) / 4)
        elif tok.isalpha() and tok not in COMMON_WORDS and len(tok) > 3:
            approx += math.ceil(len(tok) / 3)
        elif all(ord(c) < 128 for c in tok):
            approx += 1
        else:
            approx += len(tok.encode("utf-8"))  # rare glyph -> byte pieces
    approx += len(re.findall(r"\n[ ]*", src.rstrip("\n")))
    return {"chars": len(src), "bytes": len(src.encode("utf-8")),
            "lexical": len(toks), "approx_bpe": approx}


def report(title, programs):
    rows = {name: measure(src) for name, src in programs.items()}
    base = rows["python"]["approx_bpe"]
    print(f"\n== {title} ==")
    print(f"{'variant':28} {'chars':>6} {'bytes':>6} {'lexical':>8} {'approxBPE':>10} {'vs python':>10}")
    for name, r in rows.items():
        print(f"{name:28} {r['chars']:>6} {r['bytes']:>6} {r['lexical']:>8} "
              f"{r['approx_bpe']:>10} {r['approx_bpe']/base:>9.2f}x")


# v6: pow operator, try/catch, crypto + HTTP headers one-liners
V6_PROGRAMS = {
    "kshana-ascii (canonical)": (
        '??{x:=2**10+3**2;!sha256("abc"),x}:{!ex()}'),
    "python": (
        "import hashlib\n"
        "try:\n"
        "    x = 2 ** 10 + 3 ** 2\n"
        "    print(hashlib.sha256(b'abc').hexdigest(), x)\n"
        "except Exception as e:\n"
        "    print(e)\n"),
}

if __name__ == "__main__":
    report("fib + loop program", PROGRAMS)
    report("v3 data demo (stdin numbers -> sort -> stats)", DEMO_PROGRAMS)
    report("v6 pow + try + sha256", V6_PROGRAMS)
    print("\nMethod: see module docstring. Approx BPE is an estimate, "
          "not a tiktoken measurement.")
