# KSHANA — Design for AI Coding Agents

**KSHANA is a programming language designed exclusively for AI coding
agents.** Humans are not the audience. The only metrics are: total tokens
from intent to working code (spec loading + generation + error feedback +
retries), generation accuracy from a short spec, and native execution speed.

## Canonical syntax (ASCII sigils — this is the whole language)

```kshana
$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}t:=0;@i:1..10{t+=fib(i)}!t
```

| Construct | Canonical | Example | Why this sigil |
|---|---|---|---|
| Function | `$name(args){...}` | `$f(a,b){^a+b}` | `$` unused in expressions; statement-initial = unambiguous |
| Return type | `$name(args):i{...}` | `$f(a:i):i{^a}` | `:` type ascription, 1-char types |
| Return | `^expr` | `^a+b` | "up/out of function"; statement-initial only |
| If / else-if / else | `?cond{...}:?cond{...}:{...}` | `?x>0{!x}:{!0}` | `?` = question; `:` after a block can only mean else |
| For range (inclusive) | `@i:1..10{...}` step `@i:1..10;2{...}` | `@i:10..1{!i}` | `@` = iteration (ilo uses `@` too); `..` inclusive both ends |
| While | `~cond{...}` | `~x<5{x++}` | `~` = repeat/again |
| Print | `!expr[,expr]` | `!t` | `!` statement-initial = emit (KARN uses `!` emit); inside an expression `!` = NOT, so print-NOT is `!(!b)` |
| Assign/declare | `x:=expr` | `t:=0` | `:=` can never be confused with `==` |
| Augmented / inc | `+= -= *= /= %=` `x++ x--` | `t+=i` | familiar, single BPE tokens |
| Logic | `&& \|\| !` | `a&&b` | ASCII, one token each |
| Compare | `== != < <= > >=` | `n<2` | ASCII standard |
| Break / continue | `!!` / `~~` | `?x==3{~~}` | doubled sigil of print/while family |
| Exit with code | `^^code` | `^^7` | doubled return sigil = leave process |
| Comment | `#...` | `# note` | standard |
| Block | `{ ... }`, `;` separates | one-line programs | indentation carries **no** meaning |
| Types | `i f s b v` | `x:f:=1.5` | int/float/string/bool/void, 1 char |
| Array types | `ai af as ab` | `a:ai:=[1,2]` | array of int/float/string/bool, 2 chars |
| Array literal / index | `[1,2,3]`, `a[i]`, `a[-1]` | `!a[0]` | negative index from end; bounds-checked (R101 JSON error) |
| Slice | `a[lo:hi]`, `s[lo:hi]` | `!s[6:]` | Python-style, clamped, hi exclusive |
| Length | `\|a\|`, `\|s\|` | `!\|a\|` | math notation; `len(a)` is a non-canonical alias |
| Push / pop | `a<<v`, `pop(a)` | `a<<4` | `<<` = into the array; `push(a,v)` alias |
| For-each | `@x:a{...}`, `@c:s{...}` | `@x:a{!x}` | same `@` family as for-range; length snapshot at start |
| Index assign | `a[i]:=v`, `a[i]+=v`, `a[i]++` | `a[0]:=9` | bounds-checked like reads |
| Array ops | `a+b` concat, `a==b` elementwise, `!a` prints `[1, 2]` | `sort(a)` in-place | reference semantics: assignment/params share the array |
| Input | `rd()` line, `rdi()` int, `rdf()` float, `eof()` | `~!eof(){a<<rdf()}` | whole stdin buffered; EOF: `rd`→`""`, `rdi`→0, `rdf`→0.0 |
| String ops | `s[i]`, `s[lo:hi]`, `sp(s,sep)` split→`as`, `jn(a,sep)` join, `<`/`>` compare | `w:=sp(s," ")` | index/slice are byte-based (UTF-8 bytes) |
| Builtins | `abs min max sqrt pow floor ceil sort rev sum pop sp jn rd rdi rdf eof ti tf ts` | `!sqrt(16.0)` | reserved names; `ti/tf/ts` = to int/float/string |
| Bool | `true false` | `b:=true` | common words = 1 BPE token each |
| String | `"..."` with `+` concat, `==`/`!=` | `!"hi "+n` | plus index/slice/split above |

Fixed arity: every `$` function takes exactly its declared argument count
(verifier rejects otherwise, E202). No overloading, no implicit conversions
except int→float promotion and int↔bool. Precedence is fixed and total:
`||` < `&&` < `==/!=` < `</<=/>/>=` < `+-` < `*/%` < unary `!/-` < call.
Canonical style: parenthesize when mixing `&&`/`||` with comparisons.

## One construct = one spelling (canonical verifier)

Aliases compile for backward compatibility (Hinglish `kaam/agar/bolo/...`,
English `fn/if/print/...`, Unicode `ƒ→↻⟳∧∨¬≤≥≠∈≔…`), but they are **not**
canonical. `kshana check --canonical file.ksh` (static verifier, runs before
execution) rejects every non-canonical spelling with E104 + the canonical
replacement. An agent generating canonical KSHANA faces exactly one valid
spelling per construct — a smaller output distribution, fewer wrong choices,
exact diffs/caches.

## Why ASCII symbols, not Unicode glyphs (critical finding)

Symbol-dense ≠ token-cheap. Byte-level BPE tokenizers learned merges from
mostly-English/code corpora: common ASCII operators (`:=`, `==`, `&&`, `->`)
are single tokens, but rare Unicode glyphs (APL `⍳⍴⌽`, BQN glyphs, and by
the same mechanism `ƒ↻⟳`) have no learned merge and fragment into multiple
byte-level tokens — APL's famous terseness measures *poorly* for LLMs for
exactly this reason, while ASCII-based J (APL's sibling) measures best.
Measured here (`bench/token_compare.py`, fib+loop program): Unicode alias
form is 59 chars but **72 UTF-8 bytes** and ~62 approx-BPE tokens vs
canonical ASCII **61 chars / 61 bytes / ~49 approx-BPE**. Fewer characters,
more tokens. Therefore: **primary syntax is ASCII; Unicode is alias-only.**

## Structured errors (repair loop)

`kshana check --json-errors file.ksh` → one JSON object on stderr, exit 1:

```json
{"ok": false, "error": {"file": "x.ksh", "line": 1, "col": 4, "code": "E201",
 "message": "variable 'y' is not defined",
 "hint": "Define it before use: name := value, or $name(...) { ... } for a function.",
 "expected": "", "got": ""}}
```

Stable codes: E100 lex, E101 indent, E102 string, E103 syntax, E104
non-canonical, E201 undefined, E202 arg-count, E203 type, E204 control-flow,
E205 duplicate, E900 backend, E901 file. Every error carries line:col,
expected/got when the parser knows them, and a concrete hint — an agent can
fix and retry without a human reading prose. `check` is the static verifier:
syntax + types + canonical form are all verified before any execution.

Structured run: `kshana run --json file.ksh` →
`{"ok":true,"exit_code":0,"stdout":"...","stderr":""}` and the process exit
code always equals the program's exit code (`^^code` sets it; normal
completion = 0; compile error = 1; usage error = 2).

## Research summary (what other agent languages taught us)

- **ilo** (Daniel John Morris) — language for AI agents, metric = total
  tokens intent→working code; prefix notation, single-character sigils
  (`?` match, `!` error, `@` iteration), positional args, static verifier
  before execution, learnable from a short spec (reported 0.33× Python
  tokens, 10/10 generation accuracy on their benchmark).
  https://danieljohnmorris.com/projects/ilo-lang/
- **Terse** (bloriner) — canonical prefix HIR for agents: fixed-arity ops,
  one spelling per construct enforced by parser, structured errors
  (stable E100–E300 codes, phase/expected/got/hint), syntax shaped by
  cl100k_base measurement (reported 0.60–1.00× Python tokens).
  https://github.com/bloriner/terse
- **KARN** — token-minimal agent language, no keywords, every operator one
  intent (`!` emit, `?` propagate), compiles to C/JS/WASM; density figures
  are author estimates, not measured benchmarks. https://karn-lang.dev/
- **ll-lang / INTHON** — same direction: constrained vocabulary, one way to
  do things, spec small enough to load whole into context.
- **Token-efficiency studies** — APL glyphs split into multiple BPE tokens;
  ASCII J is among the most token-efficient languages measured; rare/exotic
  symbols severely hurt efficiency.
  https://discourse.julialang.org/t/julia-is-one-of-the-most-token-efficient-programming-languages/134996/9

KSHANA's position: ilo/Terse prove constrained + verified + sigils; KARN
proves symbol-per-intent + C codegen; APL/J prove ASCII beats glyphs.
KSHANA combines them with what they don't emphasize: **native speed**
(C → gcc -O2 binary, fib(35) ~68× Python measured in v1) and a spec this
file — short enough to load whole, every time.

## Token comparison (measured, honest method)

Same program (fib + loop + print), `bench/token_compare.py`. No tiktoken in
this environment, so approx-BPE is a stated-assumption estimate (ASCII op =
1, uncommon word = ceil(len/3), newline+indent run = 1, non-ASCII glyph =
its UTF-8 byte length), **not** a measured BPE count:

| Variant | Chars | Bytes | Lexical | Approx BPE | vs Python |
|---|---:|---:|---:|---:|---:|
| KSHANA ASCII (canonical) | 61 | 61 | 49 | 49 | 0.86× |
| KSHANA Unicode (alias) | 59 | 72 | 49 | 62 | 1.09× |
| KSHANA Hinglish (legacy) | 139 | 139 | 45 | 58 | 1.02× |
| Python | 144 | 144 | 50 | 57 | 1.00× |

Honest reading: on this tiny program the approx-token win over Python is
modest (0.86×) because every operator is a token in any language; the big
wins are chars/bytes (0.42×), zero indentation, one spelling, and error
feedback that doesn't burn retries. Unicode loses despite fewer chars.

v3 data demo (read numbers from stdin, sort, print count/avg/min/max/median;
`examples/data.ksh` vs equivalent Python, same method): KSHANA canonical
111 chars / ~87 approx-BPE vs Python 202 chars / ~111 approx-BPE = **0.78×**
approx tokens, 0.55× chars. The win grows when the program uses arrays,
input and builtins, because Python spends tokens on `import sys`,
`len(a)` repeats and indentation that KSHANA does not have.

## Canonical formatter

`kshana fmt file.ksh` rewrites any valid KSHANA (Hinglish/English/Unicode
aliases included) into canonical ASCII-sigil form; `-w` overwrites in place,
`--json` returns `{"ok":true,"formatted":...}`. Comments are dropped.
Output is idempotent (`fmt(fmt(x)) == fmt(x)`), passes `check --canonical`,
and is verified to produce identical program output
(`tests-symbol/run_fmt_tests.py`, 22/22). An agent can generate in whatever
form is easiest, then canonicalize before diff/cache/store.

Undefined-name errors carry a did-you-mean hint
(`{"code":"E201",...,"hint":"Did you mean 'count'?"}`) computed over
in-scope variables, globals, functions and builtins.

## v4 additions (structs, modules, match, file I/O, arena, strict)

- **Structs** `%Name{f:i}` / `Name{v}` / `p.f`: one sigil to define, the
  Capital name to construct — fixed arity and field types are verified
  statically, so an agent cannot build a malformed record. Arrays of
  structs are `aName`, mirroring `ai/af/as/ab`.
- **Modules** `&"path.ksh"`: include-once splicing, cycles rejected
  (E206). `fmt` inlines imports — canonical form stays one file, which
  keeps diff/cache/dedup exact for agents.
- **Match** `?=x{1{}:{}}`: literal patterns only, subject evaluated once.
  Deliberately no destructuring yet: one pattern form, no ambiguity.
- **File I/O as values** (`fr/fw/fa/fx/fe`): no exceptions, no hidden
  control flow; failure is a bool/string the agent branches on.
- **Higher-order ops** `map/flt/red` take a `$function` name, not a
  lambda: no closure syntax to invent, signatures checked statically.
- **Arena allocator**: every allocation tracked, freed at exit, OOM is
  structured R102. Removes the v3 leak limitation for agent-sized
  programs without adding lifetime syntax agents would get wrong.
- **`--strict` warnings** (W201-W205): unused/unreachable/missing-return/
  shadowing, JSON-reported; strict mode fails the build so repair loops
  catch dead code the same way they catch errors.

## v4.1 additions (self-hosting Stage 1)

Writing a compiler in KSHANA exposed real gaps, fixed with the same
rules (ASCII, one spelling, fixed arity): `args()` argv, `err(s)`
stderr, `ord/chr` char codes, `alp/dig/aln/spc` classification, and
`*name` writable-global declaration (globals were read-only inside
functions; a compiler needs mutable state, and an explicit sigil keeps
shadowing unambiguous). The lexer and expression parser now exist in
KSHANA (`self/`) and are verified token-for-token / AST-for-AST
against the Python compiler — see SELF-HOSTING.md.

## Limitations (v4)

Nested arrays and classes/methods not yet. Memory is arena-freed at exit
only (no per-object free during the run). Arrays are reference types —
assignment and function parameters share the same array (documented,
deliberate); structs are value types. String index/slice/case are
byte/ASCII-based. `rd()` at EOF returns `""` (use `eof()`). `sort` does
not work on struct arrays. Functions/structs/imports top-level only. No
overflow/div-zero checks (C semantics).

## v6.2 additions (embedding, interfaces, Result, always-on trace, packages)

Composition over inheritance, spelled with one sigil each: embedding
`%Dog{+Animal}` (flatten + promote + implicit conversion), interfaces
`%%Shape{area():i}` with implements `%Rect:Shape{...}` verified at
compile time, Result `ri` with `ok(v)`/`bad("msg")` and
`.orelse/.map/.then/.must`, and a package manager with semver
constraints, `kshana.json` manifest, `kshana.lock` lockfile and a local
`kshana-index.json` registry index. The stack trace is always on via a
frame-pointer walk (zero per-call instrumentation): error JSON always
has `"stack"`, `trace()` returns it as a string. Measured fib(35):
75ms always-on vs 24ms no-trace vs 156ms old per-call tracking. Exact
frames require `noinline` user functions and no sibling-call
optimization, so deep tail recursion can overflow — stated plainly in
SPEC.md section 11.

## v6.3 additions (LSP, interactive debugger, platforms)

Tooling for agents and editors: `kshana lsp` (stdio JSON-RPC;
diagnostics from the real analyzer with stable codes/hints, hover
with all 147 builtins documented, completion, document symbols,
formatting; full-document sync, byte-offset positions) with the VS
Code extension as a dependency-free LSP client. The `--debug`
instrumentation now also carries an interactive debugger
(`kshana debug`, `--break <line|fn>`: breakpoints, step/next over
calls, `p <var>`/`vars` from codegen-registered frame tables, `bt`);
`rdb(n)` exact-byte stdin read is the LSP framing primitive.
Platform pass: Windows guards in generated C (regex stub,
mkdir/realpath/localtime/sysconf/HOME/TEMP fallbacks, `.exe`
naming), `_XOPEN_SOURCE`/`_DARWIN_C_SOURCE` for clang, portable
line reader instead of POSIX `getline`. Honest status: Linux
gcc/clang tested; macOS untested (audit only); Windows mingw-w64
untested (no toolchain to cross-compile; `.exe` naming simulated),
MSVC unsupported. See README platform matrix.

## v6.7 additions (sockets, futures, UTF-8, generics, LSP rename)

Agent-facing summary: TCP builtins are error-as-value (`-1` +
`tcperr()`), listen on port 0 and read `tcpport(fd)` for tests that
must not collide. Futures are typed (`ui`/`aui`) so `await` on a
plain int is a compile error, not a runtime surprise; `awaitt`
mirrors the timed-channel `[1,v]`/`[0,0]` shape agents already know.
UTF-8 builtins are a separate codepoint layer (`ulen` vs `|s|` bytes)
so byte semantics elsewhere never change silently. Generics keep the
one-spelling rule (`$id<T>(x:T):T`) and monomorphize identically in
both compilers; inference is syntactic and its failure mode is an
actionable error ("annotate the argument"), not a guess. LSP rename/
references are document-local and skip strings/comments. Full
semantics: SPEC.md section 15.

## v6.8 additions (generics complete, string futures, TLS, SQLite, test, prof)

Agent-facing summary: generics now infer from expected-type context
(`xs:as:=empty()`), support generic methods (`$Point.pick<T>`) and
generic structs (`%Box<T>{v:T}`, `Box{42}`, `Box<s>`, `aBox<i>`,
clone methods) — still one spelling, monomorphized identically in
both compilers, inference failure is an actionable annotate error.
String futures (`us`/`aus`, `futs/awaits/futsall`) mirror the int
futures agents already know and make parallel HTTP a three-liner
(`examples/async_http.ksh`); `hreq` covers any method/headers. TLS
and SQLite are error-as-value with `tlserr()`/`sqlerr()`, loaded via
dlopen so generated C never gains a link dependency and a missing
library degrades to -1, not a build failure; since v7.0 `tlsconnect`
verifies CA + hostname by default and the insecure path must be
spelled `tlsconnecti` — the safe choice is the short name. SQLite
`sqlexecp`/`sqlqueryp` bind `?` parameters, so agents never splice
values into SQL. `assert`/`assertm` + `kshana test` discovery give agents a
verify loop inside the language; `kshana prof`/`--coverage` report
calls+inclusive ms and statement-line coverage on stderr. Full
semantics: SPEC.md section 16.

## v6.9 additions (external-report fixes)

Agent-facing summary: bool output is `true`/`false` now (parse that;
`sach`/`jhooth` still accepted as input). Variables may shadow
builtin names (`mv:=5`), call position stays builtin. `s += x` is
O(N) total for non-aliasing string vars (builder); keep the var
unaliased to get it. `--check-overflow` turns silent wrap into
catchable R113; `--release` is fast + unchecked indexing (OOB UB).
`sorted(a)` copies, `sort(a)`/`sortcmp(a,cmp)` mutate; `jparse`
handle avoids revalidating JSON per lookup; HTTP bodies ride curl
stdin, not argv. W201 lines are real, `_` discards. Full semantics:
SPEC.md section 17.

## v7.0 additions (multi-error, safe defaults)

Compile errors are now a list: the analyzer recovers per statement
and `--json-errors` returns `errors:[...]` (first error also in
`error` for compatibility), so an agent fixes every problem in one
retry instead of one compile per error. `tlsconnect` verifies
certificates by default (breaking; `tlsconnecti` = explicit
insecure). `sortcmp` is a stable merge sort. `stdlib/kbig.ksh` adds
pure-KSHANA bigint (add/sub/mul/cmp/pow/fact; no division yet).
Full semantics: SPEC.md section 18.


## v7.3 additions (arena scope, thread-local, router pool)

- `memmark():i` / `memreset(mark):i` / `memstat():s`: scoped arena
  reclamation for long-running agent loops. Reset frees whole chunks
  after the mark; pointers allocated after the mark must not be used
  afterwards, and no other thread may allocate across a reset.
  Array backing buffers are not reclaimed. `KSHANA_MEM_REPORT=1`
  prints a JSON leak report to stderr at exit.
- `tlsset(key,value):b` / `tlsget(key):s`: 32 thread-local string
  slots per thread (request-scoped state in threaded servers).
- `kweb` router: `krservepool(port,maxconn,workers)` thread pool
  (maxconn counts connections; handlers concurrent, guard shared
  state with locks), chunked request decode + `krchunked()` response,
  100-continue, chunked+Content-Length rejected (400).
- Platforms: `release/kshana.c` cross-compiles via zig cc to Windows
  PE and macOS Mach-O (compile-verified only, not run on target OS).

## v7.4 additions (websocket, arena debug, workspace LSP)

Websocket chose RFC 6455 over HTTP/2: implementable correctly in
stdlib KSHANA on raw-byte socket builtins (`tcpsendb/tcprecvb`,
ai 0-255) without a C dependency; frames stay byte-exact end to
end, handler payloads are strings. Arena safety is debug-mode
canary+poison+registry (`KSHANA_MEM_DEBUG=1`, `memcheck()`)
rather than GC/RC: zero production cost, catches use-after-reset
and heap overwrite in tests. LSP workspace scan is capped
(500 files) and re-read per request; open documents override
disk. Formatter expand only breaks statement blocks (brace pairs
with a direct `;`), so literals stay compact and output always
re-parses.

## v7.5 additions (wss, Windows sockets, migrate, testing stdlib)

Wss reuses the TLS handle layer through raw-byte builtins
(`tlssendb/tlsrecvb`) instead of a second frame stack: kws transport
is one `tls:b` flag through read-head/serve/client, and leftover
bytes after the handshake live in thread-local hex slots so pool
workers never share a rest buffer. Windows sockets are a parallel
Winsock2 branch (SOCKET handles in `long long`, lazy WSAStartup,
FormatMessageA errors) rather than an abstraction over POSIX, so the
POSIX path is untouched; TLS/SQLite unify via `ks_dlopen/ks_dlsym`
macros (LoadLibraryA on Windows). Migration is the formatter with a
verification gate: canonical violations are counted/reported, the
rewritten source must analyze with zero violations before `--write`
touches the file (`.bak` kept), and W210 makes the deprecated
spellings visible in `check`/`--strict` first. Property testing is
stdlib-only with its own seeded LCG (global `rnd()` untouched, so a
reported seed reproduces the failure) and verified shrinking.
