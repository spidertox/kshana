#!/usr/bin/env python3
"""Cross-platform release artifacts (v7.5).

Builds the KSHANA compiler binary for every target from the single
release/kshana.c (no Python needed), writes SHA256SUMS, and zips the
set. Binaries are NOT committed to the repo; the zip is a release
artifact (attach it to the GitHub release / share it directly).

Targets:
  linux-x86_64    host cc (native, runnable here)
  linux-arm64     zig cc -target aarch64-linux-musl (static)
  windows-x86_64  zig cc -target x86_64-windows-gnu  (.exe)
  macos-x86_64    zig cc -target x86_64-macos-none
  macos-arm64     zig cc -target aarch64-macos-none

Cross binaries are COMPILE-VERIFIED ONLY (magic bytes + size); they
have not been run on Windows/macOS/arm64 hardware. Windows sockets
are real Winsock2 since v7.5 (linked -lws2_32 below); TLS/SQLite
load their DLLs at runtime there; regex uses the embedded NFA engine
since v7.7. The zip also carries stdlib/*.ksh and LICENSE (v8.56
release audit: an extracted binary must resolve &"stdlib/..."
imports with no repo checkout).

Usage:
  python3 scripts/cross_release.py [--out DIR] [--zip PATH]
                                   [--targets a,b] [--list]
Zig discovery: $ZIG, `zig` on PATH, `python3 -m ziglang`, or
~/workspace/kshana-production/tools/zigpkg/ziglang/zig.
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGETS = {
    "linux-x86_64": (None, "kshana-linux-x86_64", b"\x7fELF"),
    "linux-arm64": ("aarch64-linux-musl", "kshana-linux-arm64", b"\x7fELF"),
    "windows-x86_64": ("x86_64-windows-gnu", "kshana-windows-x86_64.exe",
                       b"MZ"),
    "macos-x86_64": ("x86_64-macos-none", "kshana-macos-x86_64",
                     b"\xcf\xfa\xed\xfe"),
    "macos-arm64": ("aarch64-macos-none", "kshana-macos-arm64",
                    b"\xcf\xfa\xed\xfe"),
}


def version() -> str:
    text = (ROOT / "bootstrap/compiler.py").read_text(encoding="utf-8")
    m = re.search(r'^VERSION = "(\d+\.\d+\.\d+)"', text, re.M)
    return m.group(1) if m else "0.0.0"


def find_zig() -> str:
    cand = os.environ.get("ZIG", "") or shutil.which("zig") or ""
    if cand:
        return cand
    local = (Path.home() / "workspace/kshana-production/tools"
             / "zigpkg/ziglang/zig")
    if local.is_file():
        return str(local)
    return ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(ROOT / "dist"))
    ap.add_argument("--zip", default="")
    ap.add_argument("--targets", default=",".join(TARGETS))
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    if args.list:
        for name, (triple, fname, _magic) in TARGETS.items():
            print(f"{name}\t{triple or 'host cc'}\t{fname}")
        return 0
    ver = version()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    src = ROOT / "release/kshana.c"
    if not src.is_file():
        print("release/kshana.c missing; regenerate it first",
              file=sys.stderr)
        return 1
    zig = find_zig()
    env = dict(os.environ)
    env.setdefault("ZIG_GLOBAL_CACHE_DIR", str(out / ".zig-global-cache"))
    env.setdefault("ZIG_LOCAL_CACHE_DIR", str(out / ".zig-local-cache"))
    built = []
    for name in [t.strip() for t in args.targets.split(",") if t.strip()]:
        if name not in TARGETS:
            print(f"unknown target {name}", file=sys.stderr)
            return 2
        triple, fname, magic = TARGETS[name]
        dest = out / fname
        if triple is None:
            cc = os.environ.get("CC", "cc")
            cmd = [cc, "-O2", "-std=c11", "-w",
                   "-fno-omit-frame-pointer", str(src),
                   "-o", str(dest), "-lm", "-pthread"]
        else:
            if not zig:
                print(f"SKIP {name}: zig not found", file=sys.stderr)
                continue
            cmd = [zig, "cc", "-target", triple, "-O2", "-std=c11",
                   "-w", "-fno-omit-frame-pointer", str(src),
                   "-o", str(dest), "-lm"]
            if name.startswith("windows"):
                cmd.append("-lws2_32")
        r = subprocess.run(cmd, capture_output=True, text=True,
                           env=env, timeout=1800)
        if r.returncode != 0 or not dest.is_file():
            print(f"FAIL {name}\n{(r.stdout + r.stderr)[-1000:]}",
                  file=sys.stderr)
            return 1
        head = dest.read_bytes()[:len(magic)]
        if head != magic:
            print(f"FAIL {name}: magic {head!r} != {magic!r}",
                  file=sys.stderr)
            return 1
        dest.chmod(0o755)
        built.append((name, fname, dest.stat().st_size))
        print(f"ok {name}: {fname} {dest.stat().st_size} bytes")
    sums = []
    for _name, fname, _size in built:
        digest = hashlib.sha256((out / fname).read_bytes()).hexdigest()
        sums.append(f"{digest}  {fname}")
    (out / "SHA256SUMS").write_text("\n".join(sums) + "\n",
                                    encoding="utf-8")
    readme = [f"# KSHANA v{ver} release artifacts", "",
              "Compiler binaries built from release/kshana.c "
              "(single-file C, no Python).", "",
              "| target | file | bytes |", "|---|---|---|"]
    for name, fname, size in built:
        readme.append(f"| {name} | {fname} | {size} |")
    readme += ["",
               "Verify: `sha256sum -c SHA256SUMS`",
               "",
               "Cross binaries (windows/macos/linux-arm64) are "
               "compile-verified only; they have not been run on "
               "the target OS. Windows: sockets are real Winsock2 "
               "(v7.5); TLS/SQLite load DLLs at runtime; regex uses "
               "the embedded NFA engine. Compiling KSHANA programs "
               "still needs a C compiler on the target machine.",
               "stdlib/ in this zip holds the .ksh modules for "
               "stdlib imports; keep it beside the binary (or "
               "install it to share/kshana/stdlib).", ""]
    (out / "README-ARTIFACTS.md").write_text("\n".join(readme),
                                             encoding="utf-8")
    if args.zip:
        zpath = Path(args.zip)
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            for _name, fname, _size in built:
                z.write(out / fname, fname)
            for mod in sorted((ROOT / "stdlib").glob("*.ksh")):
                z.write(mod, "stdlib/" + mod.name)
            z.write(ROOT / "LICENSE", "LICENSE")
            z.write(out / "SHA256SUMS", "SHA256SUMS")
            z.write(out / "README-ARTIFACTS.md", "README-ARTIFACTS.md")
        print(f"zip: {zpath} {zpath.stat().st_size} bytes "
              f"({len(built)} binaries + checksums)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
