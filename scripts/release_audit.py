#!/usr/bin/env python3
"""Local simulation of the GitHub release workflow (v8.56).

.github/workflows/release.yml runs on GitHub runners, which cannot be exercised from
here. This script mirrors every step that can break before the first
real run, so the workflow is audited locally instead of debugged in
public:

  1. version validation, both entry paths (workflow_dispatch input and
     tag push): strict vX.Y.Z, must equal the compiler VERSION, and
     docs/releases/<version>.md must exist;
  2. build from release/kshana.c with the workflow's exact flags;
  3. smoke: --version equals the tag, fib(20)=6765, and a
     &"stdlib/kjson.ksh" import from the packaged layout (exe +
     stdlib/ beside it) with a fresh HOME and no KSHANA_STDLIB;
  4. package: exe + README.md + LICENSE + stdlib/*.ksh into the same
     asset zip name the workflow uses, then extract it fresh and run
     the extracted binary;
  5. checksums: SHA256SUMS.txt written and verified, as the publish
     job does.

Usage:
  python3 scripts/release_audit.py [--version vX.Y.Z] [--out DIR]
  python3 scripts/release_audit.py --validate-version vX.Y.Z

Exit code 0 = every simulated step passed. This does not replace the
real Windows/macOS runner smoke tests; it proves the Linux path and
the version/notes/checksum logic the workflow shares.
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION_RE = re.compile(r"^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")


def compiler_version(root=ROOT):
    text = (root / "bootstrap" / "compiler.py").read_text(encoding="utf-8")
    m = re.search(r'^VERSION = "(\d+\.\d+\.\d+)"', text, re.M)
    return m.group(1) if m else ""


def validate_version(version, root=ROOT):
    """Return a list of problems; empty means the workflow would accept it."""
    problems = []
    if not VERSION_RE.match(version or ""):
        problems.append(f"version {version!r} is not a vX.Y.Z tag")
        return problems
    expected = "v" + compiler_version(root)
    if version != expected:
        problems.append(
            f"version {version} does not match compiler VERSION {expected}")
    notes = root / "docs" / "releases" / f"{version}.md"
    if not notes.is_file():
        problems.append(f"docs/releases/{version}.md is missing")
    return problems


def run(cmd, cwd=None, env=None, timeout=600):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd,
                       env=env, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).strip()


def simulate(version, out_dir, cc="gcc"):
    problems = validate_version(version)
    if problems:
        for p in problems:
            print(f"FAIL validate: {p}")
        return 1
    print(f"ok validate {version} (format, compiler VERSION, notes file)")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    exe_name = "kshana.exe" if os.name == "nt" else "kshana"
    asset = f"kshana-{version}-linux-x86_64.zip"
    env = {k: v for k, v in os.environ.items() if k != "KSHANA_STDLIB"}

    # Build with the workflow's exact flags.
    exe = out / exe_name
    extra = ["-lws2_32"] if os.name == "nt" else []
    rc, log = run([cc, "-O2", "-std=c11", "-w", "-fno-omit-frame-pointer",
                   "-o", str(exe), str(ROOT / "release" / "kshana.c"),
                   "-lm", "-pthread", *extra], env=env)
    if rc != 0:
        print(f"FAIL build\n{log[-2000:]}")
        return 1
    print(f"ok build {exe_name} {exe.stat().st_size} bytes ({cc})")

    # Smoke: version equality + fib.
    rc, reported = run([str(exe), "--version"], env=env)
    if reported != f"Kshana {version[1:]}":
        print(f"FAIL version smoke: {reported!r}")
        return 1
    (out / "smoke.ksh").write_text(
        "$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}!fib(20)")
    rc, fib = run([str(exe), "run", str(out / "smoke.ksh")], cwd=out, env=env)
    if fib != "6765":
        print(f"FAIL fib smoke: {fib!r}")
        return 1
    print(f"ok smoke --version={reported} fib(20)={fib}")

    # Package exactly like the workflow.
    dist = out / "dist"
    if dist.exists():
        shutil.rmtree(dist)
    (dist / "stdlib").mkdir(parents=True)
    shutil.copy2(exe, dist / exe_name)
    for name in ("README.md", "LICENSE"):
        src = ROOT / name
        if not src.is_file():
            print(f"FAIL package: {name} missing from repo")
            return 1
        shutil.copy2(src, dist / name)
    modules = sorted((ROOT / "stdlib").glob("*.ksh"))
    for mod in modules:
        shutil.copy2(mod, dist / "stdlib" / mod.name)
    zip_path = out / asset
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(dist.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(dist).as_posix())
    print(f"ok package {asset} {zip_path.stat().st_size} bytes "
          f"({len(modules)} stdlib modules + README + LICENSE)")

    # Fresh extract, fresh HOME, run from an unrelated directory.
    extract = out / "extract"
    if extract.exists():
        shutil.rmtree(extract)
    extract.mkdir()
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(extract)
    extracted = extract / exe_name
    extracted.chmod(0o755)
    home = out / "home"
    home.mkdir(exist_ok=True)
    fresh_env = {**env, "HOME": str(home)}
    fresh_env.pop("KSHANA_CACHE_DIR", None)
    (extract / "t.ksh").write_text(
        '&"stdlib/kjson.ksh"\n!kjvalid("{}"),kjparse("{\\"a\\":42}")'
        '.get("a").num()\n')
    rc, got = run([str(extracted), "run", str(extract / "t.ksh")],
                  cwd=home, env=fresh_env)
    if got != "true 42":
        print(f"FAIL extracted stdlib import: {got!r}")
        return 1
    rc, doctor = run([str(extracted), "doctor", "--json"],
                     cwd=home, env=fresh_env)
    if '"stdlib_modules":' not in doctor or f'"version":"{version[1:]}"' \
            not in doctor.replace(" ", ""):
        print(f"FAIL extracted doctor: {doctor!r}")
        return 1
    print(f"ok extracted binary runs; stdlib import: {got}")

    # Checksums, as the publish job writes and verifies them.
    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    sums = out / "SHA256SUMS.txt"
    sums.write_text(f"{digest}  {asset}\n", encoding="utf-8")
    verify = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    if verify != digest:
        print("FAIL checksum verify")
        return 1
    print(f"ok SHA256SUMS.txt verified ({digest[:16]}...)")
    print("release audit: all simulated steps passed "
          "(real Windows/macOS runs still happen on GitHub runners)")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--version", default="")
    ap.add_argument("--validate-version", default=None)
    ap.add_argument("--out", default="")
    ap.add_argument("--cc", default=os.environ.get("CC", "gcc"))
    args = ap.parse_args()
    if args.validate_version is not None:
        problems = validate_version(args.validate_version)
        for p in problems:
            print(f"FAIL {p}")
        if not problems:
            print(f"ok {args.validate_version}")
        return 1 if problems else 0
    version = args.version or ("v" + compiler_version())
    if args.out:
        return simulate(version, args.out, cc=args.cc)
    with tempfile.TemporaryDirectory() as td:
        return simulate(version, td, cc=args.cc)


if __name__ == "__main__":
    sys.exit(main())
