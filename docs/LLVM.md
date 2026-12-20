# LLVM backend: feasibility assessment (v6.4.0)

**Decision: no direct LLVM IR backend for now.** KSHANA already gets
LLVM's optimizer today through clang, and a direct IR emitter would
cost a second codegen in both compilers for no measured gain. This
document records the evidence and the plan if that ever changes.

## What exists today

KSHANA compiles to C11, then to a native binary with `cc`/`gcc`/`clang`
(`CC` env or `--cc`). With `CC=clang` the generated C goes through
LLVM's full optimization pipeline — that *is* an LLVM backend, with C
as the portable IR. Measured on the public bench suite
(`bench/run_bench.py`, linux-x86_64):

| benchmark | gcc 13.3 best (ms) | clang 23 best (ms) |
|---|---:|---:|
| fib35 | 73.7 | 90.4 |
| sort | 44.4 | 46.0 |
| json | 72.2 | 66.9 |
| string | 88.9 | 88.5 |
| thread | 73.2 | 59.2 |
| loop | 0.9 | 1.0 |

Mixed, within ~20%: LLVM is not leaving obvious performance on the
table through the C route. (fib is dominated by the always-on stack
trace frame pointers, which any backend must also emit.)

## Why a direct IR emitter is not feasible as a small step

1. **The runtime is the language.** The generated C is ~1,600 lines of
   runtime (arena allocator, strings, JSON, regex, HTTP via curl,
   threads/locks/channels, stack-trace frame walk, debugger tables)
   plus user code. A direct backend must re-emit or re-link all of
   that in IR — the runtime would exist twice (C and IR) and drift.
2. **Parity burden doubles.** Every feature must be implemented in the
   Python compiler *and* the self-hosted KSHANA compiler, byte-identical
   (bootstrap fixpoint). A second backend doubles codegen surface in
   both, for every future feature.
3. **Portability regresses.** C11 compiles on Termux/Android, macOS and
   Windows (MSYS2) with whatever compiler is present. Direct IR needs
   clang/llc at build time on the target — a heavier dependency,
   especially on Termux where KSHANA currently works with just clang
   as a C compiler anyway.
4. **Frame-pointer traces.** The always-on stack trace walks the frame
   pointer chain and maps return addresses through a user-function
   table. In IR this needs `frame-pointer=all` attributes and the same
   noinline/sibling-call restrictions — doable, but it caps the very
   optimizations (inlining, tail calls) that motivate LLVM.

## If it is ever built: the plan

1. Emit LLVM IR for **user code only**, linking against the existing
   runtime compiled once to an object file (the build cache already
   splits runtime/user translation units). Runtime stays C.
2. Start with the scalar subset (i/f/b/s, arrays, structs), declare
   runtime functions as external symbols with the exact C ABI the
   runtime header already exposes.
3. Keep `emit-c` as the reference: CI diffs behavior (test suites run
   against both backends), not text.
4. Gate it behind `--backend=llvm` (requires clang), never the default,
   until it beats `CC=clang` on the bench suite by a real margin.

Trigger to revisit: a workload where `CC=clang` through C is measurably
worse than hand-written IR, or a target with LLVM but no C compiler.
Neither exists today.
