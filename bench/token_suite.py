#!/usr/bin/env python3
"""Agent token-efficiency suite (v7.2): 20 equivalent programs in
KSHANA canonical ASCII vs idiomatic Python.

Method (same estimator as bench/token_compare.py, NO real BPE):
- chars / UTF-8 bytes / lexical tokens
- approx BPE: ASCII operator = 1, short/common identifier = 1,
  uncommon word = ceil(len/3), string content = ceil(len/4),
  newline+indent run = 1. This is an ESTIMATE with stated
  assumptions, labeled approx-BPE everywhere; it is not a tiktoken
  measurement and must not be quoted as one.
Both sides are validated: Python via ast.parse, KSHANA via
`kshana check` (KSHANA_BIN env, ./kshana-bin, or the Python seed).
Programs are equivalent in behaviour, written idiomatically for
each language (not transliterations, no golfing either side)."""
import ast
import os
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from token_compare import measure  # noqa: E402

PROGRAMS = [
    ("fib-recursive",
     "$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}!fib(20)",
     "def fib(n):\n    if n < 2:\n        return n\n"
     "    return fib(n - 1) + fib(n - 2)\nprint(fib(20))\n"),
    ("loop-sum",
     "t:=0;@i:1..100{t+=i}!t",
     "total = 0\nfor i in range(1, 101):\n    total += i\nprint(total)\n"),
    ("primes-sieve",
     "n:=50;s:ab:=[];@i:0..n{s<<true}s[0]:=false;s[1]:=false;"
     "@i:2..n{?s[i]{j:=i*i;~j<=n{s[j]:=false;j+=i}}}"
     "@i:2..n{?s[i]{!i}}",
     "n = 50\nsieve = [True] * (n + 1)\nsieve[0] = sieve[1] = False\n"
     "for i in range(2, n + 1):\n    if sieve[i]:\n"
     "        for j in range(i * i, n + 1, i):\n            sieve[j] = False\n"
     "for i in range(2, n + 1):\n    if sieve[i]:\n        print(i)\n"),
    ("fizzbuzz",
     "@i:1..15{?i%15==0{!\"FizzBuzz\"}:?i%3==0{!\"Fizz\"}"
     ":?i%5==0{!\"Buzz\"}:{!i}}",
     "for i in range(1, 16):\n    if i % 15 == 0:\n        print('FizzBuzz')\n"
     "    elif i % 3 == 0:\n        print('Fizz')\n"
     "    elif i % 5 == 0:\n        print('Buzz')\n    else:\n        print(i)\n"),
    ("string-reverse-words",
     "w:=sp(\"the quick brown fox\",\" \");rev(w);!jn(w,\" \")",
     "words = 'the quick brown fox'.split(' ')\nwords.reverse()\n"
     "print(' '.join(words))\n"),
    ("word-frequency",
     "m:mi:={};@w:sp(\"a b a c b a\",\" \"){m[w]:=mget(m,w,0)+1}!m",
     "counts = {}\nfor w in 'a b a c b a'.split(' '):\n"
     "    counts[w] = counts.get(w, 0) + 1\nprint(counts)\n"),
    ("sort-stats",
     "a:=[5,2,8,1,9,3];sort(a);!a,\"min\",a[0],\"max\",a[-1],"
     "\"avg\",sum(a)/|a|",
     "a = [5, 2, 8, 1, 9, 3]\na.sort()\nprint(a, 'min', a[0], 'max', a[-1],"
     " 'avg', sum(a) / len(a))\n"),
    ("binary-search",
     "$bs(a:ai,x:i):i{lo:=0;hi:=|a|-1;~lo<=hi{mid:=(lo+hi)/2;"
     "?a[mid]==x{^mid}:?a[mid]<x{lo:=mid+1}:{hi:=mid-1}}^-1}"
     "!bs([1,3,5,7,9],7),bs([1,3,5,7,9],4)",
     "def bs(a, x):\n    lo, hi = 0, len(a) - 1\n    while lo <= hi:\n"
     "        mid = (lo + hi) // 2\n        if a[mid] == x:\n"
     "            return mid\n        elif a[mid] < x:\n            lo = mid + 1\n"
     "        else:\n            hi = mid - 1\n    return -1\n"
     "print(bs([1, 3, 5, 7, 9], 7), bs([1, 3, 5, 7, 9], 4))\n"),
    ("gcd-lcm",
     "$gcd(a,b){~b!=0{t:=b;b:=a%b;a:=t}^a}!gcd(1071,462),1071*462/gcd(1071,462)",
     "def gcd(a, b):\n    while b:\n        a, b = b, a % b\n    return a\n"
     "print(gcd(1071, 462), 1071 * 462 // gcd(1071, 462))\n"),
    ("factorial-big",
     "f:=1;@i:1..20{f*=i}!f",
     "f = 1\nfor i in range(1, 21):\n    f *= i\nprint(f)\n"),
    ("read-numbers-stats",
     "a:af:=[];~!eof(){a<<rdf()}sort(a);!|a|,sum(a)/|a|,a[|a|/2]",
     "import sys\na = [float(x) for x in sys.stdin.read().split()]\n"
     "a.sort()\nprint(len(a), sum(a) / len(a), a[len(a) // 2])\n"),
    ("json-extract",
     "j:=fr(\"data.json\");!jget(j,\"user.name\"),jnum(j,\"user.age\"),"
     "jkeys(j,\"user\")",
     "import json\nwith open('data.json') as f:\n    data = json.load(f)\n"
     "print(data['user']['name'], data['user']['age'], "
     "list(data['user'].keys()))\n"),
    ("file-lines-filter",
     "@l:sp(fr(\"log.txt\"),\"\\n\"){?has(l,\"ERROR\"){!l}}",
     "with open('log.txt') as f:\n    for line in f:\n"
     "        if 'ERROR' in line:\n            print(line.rstrip())\n"),
    ("http-get-json",
     "r:=hget(\"https://api.example.com/users/1\");!jget(r,\"name\")",
     "import json\nimport urllib.request\n"
     "with urllib.request.urlopen('https://api.example.com/users/1') as resp:\n"
     "    data = json.loads(resp.read())\nprint(data['name'])\n"),
    ("regex-extract",
     "s:=\"order 12345 total 678\";!rxf(s,\"[0-9]+\"),rxm(s,\"total\")",
     "import re\ns = 'order 12345 total 678'\n"
     "print(re.search(r'[0-9]+', s).group(), bool(re.search('total', s)))\n"),
    ("try-catch-div",
     "$div(a,b){?b==0{thr(\"zero se divide\")}^a/b}"
     "??{!div(10,0)}:{!\"error:\",ex()}",
     "def div(a, b):\n    if b == 0:\n        raise ValueError('zero se divide')\n"
     "    return a // b\ntry:\n    print(div(10, 0))\n"
     "except ValueError as e:\n    print('error:', e)\n"),
    ("struct-point",
     "%Point{x:i,y:i}$Point.dist2():i{^self.x*self.x+self.y*self.y}"
     "p:=Point{3,4};!p,p.dist2()",
     "class Point:\n    def __init__(self, x, y):\n        self.x = x\n"
     "        self.y = y\n    def dist2(self):\n"
     "        return self.x * self.x + self.y * self.y\n"
     "p = Point(3, 4)\nprint(p.x, p.y, p.dist2())\n"),
    ("matrix-sum",
     "m:=[[1,2,3],[4,5,6]];t:=0;@row:m{@v:row{t+=v}}!t",
     "m = [[1, 2, 3], [4, 5, 6]]\ntotal = 0\nfor row in m:\n"
     "    for v in row:\n        total += v\nprint(total)\n"),
    ("csv-column-sum",
     "t:=0;@l:sp(fr(\"sales.csv\"),\"\\n\"){?|l|>0{p:=sp(l,\",\");"
     "?|p|>=2{t+=ti(p[1])}}}!t",
     "total = 0\nwith open('sales.csv') as f:\n    for line in f:\n"
     "        parts = line.strip().split(',')\n"
     "        if len(parts) >= 2:\n            total += int(parts[1])\n"
     "print(total)\n"),
    ("sha256-hash",
     "!sha256(\"namaste\"),|sha256(\"namaste\")|",
     "import hashlib\nh = hashlib.sha256(b'namaste').hexdigest()\n"
     "print(h, len(h))\n"),
]


def validate():
    root = Path(__file__).resolve().parent.parent
    kbin = os.environ.get("KSHANA_BIN", "")
    if kbin:
        cmd = [kbin, "check"]
    elif (root / "kshana-bin").exists():
        cmd = [str(root / "kshana-bin"), "check"]
    else:
        cmd = [sys.executable, str(root / "bootstrap" / "compiler.py"),
               "check"]
    bad = []
    with tempfile.TemporaryDirectory() as td:
        for name, ksh, py in PROGRAMS:
            try:
                ast.parse(py)
            except SyntaxError as e:
                bad.append(f"{name}: python {e}")
            f = Path(td) / (name + ".ksh")
            f.write_text(ksh + "\n")
            r = subprocess.run(cmd + [str(f)], capture_output=True,
                               text=True, timeout=60)
            if r.returncode != 0:
                bad.append(f"{name}: kshana {r.stderr.strip()}")
    return bad


def main():
    bad = validate()
    if bad:
        print("VALIDATION FAILURES:")
        for b in bad:
            print(" ", b)
        return 1
    print(f"{'program':24} {'ksh chars':>9} {'py chars':>9} "
          f"{'ksh approxBPE':>13} {'py approxBPE':>12} {'ratio':>6}")
    ratios, k_tot, p_tot = [], 0, 0
    for name, ksh, py in PROGRAMS:
        km, pm = measure(ksh), measure(py)
        ratio = km["approx_bpe"] / pm["approx_bpe"]
        ratios.append(ratio)
        k_tot += km["approx_bpe"]
        p_tot += pm["approx_bpe"]
        print(f"{name:24} {km['chars']:>9} {pm['chars']:>9} "
              f"{km['approx_bpe']:>13} {pm['approx_bpe']:>12} {ratio:>6.2f}")
    print(f"\n{len(PROGRAMS)} programs, all validated "
          f"(python ast + kshana check)")
    print(f"total approx-BPE: kshana {k_tot} vs python {p_tot} "
          f"= {k_tot / p_tot:.2f}x")
    print(f"median per-program ratio: {statistics.median(ratios):.2f}x; "
          f"kshana smaller in {sum(1 for r in ratios if r < 1)}"
          f"/{len(ratios)}")
    print("NOTE: approx-BPE is an estimate (see docstring), "
          "not a tiktoken measurement.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
