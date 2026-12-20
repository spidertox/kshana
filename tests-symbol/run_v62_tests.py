#!/usr/bin/env python3
"""v6.2 behaviour tests: embedding/interfaces/Result error cases,
always-on stack trace (JSON + trace()), package manager semver/lockfile/
registry index/update -- python compiler aur (KSHANA_BIN set ho to)
self-hosted binary dono par."""
import json, os, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = [sys.executable, str(ROOT / "bootstrap" / "compiler.py")]
BIN = os.environ.get("KSHANA_BIN", "")
passed = failed = 0

def check(name, cond, detail=""):
    global passed, failed
    print(f"{'PASS' if cond else 'FAIL'} {name}" + (f" {detail}" if not cond else ""))
    passed, failed = passed + bool(cond), failed + (not cond)

def run(cmd, args, cwd=None, env=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    return subprocess.run(cmd + args, capture_output=True, text=True,
                          cwd=cwd, env=e, timeout=180)

ERROR_CASES = [
    ("implements-missing",
     "%%Shape{area():i,name():s}\n%Rect:Shape{w:i}\n"
     "$Rect.area():i{^self.w}\n!Rect{2}.area()\n", "name"),
    ("implements-sig-mismatch",
     "%%Shape{area():i}\n%Rect:Shape{w:i}\n"
     "$Rect.area():s{^\"x\"}\n!1\n", "area"),
    ("ambiguous-promotion",
     "%A{x:i}\n$A.hello():s{^\"a\"}\n%B{y:i}\n$B.hello():s{^\"b\"}\n"
     "%C{+A,+B}\nc:=C{1,2}\n!c.hello()\n", "ambiguous"),
    ("duplicate-embedded-field",
     "%A{x:i}\n%B{+A,x:i}\n!1\n", "x"),
    ("bad-without-context",
     "x:=bad(\"msg\")\n!x\n", "bad"),
    ("iface-method-on-interface",
     "%%Shape{area():i}\n$Shape.area():i{^0}\n!1\n", "Shape"),
    ("result-field-readonly",
     "r:ri:=ok(1)\nr.ok=false\n!r\n", "ok"),
    ("embed-cycle",
     "%A{+B}\n%B{+A}\n!1\n", "cycle"),
    ("iface-embed-cycle",
     "%%A{+B}\n%%B{+A}\n!1\n", "cycle"),
]

RUNTIME_CASES = [
    ("iface-nil-call-r109",
     "%%Shape{area():i}\n%Rect:Shape{w:i}\n$Rect.area():i{^self.w}\n"
     "$none():Shape{?false{^Rect{0}}}\n!none().area()\n", "R109"),
    ("result-must-r108",
     "r:ri:=bad(\"boom\")\n!r.must()\n", "R108"),
]

def compiler_suites(label, cmd, td):
    td.mkdir(parents=True, exist_ok=True)
    for name, src, needle in ERROR_CASES:
        f = td / (name + ".ksh"); f.write_text(src)
        r = run(cmd, ["check", str(f)])
        check(f"{label}-{name}", r.returncode != 0 and needle in r.stderr,
              r.stdout + r.stderr)
    for name, src, needle in RUNTIME_CASES:
        f = td / (name + ".ksh"); f.write_text(src)
        r = run(cmd, ["run", str(f)])
        check(f"{label}-{name}", r.returncode != 0 and needle in r.stderr,
              r.stdout + r.stderr)
    # stack trace hamesha: JSON error mein stack, bina --debug ke
    f = td / "trace.ksh"
    f.write_text("$inner():i{^1/0}\n$mid():i{^inner()}\n"
                 "$outer():i{^mid()}\n!outer()\n")
    r = run(cmd, ["--json-errors", "run", str(f)])
    try:
        err = json.loads(r.stderr.strip().splitlines()[-1])["error"]
        stack = err.get("stack", [])
    except Exception:
        stack = []
    check(f"{label}-trace-json-stack",
          stack == ["main:1", "outer:3", "mid:2", "inner:1"],
          r.stdout + r.stderr)
    # trace() builtin try ke baad
    f.write_text("$inner():i{^1/0}\n$outer():i{^inner()}\n"
                 "??{!outer()}:{!ex()}\n!trace()\n")
    r = run(cmd, ["run", str(f)])
    check(f"{label}-trace-builtin",
          r.stdout == "division by zero\nmain:1 > outer:2 > inner:1\n",
          r.stdout + r.stderr)

def pkg_suite(label, cmd, td):
    td.mkdir(parents=True, exist_ok=True)
    # local libs: mylib (dep par nirbhar) + dep
    dep = td / "dep"; dep.mkdir()
    (dep / "dep.ksh").write_text("$depval():i{^40}\n")
    (dep / "kshana.json").write_text(
        json.dumps({"name": "dep", "version": "1.1.0"}))
    lib = td / "mylib"; lib.mkdir()
    (lib / "mylib.ksh").write_text('&"pkg:dep"\n$answer():i{^depval()+2}\n')
    (lib / "kshana.json").write_text(json.dumps(
        {"name": "mylib", "version": "1.2.0",
         "dependencies": {"dep": f"{dep}@^1.0.0"}}))
    proj = td / "proj"; proj.mkdir()
    (proj / "kshana.json").write_text(json.dumps(
        {"name": "proj",
         "dependencies": {"mylib": f"{lib}@^1.0.0"}}))
    (proj / "main.ksh").write_text('&"pkg:mylib"\n!answer()\n')
    home = {"HOME": str(td / "home")}
    r = run(cmd, ["install"], cwd=proj, env=home)
    check(f"{label}-pkg-manifest-install",
          r.returncode == 0 and "installed mylib@1.2.0" in r.stdout
          and "installed dep@1.1.0" in r.stdout, r.stdout + r.stderr)
    lock = json.loads((proj / "kshana.lock").read_text())
    check(f"{label}-pkg-lockfile",
          lock["version"] == 1
          and lock["packages"]["mylib"]["version"] == "1.2.0"
          and lock["packages"]["mylib"]["constraint"] == "^1.0.0"
          and lock["packages"]["dep"]["version"] == "1.1.0",
          json.dumps(lock))
    r = run(cmd, ["run", "main.ksh"], cwd=proj, env=home)
    check(f"{label}-pkg-import", r.stdout == "42\n", r.stdout + r.stderr)
    r = run(cmd, ["list"], cwd=proj, env=home)
    check(f"{label}-pkg-list",
          "mylib\t1.2.0\tmylib.ksh" in r.stdout
          and "dep\t1.1.0\tdep.ksh" in r.stdout, r.stdout + r.stderr)
    # constraint fail: local version satisfy nahi karta
    r = run(cmd, ["install", f"{lib}@^2.0.0"], cwd=proj, env=home)
    check(f"{label}-pkg-constraint-fail", r.returncode != 0,
          r.stdout + r.stderr)
    # locked: packages mita kar lockfile se wapas
    subprocess.run(["rm", "-rf", str(td / "home" / ".kshana" / "packages")])
    r = run(cmd, ["install", "--locked"], cwd=proj, env=home)
    check(f"{label}-pkg-locked", r.returncode == 0, r.stdout + r.stderr)
    r = run(cmd, ["run", "main.ksh"], cwd=proj, env=home)
    check(f"{label}-pkg-locked-run", r.stdout == "42\n", r.stdout + r.stderr)
    # update: up to date
    r = run(cmd, ["update"], cwd=proj, env=home)
    check(f"{label}-pkg-update",
          r.returncode == 0 and "already up to date" in r.stdout,
          r.stdout + r.stderr)
    # remove: manifest + lock saaf
    r = run(cmd, ["remove", "mylib"], cwd=proj, env=home)
    manifest = json.loads((proj / "kshana.json").read_text())
    lock = json.loads((proj / "kshana.lock").read_text())
    check(f"{label}-pkg-remove",
          r.returncode == 0 and "mylib" not in manifest["dependencies"]
          and "mylib" not in lock["packages"], r.stdout + r.stderr)

    # git repo + registry index + semver resolution + branch pin
    gitlib = td / "gitlib"; gitlib.mkdir()
    def git(*args):
        subprocess.run(["git", "-C", str(gitlib)] + list(args),
                       capture_output=True, text=True, check=True,
                       env={**os.environ, "GIT_AUTHOR_NAME": "t",
                            "GIT_AUTHOR_EMAIL": "t@t",
                            "GIT_COMMITTER_NAME": "t",
                            "GIT_COMMITTER_EMAIL": "t@t"})
    git("init", "-q", "-b", "main")
    for ver, val in [("1.0.0", 1), ("1.2.0", 2), ("2.0.0", 3)]:
        (gitlib / "gitlib.ksh").write_text(f"$gv():i{{^{val}}}\n")
        (gitlib / "kshana.json").write_text(
            json.dumps({"name": "gitlib", "version": ver}))
        git("add", "-A"); git("commit", "-qm", ver); git("tag", "v" + ver)
    git("checkout", "-qb", "dev")
    (gitlib / "gitlib.ksh").write_text("$gv():i{^99}\n")
    git("add", "-A"); git("commit", "-qm", "dev")
    git("checkout", "-q", "main")
    proj2 = td / "proj2"; proj2.mkdir()
    (proj2 / "kshana-index.json").write_text(json.dumps(
        {"packages": {"gitlib": {"source": str(gitlib),
                                 "versions": ["1.0.0", "1.2.0", "2.0.0"]}}}))
    home2 = {"HOME": str(td / "home2")}
    r = run(cmd, ["install", "gitlib@^1.0.0", "--save"], cwd=proj2, env=home2)
    lock = json.loads((proj2 / "kshana.lock").read_text())
    check(f"{label}-pkg-index-semver",
          r.returncode == 0
          and lock["packages"]["gitlib"]["version"] == "1.2.0"
          and lock["packages"]["gitlib"]["ref"] == "v1.2.0"
          and len(lock["packages"]["gitlib"]["commit"]) == 40,
          r.stdout + r.stderr + json.dumps(lock))
    r = run(cmd, ["install", "gitlib@^3.0.0"], cwd=proj2, env=home2)
    check(f"{label}-pkg-no-matching-version",
          r.returncode != 0 and "available: 1.0.0, 1.2.0, 2.0.0" in r.stderr,
          r.stdout + r.stderr)
    r = run(cmd, ["install", f"{gitlib}#dev", "--force", "--save"],
            cwd=proj2, env=home2)
    (proj2 / "use.ksh").write_text('&"pkg:gitlib"\n!gv()\n')
    r2 = run(cmd, ["run", "use.ksh"], cwd=proj2, env=home2)
    check(f"{label}-pkg-branch-pin",
          r.returncode == 0 and r2.stdout == "99\n",
          r.stdout + r.stderr + r2.stdout + r2.stderr)
    r = run(cmd, ["update", "gitlib"], cwd=proj2, env=home2)
    check(f"{label}-pkg-update-branch",
          r.returncode == 0 and "already up to date" in r.stdout,
          r.stdout + r.stderr)
    # index mein nahi hai
    r = run(cmd, ["install", "nosuchpkg@^1.0.0"], cwd=proj2, env=home2)
    check(f"{label}-pkg-index-missing", r.returncode != 0,
          r.stdout + r.stderr)

with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    compiler_suites("py", PY, td / "py")
    pkg_suite("py", PY, td / "pkgpy")
    if BIN:
        compiler_suites("self", [BIN], td / "self")
        pkg_suite("self", [BIN], td / "pkgself")

print(f"\n{passed}/{passed+failed} tests pass")
sys.exit(1 if failed else 0)
