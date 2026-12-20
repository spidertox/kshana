#!/usr/bin/env python3
"""Run every test suite with the KSHANA-written compiler binary.
Usage: run_self_tests.py /path/to/kshana-self-binary"""
import subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
BIN = sys.argv[1] if len(sys.argv) > 1 else "/tmp/kshana-self"
def run_file(f):
    stdin = f.with_suffix(".stdin")
    inp = stdin.read_text() if stdin.exists() else ""
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "prog"
        b = subprocess.run([BIN, "build", str(f), "-o", str(out)], capture_output=True, text=True, timeout=120)
        if b.returncode != 0: return f"build fail: {b.stderr.strip()[:300]}"
        r = subprocess.run([str(out)], input=inp, capture_output=True, text=True, timeout=30)
        return r.stdout
total = passed = 0
for suite in ["tests", "tests-symbol"]:
    for f in sorted((ROOT / suite).glob("*.ksh")):
        exp = f.with_suffix(".expected")
        if not exp.exists(): continue
        total += 1
        got = run_file(f)
        if got == exp.read_text(): passed += 1; print(f"PASS {suite}/{f.name}")
        else: print(f"FAIL {suite}/{f.name}\n expected={exp.read_text()!r}\n got={got!r}")
# emit-c identical vs Python on every .ksh (except fixtures that error)
ident = checked = 0
for f in sorted(ROOT.rglob("*.ksh")):
    py = subprocess.run([str(ROOT/"kshana"), "emit-c", str(f)], capture_output=True, text=True, timeout=60)
    sf = subprocess.run([BIN, "emit-c", str(f)], capture_output=True, text=True, timeout=180)
    if py.returncode != 0:
        ok = sf.returncode != 0
        print(("PASS" if ok else "FAIL"), "error-parity", f.relative_to(ROOT))
        total += 1; passed += 1 if ok else 0
        continue
    checked += 1; total += 1
    if sf.stdout == py.stdout: ident += 1; passed += 1
    else: print("FAIL emit-c diff", f.relative_to(ROOT), sf.stderr[:200])
print(f"\n{passed}/{total} pass; emit-c byte-identical {ident}/{checked}")
sys.exit(0 if passed == total else 1)
