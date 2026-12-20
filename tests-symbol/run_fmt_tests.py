#!/usr/bin/env python3
"""fmt verify: har test (legacy + symbol) canonical form mein badle,
fmt idempotent ho, canonical check pass ho, aur output wahi rahe."""
import subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
files = sorted((ROOT / "tests").glob("*.ksh")) + \
    sorted((ROOT / "tests-symbol").glob("*.ksh"))
passed = failed = 0
for f in files:
    fmt1 = subprocess.run([sys.executable, str(ROOT / "bootstrap" / "compiler.py"), "fmt", str(f)],
                          capture_output=True, text=True)
    if fmt1.returncode != 0:
        print(f"FAIL {f.name}: fmt error\n{fmt1.stderr}"); failed += 1; continue
    with tempfile.TemporaryDirectory() as td:
        canon = Path(td) / "canon.ksh"
        canon.write_text(fmt1.stdout, encoding="utf-8")
        fmt2 = subprocess.run([sys.executable, str(ROOT / "bootstrap" / "compiler.py"), "fmt", str(canon)],
                              capture_output=True, text=True)
        check = subprocess.run([sys.executable, str(ROOT / "bootstrap" / "compiler.py"),
                                "check", "--canonical", str(canon)],
                               capture_output=True, text=True)
        stdin_file = f.with_suffix(".stdin")
        stdin_data = stdin_file.read_text(encoding="utf-8") if stdin_file.is_file() else None
        binary = Path(td) / "prog"
        build = subprocess.run([sys.executable, str(ROOT / "bootstrap" / "compiler.py"), "build",
                                str(canon), "-o", str(binary)],
                               capture_output=True, text=True)
        run = subprocess.run([str(binary)], input=stdin_data,
                             capture_output=True, text=True, timeout=60) \
            if build.returncode == 0 else None
        expected = f.with_suffix(".expected").read_text(encoding="utf-8")
    ok = (fmt2.stdout == fmt1.stdout and check.returncode == 0
          and run is not None and run.stdout == expected and run.returncode == 0)
    print(f"{'PASS' if ok else 'FAIL'} fmt {f.parent.name}/{f.name}")
    if not ok:
        failed += 1
        print(f"  idempotent={fmt2.stdout == fmt1.stdout} canonical={check.returncode == 0} "
              f"output={run.stdout if run else None!r} expected={expected!r}")
        print("  formatted:", fmt1.stdout)
    else:
        passed += 1
print(f"\n{passed}/{passed+failed} fmt tests pass")
sys.exit(1 if failed else 0)
