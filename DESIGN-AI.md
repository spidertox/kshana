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

## v8.46 additions (kjwt JWT HS256 sign/verify)

HS256 sign/verify with pure-KSHANA SHA-256+HMAC over byte arrays (strings cannot carry the NUL bytes HMAC feeds back into the hash, so the sha256() builtin cannot do this), strict base64url, alg-confusion protection (only HS256; none/RS256 rejected), constant-time signature compare, exp/nbf/iat validation against a caller-supplied now plus leeway, error-as-value Kjwt result, unverified kjwtpeek for kid routing, kjwtsignkid.

## v8.45 additions (kcron cron expressions)

`stdlib/kcron.ksh` is pure KSHANA and caller-timed like kret/
krate: the caller passes epoch + fixed offset (kdate model, no
tz database), so next-run computation is deterministic and
oracle-testable. The dom/dow rule is Vixie-exact, including the
star-flag subtlety (`*/2` dom + restricted dow = AND, not OR),
because agents generating schedules expect system-cron
semantics, not a simplified guess. Unsupported extensions
(`@reboot`, `L`/`W`/`#`, wrapped ranges) throw named errors
instead of being silently approximated; impossible dates throw
after a bounded 10-year search. Next-run jumps by month/day/
hour/minute instead of stepping, so Feb-29-across-a-century
(2096 -> 2104) is a few hundred iterations.

## v8.44 additions (TLS ALPN + HTTPS HTTP/2 server)

ALPN is opt-in at the runtime layer (`tlslistenh2` server select
callback preferring h2 over http/1.1 with NOACK fallback,
`tlsconnecth2`/`tlsconnecth2i` client offer, `tlsalpn(h)` query)
because making plain `tlslisten`/`tlsconnect` negotiate h2 would
break every existing HTTP/1.1/wss peer that then receives frames
it cannot speak. `krservetlsh2*` dispatches per connection on
the negotiated protocol, reusing the v8.43 engine over
`tlsrecvb`/`tlssendb` (transport is now a bool in `krh2conn`).
Verify-by-default is untouched: `tlsconnecth2` verifies,
`tlsconnecth2i` is the named insecure opt-out, mirroring
`tlsconnect`/`tlsconnecti`.

## v8.43 additions (HTTP/2 server, h2c)

Phase BJ investigated secure WebSocket first: wss was already
complete (v7.5 client verify-by-default + explicit insecure,
server and pool; v7.6 permessage-deflate/subprotocols), so the
phase shipped the fallback — the HTTP/2 server half.
`krserveh2*` in `stdlib/kweb.ksh` speaks h2c prior-knowledge in
pure KSHANA on the existing router: HPACK decode (static+dynamic
table, Huffman for every header-legal byte), multiplexed streams,
flow control with pending DATA flushed as windows open,
CONTINUATION, trailers, protocol-error RST/GOAWAY. The Huffman
table was extracted by probing a reference encoder and verified
against curl, node and the RFC 7541 vectors. Cleartext only at
the time (https via ALPN added in v8.44); the v8.42 client
(Upgrade/ALPN) deliberately does not silently fall back to
prior-knowledge.

## v8.42 additions (HTTP/2 client)

`h2get/h2post/h2req/h2ver/h2last` over `curl --http2` (https ALPN,
http h2c Upgrade). Strict by design: an agent that asked for HTTP/2
must never be handed an HTTP/1.1 response labelled as success, so
fallback is `""` + `fe()` naming the negotiated version, and
`h2last()`/`h2ver(url)` make the actual protocol observable.
Fallback is explicit: call `hget/hpost/hreq`. (Server: v8.43.)
no prior-knowledge h2c, no server push/multiplexing API (one curl
process per request, like the HTTP/1.1 builtins).

## v8.41 additions (kmsgpack MessagePack)

Pure-KSHANA `stdlib/kmsgpack.ksh` (see README v8.41.0).

## v8.40 additions (ORM exact round-trip)

`stdlib/korm.ksh`: `kqrunm(db,q):ams` returns exact values from the
query builder (hex-encoded select rewrite; raw `kqrun` stays
tab-joined). All generated SQL double-quotes identifiers, so
SQLite keyword table/column names (`order`/`select`/`from`) work
through table/insert/find/all/where/update/delete/count and typed
tables. Prefer `kqrunm` over `kqrun` whenever values may contain
tab/newline.

## v8.39 additions (LSP URI canonicalization)

Both language servers share one canonical file-URI form: path ->
URI percent-encodes every byte except unreserved, "/" and the
Windows drive ":"; URI -> path percent-decodes byte-wise with
invalid "%" kept literal; "file://localhost" is local, other
authorities (UNC/remote) unsupported. Client URIs are canonicalized
at intake so open documents match workspace-scan URIs.

## v8.38 additions (kret retry + circuit breaker)

retry policy + circuit breaker in pure KSHANA: exponential backoff with deterministic seeded jitter and a closed/open/half-open breaker, caller-supplied time (delayfor/recordfail/shouldretry/nextdelay, allowcall/mode/waituntil).

## v8.37 additions (krate token bucket)

rate limiter with caller-supplied time (allow/allowcost/tokens), deterministic and testable.

## v8.36 additions (kuf union-find)

disjoint set with path compression and union by size (union/find/connected/components/size).

## v8.35 additions (kheap priority queue)

min-heap with int priority and string payload (add/pop/peek/size/empty).

## v8.34 additions (kbloom Bloom filter)

probabilistic set, no false negatives, double hashing over a bit array (add/has/count/fill).

## v8.33 additions (klru LRU cache)

Parallel key/value arrays in LRU-to-MRU order; promotion and
eviction are in-place shifts (struct field reassignment does
not mutate the caller's copy, array mutation does).

## v8.32 additions (ktrie prefix trie)

Node-pool arrays instead of recursive structs: mutation
through array fields, iterative DFS for completion.

## v8.31 additions (kexpr evaluator)

User formulas never reach eval: a small recursive-descent
parser with an explicit function whitelist is the safe path.

## v8.30 additions (kgraph algorithms)

Map-of-arrays graph representation agents can construct
inline; Dijkstra verified against a heapq oracle.

## v8.29 additions (kvec vector math)

Softmax subtracts the max first (numerical stability);
cosine/unit throw on zero vectors instead of NaN.

## v8.28 additions (kmatrix matrices)

Partial pivoting keeps det/inv stable for small dense
matrices; A*A^-1=I is the property oracle.

## v8.27 additions (kqueue deque/ring)

Head-index deque with compaction keeps both ends amortized
O(1) without a linked list; oracle is collections.deque.

## v8.26 additions (kcase conversion)

Acronym runs are the hard case in word splitting; the
splitter handles them explicitly and tests pin it.

## v8.25 additions (krand seeded PRNG)

Reproducibility is the feature: same seed, same sequence,
both compilers — verified by cross-compiler equality test.

## v8.24 additions (kpath helpers)

Lexical path math only — no filesystem access, so results
are deterministic and posixpath-verifiable.

## v8.23 additions (kprog progress)

Long agent jobs report progress with the same bar/ETA
format everywhere; exact-string tests pin the format.

## v8.22 additions (kcolor ANSI)

Color respects NO_COLOR and tty detection by default;
force override exists for tests and CI logs that want it.

## v8.21 additions (kvalid validators)

Validators state their limits in the header; pragmatic
form checks, not RFC-complete parsers.

## v8.20 additions (kcrc checksums)

No bitwise operators in the language, so XOR is arithmetic;
correctness is pinned to zlib vectors, speed is secondary
for a checksum helper.

## v8.19 additions (kbase codecs)

Arithmetic-only codecs (no bitwise operators needed);
RFC test vectors are the oracle.

## v8.18 additions (ktmpl HTML template)

Escaped-by-default is the safe default for agent-generated
HTML; raw insertion needs the explicit triple-brace form.

## v8.17 additions (kfmt number formatting)

Binary (KiB) vs decimal (KB) units are never conflated;
parse/format round-trip is property-tested.

## v8.16 additions (ktable rendering)

Agent output formatting as stdlib: exact-render tests
pin spacing so tables stay aligned across versions.

## v8.15 additions (kglob matching)

Path patterns agents already know from shells, with the
slash rules stated in the header and fnmatch as oracle.

## v8.14 additions (kdiff line diff)

Diff output is agent-consumable: fixed two-char prefixes,
and the reconstruction property is the test oracle.

## v8.13 additions (ksemver)

Package-manager constraints already existed in the CLI;
ksemver exposes the same semantics to programs, verified
against the semver.org precedence chain.

## v8.12 additions (kurl URL handling)

Encoding is byte-wise, so UTF-8 text percent-encodes
correctly without a Unicode table; verified vs `urllib`.

## v8.11 additions (ktime durations)

Parse/format pairs ship with round-trip property tests;
backoff jitter is deterministic so agent retries are
reproducible in tests.

## v8.10 additions (kenv .env config)

Config parsing is agent-facing surface: typed getters with
defaults and a require-check turn missing-config crashes
into one clear startup error list.

## v8.9 additions (kstats statistics)

Numeric stdlib verified against an independent oracle
(Python `statistics`) with tolerance, not eyeballed values.

## v8.8 additions (kds data structures)

Method `self` is a copy: scalar/array field reassignment
does not stick, so structures mutate array/map fields in
place (`pop`, index assignment, `<<`). This is documented
in the module header because it is the one non-obvious
rule stdlib authors must know.

## v8.7 additions (kcli + klog stdlib)

Runtime-in-KSHANA continues: features that do not need C
ship as stdlib modules agents can read and adapt, with the
same both-compilers test obligation as compiler features.

## v8.6 additions (Montgomery kbpowmod)

Algorithm upgrades stay behind the same API and are verified
against an independent oracle (Python `pow()`), including the
fallback path for moduli the fast path cannot take.

## v8.5 additions (playground subset expansion)

The subset interpreter is a second implementation, so every
builtin added there is a parity obligation — verified by
moving canonical programs from the unsupported list to the
byte-identical match list, not by eyeballing. Crypto hashes
are pure JS with known-answer tests from the canonical suite.

## v8.4 additions (LSP multi-diagnostics)

Multi-error only helps if every surface shows it. The CLI
did (text + JSON); the self-hosted LSP still published one
diagnostic. Parity between the two servers is the contract:
same document, same diagnostics, whichever binary the editor
launched.

## v8.3 additions (owned-buffer registry)

The arena's scoped reset had a hole: the two malloc-backed
buffer kinds (array growth, string-builder append) leaked
until exit, so a mark/reset loop still grew. The fix is a
sequence-numbered registry — registration order is the only
lifetime information available without a GC, and it matches
the existing contract (nothing created after the mark may be
used after reset). Pre-mark buffers are never freed, so the
safe pattern (allocate long-lived state, mark, churn, reset)
works exactly as agents would write it.

## v8.2 additions (parse multi-error recovery)

Statement-boundary recovery completes the multi-error story:
lexer, parser and analyzer all report in one pass. The two
hard parts were cascade suppression (the self-hosted parser
does not throw, so one bad statement can record several
errors — only the first per statement is kept) and sync
semantics (recovery must not skip the next good statement:
sync stops at the first token past the error line). Both
compilers produce identical error lists on the test corpus,
which is the real contract — an agent repairing code should
not care which compiler binary it invoked.

## v8.1 additions (lexer multi-error)

Total token cost includes error-feedback retries, so every
error the compiler can report in one pass is a retry saved.
The analyzer has collected errors since v7; the lexer now
does the same with per-line recovery — the simplest recovery
that cannot cascade, since a bad line's tokens are dropped
wholesale. Parse recovery (statement-boundary sync) is the
remaining piece and is riskier: placeholder nodes must not
poison the analyzer, and both compilers must agree on the
first error exactly.

## v8.0 additions (bigint limb division + Karatsuba)

Pure-KSHANA stdlib performance is a design proof: if the
language is fast enough that its own bigint can do Knuth
Algorithm D and Karatsuba without native help, agents can
trust it for real work. Decimal long division was the honest
weak spot (quadratic with a huge constant, OOM at a few
thousand digits); limb division fixed it by ~470x at 900
digits. The algorithms are textbook, the verification is
fuzzing against Python's bigint — an independent oracle —
plus the `a == q*b + r` identity at 27,000 digits.

## v7.9 additions (router streaming, binary, read timeout)

The router's last structural gaps were response-shaped: a
handler could only return a complete string. Streaming uses
the same callback mechanism as everything else — an interface
(`KChunkSource`) — plus a marker response the server resolves,
because the handler signature (`handle(req):s`) is the public
contract and changing it would break every existing handler.
The marker is an internal header stripped before sending;
registries are lock-guarded for pool workers and entries are
cleared after use. Binary responses ride the same marker path
to reach `tcpsendb`, since a KSHANA string cannot carry NUL.
Read timeouts are a runtime builtin (`tcprecvt`/`tlsrecvt`),
not a router trick, because every socket program needs the
slowloris guard, not just HTTP servers.

## v7.8 additions (WASM compiler in the playground)

The playground stopped being only an interpreter: the real
compiler now compiles to `wasm32-wasi` and the page drives
`check`/`fmt`/`emit-c` through a ~200-line WASI shim with
in-memory files. That matters for agents: the browser is where
a human evaluates the language, and exact structured errors +
canonical verification beat a subset's approximations. The
port was mostly guards, not rewrites — WASI preview1 simply
lacks subprocesses/sockets/signals/dlopen, and each missing
capability already had an error-as-value shape to degrade into.
The one real loss is try/catch (no setjmp runtime in zig-musl);
it is documented on the page and in SPEC rather than silently
misbehaving. `kshana.wasm` stays a build artifact: binaries do
not belong in git, and `scripts/build_wasm.py` rebuilds it from
`release/kshana.c` in one command.

## v7.7 additions (Windows regex engine, arena chunk cache)

The last Windows stub is gone: regex. mingw has no `regex.h`, so
the runtime now embeds a Thompson-NFA (Pike VM) engine compiled
only where POSIX regex is absent (or `KSHANA_OWN_REGEX` is
defined, which is how it is tested on Linux against glibc).
Leftmost-longest match semantics were chosen over PCRE-style
leftmost-first so Windows and POSIX builds return the same match
for the same pattern — an agent should not see platform-dependent
`rxf` results. Backreferences are the one deliberate omission
(they break the linear-time NFA guarantee; glibc accepts `\1`,
the own engine treats it as a literal). Arena: freed standard
chunks go to an 8-entry free-list instead of `free()`, because
the mark/reset loop is exactly the long-running-server pattern
and malloc/free churn per iteration was pure overhead; the debug
registry compacts on reset so it cannot grow without bound.

## v7.6 additions (zlib, websocket negotiation, round-trip fixes)

Compression is a dlopen builtin pair like TLS/SQLite, not a link
dependency: `zdef/zinf` raw DEFLATE, plus `zdefl/zinfl` flag forms
because permessage-deflate is not plain DEFLATE — RFC 7692 needs
Z_SYNC_FLUSH output with the `00 00 FF FF` tail stripped on send
and re-appended before a partial inflate on receive (a Z_FINISH
stream stripped the same way corrupts; found by test). Websocket
negotiation state (subprotocol, deflate on/off) lives in the same
thread-local slots as handshake leftovers, so pool workers stay
isolated without changing handler signatures; server config is two
module globals (`kw_protocols`, `kw_deflate`) set before serving.
ORM round-trip is fixed in SQL, not in the runtime row format:
hex-encoding values keeps `sqlquery`'s tab-joined contract (and
every other consumer) unchanged at ~2x payload for ORM reads.
LSP URI encoding is byte-wise percent-encoding in the self-hosted
server, matching `Path.as_uri()` in the Python one, so open-doc
override matching works on paths with spaces/`#`/non-ASCII.

## v8.47 additions (kotp HOTP/TOTP)

HOTP (RFC 4226) + TOTP (RFC 6238) in pure KSHANA over byte arrays: SHA-1 and SHA-512 implemented in the module (SHA-512 words as hi/lo 32-bit pairs, since KSHANA ints are signed 64-bit), SHA-256+HMAC byte machinery reused from kjwt. Base32 secrets normalized like authenticator apps (lowercase/spaces/hyphens/optional padding), digits 6/8, period config, caller-supplied `now`, windowed verification that never throws and scans the whole window, matched step/counter returned for replay protection and HOTP resync, `otpauth://` provisioning URLs. Generation throws `kotp: ...` on programmer error. No secret generation: there is no CSPRNG builtin, so callers encode their own random bytes with `kotpb32enc`.

## v8.48 additions (kpass PBKDF2 password hashing)

PBKDF2-HMAC-SHA256 (RFC 8018) in pure KSHANA over byte arrays, reusing kjwt's SHA-256/HMAC machinery. The iteration loop adds two standard optimizations because kjwt's per-bit arithmetic XOR is too slow for a meaningful work factor: HMAC midstates (ipad/opad blocks compressed once per password, 2 compressions per iteration instead of 4) and a 64K byte-XOR table built at import (~11 ms; AND derived as (a+b-xor)/2) — together ~0.12 ms/iteration on the dev machine, roughly 18x the naive kjw_hmac chain, verified byte-for-byte against hashlib.pbkdf2_hmac and published vectors. U1 of each block still goes through kjwt's generic kjw_hmac. Records are PHC-style `$pbkdf2-sha256$i=<iters>$<salt-b64>$<hash-b64>` with standard-alphabet base64, no padding, canonical re-encoding required, salt 8..64 bytes, hash 16..64, and a 5,000,000-iteration cap enforced in parse/verify as a DoS guard (verify reads the count from the stored string). `kpassverify` is constant-time over the hash and never throws; generation throws `kpass: ...` on programmer error; the raw `kpassderive` primitive keeps RFC ranges (salt 1..64, dklen 1..64) so published vectors run, while record functions enforce salt >= 8 / dklen >= 16. Calibration is explicit: `kpasscalibrate` takes caller-measured timing, `kpassmeasure(targetms)` times itself with an adaptive sample and a 1000-iteration floor. Salt generation is deliberately absent (no CSPRNG builtin; `rnd()` is not suitable) and the docs state plainly that OWASP's 600,000-iteration native guidance is ~a minute at pure-KSHANA speed, so the calibrated work factor is weaker than native at the same wall time — prefer platform argon2id/bcrypt/PBKDF2 for high-value storage.

## v8.49 additions (CSPRNG builtin)

`csprng(n):ai`, `csprnghex(n):s`, `csprngb64(n):s` (n 1..1048576) close the "no CSPRNG builtin" limitation that kjwt (v8.46), kotp (v8.47) and kpass (v8.48) each had to state. One runtime fill function, identical C from both compilers: Linux/Android `getrandom(2)` syscall with `/dev/urandom` fallback only when the syscall itself is unavailable (ENOSYS etc.), macOS/BSD `getentropy` in 256-byte chunks then `/dev/urandom`, other POSIX `/dev/urandom` read loop (EINTR-safe, O_CLOEXEC), Windows `BCryptGenRandom` resolved at runtime from bcrypt.dll with `BCRYPT_USE_SYSTEM_PREFERRED_RNG` (no link-time dependency, consistent with the dlopen pattern for libssl/libz/sqlite), WASI `random_get` via import attribute. Failure semantics are the language-wide error-as-value: `[]`/`""` plus `fe()`, and the buffer is zeroed on partial failure. There is deliberately no weak fallback — substituting `rnd()`/time/xorshift for a failed secure source is exactly the silent downgrade that breaks salts and secrets, so the API fails loudly instead. `hush(true)` suppresses the builtins (dry-run/REPL replay must not mint real secrets), returning the same error-as-value shape with a hush message. Registration is complete in both compilers (arity, return type, arg check, codegen dispatch, generic-inference table, LSP hover/completion), the VS Code grammar/snippets, and the playground JS interpreter lists them unsupported (the WASM compiler build supports them through WASI). Stdlib helpers `kpassnewsalt`/`kpasshashnew`, `kotpnewsecret`/`kotpnewsecretx` (16..64 bytes, default 20) and `kjwtnewsecret` (32 bytes hex) throw if the CSPRNG is unavailable rather than degrading. Tests assert shape/contract (lengths, alphabets, padding, invalid-n, hush, helper round-trips) and pairwise distinctness of repeated draws as a sanity check; entropy quality is delegated to the OS CSPRNG and is not measured or claimed beyond naming the source.

## v8.51 additions (string/stdlib perf round 2)

Measured large workloads first (kcsv/kxml/kconf/kjson/split-join-replace/sort): TOML/YAML/kjson/builtins/sort were already linear-fast; the quadratic spots were (1) returned accumulators disqualified from the builder by the owned-var analysis (return = unsafe), making `out+=...; ^out` copy-per-append and OOM at 20k rows, (2) the 8-slot length cache self-evicting when a parser alternates ord(bigsrc)/ord(small) (kxml 1MB parse 2.8s despite ord() everywhere), (3) kcsvparse char-by-char field building (long field quadratic/OOM), (4) the builder table's 1024-entry linear scan per append/seal, exposed once returned accumulators became builders (kjson regressed 2x until hash-indexed with tombstone compaction; tombstones alone re-lengthened probes, so compaction at >512). Sealing on return is the alias-safety key: the frame is dead, the table entry is dropped, and any caller append treats the buffer as foreign and copies -- no refcounting, no observable mutation. Both compilers emit identical runtime C; fixpoint holds.

## v8.50 additions (khkdf HKDF)

HKDF (RFC 5869) extract+expand in pure KSHANA over byte arrays, HMAC-SHA-256 default / HMAC-SHA-512, reusing kjwt's SHA-256/HMAC and kotp's SHA-512 hi/lo pairs via ko_hmac dispatch — no new hash code, the module is the RFC construction plus validation. Empty salt is HashLen zero bytes and empty info is allowed exactly as RFC 5869 s2.2/s2.3 prescribe (not an error), the expand counter is one byte so len is capped at 255*HashLen (8160/16320) and checked before any work, PRK shorter than HashLen is rejected in expand while a longer PRK is accepted as the HMAC key as-is, SHA1 is deliberately not offered even though kotp has it (HKDF-SHA1 exists but SHA-256/512 cover the use and a smaller surface is safer), and ikm must be non-empty. The docs state plainly that HKDF adds no entropy and has no work factor: ikm must already be strong (csprng, ECDH), passwords belong in kpass/PBKDF2, and distinct info strings are the domain-separation mechanism. Verified byte-for-byte against RFC 5869 SHA-256 test cases 1-3 (PRK+OKM) and an independent Python hmac/hashlib oracle fuzz over both hashes including empty salt/info, unicode text wrappers, prefix/domain-separation properties and full-hex L-max derivations, on both compilers.

## v8.50 maturity audit

Cache key is now SHA-256 over generated C + cc name/version fingerprint + flags + mode tags + OS/arch (was dual-polynomial over C+cc-name+version+fast); default cache dir per-user ~/.cache/kshana 0700 (was shared $TMPDIR, pre-plantable); --keep-c works on hits; empty entries rebuilt. String length cache: thread-local 8-entry, validated s[n]==0/s[n-1]!=0, invalidated on memreset/str_append — s[i]/ord/slice/|s| were each strlen()ing the whole string (O(n^2) char loops; kjson 50k-string parse 4.8s->0.03s with kjson hot-path ord()+cached-length+slice segments). WS permessage-deflate inflated cap at kw_maxmsg (1009), zinf cap before alloc. See docs/SECURITY.md v8.50 audit for disposition of each assessment point.

## v8.52 additions (package/router security round 2)

- Package data (names, specs, manifest, index, lockfile) is
  validated before it reaches the filesystem/git: escaping
  symlinks reject installs, meta/index writes never follow
  planted symlinks, `pkg:` imports are symlink-contained,
  strict semver prerelease, git URL whitespace/`::` rejected,
  plaintext sources warn, remote index local paths rejected,
  registry cache origin verified, lockfile entries validated.
- Router (`stdlib/kweb.ksh`) strict HTTP/1.1 parsing: exact
  request line, token headers, no obs-fold, digits-only CL,
  exact chunked TE, validated trailers, 431 oversized headers,
  `kr_readtimeout` default 30000 ms. `krstaticpath`/
  `krstaticfile` contained static serving. Method-override
  headers are not honored.

## v8.55 additions (agent error ergonomics)

- Audit method: 116 agent-mistake programs x both compilers x
  `check --json-errors`, scored on one-retry fixability (line/col,
  expected, hint, did-you-mean, canonical form). 114/116 now emit
  identical parsed JSON; exceptions: legacy `def` parser recovery
  position, exe-relative stdlib lookup outside the repo.
- Error classification is a specific-before-generic table shared
  byte-identically by both compilers (a field/argument/condition
  message mentioning "string" must not fall into the generic string
  rule); unknown characters get per-character canonical hints
  (`&` -> import/`&&`, backtick -> concatenation).
- `expected`/`got` are derived from the message in both compilers
  (arity, types, canonical spelling, field/method, import path), so
  the JSON is actionable without parsing Hinglish prose. Text mode
  prints the same expected/got + hint lines.
- Unknown names: other-language aliases (`str`->`ts(x)`,
  `a.append(v)`->`a<<v`, `a.length`->`|a|`, `null`->default/Result)
  beat did-you-mean; unknown field/method list the struct's
  fields/methods; calling a variable names its type.
- Multi-error: `errors[]` always present, canonical violations and
  --strict warnings use the same one-object shape, cascade
  "unknown type" errors are suppressed so every listed error is
  independently fixable.
- docs/AGENT-QUICKSTART.md: spec load order (quickstart ->
  cheatsheet -> symbols -> spec feature), canonical rules, traps
  table, error-JSON repair loop.

## v8.54 additions (cold-start speed)

- Profiled cold first run (v8.53: 3.65s cold, 18ms warm, 146ms
  changed-with-rt.o, 310ms --no-cache, 3ms emit-c): ~3.4s was
  cc -O2 optimising the whole de-static'd runtime TU (376
  functions, mostly unused) synchronously for the cached rt.o.
  Single-TU with static runtime dead-stripped: ~0.31s. Runtime
  slicing measured and rejected (hello needs 56/423 functions,
  59KB slice, ~0.46s compile -- worse than single-TU; user-TU
  header compile 80ms + link 40ms explain the 146ms changed path).
- Fix (both compilers): cold cache = single-TU compile + rt.o
  warmed by a detached, nice'd (19), lock-guarded background
  process (sleep 2 so an immediate edit-rerun does not fight it;
  stale lock stolen after 180s; atomic rename; v8.50 cache keys
  identical, cross-compiler bin/rt hashes verified equal).
  KSHANA_NO_WARM=1 / KSHANA_WARM_SYNC=1 (old path) /
  KSHANA_WARM_BG=1 (force on single-core; skipped there and on
  Windows by default). Measured: cold 333ms, warm 17ms,
  changed-immediately 322ms, changed-after-warm 144ms,
  install.sh 16.6s -> 13.1s same session. doctor reports
  runtime-cache warm/cold.

## v8.53 additions (first-run experience)

- Simulated new-user audit (fresh install, first program, typo,
  package install, docs copy-paste) with measured times: install
  ~13-17s, cold first run ~3.7s (runtime object compile), warm
  ~18ms, `--no-cache` ~0.3s.
- Stdlib search path for `&"stdlib/..."` (relative, then
  $KSHANA_STDLIB, exe stdlib/ + ../share/kshana/stdlib,
  ~/.kshana/stdlib, ~/.local/share/kshana/stdlib, ./stdlib);
  `install.sh --prefix` installs stdlib modules. Previously
  stdlib imports only worked relative to the importing file.
- `kshana doctor [--json]`, full `--help`/`help <command>`,
  `version`, unknown-command did-you-mean, extra-arg and
  directory errors, cc-missing preflight with install hint,
  did-you-mean threshold raised (no more `prnt` -> `csprng`).

## v8.56 additions (release readiness)

The release workflow (`ci/release.yml`) is audited locally before
its first GitHub run: `scripts/release_audit.py` simulates version
validation (dispatch input and tag path), the build flags, the
version/fib/stdlib smoke, zip packaging, a fresh extract and
checksum verification. Release zips carry `stdlib/` and `LICENSE`
beside the binary, so `&"stdlib/..."` imports work from an extracted
release with no repository checkout. The workflow refuses a version
that does not match the compiler `VERSION` or lacks
`docs/releases/<version>.md`. Demo: `examples/v856.ksh`.

## v8.57 additions (UDP + DNS)

The socket family gains UDP in both compilers
(udpconnect/udpbind/udpsendb/udpsendto/udprecvb/udpclose/udperr,
POSIX + Winsock2 + WASI stub, hush-aware, error-as-value), closing
the gap that made DNS impossible. `stdlib/kdns.ksh` is the DNS
client in pure KSHANA: wire codec, compression-pointer parsing
(backwards-only, so loops error instead of hanging), A/AAAA/CNAME/
MX/TXT, caller-configured timeout/retry, stray-ID packets ignored.
Honest limits: no EDNS0, no TCP fallback (TC is surfaced, not
followed), no DNSSEC. Demo: `examples/v857.ksh`.

## v8.58 additions (DNS EDNS0 + TCP fallback)

The v8.57 kdns limits (no EDNS0, no TCP fallback) are closed in
pure KSHANA: OPT pseudo-record build/parse, FORMERR retry without
EDNS0, TC retry over length-prefixed TCP with exact-length
reassembly. One runtime builtin was added to both compilers,
`tcprecvbt(fd,max,ms):ai`, because raw byte receive had no timeout
variant and a DNS TCP read must not block forever.

## v8.65 additions (string/JSON/sort performance)

Profiling the big benchmark found codegen, not algorithms, was
the string/JSON gap: `|expr|` emitted `(expr ? expr->len : 0)`,
running call operands twice. Single evaluation plus JSON
raw-key comparison and a no-escape decode fast path put both
sections ahead of CPython. Int sort moved from qsort+indirect
comparator to a radix sort; the old comparator also overflowed
on extreme values. Lesson kept: measure the generated C, not
just the runtime functions. Demo: `examples/v865.ksh`.

## v8.64 additions (MQTT client + Redis pub/sub/cluster)

`stdlib/kmqtt.ksh` is an MQTT 3.1.1 client in pure KSHANA:
remaining-length varint codec, CONNECT with clean session/
username/password/keepalive, CONNACK refusal codes as error
values, QoS 1 PUBLISH waiting for the matching PUBACK while
queueing (and PUBACKing) interleaved incoming publishes for
`kmqttnext`, SUBACK 128 as a session-preserving refusal, and
a soft receive timeout (`kind="timeout"`, fd kept) so a
subscriber loop can poll without reconnecting. No runtime
change: it rides `tcprecvbt`/`tlsrecvbt`. `stdlib/kredis.ksh`
closes its v8.63 limits: pub/sub confirmations and messages
share the RESP array shape, so `kredisnext` is a soft-timeout
read plus a queue for messages that arrive during other
commands; cluster mode retries MOVED/ASK exactly once (ASK
keeps the original session after ASKING, MOVED adopts the
new node and resets subscriptions), re-sending credentials
recorded at AUTH time only when cluster mode was already on.
Honest limits: no QoS 2, no last-will, no MQTT 5, keepalive
PINGREQ is the caller's job, no slot-map cache, pipelines
and (p)subscribe are not redirect-retried. Demo:
`examples/v864.ksh`.

## v8.63 additions (tlsrecvbt + Redis client)

The v8.62 FTP limit — TLS data reads blocking until EOF — is
closed by one runtime builtin in both compilers,
`tlsrecvbt(handle,max,ms):ai`, mirroring `tcprecvbt` (v8.58):
socket-level poll/select on the underlying fd, then
`SSL_read`, `[]` + `tlserr()="timeout"` on timeout, same
buffered-plaintext caveat as `tlsrecvt`. kftp data reads use
it with the session timeout per chunk, so a stalled FTPS
data channel is a timeout error, not a hang (slow-data
oracle). On the byte builtins, `stdlib/kredis.ksh` is a
Redis client in pure KSHANA: RESP2 encode/parse with RESP3
shapes flattened, AUTH/PING/SET/GET (binary-safe)/DEL/
EXPIRE/TTL/INCR/HSET/HGETALL/LPUSH/LRANGE, generic
`krediscmd`, and `kredispipeline` that drains every reply so
an error reply cannot desync the session. Server errors keep
the session usable; transport failures close it. Honest
limits: no pub/sub, no cluster redirects, bulk cap 10 MB (pub/sub + cluster closed in v8.64).
Demo: `examples/v863.ksh`.

## v8.62 additions (FTP client)

`stdlib/kftp.ksh` is the FTP client in pure KSHANA: multiline
reply-code parsing, FEAT discovery (a 5xx FEAT is tolerated
with empty feats), USER/PASS (direct-230 login needs no PASS),
EPSV-first passive data channels with PASV fallback — the data
connection always targets the control host, so a spoofed PASV
address cannot bounce the client elsewhere — LIST (Unix +
Windows lines) / MLSD (RFC 3659 facts) / NLST entry parsing,
binary RETR/STOR over the raw-byte builtins (`c.bytes:ai` is
authoritative; `c.data` is a text view because NUL cannot live
in a KSHANA string). No runtime change: explicit FTPS reuses
the v8.59 `tlsstart` upgrade (AUTH TLS, then PBSZ 0 + PROT P
so data is TLS too, FEAT re-run inside TLS) and implicit FTPS
reuses `tlsconnect` with the same PBSZ/PROT negotiation.
Errors never echo the PASS argument — only the verb. Honest
limits: passive mode only (no PORT/EPRT), no REST/APPE,
transfer cap 10 MB, TLS data reads block until EOF (there is
no `tlsrecvbt` builtin yet — closed in v8.63). Demo:
`examples/v862.ksh`.

## v8.61 additions (POP3 client)

`stdlib/kpop3.ksh` is the POP3 client in pure KSHANA: +OK/-ERR
status lines, multiline dot-unstuffing, CAPA discovery (a -ERR
CAPA is tolerated with empty caps), USER/PASS and APOP (the
greeting timestamp is captured at connect; the digest reuses
the `md5` builtin, so the password never crosses the wire),
STAT/LIST/UIDL/RETR/TOP/DELE/NOOP/RSET/QUIT. No runtime
change: STLS reuses the v8.59 `tlsstart` upgrade (pre-TLS caps
discarded, CAPA re-run) and implicit TLS reuses `tlsconnect`.
Errors never echo the PASS/APOP argument — only the verb.
Honest limits: no AUTH (SASL), no PIPELINING, message cap
10 MB. Demo: `examples/v861.ksh`.

## v8.60 additions (IMAP client)

`stdlib/kimap.ksh` is the IMAP client in pure KSHANA: tagged
responses, untagged data, literal ({n}) parsing (literals are
stashed in `c.lits` and replaced by placeholders in the logical
line, so message bytes never confuse structure parsing),
capability discovery, LOGIN/SELECT/SEARCH/FETCH/STORE/
EXPUNGE/LIST/APPEND. No runtime change: STARTTLS reuses the
v8.59 `tlsstart` upgrade and implicit TLS reuses `tlsconnect`.
Honest limits: no IDLE, no AUTHENTICATE (LOGIN only), literal
cap 10 MB. Demo: `examples/v860.ksh`.

## v8.59 additions (SMTP client + STARTTLS upgrade)

`stdlib/ksmtp.ksh` is the SMTP client in pure KSHANA: multiline
reply parsing, EHLO extension/AUTH discovery, AUTH PLAIN/LOGIN,
dot-stuffed DATA, per-recipient outcomes. The one runtime gap
was STARTTLS: `tlsconnect` always dials a fresh connection, so
an established plaintext session could not be upgraded. Both
compilers gained `tlsstart(fd,host)`/`tlsstarti(fd,host)`,
which wrap a connected TCP fd in client TLS (verify-by-default
like `tlsconnect`, fd closed on failure). The same builtin
unlocks IMAP/POP3 STARTTLS clients later. Honest limits: no
PIPELINING/CHUNKING/BINARYMIME, no CRAM-MD5/XOAUTH2, AUTH
credentials are base64 (use TLS). Demo: `examples/v859.ksh`.
