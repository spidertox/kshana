# Constrained generation: GBNF grammar + JSON schema

Two tools for getting an LLM to emit KSHANA reliably, with their limits
stated plainly. Neither replaces the compiler's own verifier — the loop is
**constrain → `kshana check --canonical --json-errors` → repair from JSON →
`kshana run --json`**.

## `kshana.gbnf` — grammar-constrained decoding

A [GBNF](https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md)
grammar for llama.cpp-style constrained decoding:

```bash
llama-cli -m model.gguf --grammar-file kshana.gbnf \
  -p 'Write a KSHANA program that prints the sum of 1..10:'
```

It covers canonical v5.1.1 surface syntax: `$` functions, `^`/`^^`,
`?`/` :?`/` :` branching, `?=` match, `~` while, `@` range/for-each,
`!` print, `:=` and augmented assignment, `!!`/`~~`, `*name` globals,
`%Name{}` structs, `&"mod.ksh"` imports, arrays/index/slice/`|a|`/`a<<v`,
field access, calls, and the full operator precedence ladder. No left
recursion, so pushdown grammar parsers accept it.

**What it cannot enforce** (a context-free grammar fundamentally can't, or
this one deliberately doesn't):

- Types, type inference, or `E203` mismatches (`"a"+1` is grammar-valid).
- Fixed arity of functions/builtins (`E202`) — `fib(1,2,3)` parses here.
- Reserved builtin names (`E205`) — a variable named `up` parses here.
- Defined-before-use (`E201`), struct field counts/types, match-pattern
  types, import existence/cycles (`E901`/`E206`).
- Canonical-form rules beyond spelling: the grammar only *generates*
  canonical spellings, but e.g. bare `=` vs `:=` is excluded by omission,
  not by an `E104` check with a hint.
- Lexical corners: `1_000_000`, single-quoted strings, and all legacy
  Hinglish/English/Unicode aliases are valid KSHANA but not generated here
  (canonical form is the generation target).

So: grammar-valid ≠ compiles. Always run the verifier and feed its JSON
error (`{code,line,col,message,hint,expected,got}`) back to the model.

**Validation status:** llama.cpp was not available in the environment where
this was written, so the grammar was validated with an Earley recognizer
over the same productions: 44 rules, no undefined references, all 15
[TUTORIAL.md](../TUTORIAL.md) programs and representative snippets
(structs, match, imports, globals, slices) accepted, and malformed
programs (unbalanced braces/brackets, missing commas/blocks, dangling
`:=`) rejected. Re-check with a real llama.cpp build before relying on it
in production; if a construct misbehaves there, the grammar — not the
language — is the thing to fix.

## `kshana-schema.json` — agent tool / structured-output envelope

A JSON Schema (draft 2020-12) for a tool call or structured-output response
carrying a generated program: `intent`, `source`, optional `filename`,
`stdin`, `args`, a `verify` block (`canonical`, `strict`,
`expected_exit_code`, `stdout_contains`, `stdout_exact`), and `notes`.

Use it as the `parameters` schema of a `write_kshana_program` tool, or as a
structured-outputs schema, so the model returns the program *and* its own
verification expectations in one object. The receiver then:

1. Writes `source` to `filename`.
2. Runs `kshana check --canonical --json-errors` (plus `--strict` if set).
   On failure, returns the JSON error to the model for repair — do not run
   the program.
3. Runs `kshana run --json file.ksh -- <args>` with `stdin` fed in, and
   compares exit code / stdout against `verify`.

**Limits, honestly:** the schema validates the envelope only. `source` is
opaque text — no JSON Schema can check KSHANA syntax, types, or arity, and
this one does not pretend to (no regex pretending to be a parser).
`stdout_contains`/`stdout_exact` are only as trustworthy as the generator
that wrote them; treat them as assertions to check, not as truth. Remember
bools print as `sach`/`jhooth` when writing expected output.
