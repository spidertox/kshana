# KSHANA Agent Quickstart (one page, v8.64.0)

KSHANA is designed exclusively for AI coding agents. This page is the
load-first document: read it, then [CHEATSHEET.md](CHEATSHEET.md) for
builtins, then `SPEC.md` / `DESIGN-AI.md` only for the feature you need.
Do not load the whole spec to write a small program.

## Spec load order

1. This page — canonical forms, traps, error repair loop.
2. [CHEATSHEET.md](CHEATSHEET.md) — types, control, every builtin family.
3. [SYMBOLS.md](SYMBOLS.md) — a sigil in depth, when unsure.
4. `SPEC.md` (repo root) — exact semantics of one feature.
5. [TUTORIAL.md](TUTORIAL.md) — worked programs; `examples/` — runnable code.
6. `DESIGN-AI.md` — why the language looks like this (rarely needed to code).

## Canonical rules (one construct, one spelling)

```kshana
$fib(n:i):i{?n<2{^n}^fib(n-1)+fib(n-2)}
!fib(20)
```

- `$name(args):type{...}` function, `^value` return, `^^code` exit.
- `x:=value` assign/declare (never `=`; `==` is comparison only).
- `!expr` print (comma-separated: `!"n=",n`), `?cond{...}:{...}` if/else,
  `~cond{...}` while, `@i:1..10{...}` range (inclusive), `@x:arr{...}` for-each.
- `!!` break, `~~` continue, `&&`/`||`/`!` logic, `{ }` blocks always
  (indentation means nothing), one statement per line or `;` separator.
- Types: `i` int, `f` float, `s` string, `b` bool, `v` void;
  `ai/af/as/ab` arrays, `aai` nested, `mi/ms` string-key maps,
  `ni/ns` int-key maps, `ri/rs` Result. Annotate empty literals:
  `a:ai:=[]`, `m:mi:={}`.
- Arrays: `[1,2]`, `a[i]`, `a[lo:hi]`, `|a|` length, `a<<v` push
  (statement only), `pop(a)`, `sort(a)`. Maps: `m["k"]`, `mhas/mget/mdel/mkeys`.
- Structs: `%Point{x:i,y:i}` define, `p:=Point{3,4}` construct
  (positional), `p.x` field, `$Point.dist2():i{^self.x*self.x}` method.
- Imports: `&"relative/path.ksh"`, `&"stdlib/kjson.ksh"`, `&"pkg:name"`.
  No `std:` prefix; stdlib files are `k*.ksh`.
- Conversions: `ti(x)` int, `tf(x)` float, `ts(x)` string.
  String + number is an error: write `"n="+ts(n)` or `!"n=",n`.
- No null/None/undefined: use a default, a bool flag, or `ok(v)/bad(msg)`
  with a `ri/rs` Result. Booleans are `true/false` lowercase.
- Fixed arity everywhere, no defaults/varargs/lambdas. Higher-order
  builtins take a `$function` name: `map(a,f)`, `flt(a,f)`, `red(a,f,init)`.
- Builtin names cannot be redefined as functions/structs (E205);
  variables may shadow them, but do not.
- Legacy Hinglish/English/Unicode aliases still compile, but they are
  non-canonical: `kshana check --canonical` rejects them (E104) and
  `kshana fmt -w file.ksh` rewrites them to canonical form.

## Other-language traps (the error hint will say this too)

| You wrote | Canonical KSHANA |
|---|---|
| `print(x)` / `prnt(x)` | `!x` (print builtin also exists) |
| `str(x)` / `int(x)` / `float(x)` | `ts(x)` / `ti(x)` / `tf(x)` |
| `a.append(v)` / `a.push(v)` | `a<<v` |
| `a.length` / `len(a)` | `\|a\|` |
| `s.upper()` / `s.split(",")` | `up(s)` / `sp(s,",")` |
| `let x = 1` / `def f():` | `x:=1` / `$f(){...}` |
| `null` / `None` / `True` | default/Result / `true` |
| `&path` / `std:json` import | `&"path.ksh"` / `&"stdlib/kjson.ksh"` |
| template string with backticks | `"text"+ts(x)` |
| `x = 5` | `x:=5` (canonical; `=` is a legacy alias) |

## Error repair loop (read the JSON, fix in one retry)

```bash
kshana check --canonical --strict --json-errors file.ksh
kshana run file.ksh
kshana doctor            # is the install/cc/cache/stdlib healthy?
```

On failure stderr is **one JSON object** (exit 1):

```json
{"ok":false,
 "error":{"file":"f.ksh","line":2,"col":4,"code":"E203","severity":"error",
          "message":"index sirf int hota hai, string diya",
          "hint":"Index/slice bounds must be int: a[0], s[1:3]. Convert with ti(x); ...",
          "expected":"int","got":"string","context":"!a[\"0\"]"},
 "errors":[ ... every error found in this pass, same shape ... ]}
```

How to use it:

- `errors[]` is always present (also for a single error); `error` is
  `errors[0]` for backward compatibility. Fix **all** of `errors[]`
  before retrying — multi-error collection reports independent errors
  in one pass (cap 20) and suppresses cascade errors about the
  `unknown` type an earlier error caused.
- `line`/`col` point at the offending token; `context` is that source line.
- `expected`/`got` are machine-readable where the fix is a substitution
  (types, argument counts, canonical spelling, field/method names).
- `hint` states the canonical form to write. For unknown names it is a
  did-you-mean, the struct's field/method list, or the canonical
  equivalent of the other-language name you used (`str` -> `ts(x)`).
- `code` is stable: `E100` lex, `E101` indent, `E102` string,
  `E103` syntax, `E104` non-canonical, `E201` undefined, `E202` arity,
  `E203` type, `E204` control flow, `E205` duplicate/reserved,
  `E206` import cycle, `E900` C backend, `E901` file/import.
  Runtime errors are `R1xx` JSON on stderr with a `stack`, catchable
  with `??{...}:{...}`.
- `--strict` turns warnings (W201-W210, e.g. W203 missing return on
  some path) into failures with the same `error`/`errors` JSON shape
  plus the original `warnings[]`. Without `--strict`, warnings print
  with a `hint:` line and the program still runs — a missing return
  yields the default `0`/`""`/`false`, so agents should check strict.
- Text mode (no `--json-errors`) prints the same information:
  `file:line:col: error[E203]: message`, then `expected:/got:` and
  `hint:` lines.
- Both compilers (Python seed and self-hosted binary) emit identical
  error JSON for the audited agent-mistake corpus
  (`tests-symbol/run_v855_tests.py` pins it as an oracle).

## Verify before you claim done

```bash
kshana check --canonical --strict --json-errors file.ksh   # static gate
kshana run file.ksh                                        # behaviour
kshana fmt file.ksh                                        # canonical form
```

`check` passing is not "it works": run it. A merged change is not a
deployed change. Report exactly what you verified.
