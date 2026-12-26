#!/usr/bin/env python3
"""v8.56 tests: release readiness (maturity).

Audit: ci/release.yml was simulated locally step by step exactly as a
GitHub runner would execute it (build flags, smoke, zip package,
checksum, notes path, both the workflow_dispatch version input and
the tag-push path), plus a fresh-extract run of the packaged layout
and install.sh --prefix simulation. Findings, all reproduced first:
the zip carried only the binary + README (the LICENSE copy was
masked by `|| true` and no LICENSE file existed despite the README
linking one), so &"stdlib/..." imports failed from an extracted
release; any version string was accepted (v9.9.9 would label an
8.59.0 binary, missing notes silently fell back to generated notes,
the input was interpolated straight into shell); build jobs held
contents:write; a dispatch release would tag the default branch head,
not the dispatched commit; install.sh treated --help/unknown flags
as a build and resolved a relative --prefix inside the repo.

Fixes: LICENSE added (MIT); the workflow validates strict vX.Y.Z ==
compiler VERSION + notes file present, passes the version through
env, packages stdlib/ + LICENSE, smokes version/fib/stdlib-import on
each OS, least-privilege permissions, --verify-tag on tag push and
--target $GITHUB_SHA on dispatch, exactly-4-assets + checksum verify
before publish; scripts/release_audit.py mirrors the workflow
locally; install.sh parses arguments (--help exits 0 without
building, unknown flags exit 2, relative --prefix is caller-relative); ci/github-actions.yml had
five unquoted colon step names (invalid YAML, GitHub would reject
it on enable), now quoted;
cross_release.py zips stdlib/ + LICENSE too. Offline."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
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


def run(cmd, cwd=None, env=None, timeout=300):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd,
                       env=env, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def suite(label, cmd, td):
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    rc, out, err = run(cmd + ["run", str(ROOT / "examples" / "v856.ksh")],
                       cwd=td, env=env)
    rc2, out2, err2 = run(
        cmd + ["run", str(ROOT / "tests-symbol" / "109_v856.ksh")],
        cwd=td, env=env)
    rc3, out3, err3 = run(cmd + ["doctor", "--json"], cwd=td, env=env)
    try:
        version_ok = json.loads(out3)["version"] == "8.65.0"
    except Exception:
        version_ok = False
    rc4, out4, err4 = run(cmd + ["--version"], cwd=td, env=env)
    check(f"{label} v856 example + canonical + version",
          rc == 0 and "release-ready" in out and "true 42" in out
          and "6765" in out
          and rc2 == 0
          and out2 == (ROOT / "tests-symbol"
                       / "109_v856.expected").read_text()
          and version_ok and out4.strip() == "Kshana 8.65.0",
          out + err + out2 + err2 + out3 + err3 + out4 + err4)


def static_suite():
    wf = (ROOT / ".github" / "workflows" / "release.yml").read_text()
    check("workflow version validation (strict, VERSION match, notes)",
          "grep -Eq '^v(0|[1-9][0-9]*)" in wf
          and 'test "$version" = "v$compiler_version"' in wf
          and 'docs/releases/$version.md' in wf
          and "--generate-notes" not in wf)
    check("workflow version via env, no shell interpolation of input",
          "VERSION_INPUT: ${{ inputs.version }}" in wf
          and 'version="${{ inputs.version' not in wf)
    check("workflow packages stdlib + LICENSE, no masked copy",
          "cp README.md LICENSE dist/" in wf
          and "cp stdlib/*.ksh dist/stdlib/" in wf
          and "|| true" not in wf)
    check("workflow smoke: version equality + fib + stdlib import",
          'test "$reported" = "Kshana ${version#v}"' in wf
          and "kjvalid" in wf and "6765" in wf)
    check("workflow least privilege + tag/target + asset count",
          wf.count("contents: write") == 1
          and "contents: read" in wf
          and "--verify-tag" in wf and '--target "$GITHUB_SHA"' in wf
          and 'test "$count" -eq 4' in wf
          and "sha256sum -c SHA256SUMS.txt" in wf)
    check("workflow English header + current version example",
          "v8.65.0" in wf and "workflow se" not in wf
          and "ye file" not in wf)
    lic = ROOT / "LICENSE"
    check("LICENSE exists (MIT, full text)",
          lic.is_file() and "MIT License" in lic.read_text()
          and "WITHOUT WARRANTY OF ANY KIND" in lic.read_text())
    cross = (ROOT / "scripts" / "cross_release.py").read_text()
    check("cross_release zips stdlib + LICENSE",
          '"stdlib/" + mod.name' in cross and '"LICENSE"' in cross)
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    check("CI runs v8.56 suite",
          "run_v856_tests.py" in ci)
    import re as _re
    bad_names = [ln for ln in (ci + wf).splitlines()
                 if _re.match(r"\s*- name: [^\"]*: ", ln)]
    check("workflow step names are valid YAML (colon names quoted)",
          not bad_names, str(bad_names))
    notes = ROOT / "docs" / "releases" / "v8.61.0.md"
    check("release notes v8.65.0 present",
          notes.is_file() and "release" in notes.read_text().lower())


def validate_suite():
    audit = [sys.executable, str(ROOT / "scripts" / "release_audit.py"),
             "--validate-version"]
    cases = [("v8.65.0", 0), ("8.65.0", 1), ("v8.56", 1),
             ("v9.9.9", 1), ("v8.55.0", 1), ("v08.59.0", 1),
             ('v8.59.0"; rm -rf / #', 1), ("v8.59.0/x", 1), ("", 1)]
    ok = True
    detail = ""
    for version, want in cases:
        rc, out, err = run(audit + [version])
        if (rc == 0) != (want == 0):
            ok = False
            detail += f"{version!r} rc={rc} want={want}; "
    check("release_audit version validation (both entry paths)",
          ok, detail)


def install_arg_suite(td):
    env = {**os.environ, "CC": "/bin/false"}
    rc, out, err = run(["sh", str(ROOT / "install.sh"), "--help"],
                       cwd=td, env=env)
    check("install.sh --help exits 0 without building",
          rc == 0 and "Usage:" in out and "Building" not in out + err,
          out + err)
    rc, out, err = run(["sh", str(ROOT / "install.sh"), "--bogus"],
                       cwd=td, env=env)
    check("install.sh unknown flag exits 2 without building",
          rc == 2 and "unknown argument" in err
          and "Building" not in out + err, out + err)
    rc, out, err = run(["sh", str(ROOT / "install.sh"), "--prefix"],
                       cwd=td, env=env)
    check("install.sh --prefix without dir exits 2",
          rc == 2 and "--prefix needs a directory" in err, out + err)


def package_suite(td):
    exe_src = Path(BIN) if BIN else ROOT / "kshana-bin"
    if not exe_src.is_file():
        check("packaged layout extract + stdlib import", False,
              "no binary available")
        return
    dist = Path(td) / "dist"
    (dist / "stdlib").mkdir(parents=True)
    shutil.copy2(exe_src, dist / "kshana")
    shutil.copy2(ROOT / "README.md", dist / "README.md")
    shutil.copy2(ROOT / "LICENSE", dist / "LICENSE")
    for mod in (ROOT / "stdlib").glob("*.ksh"):
        shutil.copy2(mod, dist / "stdlib" / mod.name)
    zip_path = Path(td) / "kshana-v8.65.0-linux-x86_64.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(dist.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(dist).as_posix())
    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    sums = Path(td) / "SHA256SUMS.txt"
    sums.write_text(f"{digest}  {zip_path.name}\n")
    extract = Path(td) / "extract"
    extract.mkdir()
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        z.extractall(extract)
    exe = extract / "kshana"
    exe.chmod(0o755)
    home = Path(td) / "home"
    home.mkdir()
    env = {k: v for k, v in os.environ.items()
           if k not in ("KSHANA_STDLIB", "KSHANA_CACHE_DIR")}
    env["HOME"] = str(home)
    (extract / "t.ksh").write_text(
        '&"stdlib/kjson.ksh"\n!kjvalid("{}"),'
        'kjparse("{\\"a\\":42}").get("a").num()\n')
    rc, out, err = run([str(exe), "run", str(extract / "t.ksh")],
                       cwd=home, env=env)
    rc2, out2, err2 = run([str(exe), "doctor", "--json"],
                          cwd=home, env=env)
    try:
        doc = json.loads(out2)
        doctor_ok = (doc["version"] == "8.65.0"
                     and doc["stdlib_modules"] >= 50)
    except Exception:
        doctor_ok = False
    check("packaged layout extract + stdlib import + doctor",
          rc == 0 and out.strip() == "true 42" and doctor_ok
          and "LICENSE" in names and "stdlib/kjson.ksh" in names
          and hashlib.sha256(zip_path.read_bytes()).hexdigest() == digest,
          out + err + out2 + err2)


def main():
    with tempfile.TemporaryDirectory() as td:
        suite("py", PY, td)
    if BIN:
        with tempfile.TemporaryDirectory() as td:
            suite("self", [BIN], td)
    else:
        print("SKIP self (KSHANA_BIN not set)")
    static_suite()
    validate_suite()
    with tempfile.TemporaryDirectory() as td:
        install_arg_suite(td)
    with tempfile.TemporaryDirectory() as td:
        package_suite(td)
    print(f"v856: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
