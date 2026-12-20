# KSHANA benchmarks

Public benchmark suite: `fib35`, `sort`, `json`, `string`, `thread`,
`loop` (`.ksh` sources in this directory). The runner builds each program
once, verifies its output, times the native binary, and prints a
Markdown table. Python equivalents are timed where the same algorithm
exists in plain CPython.

```sh
python3 bench/run_bench.py            # gcc (default CC)
python3 bench/run_bench.py --cc clang # clang/LLVM backend via C
```

## Results (v6.6.0, linux-x86_64, gcc, min/median of 5)

| benchmark | workload | compile (ms) | kshana best (ms) | kshana median (ms) | python best (ms) | speedup |
|---|---|---:|---:|---:|---:|---:|
| fib35 | fib(35) recursion | 529 | 76.1 | 78.6 | 1,590 | 21x |
| fib35 `--fast` | fib(35), approximate trace | — | 24.4 | 24.9 | 1,590 | 65x |
| sort | sort 200k ints + checksum | 567 | 44.4 | 45.8 | — | — |
| json | 20k x jget/jkeys on one doc | 648 | 72.2 | 73.2 | 230 | 3.19x |
| string | join 10k parts, 100x split+count | 636 | 52.2 | 53.9 | 68 | 1.31x |
| thread | 8 threads x sum loop (spn/join) | 570 | 73.2 | 107.3 | — | — |
| loop | sum 1..100,000,000 loop | 476 | 0.9 | 1.0 | 9,910 | 10,622x |

Honest notes:

- Times include process startup (~1 ms). Compile time is one full
  build (compiler + C compiler, no cache); cached rebuilds are ~free.
- `loop` is closed-form optimized by gcc -O2, so it is **not** a
  per-iteration cost. `fib35` cannot be closed-formed; its number
  includes the always-on stack-trace frame pointers
  (`-fno-omit-frame-pointer -fno-optimize-sibling-calls` plus
  `noinline` user functions). `--fast` drops all three: 24 ms, with
  approximate traces and constant-stack tail recursion.
- `string` was slower than CPython in v6.4.0 (0.74x, 89 ms). v6.6.0
  rewrote `sp` as a one-pass scan with a growing pointer array (dense
  separators made per-match `memchr`/`strstr` calls the bottleneck),
  `cnt` as a first-byte scan + `memcmp`, stopped zero-filling arena
  buffers that are fully overwritten, and made `ts(int)` manual:
  ~52 ms, 1.31x CPython.
- `json`: `jget`/`jkeys` re-parse the document per call; the Python
  equivalent also `json.loads()` inside the loop (3 parses/iteration).
- `sort`/`thread` have no Python column: the RNG sequence and the GIL
  make a same-algorithm comparison meaningless.

## Compiler speed (v6.4.0)

The self-hosted compiler itself got faster in v6.4.0 (lexer was O(n²)
on long lines: per-token column recount + substring copies; AST child
access was O(n²) for many-child nodes):

- `kshana check self/cli.ksh`: ~750–1460 ms (v6.3.0) → ~410–510 ms.
- 5,000-element array literal on one line: ~800 ms → ~63 ms.
- Deeply nested input is now rejected at depth 1000 with E105 instead
  of hanging or segfaulting (see docs/SECURITY.md).

Older one-off scripts (`benchmark.py`, `token_compare.py`, `fib.ksh`,
`sum.ksh`) remain for history; `run_bench.py` is the suite to cite.
