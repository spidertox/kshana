# KSHANA benchmarks

Public benchmark suite: `fib35`, `sort`, `json`, `string`, `builder`,
`sortcmp`, `thread`, `loop` (`.ksh` sources in this directory). The runner builds each program
once, verifies its output, times the native binary, and prints a
Markdown table. Python equivalents are timed where the same algorithm
exists in plain CPython.

```sh
python3 bench/run_bench.py            # gcc (default CC)
python3 bench/run_bench.py --cc clang # clang/LLVM backend via C
```

## Regression gate (v7.5)

```sh
python3 bench/regression.py            # compare vs bench/baseline.json
python3 bench/regression.py --json     # machine-readable
python3 bench/regression.py --update   # deliberate re-baseline only
```

Builds + output-verifies each bench (plus `check self/cli.ksh`
compiler speed when `kshana-bin` exists), times min-of-N, and fails
past `max(baseline * 2.5, baseline + 50 ms)` per benchmark. Wired
into `ci/github-actions.yml`. Baselines are machine-class specific;
re-measure deliberately when the CI runner class changes.

## Results (v7.0.0, linux-x86_64, gcc, min/median of 5)

| benchmark | workload | compile (ms) | kshana best (ms) | kshana median (ms) | python best (ms) | speedup |
|---|---|---:|---:|---:|---:|---:|
| fib35 | fib(35) recursion | 490 | 76.6 | 79.4 | 1,599 | 21x |
| fib35 `--fast` | fib(35), approximate trace | — | 24.5 | 24.7 | 1,599 | 65x |
| sort | sort 200k ints + checksum | 645 | 45.0 | 45.6 | — | — |
| json | 20k x jget/jkeys on one doc | 673 | 74.8 | 80.2 | 234 | 3.12x |
| string | join 10k parts, 100x split+count | 558 | 47.6 | 49.0 | 69 | 1.44x |
| builder | 100k owned `s+=x` concats (string builder) | 501 | 2.1 | 2.1 | 199 | 94x |
| sortcmp | sortcmp 200k reversed ints (merge sort) | 620 | 13.5 | 14.3 | — | — |
| thread | 8 threads x sum loop (spn/join) | 599 | 43.2 | 100.5 | — | — |
| loop | sum 1..100,000,000 loop | 479 | 0.8 | 1.0 | 9,519 | 11,287x |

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
- `sort`/`thread`/`sortcmp` have no Python column: the RNG sequence and
  the GIL make a same-algorithm comparison meaningless.
- `builder` (new in v7.0.0 suite, builder itself v6.9.0): 100k owned
  `s += "x"` concats in ~2 ms via the capacity-doubling string builder;
  before v6.9.0 this shape was O(N^2) (~17.9 s measured then). CPython
  `s += 'x'` in a loop is 199 ms here (its own in-place optimization
  does not apply across this loop shape in this build).
- `sortcmp` (merge sort since v7.0.0): 200k reversed ints with a user
  comparator in ~13.5 ms; the v6.9.0 insertion sort was O(N^2)
  comparator calls on this input.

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
