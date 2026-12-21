#!/usr/bin/env python3
"""v8.53 tests: first-run experience (ecosystem maturity).

Audit (fresh dir, v8.52): install.sh took ~16.6s then suggested
`run examples/data.ksh`, which blocks on stdin / crashes on empty
stdin (-nan + index error); --help was one usage wall with no
command descriptions; `version`/`doctor` were treated as file
commands; unknown commands had no did-you-mean; extra arguments
were silently ignored (self compiler); running a directory said
"source file UTF-8 nahi hai (NUL byte)"; a missing C compiler said
"report this as a compiler bug"; &"stdlib/kjson.ksh" resolved only
relative to the importing file, so stdlib imports broke outside
the repo root and for installed binaries (Termux even installs
stdlib to share/kshana/stdlib, which the compiler never searched);
docs/REGISTRY.md worked example ran publish from the wrong
directory; did-you-mean suggested 'csprng' for 'prnt'.
Fixes, both compilers: kshana doctor [--json], full --help +
help <command>, version subcommand, unknown-command/flag
did-you-mean, extra-argument and directory errors with hints,
cc-missing preflight, stdlib search path, install.sh --prefix
copies stdlib to share/kshana/stdlib, data.ksh empty-stdin guard,
corrected quickstart/registry docs. Offline."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = [sys.executable, str(ROOT / "bootstrap" / "compiler.py")]
BIN = os.environ.get("KSHANA_BIN", "")
passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    print(f"{'PASS' if cond else 'FAIL'} {name}"
          + (f" {detail}" if not cond else ""))
    passed, failed = passed + bool(cond), failed + (not cond)


def run(cmd, args, cwd, home, timeout=180, inp=None, extra_env=None):
    env = {**os.environ, "HOME": str(home),
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    if extra_env:
        env.update(extra_env)
    return subprocess.run(cmd + args, capture_output=True, text=True,
                          cwd=cwd, env=env, timeout=timeout, input=inp)


def suite(label, cmd, td):
    td = Path(td)
    home = td / "home"; home.mkdir(parents=True)
    work = td / "work"; work.mkdir(parents=True)
    hello = work / "hello.ksh"
    hello.write_text('!"hello",40+2\n')

    r = run(cmd, ["--help"], work, home)
    r2 = run(cmd, ["help", "run"], work, home)
    r3 = run(cmd, ["help", "boguscmd"], work, home)
    check(f"{label} help lists commands + topics",
          r.returncode == 0 and "doctor" in r.stdout
          and "first run" in r.stdout and "kshana run hello.ksh" in r.stdout
          and r2.returncode == 0 and "usage: kshana run" in r2.stdout
          and r3.returncode == 2 and "unknown command" in r3.stderr,
          r.stdout + r.stderr + r2.stdout + r3.stderr)

    r = run(cmd, ["version"], work, home)
    r2 = run(cmd, ["--version"], work, home)
    check(f"{label} version subcommand + flag",
          r.returncode == 0 and r.stdout.strip() == "Kshana 8.53.0"
          and r2.stdout.strip() == "Kshana 8.53.0",
          r.stdout + r.stderr + r2.stdout)

    r = run(cmd, ["doctor"], work, home)
    try:
        rj = run(cmd, ["doctor", "--json"], work, home)
        doc = json.loads(rj.stdout)
        jok = (doc["ok"] and doc["version"] == "8.53.0"
               and doc["cc"]["ok"] and doc["cc"]["path"]
               and doc["stdlib_modules"] >= 50 and doc["cache_ok"]
               and "curl" in doc and "git" in doc)
    except Exception as e:  # noqa: BLE001
        jok, doc = False, str(e)
    check(f"{label} doctor text + json",
          r.returncode == 0 and "ok   cc:" in r.stdout
          and "stdlib:" in r.stdout and "doctor: ok" in r.stdout and jok,
          r.stdout + r.stderr + str(doc))

    r = run(cmd, ["rn", "hello.ksh"], work, home)
    r2 = run(cmd, [], work, home)
    r3 = run(cmd, ["run", "--bogus-flag", "hello.ksh"], work, home)
    check(f"{label} unknown command did-you-mean / no-args / bad flag",
          r.returncode == 2 and "did you mean 'kshana run'" in r.stderr
          and r2.returncode == 2 and "--help" in r2.stderr
          and r3.returncode == 2,
          r.stderr + r2.stderr + r3.stderr)

    r = run(cmd, ["check", str(hello), "extra"], work, home)
    r2 = run(cmd, ["run", "nope.ksh"], work, home)
    r3 = run(cmd, ["run", str(work)], work, home)
    check(f"{label} extra arg / missing file / directory hints",
          r.returncode == 2 and "unexpected" in (r.stdout + r.stderr)
          or (r.returncode == 2 and "unrecognized" in r.stderr)
          and r2.returncode == 1 and "hint:" in r2.stderr
          and r3.returncode == 1 and "directory" in r3.stderr,
          r.stdout + r.stderr + r2.stderr + r3.stderr)

    # stdlib import from outside the repo (the big first-run gap)
    prog = work / "usestd.ksh"
    prog.write_text('&"stdlib/kjson.ksh"\n'
                    '!kjstringify(kjparse("{\\"a\\":1}"))\n')
    r = run(cmd, ["run", str(prog)], work, home)
    prog.write_text('&"stdlib/nope.ksh"\n!1\n')
    r2 = run(cmd, ["run", str(prog)], work, home)
    check(f"{label} stdlib search path + missing-module hint",
          r.returncode == 0 and r.stdout.strip() == '{"a":1}'
          and r2.returncode == 1 and "doctor" in r2.stderr,
          r.stdout + r.stderr + r2.stderr)

    # KSHANA_STDLIB override points at a copied module dir
    mylib = td / "mylib"; mylib.mkdir()
    (mylib / "khello.ksh").write_text('$khello():s{^"from-env"}\n')
    prog.write_text('&"stdlib/khello.ksh"\n!khello()\n')
    r = run(cmd, ["run", str(prog)], work, home,
            extra_env={"KSHANA_STDLIB": str(mylib)})
    check(f"{label} KSHANA_STDLIB override",
          r.returncode == 0 and r.stdout.strip() == "from-env",
          r.stdout + r.stderr)

    # no C compiler: clear install hint, not "compiler bug"
    r = run(cmd, ["run", "--no-cache", str(hello)], work, home,
            extra_env={"PATH": "/nonexistent"})
    r2 = run(cmd, ["doctor"], work, home,
             extra_env={"PATH": "/nonexistent"})
    check(f"{label} cc missing preflight + doctor FAIL",
          r.returncode == 1 and "C compiler nahi mila" in r.stderr
          and "doctor" in r.stderr and "compiler bug" not in r.stderr
          and r2.returncode == 1 and "FAIL cc" in r2.stdout,
          r.stdout + r.stderr + r2.stdout + r2.stderr)

    # first program + canonical check (README quickstart, exact)
    r = run(cmd, ["run", str(hello)], work, home)
    r2 = run(cmd, ["check", "--canonical", "--json-errors", str(hello)],
             work, home)
    bad = work / "bad.ksh"; bad.write_text("!prnt(1)\n")
    r3 = run(cmd, ["run", str(bad)], work, home)
    check(f"{label} hello world + check + sane did-you-mean",
          r.returncode == 0 and r.stdout.strip() == "hello 42"
          and r2.returncode == 0
          and r3.returncode == 1 and "csprng" not in r3.stderr,
          r.stdout + r.stderr + r2.stderr + r3.stderr)

    # data.ksh: empty stdin is friendly, numbers still work
    data = str(ROOT / "examples" / "data.ksh")
    r = run(cmd, ["run", data], work, home, inp="")
    r2 = run(cmd, ["run", data], work, home, inp="3\n1\n2\n")
    check(f"{label} data.ksh empty-stdin guard",
          r.returncode == 2 and "no numbers" in r.stdout
          and r2.returncode == 0 and "avg 2" in r2.stdout,
          r.stdout + r.stderr + r2.stdout + r2.stderr)

    # registry worked example (docs/REGISTRY.md, corrected flow)
    pkg = td / "demopkg"; pkg.mkdir()
    (pkg / "kshana.json").write_text(
        '{"name": "demopkg", "version": "1.0.0"}\n')
    (pkg / "demopkg.ksh").write_text("$demopkg():i{^7}\n")
    for a in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "v1"],
              ["tag", "v1.0.0"]):
        subprocess.run(["git", "-C", str(pkg), *a], check=True,
                       capture_output=True,
                       env={**os.environ,
                            "GIT_AUTHOR_NAME": "t",
                            "GIT_AUTHOR_EMAIL": "t@t",
                            "GIT_COMMITTER_NAME": "t",
                            "GIT_COMMITTER_EMAIL": "t@t"})
    reg = td / "my-registry"; reg.mkdir()
    r1 = run(cmd, ["publish", "--registry", str(reg),
                   "--source", str(pkg)], pkg, home)
    r2 = run(cmd, ["install", "demopkg@^1.0.0", "--index", str(reg)],
             work, home)
    use = work / "use.ksh"
    use.write_text('&"pkg:demopkg"\n!demopkg()\n')
    r3 = run(cmd, ["run", str(use)], work, home)
    check(f"{label} registry publish->install->import example",
          r1.returncode == 0 and r2.returncode == 0
          and r3.returncode == 0 and r3.stdout.strip() == "7",
          r1.stdout + r1.stderr + r2.stdout + r2.stderr
          + r3.stdout + r3.stderr)

    r = run(cmd, ["run", str(ROOT / "examples" / "v853.ksh")], work, home)
    r2 = run(cmd, ["run", str(ROOT / "tests-symbol" / "106_v853.ksh")],
             work, home)
    check(f"{label} v853 example + canonical",
          r.returncode == 0 and "first-run-experience" in r.stdout
          and r2.returncode == 0
          and r2.stdout == (ROOT / "tests-symbol"
                            / "106_v853.expected").read_text(),
          r.stdout + r.stderr + r2.stdout + r2.stderr)


def install_suite(td):
    """install.sh --prefix copies stdlib; prefix binary finds it."""
    td = Path(td)
    prefix = td / "prefix"
    home = td / "home"; home.mkdir(parents=True)
    env = {**os.environ, "HOME": str(home)}
    r = subprocess.run(["sh", "./install.sh", "--prefix", str(prefix)],
                       capture_output=True, text=True, cwd=ROOT,
                       env=env, timeout=300)
    exe = prefix / "bin" / "kshana"
    stdlib = prefix / "share" / "kshana" / "stdlib"
    prog = td / "usestd.ksh"
    prog.write_text('&"stdlib/kstr.ksh"\n!ksslug("Installed Stdlib")\n')
    r2 = subprocess.run([str(exe), "run", str(prog)],
                        capture_output=True, text=True, cwd=td,
                        env=env, timeout=180) if exe.exists() else None
    r3 = subprocess.run([str(exe), "doctor"], capture_output=True,
                        text=True, cwd=td, env=env,
                        timeout=60) if exe.exists() else None
    check("install.sh --prefix stdlib + doctor + import",
          r.returncode == 0 and exe.exists()
          and len(list(stdlib.glob("*.ksh"))) >= 50
          and "doctor" in r.stdout
          and r2 is not None and r2.stdout.strip() == "installed-stdlib"
          and r3 is not None and r3.returncode == 0
          and "share/kshana/stdlib" in r3.stdout,
          r.stdout + r.stderr
          + (r2.stdout + r2.stderr if r2 else "")
          + (r3.stdout + r3.stderr if r3 else ""))


def main():
    with tempfile.TemporaryDirectory() as td:
        suite("py", PY, Path(td) / "py")
    if BIN:
        with tempfile.TemporaryDirectory() as td:
            suite("self", [BIN], Path(td) / "self")
    else:
        print("SKIP self (KSHANA_BIN not set)")
    with tempfile.TemporaryDirectory() as td:
        install_suite(td)
    print(f"v853: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
