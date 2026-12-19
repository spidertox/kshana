# Self-hosting KSHANA

Goal: the KSHANA compiler, written in KSHANA, compiling itself.
Today the compiler is `compiler.py` (Python, ~3,300 lines). Self-hosting
is staged: each stage is verified against the Python compiler before the
next one starts. No stage is claimed done until a comparison test proves it.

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

- `self/lexlib.ksh` — the lexer library. Mirrors `compiler.py`'s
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

## Stage 2 — statement parser (next)

Full `Parser` in KSHANA producing an AST (structs + arrays of structs,
or a node-pool with parallel arrays). Verified by printing a canonical
AST dump for every repo `.ksh` file and diffing against Python.
Needs: recursive types or node pools (no nested arrays yet — this is
the main language gap), and error recovery that matches E103 positions.

## Stage 3 — analyzer

Scope collection, type inference fixpoint, semantic checks, warnings.
Needs: a map type or disciplined parallel arrays at symbol-table
scale, and string-keyed lookup performance that does not degrade on
the compiler's own source.

## Stage 4 — C codegen + CLI

Emit C identical (or equivalent-and-diffed) to `compiler.py`, plus
`build/run/check/fmt` CLI, JSON errors, canonical verifier.
Needs: subprocess execution (to call gcc) — not in the language yet;
either a `sys(cmd)` builtin or the driver stays a shell script.

## Stage 5 — fixpoint

KSHANA compiler compiles itself; the result compiles itself again;
outputs must match. Python compiler becomes the bootstrap seed only.
