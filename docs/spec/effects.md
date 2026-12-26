# KSHANA Effects + Fails (Blood-inspired Phase 1)

Status: implemented as an agent diagnostics tool
(`scripts/effects_audit.py`), not yet a compiler pass. Compiler
grammar is unchanged, so all existing programs keep compiling and
the self-hosting fixpoint is untouched. This is deliberate: opt-in
annotations first, enforcement in the compiler only after the
annotation syntax is confirmed.

## Annotation syntax (comment-based, zero grammar change)

```kshana
#pure
$parse(s:s):i{^|s|}

#needs Net
#fails NetError
$fetch(u:s):s{^hget(u)}
```

- `#needs Cap...` directly above a `$fn` declares the capability
  ceiling. `#pure` is `#needs` with the empty set.
- `#fails Name...` records typed failures in the audit. Not yet
  enforced (KSHANA has three failure channels today: `thr`/`??`,
  Result `bad(...)`, error-as-value + `fe()`; unifying them is the
  next Phase-1 step).
- Unannotated functions are inferred and audited only
  (backward compatible). Annotated functions are enforced:
  inferred effects (transitive through calls) must be a subset of
  declared.
- Top-level code is audited as `<main>`, never enforced.

## Capabilities

`Fs Net Clock Env Random Process Tasks Stdio Db State Unsafe Fail`

Builtins are tagged by family, e.g. `fr/fw/fa/fx/ls/rm` = Fs,
`hget/hpost/tcp*/tls*/udp*/h2*` = Net, `now/today/date/clock/slp`
= Clock, `env/args/cwd` = Env, `rnd/rndi/uuid/csprng*` = Random,
`sh/shc/sys` = Process (unbounded: a shell can do anything),
`spn/fut/ch*/lock*` = Tasks, `rd/out/err` + `!` print = Stdio,
`sql*` = Db, `tlsset/tlsget` + global writes = State,
`hush/memmark/memreset` = Unsafe, `thr/assert/.must()` = Fail.
Everything else (math, string, JSON, regex, sort, `ok/bad`) is pure.

## CLI for agents

```sh
python3 scripts/effects_audit.py file.ksh        # check + audit, JSON
python3 scripts/effects_audit.py --audit file.ksh
```

Output is one JSON object: `{ok, diagnostics, audit}`.
Diagnostics: `{code, severity, file, line, col, message, fix_hint}`
with stable codes `KSH-EFFECT-001` (undeclared effect, with the
transitive call chain), `KSH-EFFECT-002` (bad annotation),
`KSH-EFFECT-003` (declared but unused, warning). Exit 1 on any
error-severity diagnostic. The audit lists per-function declared /
direct / inferred effects, calls, fails, and unresolved refs, and
answers: "can this program touch the network? prove it."

## Known holes (honest list)

- `sh/shc/sys` are marked Process + unbounded; the tool cannot see
  inside a shell command.
- Imports (`&"mod.ksh"`) are reported as unresolved, not followed;
  pass imported files explicitly to audit them together.
- Method calls resolve only when exactly one candidate exists;
  dynamic/higher-order refs beyond `map/flt/red/sortcmp/spn/fut`
  bare names are unresolved and listed, never silently assumed pure
  in the audit output.
- `#fails` is recorded, not enforced. `provide {MemFs, FixedClock}`
  test binding is not implemented yet; `hush(true)` remains the
  runtime dry-run mechanism.
- No compiler enforcement yet: `kshana check` does not run this.
  Next step is folding the same rules into `self/analyze.ksh` +
  bootstrap with identical diagnostics and fixpoint parity.

## Examples

`examples/effects.ksh` (pure parser, `#needs Net` fetch, transitive
caller). Tests: `tests-symbol/run_effects_tests.py`.
