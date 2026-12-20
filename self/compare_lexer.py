#!/usr/bin/env python3
"""Compare self/lexer.ksh (compiled by the Python compiler) token-for-token
against compiler.py's Lexer, on every .ksh file in the repo."""
import subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from compiler import Lexer, KshanaError

def esc(s):
    return (s.replace("\\", "\\\\").replace("|", "\\|")
             .replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r"))

def py_tokens(path):
    src = path.read_text(encoding="utf-8")
    out = []
    for t in Lexer(src, str(path)).tokenize():
        v = "" if t.value is None else str(t.value)
        if t.kind == "NUMBER" and isinstance(t.value, float):
            v = format(t.value, ".15g")
            if not any(ch in v for ch in ".eE"): v += ".0"
        out.append(f"{t.kind}|{esc(v)}|{t.line}|{t.col}")
    return out

def main():
    files = sorted(p for p in ROOT.rglob("*.ksh") if ".git" not in str(p))
    with tempfile.TemporaryDirectory() as td:
        binary = Path(td) / "klexer"
        build = subprocess.run([sys.executable, str(ROOT / "bootstrap" / "compiler.py"), "build",
                                str(ROOT / "self" / "lexer.ksh"), "-o", str(binary)],
                               capture_output=True, text=True)
        if build.returncode != 0:
            print("FAIL build self/lexer.ksh\n", build.stderr); return 1
        passed = failed = skipped = 0
        for f in files:
            try:
                expected = py_tokens(f)
            except KshanaError as e:
                print(f"SKIP {f.relative_to(ROOT)} (python lexer error: {e.code})")
                skipped += 1; continue
            run = subprocess.run([str(binary), str(f)], capture_output=True, text=True)
            got = run.stdout.splitlines()
            if run.returncode == 0 and got == expected:
                print(f"PASS {f.relative_to(ROOT)} ({len(expected)} tokens)")
                passed += 1
            else:
                failed += 1
                print(f"FAIL {f.relative_to(ROOT)} rc={run.returncode} {run.stderr.strip()}")
                for i, (a, b) in enumerate(zip(expected, got)):
                    if a != b:
                        print(f"  first diff at token {i}: python={a!r} kshana={b!r}")
                        break
                if len(expected) != len(got):
                    print(f"  token count python={len(expected)} kshana={len(got)}")
        print(f"\n{passed} pass, {failed} fail, {skipped} skip ({len(files)} files)")
        return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
