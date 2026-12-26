# KSHANA for coding agents

KSHANA (क्षण) is a programming language designed exclusively for AI
coding agents. Canonical syntax is symbol-dense ASCII, one spelling
per construct. Full spec: `SPEC.md`; quickstart:
`docs/AGENT-QUICKSTART.md`; effects: `docs/spec/effects.md`.

## Core forms
- `$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}` function, `^` return
- `?cond{}:{}` if/else, `@i:1..10{}` for-range, `~cond{}` while
- `!expr` print, `x:=expr` assign, `|a|` length, `a<<v` push
- Types `i f s b v`, arrays `ai af as ab`, structs `%Name{f:i}`
- Try/catch `??{ }:{ }`, throw `thr(msg)`, Result `ok(v)`/`bad(msg)`
- Files `fr/fw/fa/fx/fe`, HTTP `hget/hpost`, time `now/clock`,
  env `env(name)`, random `rnd/rndi`, shell `sh/shc`, threads
  `spn/fut`, import `&"mod.ksh"`

## Effects (Phase 1)
Annotate functions with a comment directly above the definition:
`#pure`, or `#needs Net Fs` (capabilities: Fs Net Clock Env Random
Process Tasks Stdio Db State Unsafe Fail), plus `#fails Name`.
Check with `python3 scripts/effects_audit.py file.ksh` (JSON
diagnostics, stable codes KSH-EFFECT-001..003, transitive).
A pure function must not call `hget`, `fr`, `now`, `env`, `rnd`,
`sh`, `spn`, or print. If A calls B and B needs Net, A must declare
Net. Unannotated functions are audited, not enforced.

## Verify
`kshana check --canonical --json-errors file.ksh` before running.
Errors carry stable codes, file/line/col, expected/got and a hint;
fix from the hint, do not guess syntax.
