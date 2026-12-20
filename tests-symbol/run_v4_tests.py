#!/usr/bin/env python3
"""v4 behaviour tests: --strict warnings, JSON errors, import cycle,
canonical form of new constructs, struct error hints."""
import json, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPILER = str(ROOT / "bootstrap" / "compiler.py")
passed = failed = 0

def run(args, cwd=None):
    return subprocess.run([sys.executable, COMPILER] + args,
                          capture_output=True, text=True, cwd=cwd)

def check(name, cond, detail=""):
    global passed, failed
    print(f"{'PASS' if cond else 'FAIL'} {name}" + (f" {detail}" if not cond else ""))
    passed, failed = passed + cond, failed + (not cond)

with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    warn = td / "warn.ksh"; warn.write_text("x:=1;!2\n")
    r = run(["check", "--json", str(warn)])
    data = json.loads(r.stdout)
    check("strict-warning-json", r.returncode == 0 and data["warnings"]
          and data["warnings"][0]["code"] == "W201", r.stdout + r.stderr)
    r = run(["check", "--strict", str(warn)])
    check("strict-fails", r.returncode == 1 and "W201" in r.stderr, r.stderr)
    clean = td / "clean.ksh"; clean.write_text("x:=1;!x\n")
    check("strict-clean", run(["check", "--strict", str(clean)]).returncode == 0)

    bad = td / "bad.ksh"; bad.write_text("%Point{x:i}\np:=Point{1,2}\n")
    r = run(["check", "--json-errors", str(bad)])
    err = json.loads(r.stderr)["error"]
    check("struct-arity-json", r.returncode == 1 and err["code"] == "E202", r.stderr)

    field = td / "field.ksh"; field.write_text("%Point{x:i}\np:=Point{1};!p.y\n")
    r = run(["check", "--json-errors", str(field)])
    err = json.loads(r.stderr)["error"]
    check("struct-field-json", r.returncode == 1 and "field" in err["message"], r.stderr)

    (td / "a.ksh").write_text('&"b.ksh"\n!1\n')
    (td / "b.ksh").write_text('&"a.ksh"\n!2\n')
    r = run(["check", "--json-errors", str(td / "a.ksh")])
    err = json.loads(r.stderr)["error"]
    check("import-cycle", r.returncode == 1 and err["code"] == "E206", r.stderr)

    missing = td / "missing.ksh"; missing.write_text('&"nope.ksh"\n!1\n')
    r = run(["check", "--json-errors", str(missing)])
    err = json.loads(r.stderr)["error"]
    check("import-missing", r.returncode == 1 and err["code"] == "E901", r.stderr)

    canon = td / "canon.ksh"
    canon.write_text('%Point{x:i}\n&"mod.ksh"\np:=Point{1};?=p.x{1{!p}:{!0}}\n')
    (td / "mod.ksh").write_text("$f(x){^x}\n")
    r = run(["check", "--canonical", str(canon)])
    check("canonical-v4", r.returncode == 0, r.stderr)

print(f"\n{passed}/{passed+failed} v4 tests pass")
sys.exit(1 if failed else 0)
