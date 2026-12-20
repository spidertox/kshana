# Self-hosting KSHANA

Goal: the KSHANA compiler, written in KSHANA, compiling itself.
As of v5.0.0 the compiler is written in KSHANA itself (`self/cli.ksh`
plus libraries, ~3,850 lines) and passes the bootstrap fixpoint test:
it compiles its own source to C, gcc builds that, and the resulting
binary compiles the same source again to byte-identical C.
`bootstrap/compiler.py` remains as the bootstrap seed and reference implementation.
Each stage was verified against the Python compiler before the next
started; no stage was claimed done until a comparison test proved it.

## Bootstrap process

1. The Python compiler (stage 0) compiles the KSHANA-written parts.
2. Each KSHANA part is diffed against the Python part it replaces
   (same input, same output, token-for-token / AST-for-AST).
3. When lexer + parser + analyzer + codegen all exist in KSHANA, the
   KSHANA compiler compiles its own source to C, gcc builds it, and the
   resulting binary must compile its own source again to identical C
   (the fixpoint test). Only then is KSHANA self-hosted.

## Stage 1 — lexer + expression parser (done, verified)

Language gaps found by trying to write a compiler in KSHANA, and fixed
in v4.1:

| Gap | Fix |
|---|---|
| No program arguments | `args()` -> `as` (argv without program name); `./kshana run f.ksh -- a b` passes through |
| No stderr | `err(s)` prints to stderr |
| No char codes | `ord(s[,i])`, `chr(code)` (byte-based, like string indexing) |
| No char classification | `alp dig aln spc` (take a 1-char string or a code; `alp` includes `_`) |
| Globals were read-only inside functions | `*name,...` global declaration: assignment/push then write the top-level variable instead of creating a local |
| Literal could not be indexed | `"abc"[1]`, `[1,2][0]` postfix now applies to literals |

Still missing (documented, with the pattern used instead):

- **No dict/map type.** Parallel arrays are the pattern
  (`kwN`/`kwK` in `self/lexlib.ksh`); linear search is fine at
  keyword-table scale. A real map is a later-stage decision.
- **No string builder.** Build an `as` array and `jn(parts,"")` once;
  repeated `+` concat is O(n^2) and arena-allocated.
- **Byte-based strings.** The lexer works on UTF-8 bytes and matches
  multi-byte sigils by prefix; columns are computed by counting
  non-continuation bytes. Non-ASCII identifiers (which the Python
  lexer accepts via `str.isalpha`) are not yet supported by the
  KSHANA lexer.
- **Recursion depth** is the C stack; deep ASTs in later stages may
  need an explicit stack or a depth limit with a structured error.

Written in KSHANA:

- `self/lexlib.ksh` — the lexer library. Mirrors `bootstrap/compiler.py`'s
  `Lexer` exactly: canonical sigils, Unicode aliases, legacy keywords,
  brace mode vs indentation mode (INDENT/DEDENT), numbers
  (underscores, floats, exponents, `1..10` ranges), string escapes,
  comments (`#`, `//`, `※`), tab expansion.
- `self/lexer.ksh` — CLI: `lexer file.ksh` prints
  `KIND|value|line|col` per token.
- `self/expr.ksh` — expression parser (precedence climbing, same
  levels as `Parser.parse_expr`): binary/unary ops, calls, index,
  slice, length, array literals, struct literals, field access.
  Prints an S-expression.

Verification (run them yourself):

```bash
python3 self/compare_lexer.py   # every .ksh in the repo, token-for-token
python3 self/compare_expr.py    # 23 expressions, AST-for-AST
```

Latest run: **46/46 files token-identical** (including
`self/lexlib.ksh` lexing its own source, 2,367 tokens) and
**23/23 expression cases AST-identical**.

Honest limits of Stage 1: the lexer and expression parser are
self-hosted; statements, the analyzer, codegen, the formatter and the
CLI are not. The KSHANA lexer reports errors as
`ERROR|message|line|col` on stderr with exit 1, not yet the full
structured E-code JSON protocol.

## Stage 2 — statement parser (done, verified)

`self/astlib.ksh` is the full statement+expression parser. The AST is a
node pool: parallel arrays (`nk/nv/naux/naux2/nl/nc/nkid/nnext`) with
first-child/next-sibling links, because KSHANA has no recursive types
yet. `self/astdump.ksh` prints a canonical AST dump.

Verification: `python3 self/compare_ast.py` — **52/52 repo `.ksh`
files AST-identical** to the Python parser (error files must error on
both sides). `parseprogkeep` appends to the pool so module imports can
splice several files into one AST.

## Stage 3 — analyzer (done, verified)

`self/analyze.ksh` mirrors the Python analyzer: scope collection,
type-inference fixpoint (call-site parameter pinning included),
semantic checks with the same messages, warnings W201-W205.
Symbol tables are parallel arrays with per-function contiguous local
ranges, so lookup stays fast on the compiler's own source.

## Stage 4 — C codegen + formatter + CLI (done, verified)

`self/codegen.ksh` emits C **byte-identical** to `bootstrap/compiler.py` on every
repo program (47/47 compilable files; the rest error identically on
both sides). `self/fmtlib.ksh` is the canonical formatter.
`self/cli.ksh` is the full CLI: `build/run/check/fmt/emit-c`,
`--json-errors`, `--canonical`, `--strict`, `--json` run output,
module import expansion (include-once, cycle E206, missing E901).

Language gaps fixed in v5.0.0 for this stage: `sys(cmd):i` (run a shell
command, normalized exit code — this is how the CLI calls gcc),
`pid():i`, `cwd():s`, `env(name):s`.

One runtime fix mattered: the arena allocator's `kshana_realloc`
linearly scanned every tracked allocation, making the self-compiler
take 47s on its own source. It is now a bump allocator over 1MB
chunks with a size header (realloc = alloc + copy, no scan); the same
compile takes ~0.35s.

## Stage 5 — fixpoint (done, verified)

```bash
self/bootstrap.sh
# FIXPOINT OK: Python, stage1 and stage2 emit identical C (8135 lines)
```

1. Python compiler builds the KSHANA compiler from `self/cli.ksh`.
2. That binary emits C for `self/cli.ksh` (imports expanded) —
   byte-identical to the Python compiler's C for the same source.
3. gcc builds that C; the new binary emits C again — byte-identical
   to step 2. Fixpoint reached.

All suites also pass under the KSHANA-written compiler:
`python3 self/run_self_tests.py /tmp/kshana-stage1` — **80/80**
(legacy + canonical test programs built and run by the self-compiler,
plus emit-c byte-identity on every repo file).

Honest limits: the Python compiler is still the bootstrap seed (a
prebuilt binary or the seed is needed for the first build); the
KSHANA lexer still rejects non-ASCII identifiers that Python accepts;
float literals lose precision beyond the lexer's `%.15g`
normalization; memory is arena-freed only at exit. Next steps:
nested arrays / a map type, struct methods, LLVM backend.
