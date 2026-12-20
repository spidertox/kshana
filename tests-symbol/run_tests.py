#!/usr/bin/env python3
"""Har .ksh test ko native binary mein compile karke output verify karo."""
import subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
tests = sorted((ROOT / "tests-symbol").glob("*.ksh"))
passed = failed = 0
for test in tests:
    expected = test.with_suffix(".expected").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as td:
        binary = Path(td) / "prog"
        build = subprocess.run([sys.executable, str(ROOT / "bootstrap" / "compiler.py"), "build",
                                str(test), "-o", str(binary)],
                               capture_output=True, text=True)
        if build.returncode != 0:
            print(f"FAIL {test.name}: compile error\n{build.stderr}")
            failed += 1
            continue
        start = time.perf_counter()
        stdin_file = test.with_suffix(".stdin")
        stdin_data = stdin_file.read_text(encoding="utf-8") if stdin_file.is_file() else None
        run = subprocess.run([str(binary)], input=stdin_data,
                             capture_output=True, text=True, timeout=60)
        elapsed = time.perf_counter() - start
    if run.stdout == expected and run.returncode == 0:
        print(f"PASS {test.name} ({elapsed*1000:.1f} ms)")
        passed += 1
    else:
        print(f"FAIL {test.name}\n  expected: {expected!r}\n  got:      {run.stdout!r}")
        failed += 1
print(f"\n{passed}/{passed+failed} tests pass")
sys.exit(1 if failed else 0)
