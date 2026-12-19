<p align="center">
  <img src="logo.svg" alt="KSHANA logo" width="180">
</p>

<h1 align="center">KSHANA</h1>

<p align="center"><strong>A programming language designed exclusively for AI coding agents.</strong></p>

<p align="center">
  Symbol-dense ASCII syntax &middot; one spelling per construct &middot; structured JSON errors<br>
  static verifier before execution &middot; native speed (C &rarr; <code>gcc -O2</code>)
</p>

---

*Kshana* (क्षण) is Sanskrit for the smallest unit of time — a single instant.
That is the promise: work that takes minutes, done in an instant.

Every mainstream language was designed for human eyes: verbose keywords,
multiple spellings for the same construct, significant whitespace, and error
messages written for people. KSHANA is designed for the agent that actually
writes the code. The only metrics are **total tokens from intent to working
code** (spec loading + generation + error feedback + retries), **generation
accuracy from a short spec**, and **native execution speed**. Humans are not
the audience.

## Example

```kshana
$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}t:=0;@i:1..10{t+=fib(i)}!t
a:af:=[];~!eof(){a<<rdf()}sort(a);!a,sum(a)/|a|,a[0],a[-1]
```

The same Fibonacci program in the legacy keyword syntax is 139 characters;
in canonical KSHANA it is 61 — less than half.

## Why

- **One spelling per construct, enforced by the parser.** `kshana check
  --canonical` rejects aliases with a stable error code and the canonical
  replacement as a hint. No decisions the model should not have to make.
- **ASCII sigils, not exotic glyphs.** Research on APL/BQN-style languages
  shows unique Unicode glyphs tokenize into multiple BPE tokens, so
  symbol-dense code can still be token-expensive. KSHANA's primary symbols
  are plain ASCII (`$ ^ ? @ ~ !`), which tokenizers handle cheaply. Unicode
  forms exist only as aliases.
- **Structured errors for repair loops.** Every failure carries a stable
  code (`E100`–`E104`, `E201`–`E205`, `E900`–`E901`), file/line/column,
  `expected`/`got`, and a concrete hint — including did-you-mean
  suggestions. `--json-errors` emits machine-readable JSON so an agent can
  fix its own code without a human in the loop.
- **Static verifier before execution.** Fixed-arity checks (including
  builtins), type inference, and semantic checks run before anything
  executes, so errors surface at compile time, not runtime.
- **Native speed.** KSHANA compiles through C to a native binary with
  `gcc -O2`. No interpreter, no runtime dependency.
- **A spec short enough to load once.** The whole canonical syntax fits in
  the table below; see [DESIGN-AI.md](DESIGN-AI.md) for the design and the
  research behind it, and [SPEC.md](SPEC.md) for the full grammar.

## Symbol table

| Symbol | Meaning | Symbol | Meaning |
|---|---|---|---|
| `$name(args){}` | function | `^expr` | return |
| `?cond{}:{}` | if / else | `@i:1..10{}` | for-range, inclusive |
| `~cond{}` | while | `!expr` | print |
| `x:=expr` | assign | `&& \|\| !` | and / or / not |
| `!!` / `~~` | break / continue | `^^code` | exit with code |
| `i f s b v` | int / float / string / bool / void | `#` | comment |
| `ai af as ab` | array types | `[1,2]` `a[i]` `a[lo:hi]` | literal / index / slice |
| `\|a\|` | length | `a<<v` push, `pop(a)` | append / pop |
| `@x:a{}` | for-each | `rd() rdi() rdf() eof()` | stdin input |
| `sort rev sum sp jn` | sort, reverse, sum, split, join | `abs min max sqrt pow floor ceil` | math builtins |

Legacy keyword syntax (Hinglish, English, and Unicode aliases) still
compiles for backward compatibility, but it is non-canonical; `kshana fmt`
rewrites any alias form into the canonical symbol form.

## Quick start

Requirements: Python 3.10+ (for the compiler) and `gcc` (for the native
binary).

```bash
./kshana run examples/data.ksh        # compile + run immediately
./kshana build demo.ksh               # build a native binary (./demo)
./kshana build demo.ksh -o myapp      # choose the binary name
./kshana check --canonical --json-errors file.ksh   # verifier, JSON errors
./kshana run --json file.ksh          # structured output + exit code
./kshana fmt file.ksh                 # rewrite to canonical form (-w in place)
./demo                                # run the binary directly, no Python needed
```

Once built, the binary is a real native executable: running it needs
neither Python nor KSHANA, only the operating system.

## Benchmarks

Measured on the development machine; see `bench/` to reproduce.

**Runtime** — `fib(35)` recursion, a workload the compiler cannot optimize
away:

| | Time |
|---|---:|
| KSHANA native | **23.1 ms** |
| Python | **1.58 s** |
| Speedup | **~68x** |

A loop-sum benchmark (`1..100,000,000`) runs in 0.84 ms natively versus
9.70 s in Python, but `gcc -O2` optimizes that particular loop toward a
closed form, so the 68x figure above is the honest estimate of native-code
speed.

**Token efficiency** — same data-processing program in both languages
(`bench/token_compare.py`):

| Variant | Characters | Approx. BPE tokens |
|---|---:|---:|
| KSHANA canonical | 111 | ~87 |
| Python | 202 | ~111 |

That is roughly **0.78x the tokens** and **0.55x the characters**. Note:
token counts are an approximate-BPE estimate with stated assumptions, not a
measured `tiktoken` count. The larger win on small programs is structural:
half the characters, no indentation, one spelling per construct, and errors
that do not burn retries.

## Architecture

```
.ksh source
    |
    v
Lexer            hand-written, indentation-aware (legacy) + sigil tokens
    |
    v
Parser           recursive descent, precedence climbing -> AST
    |
    v
Analyzer         scope collection, iterative type inference, semantic checks
    |
    v
C code generator AST -> C11 source
    |
    v
gcc -O2          native machine-code binary
```

The whole compiler is one file, `compiler.py` (~2,300 lines, Python standard
library only).

## Tests

```bash
python3 tests/run_tests.py               # 8 legacy-syntax tests
python3 tests-symbol/run_tests.py        # 14 canonical tests (arrays, input, demo)
python3 tests-symbol/run_fmt_tests.py    # 22 formatter idempotence checks
```

Every test program is compiled to a native binary and verified against its
expected output. Latest run: **8/8, 14/14, and 22/22 pass**.

## Limitations

Stated plainly:

- No nested arrays, structs, classes, file I/O, or modules yet.
- Array/string memory is not freed (a leak — fine for agent-sized programs,
  not for long-running servers).
- String indexing is byte-based, not Unicode-codepoint-based.
- Integer overflow and division by zero follow C semantics.
- Single-file programs only.

## Roadmap

1. Structs/records and nested arrays
2. Modules/imports and a standard library (math, string, file)
3. LLVM backend (direct LLVM IR instead of C)
4. MCP server so agents can call the compiler as a structured tool
5. Package manager; KSHANA playground inside the Intelli AI app

## Repository layout

```
compiler.py               the compiler (lexer + parser + analyzer + codegen + CLI)
kshana                    CLI launcher (./kshana run file.ksh)
logo.svg / logo-light.svg project logo (dark / light)
examples/                 example programs
tests/                    legacy-syntax tests + expected output + runner
tests-symbol/             canonical-syntax tests + formatter tests
bench/                    runtime and token benchmarks
SPEC.md                   language specification (grammar + semantics)
DESIGN-AI.md              design rationale and research
prototype_transpiler.py   the first prototype, kept for history; do not use
```

## License

MIT — see [LICENSE](LICENSE).
