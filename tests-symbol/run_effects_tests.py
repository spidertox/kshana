#!/usr/bin/env python3
"""Phase-1 effects tool tests: pure/declared/transitive/unknown/unused."""
import json, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TOOL = [sys.executable, str(ROOT / "scripts" / "effects_audit.py")]
passed = failed = 0
def check(name, cond, detail=""):
    global passed, failed
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f" {detail}"))
    passed, failed = passed + bool(cond), failed + (not cond)
def run(src):
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "t.ksh"; f.write_text(src)
        r = subprocess.run(TOOL + [str(f)], capture_output=True, text=True)
        return r.returncode, json.loads(r.stdout)
rc, out = run('#pure\n$p(s:s):i{^|s|}\n')
check("pure-ok", rc == 0 and out["ok"], out)
rc, out = run('#pure\n$p(u:s):s{^hget(u)}\n')
check("pure-net-rejected", rc == 1 and out["diagnostics"][0]["code"] == "KSH-EFFECT-001", out)
rc, out = run('#needs Net\n$f(u:s):s{^hget(u)}\n#needs Net Stdio\n$g(u:s){!$f(u)}\n')
check("declared-transitive-ok", rc == 0 and out["ok"], out)
rc, out = run('#needs Net\n$f(u:s):s{^hget(u)}\n#pure\n$g(u:s):s{^$f(u)}\n')
check("transitive-violation", rc == 1 and "transitively" in out["diagnostics"][0]["message"], out)
# note: $f call form above may parse as edge f; also plain form
rc, out = run('#needs Net\n$f(u:s):s{^hget(u)}\n#pure\n$g(u:s):s{^f(u)}\n')
check("transitive-plain", rc == 1, out)
rc, out = run('#needs Bogus\n$f():i{^1}\n')
check("unknown-cap", rc == 1 and any(d["code"] == "KSH-EFFECT-002" for d in out["diagnostics"]), out)
rc, out = run('#needs Net\n$f():i{^1}\n')
check("unused-warning", rc == 0 and any(d["code"] == "KSH-EFFECT-003" for d in out["diagnostics"]), out)
rc, out = run('$f(u:s):s{^hget(u)}\n')
fn = [a for a in out["audit"]["functions"] if a["function"] == "f"][0]
check("unannotated-audited", rc == 0 and fn["inferred"] == ["Net"], out)
print(f"{passed}/{passed+failed} effects tests passed")
sys.exit(1 if failed else 0)
