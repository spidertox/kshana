# Bootstrap seed

This folder contains the original Python implementation of the KSHANA
compiler. It is **not** the main compiler anymore — the real compiler is
written in KSHANA itself and lives in [`../self/`](../self/).

The Python version is kept only as a bootstrap seed: it builds the first
KSHANA-written compiler binary, after which KSHANA compiles itself
(see `../SELF-HOSTING.md` and the fixpoint test in `../self/bootstrap.sh`).

`prototype_transpiler.py` is the very first prototype, kept for history.
Do not use it.
