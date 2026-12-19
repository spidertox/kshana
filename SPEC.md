# Kshana Language Specification v3

**KSHANA is a programming language designed exclusively for AI coding agents.**
Canonical syntax is ASCII sigils (see DESIGN-AI.md for design + research):
`$` function, `^` return, `?`/`:` if/else, `@i:a..b[;step]` for-range,
`~` while, `!` print, `:=` assign, `&& || !` logic, `!!` break, `~~`
continue, `^^code` exit, `{}` blocks, `;` separator, types `i f s b v`,
array types `ai af as ab`, `[1,2]` literal, `a[i]`/`a[lo:hi]` index/slice,
`|a|` length, `a<<v` push, `@x:a{}` for-each, input `rd()/rdi()/rdf()/eof()`,
builtins `abs min max sqrt pow floor ceil sort rev sum pop sp jn ti tf ts`.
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
