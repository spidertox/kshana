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

## Results (v6.4.0, linux-x86_64, gcc 13.3, min/median of 5)

| benchmark | workload | compile (ms) | kshana best (ms) | kshana median (ms) | python best (ms) | speedup |
|---|---|---:|---:|---:|---:|---:|
| fib35 | fib(35) recursion | 456 | 73.7 | 74.3 | 1,581 | 21x |
| sort | sort 200k ints + checksum | 567 | 44.4 | 45.8 | — | — |
| json | 20k x jget/jkeys on one doc | 648 | 72.2 | 73.2 | 230 | 3.19x |
| string | join 10k parts, 100x split+count | 506 | 88.9 | 89.5 | 66 | 0.74x |
| thread | 8 threads x sum loop (spn/join) | 570 | 73.2 | 107.3 | — | — |
| loop | sum 1..100,000,000 loop | 476 | 0.9 | 1.0 | 9,910 | 10,622x |

Honest notes:

- Times include process startup (~1 ms). Compile time is one full
  build (compiler + C compiler, no cache); cached rebuilds are ~free.
- `loop` is closed-form optimized by gcc -O2, so it is **not** a
  per-iteration cost. `fib35` cannot be closed-formed; its number
  includes the always-on stack-trace frame pointers
  (`-fno-omit-frame-pointer -fno-optimize-sibling-calls`): the same
  program without trace support runs in ~24 ms.
- `string` is slower than CPython (0.74x): CPython's `str.split` is a
  highly optimized C loop. KSHANA's `sp` was rewritten in v6.4.0 to
  split into one shared buffer (no allocation per part), which took
  this benchmark from ~142 ms to ~89 ms.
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
