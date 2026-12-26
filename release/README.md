# KSHANA release — no Python needed

`kshana.c` is the complete KSHANA compiler (written in KSHANA, `self/cli.ksh`
plus libraries) emitted as a single C11 source file. It is plain text, so it
survives git hosting intact on every architecture, unlike a committed binary.

Build the native compiler with any C compiler — no Python anywhere:

```bash
./install.sh                 # builds ./kshana-bin and smoke-tests it
./kshana-bin doctor
./kshana-bin run examples/agent.ksh
# or manually:
cc -O2 -std=c11 -w -fno-omit-frame-pointer release/kshana.c -o kshana-bin -lm -pthread
```

Verified: the resulting binary (868,080 bytes, linux-x86_64, v8.65.0) compiles and runs
KSHANA programs with `python3` absent from `PATH`, and recompiling
`self/cli.ksh` with it emits byte-identical C (bootstrap fixpoint,
31,568 lines).

Cross-compile (v8.43, zig cc, compile-verified only — not run on the
target OS): Windows x86_64 PE, macOS x86_64/arm64 Mach-O, and static
aarch64-linux-musl ELF all build from this same `kshana.c`.
`python3 scripts/cross_release.py --zip kshana-v8.65.0-release.zip`
builds all five targets + SHA256SUMS + README-ARTIFACTS.md and zips
them (binaries are release artifacts, never committed):

```bash
zig cc -target x86_64-windows-gnu -O2 -std=c11 -w -fno-omit-frame-pointer release/kshana.c -o kshana.exe -lm -lws2_32
zig cc -target x86_64-macos-none   -O2 -std=c11 -w -fno-omit-frame-pointer release/kshana.c -o kshana-macos -lm
zig cc -target aarch64-macos-none  -O2 -std=c11 -w -fno-omit-frame-pointer release/kshana.c -o kshana-macos-arm -lm
zig cc -target aarch64-linux-musl  -O2 -std=c11 -w -fno-omit-frame-pointer release/kshana.c -o kshana-aarch64 -lm
```

WASM/browser: `python3 scripts/build_wasm.py` (zig cc,
wasm32-wasi) builds `playground/kshana.wasm` from this same
`kshana.c` — check/fmt/emit-c/lsp in a browser tab; run/build,
sockets, dlopen and try/catch degrade as documented in
`playground/README.md`.

Windows notes: sockets are real Winsock2 since v7.5 (link
`-lws2_32`); TLS/SQLite load `libssl-3-x64.dll`/`sqlite3.dll` at
runtime (missing DLL = error-as-value); regex uses KSHANA's own
embedded NFA engine since v7.7 (no backreferences);
winpthreads + MSYS2-style shell quoting for CLI subprocess paths;
MSVC is unsupported. Compile-verified with zig, not yet run on a
real Windows machine. macOS: POSIX paths should work but are untested
on real hardware.

Regenerate this file after compiler changes:

```bash
./kshana-bin emit-c self/cli.ksh > release/kshana.c
```

`bootstrap/compiler.py` remains in the repo only as history/reference seed;
it is not needed to build or use KSHANA.
