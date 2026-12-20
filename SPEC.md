# Kshana Language Specification v5.1

**KSHANA is a programming language designed exclusively for AI coding agents.**
Canonical syntax is ASCII sigils (see DESIGN-AI.md for design + research):
`$` function, `^` return, `?`/`:` if/else, `@i:a..b[;step]` for-range,
`~` while, `!` print, `:=` assign, `&& || !` logic, `!!` break, `~~`
continue, `^^code` exit, `{}` blocks, `;` separator, types `i f s b v`,
array types `ai af as ab`, `[1,2]` literal, `a[i]`/`a[lo:hi]` index/slice,
`|a|` length, `a<<v` push, `@x:a{}` for-each, input `rd()/rdi()/rdf()/eof()`,
builtins `abs min max sqrt pow floor ceil sort rev sum pop sp jn ti tf ts`,
self-hosting builtins `args() err(s) ord(s[,i]) chr(c) alp dig aln spc`,
process builtins `sys(cmd):i pid():i cwd():s env(name):s` (v5),
agent stdlib (v5.1, section 8): JSON `js jget jnum jarr jkeys jesc jobj`,
HTTP `hget hpost hcode`, time/random `now today date clock rnd rndi seed`,
regex `rxm rxf rxr`, capture `sh shc`, paths `ls mkd rm cp mv isd base dir ext`,
`*name,...` writable-global declaration inside functions.
`kshana fmt` rewrites any alias form into this canonical form.
Hinglish/English/Unicode forms below are backward-compatible aliases for
the same grammar; `kshana check --canonical` enforces the canonical form
(E104). Errors carry stable codes E100-E104/E201-E205/E900-E901 and
`--json-errors` emits {file,line,col,code,message,hint,expected,got}.

Canonical grammar (EBNF):
```ebnf
program  = { statement } ;
funcdef  = "$" NAME "(" [ param {"," param} ] ")" [ ":" type ] block ;
param    = NAME [ ":" type ] ;
type     = "i"|"f"|"s"|"b"|"v" ;
block    = "{" { statement } "}" ;
statement= funcdef | "?" expr block [ ":" (block | if_stmt | statement) ]
         | "~" expr block | "@" NAME ":" expr ".." expr [ ";" expr ] block
         | "@" NAME ":" expr block            (* for-each over array/string *)
         | "!" [ expr {"," expr} ] | "^" [ expr ] | "^^" [ expr ]
         | "!!" | "~~" | NAME [":" type] assign_op expr
         | NAME "[" expr "]" assign_op expr   (* index assign *)
         | NAME "<<" expr                     (* push *)
         | expr ;
assign_op= ":=" | "+=" | "-=" | "*=" | "/=" | "%=" ;
type     = "i"|"f"|"s"|"b"|"v"|"ai"|"af"|"as"|"ab" ;
expr     = or ;  or = and {"||" and} ;  and = eq {"&&" eq} ;
eq       = cmp {("=="|"!=") cmp} ;  cmp = add {("<"|"<="|">"|">=") add} ;
add      = mul {("+"|"-") mul} ;  mul = unary {("*"|"/"|"%") unary} ;
unary    = ("-"|"!") unary | postfix ;
postfix  = atom { "[" [expr] [":" [expr]] "]" } ;  (* index / slice *)
atom     = NUMBER | STRING | "true" | "false"
         | "[" [expr {"," expr}] "]"          (* array literal *)
         | "|" expr "|"                       (* length *)
         | NAME [ "(" [expr {"," expr}] ")" ] | "(" expr ")" ;
```
Statements are separated by `;`, newline, or `}`. Fixed arity is verified
(E202), including builtins. Arrays are reference types (assignment and
parameters share); index/slice are bounds-checked at runtime (negative
index counts from the end; out-of-bounds prints a JSON R101 error to
stderr and exits 1); slice bounds clamp Python-style. Empty array literal
needs a type annotation (`a:ai:=[]`) or a later `a<<v` push to infer from.
For-each snapshots the length at loop start. Input reads all of stdin
(buffered): `rd()` next line, `rdi()`/`rdf()` next whitespace-separated
number, `eof()` true when only whitespace remains. Precedence is total as above; parenthesize mixed `&&`/`||` +
comparisons in canonical style.

---

# Legacy alias syntax (v1, still compiles)

## 1. Lexical structure

- Source is UTF-8 text. Each statement is on one line.
- `#` starts a comment to end of line (not inside strings).
- Blocks are formed by indentation (Python-style). Indent levels must be
  consistent; a tab counts as 4 spaces. Blank and comment-only lines do
  not count toward indentation.
- Identifiers start with a letter or `_`, then letters/digits/`_`.
- Keywords: `kaam wapas agar warna jabtak dohrao in bolo sach jhooth aur ya
  nahi roko jaari kadam` and English aliases `if else while for return print
  and or not break continue true false`.
- Numbers: `42`, `1_000_000` (int), `3.14`, `2.5e3` (float).
- Strings: double or single quotes, escapes `\n \t \r \\ \" \' \0`.

## 2. Grammar (EBNF)

```ebnf
program     = { statement } ;
statement   = funcdef | if_stmt | while_stmt | for_stmt | print_stmt
            | return_stmt | break_stmt | continue_stmt | assign_stmt
            | expr_stmt ;
funcdef     = "kaam" NAME "(" [ param { "," param } ] ")"
              [ "->" type ] ":" block ;            (* top level only *)
param       = NAME [ ":" type ] ;
type        = "int" | "float" | "string" | "bool" | "void" ;
block       = NEWLINE INDENT statement { statement } DEDENT
            | statement ;                          (* one-line block *)
if_stmt     = "agar" expr ":" block
              [ "warna" ( if_stmt | ":" block ) ] ;
while_stmt  = "jabtak" expr ":" block ;
for_stmt    = "dohrao" NAME "in" expr ".." expr [ "kadam" expr ] ":" block ;
print_stmt  = "bolo" [ expr { "," expr } ] ;
return_stmt = "wapas" [ expr ] ;
break_stmt  = "roko" ;
continue_stmt = "jaari" ;
assign_stmt = NAME [ ":" type ] assign_op expr ;
assign_op   = "=" | "+=" | "-=" | "*=" | "/=" | "%=" ;
expr_stmt   = expr ;

expr        = or_expr ;
or_expr     = and_expr { "ya" and_expr } ;
and_expr    = equality { "aur" equality } ;
equality    = comparison { ("==" | "!=") comparison } ;
comparison  = additive { ("<" | "<=" | ">" | ">=") additive } ;
additive    = multiplicative { ("+" | "-") multiplicative } ;
multiplicative = unary { ("*" | "/" | "%") unary } ;
unary       = ("-" | "nahi") unary | atom ;
atom        = NUMBER | STRING | "sach" | "jhooth"
            | NAME [ "(" [ expr { "," expr } ] ")" ]
            | "(" expr ")" ;
```

## 3. Semantics

### Types and inference
- Types: `int` (64-bit signed), `float` (64-bit double), `string`, `bool`,
  and `void` for functions.
- A variable's type is inferred from its first assignment, parameter types
  from call sites (or annotations), and return types from `wapas`
  expressions. Inference iterates to a fixpoint, so recursion is handled.
- Mixing `int` and `float` promotes to `float`. A type that cannot be
  inferred anywhere defaults to `int`.
- Annotations (`x: float = ...`, `kaam f(a: int) -> string:`) override
  inference. Assigning a wrong type is a compile-time error.

### Scope
- Top-level variables are global; functions can read them.
- Assignment inside a function always creates/uses a local variable. A name
  never assigned in the function is read from the global scope.
- The loop variable belongs to the enclosing scope; it keeps its last
  value after the loop.
- Local variables start as zero / `""` / false.

### Control flow
- An `agar` condition may be `bool` or numeric (0 = false, else true).
- `dohrao i in a..b` includes both ends. If both bounds are literals and
  `a > b`, the loop runs in reverse. `kadam s` sets the step.
- `roko` breaks a loop, `jaari` continues it. Both are valid only inside
  a loop.
- `wapas` is valid only inside a function. A valueless `wapas` is allowed
  only in a `void` function. Reaching the end of a function returns the
  default value (0 / 0.0 / "" / false).

### Expressions
- `+` adds numbers or concatenates strings. Other arithmetic is numeric
  only. `%` is int-only.
- Int `/` truncates (`7/2 = 3`, `-7/2 = -3`). Float division is IEEE-754.
- String `==`/`!=` compares content, not pointers.
- `aur`/`ya` short-circuit (like C `&&`/`||`).
- Recursion and mutual recursion are supported (C prototypes are emitted
  first).

### Print
- `bolo` prints values space-separated with a trailing newline. A bare
  `bolo` prints an empty line.
- `bool` prints as `sach`/`jhooth`. `float` uses `%.15g`.

## 4. Compilation model

KSHANA source -> AST -> C11 source -> `gcc -O2` -> native binary. Every
KSHANA name is emitted with a `kshana_` prefix in C to avoid keyword
collisions. String concatenation uses a runtime helper, `kshana_concat`
(malloc, never freed — a known limitation).

## 5. Errors

Lexer, parser, and semantic errors are reported as
`file:line:column: error: ...` and the compiler exits with code 1.
Undefined variables/functions, wrong argument counts, type mismatches,
`roko` outside a loop, `wapas` outside a function, and indentation errors
are all caught at compile time.

## 6. v4 additions

### Structs (records)

```kshana
%Point{x:i,y:i}                 # definition, top level, Capital name
%Rect{origin:Point,tags:as}     # fields: i/f/s/b, ai/af/as/ab, Struct, aStruct
p:=Point{3,4}                   # construction, positional, fixed arity
!p,p.x                          # print: Point{x=3, y=4}; field access
p.x+=1                          # field assignment (also =, ++, --)
$dist2(p:Point):i{^p.x*p.x+p.y*p.y}
tasks:aTask:=[Task{"a",true,30}]  # aName = array of struct
```

Structs are value types (assignment/parameters copy), support `==`/`!=`
(fieldwise), nested structs, and arrays of structs (`aName`: literal,
index, slice, push, pop, concat, equality, for-each, `map`/`flt`/`red`).
By-value struct cycles are rejected at compile time. `sort` is not
available for struct arrays. No methods yet.

### Modules

```kshana
&"mod/util.ksh"
```

Top-level only. Path resolves relative to the importing file. Modules are
spliced into one program, include-once per resolved path; import cycles
are error `E206`, missing files `E901`. `kshana fmt` inlines imports, so
canonical form is a self-contained single file.

### Pattern matching

```kshana
?=x{1{!"one"}2,3{!"two-three"}:{!"other"}}
?=s{"go"{!"yes"}:{!"no"}}
```

Subject is evaluated once; patterns are literals (int/float/string/bool,
negative numbers allowed) of the subject type; `:{}` is the default case.

### File I/O (error-as-value)

| Builtin | Meaning |
|---|---|
| `fr(path)` | read whole file -> string; `""` on error |
| `fw(path,content)` / `fa(path,content)` | write / append -> bool |
| `fx(path)` | file exists -> bool |
| `fe()` | last file error message, `""` if last op succeeded |

No exceptions: every failure is a value the agent can branch on.

### Standard library additions

`up lo tr` (upper/lower/trim, ASCII), `has pre suf` (contains/prefix/
suffix -> bool), `rep(s,old,new)`, `idx(a,v)` (index or -1),
`map(a,f)` / `flt(a,f)` / `red(a,init,f)` where `f` is a `$function`
name (`map` may change the element type), constants `pi tau eu`
(predefined floats, shadowable).

### Memory

All runtime allocations go through an arena allocator, tracked and freed
at process exit (`atexit`). Out-of-memory is structured error `R102`.
There is no per-object free during the run.

### Warnings and --strict

The analyzer reports warnings: `W201` unused variable/parameter, `W202`
unused function, `W203` missing return on some path, `W204` unreachable
statement, `W205` local shadows global. `kshana check --json` includes a
`warnings` array; `--strict` (check/build/run) turns warnings into a
failing exit code.

## 7. v5 additions — self-hosting complete

The compiler is written in KSHANA (`self/cli.ksh` + `self/lexlib.ksh`,
`astlib.ksh`, `analyze.ksh`, `codegen.ksh`, `fmtlib.ksh`) and passes
the bootstrap fixpoint test (`self/bootstrap.sh`): it compiles its own
source to C byte-identical to the Python seed compiler, and the
resulting binary compiles the same source again to identical C.

New builtins:

| Builtin | Meaning |
|---|---|
| `sys(cmd)` | run shell command -> normalized exit code (128+signal) |
| `pid()` | process id -> int |
| `cwd()` | current working directory -> string (`""` on error) |
| `env(name)` | environment variable -> string (`""` if unset) |

The runtime arena is a bump allocator over 1MB chunks; allocations are
freed at process exit.

## 8. v5.1 additions — agent standard library

All of these are error-as-value, like file I/O: on failure they return
`""` / `0` / `false` / empty array and set the message returned by `fe()`
(now the last I/O error: file, JSON, HTTP, process, regex or path).
The new names are reserved and cannot be redefined or used as variables.

### JSON

| Builtin | Meaning |
|---|---|
| `js(s):b` | true iff `s` is one well-formed JSON value (nesting depth <= 200) |
| `jget(json,path):s` | value at dotted path (`"a.b.0.c"`; `""` = root). Strings are decoded (`\uXXXX` incl. surrogate pairs -> UTF-8); numbers/bools/null return their literal text; objects/arrays return their raw JSON slice; missing/invalid -> `""` |
| `jnum(json,path):f` | numeric value at path (numeric strings accepted); missing/invalid -> `0` |
| `jarr(json,path):as` | array elements as strings (same conversion as `jget`); not an array -> `[]` |
| `jkeys(json[,path]):as` | object keys in document order; not an object -> `[]` |
| `jesc(s):s` | JSON-escape a string's contents (no surrounding quotes) |
| `jobj(keys:as,vals:as):s` | build a JSON object. A value that is already valid non-string JSON (`"42"`, `"true"`, `"null"`, `"{...}"`, `"[...]"`) is embedded raw; any other value is quoted and escaped. Extra keys/values are dropped |

Keys containing a literal `.` cannot be addressed by path. Each lookup
re-validates the whole document (O(n) per call) — fine for API responses,
not a streaming parser. There is no JSON mutation; rebuild with `jobj`.

### HTTP (curl subprocess)

| Builtin | Meaning |
|---|---|
| `hget(url):s` | GET body; redirects followed, 30s timeout; failure -> `""` |
| `hpost(url,body):s` | POST `body` with `Content-Type: application/json`; failure -> `""` |
| `hcode(url):i` | final HTTP status code; `0` on transport failure (and for `file://`) |

Requires `curl` on PATH at runtime — the only non-libc dependency.
No custom headers/auth, no streaming; the POST body travels in argv
(shell-quoted), so very large bodies hit OS argv limits. HTTP error
statuses (4xx/5xx) still return the body with `fe()==""`; check `hcode`
if the status matters (that is a second request).

### Time and random

| Builtin | Meaning |
|---|---|
| `now():i` | Unix epoch seconds |
| `today():s` | local date `YYYY-MM-DD` |
| `date(fmt):s` | local time formatted with `strftime` codes; `""` if the result exceeds 255 chars |
| `clock():f` | monotonic seconds (for durations; arbitrary origin) |
| `seed(n:i):v` | seed the PRNG; same seed -> same sequence |
| `rnd():f` | uniform float in [0,1) |
| `rndi(lo,hi):i` | uniform int in [lo,hi] inclusive (bounds auto-swapped) |

The PRNG is xorshift64\* — deterministic after `seed()`, **not**
cryptographic. Unseeded, it seeds itself from time+pid on first use.

### Regex (POSIX extended, `REG_NEWLINE`)

| Builtin | Meaning |
|---|---|
| `rxm(s,pat):b` | true iff the pattern matches anywhere in `s` |
| `rxf(s,pat):s` | first whole match, or `""` |
| `rxr(s,pat,repl):s` | replace all matches; `&` in `repl` = whole match, `\&` = literal `&` |

Invalid pattern: `rxm` -> false, `rxf` -> `""`, `rxr` -> original string,
`fe()` set. No capture-group references (`\1`) in replacements, no
lookahead/backreferences in patterns (POSIX ERE, not PCRE). `.` does not
match newline; `^`/`$` are line anchors.

### Process capture

| Builtin | Meaning |
|---|---|
| `sh(cmd):s` | run via shell, return stdout with trailing newlines stripped; stderr is inherited |
| `shc(cmd):i` | run via shell, discard stdout, return normalized exit code (128+signal) |

`sys(cmd)` (v5) still streams stdout/stderr to the terminal. `sh`/`shc`
each run the command fresh — calling both runs it twice.

### Paths and files

| Builtin | Meaning |
|---|---|
| `ls(dir):as` | sorted entry names (no `.`/`..`); `""` means `.`; failure -> `[]` |
| `mkd(path):b` | create directory and parents (`mkdir -p`); true if it exists after |
| `rm(path):b` | remove a file or an *empty* directory; false if missing/non-empty (no recursive delete) |
| `cp(src,dst):b` | binary copy, overwrites `dst` |
| `mv(src,dst):b` | rename, falling back to copy+delete across filesystems |
| `isd(path):b` | true iff path is a directory |
| `base(path):s` | last component (`"/a/b/"` -> `"b"`, `"/"` -> `"/"`) |
| `dir(path):s` | parent (`"file.txt"` -> `"."`, `"/file.txt"` -> `"/"`) |
| `ext(path):s` | extension without dot; `""` for none or dotfiles |
