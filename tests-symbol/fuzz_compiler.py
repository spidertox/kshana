#!/usr/bin/env python3
"""Seeded fuzzing for the KSHANA compiler (v6.4).

Mutates seed programs (tests-symbol + examples + self compiler sources)
and feeds them to:
  1. the Python compiler in-process (analyze + codegen + fmt), and
  2. optionally the self-hosted binary (KSHANA_BIN) via check/emit-c/fmt.

A bug is: an unhandled Python exception (anything but KshanaError), a
self-compiler exit code other than 0/1, a sanitizer report, or a hang
(timeout). Clean structured errors are expected and counted.

Usage:
  python3 tests-symbol/fuzz_compiler.py [--cases 5000] [--seed 12345]
  KSHANA_BIN=./kshana-bin python3 tests-symbol/fuzz_compiler.py --self-cases 300
For ASan: build the self compiler with -fsanitize=address,undefined and
point KSHANA_BIN at it (ASAN_OPTIONS=detect_leaks=0 where LSan cannot run).
"""
import argparse
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bootstrap"))
import compiler as C  # noqa: E402

TOKENS = ["x", "y", "i", "f", "s", "b", "ai", "as", "af", "mi", "$g", "^",
          "?", "{", "}", ":", ";", "(", ")", "[", "]", "<<", ">>", "==",
          "!=", "<=", ">=", "&&", "||", "!", "@", "#", "%", "%%", "&", "|",
          "..", "0", "1", "-1", "999999999999999999999", "1e999", "3.14",
          '"str"', '""', "true", "false", "sach", "jhooth", "+=", "-=",
          "*=", "/=", "%=", "**", "//", "/*", "*/", "'a'", "r<i>", "ok(",
          "bad(", "->", "=>", "::", "??", "^^", "!!", "~~", "_", "__",
          "a" * 200, "9" * 100, "\n", "\x01", "é", "क्षण"]


def seeds():
    out = []
    for pat in ("tests-symbol/*.ksh", "examples/*.ksh", "self/*.ksh"):
        for p in sorted(ROOT.glob(pat)):
            out.append((p.name, p.read_text(encoding="utf-8",
                                            errors="replace")))
    return out


def mutate(rng, src):
    kind = rng.randrange(6)
    if kind == 0:
        return " ".join(rng.choice(TOKENS)
                        for _ in range(rng.randrange(1, 60)))
    if kind == 1:
        s = list(src)
        for _ in range(rng.randrange(1, 20)):
            if not s:
                break
            i = rng.randrange(len(s))
            op = rng.randrange(3)
            if op == 0:
                s[i] = rng.choice("{}()[]:;@#%!?^&|<>+-*/=\\\"' \nxyz019")
            elif op == 1:
                s.insert(i, rng.choice(TOKENS))
            else:
                del s[i]
        return "".join(s)
    if kind == 2:
        i, j = rng.randrange(len(src) + 1), rng.randrange(len(src) + 1)
        return src[min(i, j):max(i, j)]
    if kind == 3:
        lines = src.split("\n")
        for _ in range(rng.randrange(1, 8)):
            if not lines:
                break
            i = rng.randrange(len(lines))
            op = rng.randrange(3)
            if op == 0:
                del lines[i]
            elif op == 1:
                lines.insert(i, rng.choice(lines))
            else:
                lines[i] = rng.choice(TOKENS) + " " + lines[i]
        return "\n".join(lines)
    if kind == 4:
        n = rng.choice([10, 50, 100, 500, 2000, 10000])
        return rng.choice([
            "x:=" + "(" * n + "1" + ")" * n,
            "x:=" + "[" * n + "]" * n,
            "?" + "sach{?" * (n // 2) + "sach{!1}" + "}" * (n // 2),
            "$g(x:i):i{^" + "g(" * n + "x" + ")" * n + "}",
            "x:=" + "- " * n + "1",
            "x:=" + "1+" * n + "1",
            'x:s:=' + '"a"+' * n + '"b"',
            "a:ai:=[1]\n!a" + "[0]" * n,
        ]) + "\n>1"
    toks = src.replace("\n", " \n ").split(" ")
    for _ in range(rng.randrange(1, 15)):
        if toks:
            toks[rng.randrange(len(toks))] = rng.choice(TOKENS)
    return " ".join(toks)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", type=int, default=5000)
    ap.add_argument("--self-cases", type=int, default=0)
    ap.add_argument("--seed", type=int, default=12345)
    ap.add_argument("--timeout", type=float, default=5)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    seed_list = seeds()
    bugs = []
    ok = err = 0
    for it in range(args.cases):
        name, src = rng.choice(seed_list)
        code = mutate(rng, src)
        try:
            C.compile_to_c(code, "/tmp/fuzz.ksh")
            C.format_source(code, "/tmp/fuzz.ksh")
            ok += 1
        except C.KshanaError:
            err += 1
        except RecursionError:
            bugs.append((name, "RecursionError", code[:800]))
        except Exception as e:  # noqa: BLE001 - that is the point
            bugs.append((name, f"{type(e).__name__}: {e}", code[:800]))
    print(f"python compiler: {args.cases} cases, {ok} compiled, "
          f"{err} clean errors, {len(bugs)} bugs")
    for b in bugs[:10]:
        print("BUG", b)

    bin_path = os.environ.get("KSHANA_BIN", "")
    if args.self_cases and bin_path:
        small = [(n, s) for n, s in seed_list if len(s) < 20000]
        sok = serr = 0
        env = dict(os.environ)
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "fz.ksh"
            for it in range(args.self_cases):
                name, src = rng.choice(small)
                code = mutate(rng, src)
                f.write_text(code, encoding="utf-8", errors="replace")
                for sub in ("check", "emit-c", "fmt"):
                    try:
                        r = subprocess.run([bin_path, sub, str(f)],
                                           capture_output=True,
                                           timeout=args.timeout, env=env)
                    except subprocess.TimeoutExpired:
                        bugs.append((name, f"{sub} TIMEOUT", code[:800]))
                        continue
                    if r.returncode not in (0, 1) \
                            or b"Sanitizer" in r.stderr \
                            or b"runtime error:" in r.stderr:
                        bugs.append((name, f"{sub} rc={r.returncode} "
                                     + r.stderr.decode(errors="replace")[:300],
                                     code[:800]))
                    elif r.returncode == 0:
                        sok += 1
                    else:
                        serr += 1
        print(f"self compiler ({bin_path}): {args.self_cases} cases x3, "
              f"{sok} ok, {serr} clean errors, "
              f"{len(bugs)} total bugs")
        for b in bugs[:10]:
            print("BUG", b)
    return 1 if bugs else 0


if __name__ == "__main__":
    sys.exit(main())
