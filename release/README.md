# KSHANA release — no Python needed

`kshana.c` is the complete KSHANA compiler (written in KSHANA, `self/cli.ksh`
plus libraries) emitted as a single C11 source file. It is plain text, so it
survives git hosting intact on every architecture, unlike a committed binary.

Build the native compiler with any C compiler — no Python anywhere:

```bash
./install.sh                 # builds ./kshana-bin and smoke-tests it
./kshana-bin run demo.ksh
# or manually:
cc -O2 -std=c11 -w -fno-omit-frame-pointer release/kshana.c -o kshana-bin -lm -pthread
```

Verified: the resulting binary (705,240 bytes, linux-x86_64, v7.4.0) compiles and runs
KSHANA programs with `python3` absent from `PATH`, and recompiling
`self/cli.ksh` with it emits byte-identical C (bootstrap fixpoint,
26,011 lines).

Cross-compile (v7.4, zig cc, compile-verified only — not run on the
target OS): Windows x86_64 PE, macOS x86_64/arm64 Mach-O, and static
aarch64-linux-musl ELF all build from this same `kshana.c`.
`python3 scripts/cross_release.py --zip kshana-v7.4.0-release.zip`
builds all five targets + SHA256SUMS + README-ARTIFACTS.md and zips
them (binaries are release artifacts, never committed):

```bash
zig cc -target x86_64-windows-gnu -O2 -std=c11 -w -fno-omit-frame-pointer release/kshana.c -o kshana.exe -lm
zig cc -target x86_64-macos-none   -O2 -std=c11 -w -fno-omit-frame-pointer release/kshana.c -o kshana-macos -lm
zig cc -target aarch64-macos-none  -O2 -std=c11 -w -fno-omit-frame-pointer release/kshana.c -o kshana-macos-arm -lm
zig cc -target aarch64-linux-musl  -O2 -std=c11 -w -fno-omit-frame-pointer release/kshana.c -o kshana-aarch64 -lm
```

Windows notes: sockets/TLS/SQLite/regex builtins are stubs or need
winpthreads + MSYS2-style shell quoting for CLI subprocess paths;
MSVC is unsupported. macOS: POSIX paths should work but are untested
on real hardware.

Regenerate this file after compiler changes:

```bash
./kshana-bin emit-c self/cli.ksh > release/kshana.c
```

`bootstrap/compiler.py` remains in the repo only as history/reference seed;
it is not needed to build or use KSHANA.
