# KSHANA Symbol Table (one page)

Canonical ASCII syntax, v5.1.1. One spelling per construct;
`kshana check --canonical` rejects every alias (Hinglish / English / Unicode)
with error `E104` plus the canonical replacement. Verified against
`SPEC.md` / `DESIGN-AI.md` and the v5.1.1 binary. Full semantics: `SPEC.md`;
quick reference: [CHEATSHEET.md](CHEATSHEET.md).

## Statements

| Symbol | Meaning | Example |
|---|---|---|
| `$name(args){}` | function definition (top level only) | `$add(a,b){^a+b}` |
| `$name(a:i):i{}` | typed params / return type | `$sq(x:i):i{^x*x}` |
| `^expr` | return from function | `^a+b` |
| `^^code` | exit process with code | `^^1` |
| `?cond{}:{}` | if / else | `?x>0{!x}:{!0}` |
| `:?cond{}` | else-if (chain after a block) | `?x<0{^"neg"}:?x==0{^"zero"}:{^"pos"}` |
| `?=x{1{}:{}}` | pattern match, literal patterns, `:{}` default | `?=s{"go"{!"yes"}:{!"no"}}` |
| `~cond{}` | while loop | `~x<5{x++}` |
| `@i:1..10{}` | for-range, **inclusive** both ends | `@i:1..10{!i}` |
| `@i:1..10;2{}` | for-range with step | `@i:1..10;3{!i}` → 1 4 7 10 |
| `@i:10..1{}` | reverse range (literal bounds) | `@i:5..1{!i}` → 5 4 3 2 1 |
| `@x:a{}` | for-each over array or string | `@x:[1,2]{!x}` |
| `!expr[,expr]` | print, space-separated, newline | `!"sum",t` |
| `!` (bare) | print empty line | `!` |
| `x:=expr` | declare / assign (never bare `=`) | `t:=0` |
| `+= -= *= /= %=` | augmented assign | `t+=i` |
| `x++` `x--` | increment / decrement | `x++` |
| `!!` | break | `?x==5{!!}` |
| `~~` | continue | `?x==2{~~}` |
| `*name` | declare writable global inside a function | `$inc(){*c;c+=1}` |
| `%Name{f:i}` | struct definition (Capital name, top level) | `%Point{x:i,y:i}` |
| `&"mod.ksh"` | import module (include-once, top level) | `&"mod/store.ksh"` |
| `# ...` | comment to end of line | `# note` |
| `{ }` `;` | block / statement separator (indentation means nothing) | `x:=1;!x` |

## Expressions

| Symbol | Meaning | Example |
|---|---|---|
| `&&` `\|\|` `!` | and / or / not (short-circuit; `!` inside an expression is NOT) | `a&&b`, `!(!b)` prints not-b |
| `== != < <= > >=` | comparison (strings compare by content) | `n<2`, `s<"world"` |
| `+ - * / %` | arithmetic; `+` also string/array concat (string+number is `E203` — convert with `ts(n)`); int `/` truncates; `%` int-only | `7/2` → `3`, `"n="+ts(42)` |
| `-x` | unary minus | `-7/2` → `-3` |
| `true` `false` | bool literals — **print as `sach` / `jhooth`** | `!true` → `sach` |
| `"..."` | string, escapes `\n \t \r \\ \" \' \0` | `"a\nb"` |
| `[1,2,3]` | array literal | `a:=[3,1,2]` |
| `a[i]` `a[-1]` | index (negative from end, bounds-checked → JSON `R101`, exit 1) | `!a[0],a[-1]` |
| `a[lo:hi]` | slice, Python-style, clamped, hi exclusive (arrays + strings) | `b[1:]`, `s[:2]` |
| `\|a\|` `\|s\|` | length | `!\|a\|` |
| `a<<v` | push onto array | `a<<4` |
| `a[i]:=v` `a[i]+=v` `a[i]++` | index assignment | `a[0]:=9` |
| `Name{1,2}` | struct construction (positional, fixed arity) | `p:=Point{3,4}` |
| `p.f` `p.f+=1` `p.f++` | field access / assignment | `!p.x` |
| `f(args)` | call (fixed arity, checked statically, `E202`) | `fib(n-1)` |
| `(expr)` | grouping — parenthesize mixed `&&`/`\|\|` + comparisons | `(a&&b)\|\|c` |

## Types

| Code | Type | Code | Type |
|---|---|---|---|
| `i` | int (64-bit) | `ai` | array of int |
| `f` | float (64-bit) | `af` | array of float |
| `s` | string | `as` | array of string |
| `b` | bool | `ab` | array of bool |
| `v` | void (function return) | `aName` | array of struct `Name` |

Annotate as `x:f:=1.5`, `a:ai:=[]` (empty literal needs the annotation or a
later `a<<v` push to infer from). Unannotated types are inferred; int→float
promotes. Arrays are reference types (assignment/params share); structs are
value types (copied).

## Precedence (total, high → low)

call/index/field > unary `!` `-` > `* / %` > `+ -` > `< <= > >=` >
`== !=` > `&&` > `||`

## Reserved names

Every builtin name is reserved — it cannot be a variable or function name
(`E205`). That includes short ones like `up`, `in`-style keywords, `pid`,
`ts`, `dir`, `ext`, `base`. Pick names like `isup`, `srvpid`, `inp`.
See the builtin table in [CHEATSHEET.md](CHEATSHEET.md).
