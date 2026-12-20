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

Verified: the resulting binary (671,392 bytes, linux-x86_64, v7.2.0) compiles and runs
KSHANA programs with `python3` absent from `PATH`, and recompiling
`self/cli.ksh` with it emits byte-identical C (bootstrap fixpoint).

Regenerate this file after compiler changes:

```bash
./kshana-bin emit-c self/cli.ksh > release/kshana.c
```

`bootstrap/compiler.py` remains in the repo only as history/reference seed;
it is not needed to build or use KSHANA.
