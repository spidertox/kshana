#!/usr/bin/env python3
"""Build playground/kshana.wasm: the real KSHANA compiler
(release/kshana.c) compiled to wasm32-wasi with zig cc.

The WASI build runs check/fmt/emit-c/lsp fully in a browser tab
(playground/kshana-wasm.js is the minimal WASI shim). run/build
need a C compiler subprocess and cannot work in WASI; sockets,
dlopen (TLS/SQLite/zlib) and try/catch degrade to error-as-value
via the __wasi__ runtime guards. Regex uses the own NFA engine.

kshana.wasm is a build artifact (like the cross-release binaries):
it is not committed. Usage:
    python3 scripts/build_wasm.py [--zig PATH] [--out PATH]
Zig lookup: --zig, $ZIG, `zig` on PATH, then the production
tools dir used by scripts/cross_release.py.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLAGS = ["-target", "wasm32-wasi", "-Os", "-std=c11", "-w",
         "-D_WASI_EMULATED_SIGNAL", "-D_WASI_EMULATED_PROCESS_CLOCKS",
         "-D_WASI_EMULATED_GETPID"]
LIBS = ["-lm", "-lwasi-emulated-signal",
        "-lwasi-emulated-process-clocks", "-lwasi-emulated-getpid"]


def find_zig(cli):
    candidates = [cli, os.environ.get("ZIG"), shutil.which("zig"),
                  str(Path.home() / "workspace/kshana-production/tools"
                      "/zigpkg/ziglang/zig")]
    for c in candidates:
        if c and Path(c).exists():
            return c
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zig")
    ap.add_argument("--out", default=str(ROOT / "playground/kshana.wasm"))
    args = ap.parse_args()
    zig = find_zig(args.zig)
    if not zig:
        print("zig not found (pass --zig or set $ZIG)", file=sys.stderr)
        return 2
    src = ROOT / "release/kshana.c"
    cmd = [zig, "cc", *FLAGS, str(src), "-o", args.out, *LIBS]
    print("+", " ".join(cmd))
    r = subprocess.run(cmd)
    if r.returncode != 0:
        return r.returncode
    size = Path(args.out).stat().st_size
    print(f"ok {args.out}: {size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
