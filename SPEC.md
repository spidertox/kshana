# Kshana Language Specification v8.65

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
(E104). Errors carry stable codes E100-E105/E201-E205/E900-E901 and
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
- `bool` prints as `true`/`false` (v6.9; was `sach`/`jhooth`). `float` uses `%.15g`.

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

v7.3 scoped reset: `memmark():i` records the arena position (handle, -1 if the 64-mark table is full); `memreset(mark):i` frees whole chunks allocated after the mark, rewinds the bump pointer, and returns freed bytes (-1 for an invalid/consumed mark; resetting a mark invalidates marks taken after it). Contract: no live arena pointer from after the mark may be used after reset, and no other thread may allocate or hold arena pointers across the reset. Array backing buffers (malloc/realloc growth) are not arena memory and are not reclaimed. `memstat():s` returns JSON `{allocs,live_bytes,chunks,peak_chunks,resets,freed_bytes}`; `KSHANA_MEM_REPORT=1` prints `{"kshana_mem":{...}}` to stderr at exit (leak report). `tlsset(key,value):b` / `tlsget(key):s` are 32 thread-local string slots per thread.

v7.4: `sha1(s):s` hex digest (legacy; websocket accept key).
`tcpsendb(fd,bytes:ai):i` / `tcprecvb(fd,max):ai` raw byte socket IO
(0-255, NUL-safe; `[]` on close/error). Arena debug:
`KSHANA_MEM_DEBUG=1` enables per-allocation header magic + tail
canary + registry and `memreset` poisoning (0xDD) of freed bytes;
`memcheck():s` returns JSON `{debug,checked,violations,
poisoned_bytes,poisoned_allocs,registered}`. Websocket RFC 6455 in
`stdlib/kws.ksh` (server+client, fragmentation, ping/pong, close
1002 on protocol error; ws:// only). LSP: `workspace/symbol` and
multi-file references/rename/definition over the initialize root
(cap 500 .ksh files). Formatter config `.kshana-fmt.json`
(`indent/expand/max_line/final_newline`) + `--fmt-*` flags; lint
warnings W206 duplicate match case, W207 constant condition, W208
self-assignment, W209 no-op arithmetic.

v7.5: `tlssendb(h,bytes:ai):i` / `tlsrecvb(h,max):ai` raw TLS byte IO
(NUL-safe, wss frames). Websocket gains wss (`kwservetls/kwconnects`
verify-by-default, `kwconnectsi` explicit insecure) and a thread pool
(`kwservepool/kwservetlspool`, workers 1..64, maxconn = connections).
Windows sockets are a real Winsock2 implementation (lazy WSAStartup,
`-lws2_32` added by the compiler on Windows); TLS/SQLite load via
LoadLibraryA/GetProcAddress there (libssl/sqlite3 DLL names), still
error-as-value when absent. Compile-verified with zig cc
x86_64-windows-gnu; not yet run on a real Windows machine.
Deprecation: legacy Hinglish spellings + `sach/jhooth` warn W210 in
`check` (rejected by `--strict`); `kshana migrate [--check] [--write]
[--json] file.ksh` rewrites legacy/non-canonical source to canonical
form (verified before writing, `.bak` backup, imports inlined like
fmt). Stdlib: `kprop.ksh` property-based testing (seeded generators,
edge cases, shrinking, `kp_last` report) and `ksnap.ksh` snapshot
testing (`ksnap/ksnapcheck/ksdiff`, `KSHANA_SNAP_UPDATE=1`).
Benchmark regression gate: `bench/regression.py` + `bench/baseline.json`
thresholds (ratio + slack), wired into `ci/github-actions.yml`.

v7.6: `zdef/zinf(bytes:ai):ai` raw DEFLATE via dlopen(libz)
(zlib1.dll on Windows), error-as-value (`[]` + `fe()`);
`zdefl(bytes,sync:b)` with sync=true uses Z_SYNC_FLUSH and
`zinfl(bytes,partial:b)` with partial=true accepts a
sync-flushed stream without stream-end — the pair RFC 7692
permessage-deflate needs. Websocket (`stdlib/kws.ksh`)
negotiates subprotocols: server allow-list global
`kw_protocols:as` (first client-offered match wins), client
`kwconnectp/kwconnectsp/kwconnectspi(host,port,path,protocols,deflate)`,
negotiated value via `kw_negproto()`/`kw_negdeflate()`
(thread-local, pool-safe); a server-selected protocol the
client did not offer fails the handshake. Permessage-deflate:
server opt-in global `kw_deflate:b`, no-context-takeover both
ways, RSV1 on compressed data frames (control frames never
compressed); `kwparse` still rejects RSV1, `kwparsex(raw,mask,allowdeflate)`
returns `[status,fin,op,len,consumed,rsv1,payload...]`.
ORM (`stdlib/korm.ksh`) reads hex-encode values in SQL
(`'V'||hex(cast(c as blob))`, `'N'` for NULL) so tab/newline/CR/
quotes/Hindi/empty values round-trip exactly through
`kormfind/kormall/kormwhere` and (v8.40) query-builder `kqrunm`;
raw `kqrun` rows stay tab-joined plain text. Generated SQL
double-quotes identifiers (v8.40), so SQLite keywords work as
table/column names. NULL reads back as `""`; typed int/float
columns follow SQLite affinity (`"007"` reads back `"7"`). Self-hosted LSP
percent-encodes workspace file URIs.

v7.7: regex on Windows. `rxm/rxf/rxr` use POSIX `regcomp`
(REG_EXTENDED|REG_NEWLINE) where available; on Windows (no
`regex.h`) the runtime embeds a Thompson-NFA (Pike VM) engine with
the same leftmost-longest semantics: literals, `. ^ $`, bracket
and POSIX classes, `* +? {m,n}`, alternation, groups, punctuation
escapes plus `\n \t \r`, and GNU `\s \S \w \W \b \B \< \>`.
No backreferences (`\1` is a literal `1` in the own engine,
unlike glibc); pattern caps 16384 AST nodes / 32768 NFA
instructions, overflow or invalid pattern is error-as-value
(`fe()` = "invalid regex pattern"). Defining `KSHANA_OWN_REGEX`
forces the own engine on any platform. Arena: `memreset` caches
up to 8 freed standard 1 MiB chunks for reuse; the debug registry
compacts on reset. `kbpow(a,n)` throws on negative `n`.

v7.8: WASI/browser build. The compiler builds for
`wasm32-wasi` (`scripts/build_wasm.py`); `check`/`fmt`/`emit-c`/
`lsp` work fully there (playground Check/Fmt/Emit C buttons run
it through an in-memory WASI shim). WASI preview1 has no
subprocesses, sockets, signals or dlopen: `sh/sys/hget/tls/sql/
zdef` and socket builtins return error-as-value, regex uses the
own NFA engine, and try/catch cannot catch (`thr()` exits with
structured R110) because zig-musl has no setjmp runtime.
`run`/`build` need a C compiler subprocess and do not work in
the WASM build; the playground Run button is a JS subset
interpreter.

v7.9: receive timeouts + router streaming. `tcprecvt(fd,max,ms):s`
and `tlsrecvt(handle,max,ms):s` wait at most `ms` for data
(negative = block like `tcprecv`); on timeout they return `""`
with `tcperr()`/`tlserr()` = `"timeout"`. TLS timeout is
socket-level: plaintext already buffered inside OpenSSL is not
v8.57: UDP datagrams. `udpconnect(host,port):i` connected socket (getaddrinfo, family-matched), `udpbind(port):i` bound server socket (port 0 ephemeral, `tcpport(fd)` reads it), `udpsendb(fd,bytes:ai):i` sends one datagram on a connected socket, `udpsendto(fd,host,port,bytes:ai):i` to an explicit peer, `udprecvb(fd,max,ms):ai` receives one datagram (poll timeout `ms`, negative blocks; timeout is `[]` + `udperr()=="timeout"`, an empty datagram is `[]` + `udperr()==""`), `udpclose(fd):b`, `udperr():s` (shares the socket error slot with `tcperr()`). Error-as-value, hush opens nothing. `stdlib/kdns.ksh` builds a DNS client on these in pure KSHANA. v8.58: EDNS0 (OPT, 1232 default) + TCP fallback on TC in kdns, plus `tcprecvbt(fd,max,ms):ai` (raw byte receive with timeout, the byte twin of `tcprecvt`). v8.63: `tlsrecvbt(handle,max,ms):ai` raw TLS byte receive with timeout (`[]` + `tlserr()=="timeout"`, the TLS twin of `tcprecvbt`; kftp data reads use it so FTPS transfers time out instead of blocking to EOF); `stdlib/kredis.ksh` builds a Redis client on the TCP/TLS byte builtins in pure KSHANA (RESP2 encode/parse, RESP3 shapes flattened, AUTH/PING/SET/GET/DEL/EXPIRE/TTL/INCR/HSET/HGETALL/LPUSH/LRANGE, pipeline, TLS). v8.64: `stdlib/kmqtt.ksh` builds an MQTT 3.1.1 client on the TCP/TLS byte builtins in pure KSHANA (CONNECT/CONNACK, PUBLISH QoS 0/1 + PUBACK, SUBSCRIBE/SUBACK, UNSUBSCRIBE, PINGREQ, DISCONNECT, TLS; no QoS 2, no last-will, no MQTT 5); kredis gains pub/sub (PUBLISH, SUBSCRIBE/PSUBSCRIBE, UNSUBSCRIBE/PUNSUBSCRIBE, kredisnext soft timeout + message queueing) and cluster MOVED/ASK one-retry handling in cluster mode (ASKING for ASK, MOVED adopts the node, credentials re-sent; pipelines/(p)subscribe not retried, no slot-map cache). v8.62: `stdlib/kftp.ksh` builds an FTP client on TCP/TLS in pure KSHANA (multiline replies, FEAT discovery, USER/PASS, EPSV/PASV passive data channels, LIST/MLSD/NLST, binary RETR/STOR, AUTH TLS + PBSZ/PROT P via tlsstart, implicit FTPS). v8.61: `stdlib/kpop3.ksh` builds a POP3 client on TCP/TLS in pure KSHANA (CAPA discovery, USER/PASS + APOP, STAT/LIST/UIDL, RETR/TOP dot-unstuffing, DELE/RSET, STLS via tlsstart, implicit TLS). v8.60: `stdlib/kimap.ksh` builds an IMAP client on TCP/TLS in pure KSHANA (tagged responses, literal parsing, LOGIN/SELECT/SEARCH/FETCH/STORE/EXPUNGE, STARTTLS via tlsstart, implicit TLS). v8.59: `tlsstart(fd,host):i`/`tlsstarti(fd,host):i` upgrade an already-connected TCP fd to client TLS (STARTTLS; verify-by-default / explicit insecure, fd ownership moves to the TLS handle, fd closed on failure, -1 + `tlserr()`); `stdlib/ksmtp.ksh` builds an SMTP client on TCP/TLS in pure KSHANA (multiline replies, EHLO extensions, AUTH PLAIN/LOGIN, dot-stuffing).
visible to poll/select, so a timeout can fire while a buffered
record waits (call again to drain). Router (`stdlib/kweb.ksh`):
`%%KChunkSource{next():s}` (chunk, `""` = end; state in an
array/map field or global because method `self` is a copy),
`krstream(code,ctype,src)`, `krssestream(src)`, `krsse(data)`;
the server sends chunked frames as chunks arrive and stops on
disconnect. `krbytesresp(code,ctype,bytes:ai)` sends a NUL-safe
binary body. KAfter middleware is skipped for stream/binary
responses. `kr_readtimeout` (ms, 0 = off) bounds every router
read (slowloris guard).

v8.0: bigint at scale. `stdlib/kbig.ksh` division is Knuth
Algorithm D over base-1e9 limbs (single-limb fast path) and
multiplication is Karatsuba above 32 limbs; semantics unchanged
(truncated division, remainder takes the dividend's sign,
division by zero throws). Measured: 27,000-digit division
60 ms, 27,000-digit square 199 ms on the development machine.

v8.1: lexer multi-error. Lexical errors are collected per
line (cap 20, deduped) and reported together in text and
`--json-errors` form, first error unchanged. Parse errors are
still reported one at a time.

v8.2: parse multi-error. The parser recovers at statement
boundaries (top level and inside blocks), reporting one error
per bad statement (cap 20, deduped) in text and
`--json-errors` form. Recovery never invents AST: failed
statements are dropped, and compilation still fails if any
error was collected.

v8.3: owned-buffer registry. Malloc buffers behind arrays
and string builders are sequence-registered; `memreset` frees
those registered after the mark and compacts the registry.
Buffers registered before the mark survive. Contract: a
buffer first allocated after the mark must not be used after
reset (grow pre-mark arrays before marking if they must
survive). `memstat()` reports `owned_buffers`/`owned_bytes`.

v8.4: LSP multi-diagnostics. Both language servers publish
every lex/parse/analyzer error as diagnostics with code and
hint.

v8.51 maturity: returned string accumulators (out+=...; ^out) use the capacity-doubling builder sealed on return (alias-safe; was quadratic/OOM); builder table hash-indexed + tombstone compaction; length cache 64 slots mixed hash (8 slots self-evicted on parser workloads); kcsv/kxml segment+ord hot paths linear on MB inputs; examples/README.md index.
v8.65 string/JSON/sort performance: |expr|/len(expr) evaluate the operand exactly once (was twice for call operands); JSON key lookup compares the raw key slice (decode only escaped keys, duplicate keys last-wins) and string decode has a no-escape fast path; sort(ai) is a 4x16-bit LSD radix sort (insertion sort under 128, qsort fallback on malloc failure), sort(af/as/ab) an inline introsort (median-of-3, insertion under 25, qsort past depth limit), comparators never subtract (extreme int values sorted correctly); nonzero literal divisors emit C / and % directly; in-range bounds checks skip the unchecked-flag load, out-of-bounds still R101. v8.64 MQTT client + Redis pub/sub/cluster: stdlib/kmqtt.ksh (60th module) pure-KSHANA MQTT 3.1.1 (kmqttconnect/kmqttconnecttls/kmqttconnectauth, kmqttpublish/kmqttpublishqos QoS 0/1, kmqttsubscribe/kmqttunsubscribe, kmqttnext soft timeout, kmqttping, kmqttdisconnect; packet codec kmqttbuildconnect/kmqttbuildpublish/kmqttparse; no QoS 2/last-will/MQTT 5) + kredis pub/sub (kredispublish, kredissubscribe/kredispsubscribe, kredisunsubscribe/kredispunsubscribe, kredisnext) and cluster redirects (kredisconnectcluster, MOVED/ASK retried once, kredisredirectparse). v8.63 Redis client + tlsrecvbt: stdlib/kredis.ksh (59th module) pure-KSHANA Redis (kredisconnect/kredisconnecttls, AUTH/PING/SET/SETEX/GET binary-safe, DEL/EXISTS, EXPIRE/TTL, INCR/INCRBY, HSET/HGET/HGETALL, LPUSH/RPUSH/LRANGE/LLEN, SELECT, krediscmd, kredispipeline; RESP2 codec kredisencode/kredisparse with RESP3 shapes flattened; no pub/sub, no cluster redirects) + tlsrecvbt(handle,max,ms):ai builtin in both compilers (kftp FTPS data reads time out per chunk). v8.62 FTP client: stdlib/kftp.ksh (58th module) pure-KSHANA FTP (kftpconnect/kftpconnecttls/kftpauthtls, USER/PASS, TYPE I/A, EPSV/PASV, LIST/MLSD/NLST, RETR/STOR binary, DELE/RMD/MKD/CWD/PWD, SIZE/MDTM; passive only, no REST/APPE). v8.61 POP3 client: stdlib/kpop3.ksh (57th module) pure-KSHANA POP3 (kpopconnect/kpopconnecttls/kpopstarttls, USER/PASS + APOP, STAT/LIST/UIDL, RETR/TOP dot-unstuffing, DELE/NOOP/RSET/QUIT; no AUTH, no PIPELINING). v8.60 IMAP client: stdlib/kimap.ksh (56th module) pure-KSHANA IMAP (kimconnect/kimconnecttls/kimstarttls, LOGIN, SELECT/EXAMINE, SEARCH/UID SEARCH, FETCH/UID FETCH literal headers/body, STORE flags, EXPUNGE, LIST, APPEND literal; no IDLE, no AUTHENTICATE). v8.59 SMTP client: stdlib/ksmtp.ksh (55th module) pure-KSHANA SMTP (ksmconnect/ksmconnecttls/ksmstarttls, AUTH PLAIN/LOGIN, MAIL/RCPT/DATA dot-stuffing, ksmsend2 modes plain/starttls(-i)/tls(-i), accepted/rejected per recipient, CRLF-injection guards) + tlsstart(fd,host)/tlsstarti STARTTLS-upgrade builtins in both compilers; no PIPELINING/CHUNKING, no CRAM-MD5/XOAUTH2. v8.58 DNS EDNS0 + TCP fallback: kdns kdquery/kdresolve advertise EDNS0 1232 (OPT pseudo-record; kdbuild2 clamps 512..4096), FORMERR retries once without EDNS0, TC retries over TCP (2-byte length prefix, exact-length reassembly via new tcprecvbt(fd,max,ms):ai builtin in both compilers, [] + tcperr()=="timeout"), kdquery2/kdquerytcp expose the knobs, KDnsResult gains via_tcp/edns_size, extended rcode bits fold into rcode; no DNSSEC, no EDNS options. v8.57 UDP + DNS: seven UDP builtins (udpconnect/udpbind/udpsendb/udpsendto/udprecvb/udpclose/udperr; POSIX + Winsock2 + WASI stub, hush-aware, error-as-value) and stdlib/kdns.ksh, a pure-KSHANA DNS client (kdquery/kdresolve, A/AAAA/CNAME/MX/TXT, compression pointers backwards-only, caller timeout/retry, stray-ID ignored; no EDNS0/TCP fallback, TC surfaced). v8.56 release readiness (no language change): release assets package stdlib/ + LICENSE beside the binary so &"stdlib/..." imports resolve from an extracted zip; ci/release.yml validates the version against the compiler VERSION and requires docs/releases/<version>.md; scripts/release_audit.py simulates the workflow locally. v8.55 agent error ergonomics: `check --json-errors` always emits one JSON object with `error` + `errors[]` (canonical violations and --strict warnings included), `expected`/`got` filled for semantic errors (types, arity, canonical spelling, field/method), hints state the canonical form (other-language alias names, field/method lists, import forms + nearby .ksh files), cascade "unknown type" errors suppressed, both compilers identical parsed JSON on the audited corpus (run_v855_tests.py oracle); docs/AGENT-QUICKSTART.md is the one-page agent entry (load order, canonical rules, error repair loop). v8.54 cold-start: cold cache compiles single-TU (static runtime dead-stripped, ~0.33s vs 3.65s) and warms the cached runtime object in a detached nice'd lock-guarded background process (v8.50 cache keys unchanged; KSHANA_NO_WARM=1 opt-out, KSHANA_WARM_SYNC=1 old synchronous split, KSHANA_WARM_BG=1 force on single-core; skipped on Windows/single-core by default); doctor reports runtime-cache warm/cold. v8.53 first-run: `kshana doctor [--json]` (cc/curl/git/cache/packages/stdlib), full `--help` + `help <command>` + `version`, unknown-command did-you-mean, extra-arg/directory errors with hints, cc-missing preflight, stdlib search path for `&"stdlib/..."` imports (relative to importing file, then $KSHANA_STDLIB, exe-relative stdlib/ and ../share/kshana/stdlib, ~/.kshana/stdlib, ~/.local/share/kshana/stdlib, ./stdlib; install.sh --prefix installs stdlib to share/kshana/stdlib). v8.52 maturity: package/router security round 2 -- escaping-symlink install rejection, publish index-symlink refusal, pkg: symlink containment, manifest validation, strict semver prerelease, plaintext-source warnings, remote-index local-path rejection, registry-cache origin check, lockfile validation; router strict request parsing (digits-only CL, exact chunked TE, token header names, no obs-fold, absolute-form rejected, 431 oversized headers), kr_readtimeout default 30000ms, krstaticpath/krstaticfile.
v8.50 maturity: build-cache SHA-256 key (cc version/flags/mode/OS-arch) + per-user ~/.cache/kshana; string length cache (s[i]/ord/slice/|s| no longer O(n^2)); WS deflate inflated cap kw_maxmsg.
v8.50: pure-KSHANA stdlib khkdf (HKDF RFC 5869
extract+expand, HMAC-SHA-256/SHA-512 over byte arrays,
kjwt/kotp machinery reused; khkdf/khkdfx/khkdf512,
khkdfextract(x)/khkdfexpand(x), khkdfstr/khkdfhex(512),
khkdfhashlen/khkdfmaxlen/khkdfvalidalgo; empty salt =
HashLen zero bytes, empty info allowed, len
1..255*HashLen = 8160/16320, SHA1 not offered, programmer
errors throw "khkdf: ..."; no entropy added, no work
factor — ikm must already be strong, passwords via kpass).
v8.49: CSPRNG builtin. csprng(n):ai / csprnghex(n):s /
csprngb64(n):s, n 1..1048576, draw from the OS secure
source only: getrandom(2) on Linux/Android (/dev/urandom
fallback if the syscall is unavailable), getentropy on
macOS/BSD, /dev/urandom on other POSIX, BCryptGenRandom
on Windows (bcrypt.dll via runtime load, system-preferred
RNG), WASI random_get. Invalid n or an unavailable source
is error-as-value ([]/"" + fe()); there is NO weak fallback
(rnd/time/xorshift are never substituted). hush(true)
suppresses ([]/"" + fe()). The JS playground interpreter
reports them unsupported; the WASM build uses random_get.
Stdlib secret helpers: kpassnewsalt/kpasshashnew,
kotpnewsecret/kotpnewsecretx, kjwtnewsecret (throw if the
CSPRNG is unavailable). This closes the "no CSPRNG builtin"
limitation carried by kjwt/kotp/kpass.
v8.48: pure-KSHANA stdlib kpass (PBKDF2-HMAC-SHA256
password hashing, RFC 8018: kjwt byte-array SHA-256/HMAC
machinery reused, HMAC-midstate + byte-XOR-table fast
iteration; PHC-style $pbkdf2-sha256$i=<iters>$<salt-b64>$
<hash-b64> records, standard base64 no padding canonical,
5,000,000-iteration DoS cap on verify; constant-time
verify never throws, parse/needs-rehash, calibration
helpers; salt caller-supplied, no CSPRNG builtin;
pure-KSHANA speed below OWASP native guidance, calibrate).
v8.47: pure-KSHANA stdlib kotp (HOTP RFC 4226 + TOTP
RFC 6238: SHA-1/SHA-256/SHA-512 in KSHANA over byte arrays,
SHA-512 as hi/lo 32-bit pairs, SHA-256 reused from kjwt;
base32 secrets normalized, digits 6/8, period config,
windowed verify that never throws, matched step/counter
for replay protection/resync, otpauth:// URLs,
caller-supplied now; no secret generation, no CSPRNG).
v8.46: pure-KSHANA stdlib kjwt (JWT HS256 sign/verify:
SHA-256+HMAC implemented in KSHANA over byte arrays — the
sha256() builtin cannot do HMAC because strings are
NUL-truncated and HMAC feeds raw digest/pad bytes back into
the hash; strict base64url, alg pinned to HS256, constant-time
signature compare, exp/nbf/iat vs caller-supplied now+leeway,
error-as-value Kjwt, unverified kjwtpeek).
v8.45: pure-KSHANA stdlib kcron (cron parser + next-run:
5/6 fields, lists/ranges/steps, month/dow names, @shortcuts,
Vixie dom/dow rule, caller-supplied epoch + fixed offset).
v8.44: TLS ALPN + HTTPS HTTP/2 server: opt-in runtime builtins
tlslistenh2/tlsconnecth2/tlsconnecth2i/tlsalpn (server select
callback prefers h2 over http/1.1, no overlap = NOACK fallback;
client verify-by-default, explicit insecure variant; plain
tlslisten/tlsconnect stay ALPN-free) and kweb krservetlsh2 /
krservetlsh2fd / krservetlsh2conn / krservetlsh2pool dispatching
per connection on the negotiated protocol, kralpn() in handlers.
v8.43: HTTP/2 server (h2c prior-knowledge) on the kweb router:
krserveh2/krserveh2fd/krserveh2conn/krserveh2pool, pure KSHANA
HPACK decode (static+dynamic table, Huffman), multiplexed streams,
flow control, CONTINUATION, trailers, PING/GOAWAY/RST,
100-continue, header validation, kr_maxbody cap. Cleartext only.
v8.42: HTTP/2 client builtins h2get/h2post/h2req/h2ver/h2last
(curl --http2, strict negotiation; HTTP/1.1 fallback is error-as-
value naming the real version).
v8.41: pure-KSHANA stdlib kmsgpack (MessagePack encode/decode
over byte arrays; KMsg tree; uint64>int64max and non-string map
keys are error-as-value).
v8.40: ORM exact round-trip completion — `kqrunm` exact-value
query-builder rows, generated SQL double-quotes identifiers
(keyword table/column names work).
v8.39: LSP file-URI canonicalization in both servers (RFC 3986
percent-encoding/decoding, localhost authority, Windows drive
colon, invalid % kept literal, remote/UNC authority unsupported).
v8.38: pure-KSHANA stdlib kret (retry + circuit breaker).
v8.37: pure-KSHANA stdlib krate (token bucket).
v8.36: pure-KSHANA stdlib kuf (union-find).
v8.35: pure-KSHANA stdlib kheap (priority queue).
v8.34: pure-KSHANA stdlib kbloom (Bloom filter).
v8.33: pure-KSHANA stdlib klru (LRU cache).
v8.32: pure-KSHANA stdlib ktrie (prefix trie).
v8.31: pure-KSHANA stdlib kexpr (expression evaluator).
v8.30: pure-KSHANA stdlib kgraph (graph algorithms).
v8.29: pure-KSHANA stdlib kvec (vector math).
v8.28: pure-KSHANA stdlib kmatrix (matrices).
v8.27: pure-KSHANA stdlib kqueue (deque/ring).
v8.26: pure-KSHANA stdlib kcase (case conversion).
v8.25: pure-KSHANA stdlib krand (seeded PRNG).
v8.24: pure-KSHANA stdlib kpath (path helpers).
v8.23: pure-KSHANA stdlib kprog (progress/sparkline).
v8.22: pure-KSHANA stdlib kcolor (ANSI colors).
v8.21: pure-KSHANA stdlib kvalid (validators).
v8.20: pure-KSHANA stdlib kcrc (checksums).
v8.19: pure-KSHANA stdlib kbase (base32/base58).
v8.18: pure-KSHANA stdlib ktmpl (HTML template).
v8.17: pure-KSHANA stdlib kfmt (number formatting).
v8.16: pure-KSHANA stdlib ktable (tables).
v8.15: pure-KSHANA stdlib kglob (glob matching).
v8.14: pure-KSHANA stdlib kdiff (line diff).
v8.13: pure-KSHANA stdlib ksemver (semantic versions).
v8.12: pure-KSHANA stdlib kurl (URL handling).
v8.11: pure-KSHANA stdlib ktime (durations/backoff).
v8.10: pure-KSHANA stdlib kenv (.env config).
v8.9: pure-KSHANA stdlib kstats (statistics).
v8.8: pure-KSHANA stdlib kds (set/heap/LRU).
v8.7: pure-KSHANA stdlib kcli (CLI parsing) + klog (leveled
logging).
v8.6: kbpowmod Montgomery reduction (gcd(m,1e9)=1), division
fallback otherwise; results identical.
v8.5: playground subset expansion (crypto/unicode/assert/
JSON handles/memstat stubs in the JS Run interpreter;
canonical 28_crypto matches native output byte-identically).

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
| `h2get(url):s` | HTTP/2 GET (`curl --http2`); body ONLY if HTTP/2 negotiated, else `""` + `fe()` |
| `h2post(url,body):s` | HTTP/2 JSON POST, strict like `h2get` |
| `h2req(method,url,body,headers:as):s` | generic HTTP/2 request, strict like `h2get` |
| `h2ver(url):s` | probe negotiated version `"2"`/`"1.1"`/`"1.0"`; `""` + `fe()` on failure |
| `h2last():s` | version of last `h2*` request on this thread; `""` if none/failed |

HTTP/2 client (v8.42): https negotiates via ALPN, http via h2c
Upgrade (curl `--http2` semantics; no prior-knowledge h2c).
HTTP/2 server (v8.43, `stdlib/kweb.ksh`): h2c prior-knowledge —
`krserveh2(port,maxconn)` / `krserveh2fd(srv,maxconn)` /
`krserveh2conn(cli,budget)` / `krserveh2pool(port,maxconn,workers)`
dispatch through the same router as HTTP/1.1. HTTPS HTTP/2
(v8.44): `krservetlsh2(port,cert,key,maxconn)` /
`krservetlsh2fd(srv,maxconn)` / `krservetlsh2conn(cli,budget)` /
`krservetlsh2pool(port,cert,key,maxconn,workers)` bind via
`tlslistenh2` (ALPN: h2 preferred, http/1.1 second, no/unknown
ALPN falls back to HTTP/1.1 instead of failing the handshake)
and dispatch per connection on `tlsalpn(cli)`; handlers read the
negotiated protocol with `kralpn()` ("h2"/"h2c"/"http/1.1"/"").
Client side: `tlsconnecth2(host,port)` offers h2+http/1.1 with
CA+hostname verification (default, like `tlsconnect`),
`tlsconnecth2i` is the explicit insecure opt-out, `tlsalpn(h):s`
returns the negotiated protocol. ALPN is opt-in: plain
`tlslisten`/`tlsconnect` offer/select nothing, so `krservetls`
(HTTP/1.1) and `kwservetls` (wss) never negotiate h2. HPACK decode covers
the static and dynamic tables, Huffman strings and table-size
updates; streams multiplex with DATA flow control in both
directions, CONTINUATION header blocks, trailers, PING ACK,
GOAWAY/RST_STREAM and `Expect: 100-continue` interim responses.
Uppercase or connection-specific header names, missing
`:method`/`:path` and content-length mismatches are RST_STREAM
PROTOCOL_ERROR; bodies over `kr_maxbody` get 413. No server
push, no h2c Upgrade; request
bodies are text and `krstream` responses are collected before
sending. Negotiation is strict — a server that falls back to
HTTP/1.1/1.0 makes `h2get/h2post/h2req` return `""` with
`fe() == "http/2 not negotiated: server used HTTP/1.1 (use
hget/hpost/hreq for HTTP/1.1 fallback)"` and `h2last() == "1.1"`;
HTTP/1.1 is never silently reported as HTTP/2. `h2ver` is the
non-strict probe (returns the actual version, `fe()==""`).
Requires curl built with HTTP/2 support (nghttp2); otherwise every
`h2*` call fails with `fe()` naming that possibility. Same 30s
timeout, redirect following and http/https proto allowlist as
`hget`. `hush(true)` makes `h2post/h2req` no-ops (like
`hpost/hreq`); `h2get/h2ver` are reads.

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

## 9. v6.0 additions — methods, try/catch, concurrency, packages, REPL

All of these are implemented identically in both compilers (the KSHANA
self-hosted compiler in `self/` and the Python seed in `bootstrap/`); the
bootstrap fixpoint (byte-identical emitted C) still holds.

### Struct methods

```kshana
%Point{x:i,y:i}
$Point.dist2():i{^self.x*self.x+self.y*self.y}
$Point.scale(k:i):Point{^Point{self.x*k,self.y*k}}
p:=Point{3,4}
!p.dist2(),p.scale(2),Point{1,2}.dist2()
```

A method is a top-level `$Struct.name(params)` definition with an implicit
`self:Struct` first parameter; `p.name(args)` calls it with `p` as `self`.
Methods are value-semantics like structs (no mutation of `self` in place —
return a new struct). There is **no inheritance** (no classes/vtables);
composition (a struct field of another struct type, plus methods on each)
is the intended pattern. A method on an undefined struct, or a call to an
undefined method, is a compile-time error (E203 with a define-it hint).

### Error handling: `??{ }:{ }`, `thr`, `ex`

```kshana
??{thr("boom")}:{!ex()}
x:=10;??{x/=0}:{!ex()};!x        # division by zero is catchable (R103)
```

`??{ body }:{ handler }` runs `body`; a runtime error inside it (index out
of bounds R101, division/modulo by zero R103, or `thr("msg")` R199) jumps
to `handler` instead of exiting, and `ex()` returns the error message.
The handler is optional (`??{ body }` swallows the error). `break`/
`continue`/`return` inside a `??` block correctly unwind the handler stack.
Uncaught runtime errors print one JSON line to stderr:
`{"ok":false,"error":{"code":"R101","severity":"error","message":...,
"line":N,"stack":[...]}}` and exit 1. The `stack` array
(`["main:1","f:1","g:2"]`) is populated in `--debug` builds and in
programs that use `??`/`thr`; it is empty otherwise, because always-on
call tracking measured ~10x slower on deep recursion (fib(35) 24ms ->
~300ms), so tracking is compiled in only where it is used. There is no
result/option type in v6; error-as-value builtins (`fe()`) plus `??`
cover the agent repair loop.

### Concurrency: `spn` / `join` (pthreads)

```kshana
$sq(n:i):i{slp(50);^n*n}
a:=spn(sq,7);b:=spn(sq,8)
!join(a),join(b)          # 49 64, computed in parallel
```

`spn(f, arg:i):i` starts `$f(i):i` on a real pthread and returns a handle
(-1 on failure, `fe()` set); `join(handle):i` waits and returns the
result (invalid handle -> 0 + `fe()`). At most 256 live threads. Only
`(int)->int` functions can be spawned in v6. The arena allocator is
mutex-protected, but shared mutable globals/arrays are **not**
synchronized by themselves — use the v6.1 locks/channels (section 10);
racing on shared state without them is undefined.
`nproc():i` returns the online CPU count, `slp(ms)` sleeps.

### Standard library additions

| Builtin | Meaning |
|---|---|
| `sin cos tan asin acos atan log log10 exp sinh cosh tanh` | libm math, `(number):f` |
| `atan2(y,x) hypot(x,y)` | two-arg libm math `:f` |
| `sgn(x):i` | -1 / 0 / 1 |
| `clamp(x,lo,hi)` | clamp; int if all int, else float; bounds auto-swapped |
| `a**b` | power operator, right-associative, binds tighter than `*` (`-2**2` = -4) |
| `padl(s,w,c) padr(s,w,c)` | pad to width `w` with first char of `c` (space if `""`) |
| `rpt(s,n)` | repeat string `n` times (`n<=0` -> `""`) |
| `rvs(s)` | reverse (bytes) |
| `cnt(s,sub):i` | non-overlapping occurrences (`sub==""` -> 0) |
| `cap(s) ttl(s)` | capitalize first letter / title-case words (ASCII) |
| `fsz(path):i` | file size, -1 + `fe()` on error |
| `fmtm(path):i` | file mtime (epoch seconds), -1 + `fe()` |
| `apth(path):s` | absolute path (realpath if it exists, else cwd-joined) |
| `home() tmpd() exe()` | `$HOME`, `$TMPDIR` or `/tmp`, argv[0] |
| `hgeth(url,headers:as)` | GET with `-H` headers, e.g. `["Authorization: Bearer x"]` |
| `hposth(url,body,headers:as)` | POST with headers (no implicit JSON content-type) |
| `hhead(url):s` | response headers only (`curl -I`) |
| `sha256(s) md5(s)` | hex digest, own C implementation (no OpenSSL) |
| `b64e(s) b64d(s)` | base64 encode/decode; invalid decode -> `""` + `fe()` |
| `hex(s) unhex(s)` | hex encode/decode; invalid -> `""` + `fe()` |
| `uuid():s` | RFC-4122 v4-shaped UUID from the PRNG (deterministic after `seed()`, not cryptographic) |
| `thr(s)` / `ex():s` | throw / last caught error message |
| `spn(f,arg) join(h) nproc() slp(ms)` | threads (above) |
| `rln():s` | read one stdin line, unbuffered (`fe()=="eof"` at EOF; do not mix with `rd()`) |
| `rdb(n):s` | read exactly n bytes from stdin (v6.3; `fe()=="eof"` if short; LSP framing primitive) |
| `tty():b` | stdin is a terminal |
| `out(s)` | print without newline + flush (prompts) |

All new names are reserved like the older builtins.

### REPL

`kshana repl` is a line-by-line interactive session. State is the
accumulated declarations (`$fn`, `%Struct`, `&"import"`) plus statements;
each entry recompiles and reruns the whole session (the binary cache keeps
this fast) and only the new stdout suffix is shown. Bare expressions are
printed (`x*2` -> `10`); multi-line entries continue while braces are
unbalanced; `:q` quits, `:reset` clears, `:help` explains. An entry that
fails to compile or exits non-zero is **not** committed, so the session
survives errors. Known limit of the rerun model: side effects of earlier
entries (file writes, `sys`) repeat on each new entry.

### Package manager (first version)

```bash
kshana install user/repo        # git clone --depth 1 into ~/.kshana/packages/repo
kshana install https://github.com/user/repo.git
kshana install ./local/dir      # copy a local directory
kshana list                     # installed packages + entry file
kshana remove repo
```

```kshana
&"pkg:repo"              # entry: repo.ksh, else main.ksh/lib.ksh/index.ksh
&"pkg:repo/sub/mod.ksh"  # explicit file inside the package
```

No version resolution, lockfile, or dependency graph in v6 — a package is
a cloned directory and imports are still include-once splicing. Installing
over an existing package needs `--force`.

### Debugger: `--debug` trace, `debug`/`--break` interactive (v6.3)

`kshana run --debug file.ksh` (also `build --debug`, `emit-c --debug`)
compiles in a trace: every statement line and function entry prints
`DBG line N` / `DBG enter name (line N) depth D` to stderr, and runtime
errors carry the full `stack` array.

Since v6.3.0 the same `--debug` instrumentation also carries an
interactive debugger. `kshana debug file.ksh`, or
`kshana run --break <line|function> [--break ...] file.ksh`, stops at
program entry and then at breakpoints; commands are read from stdin
and the prompt/output go to stderr: `b <line|fn>`, `clear <line|fn>`,
`info`, `c` (continue), `s` (step into), `n` (next — steps over
calls; blocks are not a depth change), `p <var>`, `vars`, `bt`, `q`,
`help`. A `--debug` binary honours `KSHANA_DBG=1` and
`KSHANA_BREAK=12,fib` at runtime. Codegen registers a per-frame
variable table (params+locals; globals in the main frame), so `p`
prints real values for `i/f/b/s`, `<ai len=N>` for arrays/maps, and
`<Type>` for structs/interfaces/Results. Limits: debugger commands
share stdin with the program (EOF disables the debugger and the
program runs on), a line breakpoint fires per statement on that line,
and debugging is single-threaded. Interactive mode suppresses the
`DBG` trace unless `KSHANA_DEBUG=1` is also set.

### `--strict-canonical`

`check --strict-canonical` is `--canonical` plus: single-quoted strings,
`++`/`--` (use `+=1`), `->` return types (use `:type`), and `_` in number
literals are all rejected (E104). Plain `--canonical` still allows those.

### Formatter

`kshana fmt` now preserves comments: each comment is emitted on its own
line before the next top-level statement (trailing comments become
standalone lines; `//` and `※` normalize to `#`). Only comments from the
main file are kept — comments inside imported modules are dropped when
imports are inlined. Formatting is idempotent and the output passes
`check --canonical` (verified over the whole test corpus).

### Token efficiency (measured)

`bench/token_compare.py` gained a v6 program (`??` + `**` + `sha256`):
KSHANA 42 chars / ~30 approx-BPE vs Python 130 chars / ~54 (0.56x tokens,
0.32x chars; approximate-BPE estimate, not a tiktoken count). The `**`
operator alone is 40% fewer characters than `pow(a,b)` form on
`x:=pow(a,b)+pow(c,2)` (20 -> 12 chars).

## 10. v6.1 additions — nested arrays, maps, locks/channels

All of these are implemented identically in both compilers; the bootstrap
fixpoint (byte-identical emitted C) still holds.

### Nested arrays and maps (recursive composite types)

Type spelling is recursive: `a<elem>` is an array, `m<value>` is a
string-key map. `ai`, `aai`, `aas`, `aaPoint`, `ami`, `mi`, `ms`, `mai`,
`mPoint`, `mmi` are all valid; struct fields, parameters and return types
accept them too. Literals nest (`[[1,2],[3]]`, `{"a":[1,2]}`), and an
empty literal takes the annotated type (`e:aai:=[]`, `m:mi:={}`); without
an annotation or a later push/assign its type cannot be inferred (E203).
Literal elements adapt to the expected composite type (`g:aaf:=[[1]]`
promotes int to float inside); non-literal composite assignment is strict
(no `aai` where `aaf` is expected), because the C layout differs.

Arrays and maps are reference types. Index, assign, augmented assign,
push (`a<<v`, `a[0]<<v`, `p.tags<<v`, `m["k"]<<v`), length `|a|`/`|m|`,
for-each, print, equality, slice (arrays/strings only, not maps),
`pop`/`rev`/`idx`/`map`/`flt`/`red` all compose one level down.
Write-through chains work through struct copies and possibly-empty inner
containers: `a[0].x:=v`, `a[0]["k"]:=v`, `m["k"][0]:=v` create/set back as
needed. `+` concatenates arrays and merges maps (right side wins);
`==`/`!=` are deep for arrays and key-based (order-insensitive) for maps.
`sort`/`sum` remain primitive-array only.

Maps: keys are strings only. Iteration (`@k:m{}`) and printing follow
insertion order; deleting and re-inserting a key moves it to the end.
`mhas(m,k):b`, `mdel(m,k):b`, `mkeys(m):as`, `mget(m,k,default)` (returns
`default` when absent). Direct index of a missing key is runtime error
**R104** (`map key not found: <key>`), catchable with `??{ }:{ }`.
Out-of-bounds array index remains **R101** at every nesting level.

### Locks

`lk:=lnew():i` allocates a lock (max 256; failure returns -1 with `fe()`
set). `lock(lk)` / `unlock(lk)` block/release; `ltry(lk):b` is
non-blocking (false + `fe()` when held or the handle is invalid). Locks
are `PTHREAD_MUTEX_ERRORCHECK` mutexes: locking a lock the same thread
already holds, or unlocking a lock not held by this thread, is runtime
error **R106** (catchable) instead of a silent deadlock. An invalid
handle to `lock`/`unlock` is **R105**. Honest limit: taking two locks in
opposite orders in two threads can still deadlock — always acquire locks
in one global order, or use `ltry`.

### Channels

`ch:=chnew(cap):i` creates an int channel (max 256; `cap` 0..1000000,
else **R105**; failure to allocate returns -1 with `fe()`). `cap>0` is a
bounded buffer, `cap==0` is rendezvous (send blocks until a receiver
takes the value). `chsend(ch,v)` / `chrecv(ch):i` block.
`chsendt(ch,v,ms):b` and `chrecvt(ch,ms):ai` time out after `ms`
milliseconds, returning `false` / `[0,0]` with `fe()` set (success is
`true` / `[1,value]`). `chclose(ch)` wakes everyone: blocked and future
senders get **R107** (timed send returns false), receivers drain buffered
values first and then get R107 (timed receive returns `[0,0]`). Invalid
handles are R105 (timed variants also raise R105 for a bad handle; only
timeout/closed are reported by value). Channels carry ints only,
matching `spn`'s `(int)->int` model.

Try/catch state, `ex()`, `fe()`, RNG state and the call stack are
per-thread, so `??{ }:{ }` and error-as-value work inside spawned
threads.

## 11. v6.2 additions — embedding, interfaces, Result, stack trace, packages

All of these are implemented identically in both compilers; the bootstrap
fixpoint (byte-identical emitted C) still holds. Demo:
`examples/v62.ksh`; tests: `tests-symbol/36_embedding_interfaces.ksh`,
`37_result_trace.ksh`, `run_v62_tests.py`.

### Struct embedding (composition)

`%Dog{+Animal,breed:s}` embeds Animal: its fields are flattened in
declaration order (`Dog{"rex",4,"lab"}`), field access is promoted
(`d.name`), and methods are promoted (`d.speak()` uses Animal's unless
Dog defines its own — own method wins). If two embedded structs promote
the same method, calling it is a compile error (ambiguous promotion);
define the method on the outer struct to resolve it. A duplicate field
name after flattening is a compile error, as is an embedding cycle.
Where an Animal is expected (assignment, parameter, return, struct/array/
map element), a Dog converts implicitly by copying the embedded fields.
`d.Animal` reads the embedded part as an Animal value; `d.Animal:=a`
writes it back field by field. Embedding is composition, not
inheritance: there are no vtables and no subtype polymorphism beyond
interfaces. Literal widening uses the common type: `[dog,cat]` where both
embed Animal is `aAnimal`.

### Interfaces

`%%Shape{area():i,name():s}` declares an interface: a method set.
Parameters may be `name:type` or bare `type`; an omitted return type is
void. An interface may embed other interfaces (`%%Sized{+Shape,
perimeter():i}`), flattening their methods; conflicting signatures for
the same method are a compile error, as is an embedding cycle.
`%Rect:Shape,Drawable{...}` declares that Rect implements those
interfaces; the compiler verifies the full method set at compile time
and lists missing or signature-mismatched methods. Signature match is
exact types (int does not satisfy float), so annotate interface methods
and their implementations. Defining a method on an interface, or giving
an interface fields, is a compile error.

A concrete struct value boxes into an interface value wherever the
interface type is expected (assignment, parameter, return, array/map
element, push, index-assign, field-assign). Interface types compose
recursively: `aShape`, `mShape`, `rShape`. `[rect,circle]` widens to
`aShape` by common interface. Method calls dispatch through a generated
switch on a tag (struct-definition order among satisfying structs).
Printing an interface value prints the concrete value; the default
(empty) interface value prints `nil`, and calling a method on it is
runtime error **R109** (catchable). Equality compares tag then concrete
value; `shape==Rect{3,4}` boxes the right side. There is no conversion
between two different interface types.

### Result type

`r<elem>` is recursive like arrays/maps: `ri`, `rs`, `rf`, `rb`,
`rPoint`, `rai`, `rri`. `ok(v)` constructs a success; `bad("msg")`
constructs a failure and needs an expected-type context (annotation
`x:ri:=bad("msg")`, return type, parameter, array/map element) because
the payload type cannot be inferred from the message. Read-only fields
`.ok` (bool), `.val` (payload), `.err` (string) are nil-safe: on the
default nil result they read `false` / payload default / `"nil result"`.
Methods: `.orelse(d)` unwraps or returns `d`; `.map(f)` applies
`f: T -> U` to a success payload; `.then(f)` applies `f: T -> rU` and
flattens; `.must()` unwraps or throws runtime error **R108** with the
error message (catchable with `??{ }:{ }`). `f` is a `$function` name,
like `map`/`flt`. Printing is `ok(3)` / `bad("msg")` / `bad("nil")`.
Equality is same-type only (`r==ok(3)`, `e==bad("msg")` work). Results
are reference types like arrays/maps; the default value is a nil result.
`ok`, `bad` and `trace` are reserved builtin names.

### Always-on stack trace

Every runtime error carries a stack trace, with no `--debug` or `??`
required: the JSON error always includes `"stack":["main:1","outer:3",
"inner:1"]` (outermost first; the line is the function's definition
line, main is `main:1`), and the `trace()` builtin returns the last
caught error's stack as `"main:1 > outer:3 > inner:1"` (or the current
stack if no error has been caught). Implementation: generated code
keeps frame pointers (`-fno-omit-frame-pointer`), user functions are
`noinline`, and sibling-call optimization is off
(`-fno-optimize-sibling-calls`), so the runtime can walk the
frame-pointer chain at error time and map return addresses to functions
through an emitted table. There is zero per-call instrumentation.
Measured fib(35): 75ms always-on vs 24ms with no trace support vs 156ms
for the previous per-call tracking. Runtime and generated-helper frames
are skipped; deep tail recursion is not optimized and can overflow the
C stack. `--debug` still adds per-line/function-entry tracing.

### Package manager: versions, lockfile, registry index

Install spec: `user/repo[@constraint][#branch]`, git URL, local
directory, or a bare name resolved through the registry index.
Constraints are semver: exact `1.2.3`, caret `^1.2.3` (with 0.x
semantics), tilde `~1.2`, comparisons `>=1.0.0,<2.0.0` (comma = AND),
wildcards `1.2.x`, `*`. For git sources the highest satisfying semver
tag is cloned (`git ls-remote --tags`, `v` prefix optional); `#branch`
pins a branch head. A plain local directory is copied and its
`kshana.json` version verified against the constraint; a local git
repository with a constraint/branch is cloned at the resolved ref.

Manifest `./kshana.json`: `{"name","version","entry","dependencies":
{name: spec}}`. `kshana install` with no spec installs the manifest
dependencies transitively (each package's own `kshana.json`
dependencies; constraints accumulate, conflicts are errors) and writes
the lockfile. `kshana install <spec> --save` (or any direct install when
a manifest exists) records the dependency in the manifest and lockfile.
Lockfile `./kshana.lock`: `{"version":1,"packages":{name:{"source",
"version","ref","commit","constraint"}}}`; `kshana install --locked`
reproduces the exact ref and commit. Each installed package keeps
`.kshana-meta.json` (source/version/ref/commit/constraint) in
`~/.kshana/packages/<name>`.

Registry index `kshana-index.json`:
`{"packages":{name:{"source":"user/repo","versions":["1.0.0",...]}}}`,
or versions as an object `{"1.0.0":{"ref":"release-1"}}` for custom
tags. Lookup order: `--index <path>`, `$KSHANA_INDEX`,
`./kshana-index.json`, `~/.kshana/index.json`. Index versions are also
the offline fallback when `git ls-remote` fails. `kshana list` prints
`name<TAB>version<TAB>entry`; `kshana update [name]` re-resolves under
the manifest/meta constraint (branch pins fetch the latest head) and
rewrites the lockfile; `kshana remove <name>` deletes the package and
its manifest/lockfile entries. There is no hosted registry service yet.
Note: the self-hosted binary rewrites manifests preserving
name/version/entry/dependencies only.

## 12. v6.3 additions — LSP server, interactive debugger, platforms

### LSP: `kshana lsp`

Stdio JSON-RPC language server (both compilers). Capabilities:
full-document sync (`didOpen`/`didChange`/`didSave`/`didClose`),
`publishDiagnostics` from the real parser+analyzer with imports
expanded (severity 1 errors with stable codes and hints, severity 2
warnings), hover (all 147 builtins documented; document symbols with
signatures), completion (builtins with snippet inserts,
keywords/types, sigil snippets, document symbols), document symbols
(functions/methods/structs/interfaces/variables), and formatting
(canonical form of the document itself; imports are not inlined,
unlike `kshana fmt`). Unknown requests get JSON-RPC error -32601;
`shutdown`+`exit` follow the protocol. Positions are byte offsets
(canonical KSHANA is ASCII; multi-byte UTF-8 counts bytes). The VS
Code extension (`vscode-kshana/`) is a dependency-free LSP client;
point `kshana.serverPath` at the binary if `kshana` is not on PATH.

### Platforms

Generated C carries Windows guards (`_WIN32`): no `sys/wait.h`/
`regex.h` (regex builtins return an error value via `fe()`),
one-argument `mkdir`, `_fullpath` for `apth`, `localtime` fallback,
`NUMBER_OF_PROCESSORS` for `nproc`, `USERPROFILE`/`TEMP` fallbacks
for `home()`/`tmpd()`, and `system()` exit codes taken directly.
The CLI appends `.exe` to build/run/cache binaries when
`OS=Windows_NT`. Feature-test macros (`_XOPEN_SOURCE 700`,
`_DEFAULT_SOURCE`, `_DARWIN_C_SOURCE` on Apple) keep clang from
erroring on implicit declarations such as `realpath`; POSIX
`getline` was replaced by a portable `fgets` loop. Status is honest:
Linux gcc/clang tested; macOS untested (audit only, no Mac);
Windows mingw-w64 untested (no toolchain available to cross-compile;
`.exe` naming simulated on Linux), needs winpthreads, and the CLI's
POSIX shell quoting means MSYS2/Git Bash rather than native cmd;
MSVC is unsupported (GNU statement expressions in generated C).

## 13. v6.4 / v6.5 additions — hardening, playground, runtime-in-KSHANA

v6.4.0 changed no syntax. It capped nesting depth at 1000 (error
E105; also for int literals above int64 max and non-finite float
literals), made invalid UTF-8/NUL source a clean E100 in both
compilers, restricted HTTP builtins to http/https, and validated
package names/URLs/refs and `pkg:` import containment
(`docs/SECURITY.md`).

v6.5.0 also changes no syntax. It adds importable stdlib modules
written in KSHANA itself — `stdlib/kjson.ksh` (JSON parser/serializer
returning a `KJson{kind,num,str,arr,obj}` value tree; kind -1 error,
0 null, 1 bool, 2 number, 3 string, 4 array, 5 object;
`kjparse/kjvalid/kjget/kjstr/kjnum/kjkeys/kjstringify/kjesc` plus
methods) and `stdlib/kstr.ksh` (`kslev/ksslug/kswords/kswrap/
kscenter/kstrunc/ksrevwords`) — and grows the browser playground
subset interpreter to most of the language. Semantics, costs and the
C/KSHANA runtime boundary: `docs/RUNTIME-KSHANA.md` and
`playground/README.md`.

## 14. v6.6 additions — fast mode, int-key maps, string channels, hush

- `--fast` (build/run/emit-c): generated C drops `KS_NOINLINE` and the
  build drops `-fno-omit-frame-pointer -fno-optimize-sibling-calls`.
  Measured fib(35): 73 ms default (exact frame-walk traces), 44 ms
  sibling-calls-only, 24 ms `--fast`. Traces under `--fast` are
  approximate; tail recursion is constant-stack. The binary/runtime
  cache keys include the mode.
- Int-key maps `n<value>` (`ni/ns/nf/nb/nai/nPoint`, recursive like
  `m<value>`): literal `{1:"a"}` infers `ns`, `{}` still needs an
  annotation (`m:ni:={}`), indexing/assignment/`mhas/mdel/mget` take
  int keys, `@k:m` iterates int keys in insertion order, `mkeys`
  returns `ai`, printing is `{1: "a"}`. Mixed string/int keys in one
  literal, or a key of the wrong kind, is a compile-time type error.
- String channels: `chnews(cap)`, `chsends`, `chrecvs`,
  `chsendts(ch,s,ms):b`, `chrecvts(ch,ms):as` (`["1",value]` or
  `["0",""]` on timeout/closed). Same bounded/rendezvous/close
  semantics as int channels; using the wrong kind of operation is
  runtime error `R111` (catchable). `chclose` works for both.
- `hush(b):b` dry-run mode: while on, `!`/`out`/`err` produce no
  output (arguments still evaluate) and `fw/fa/sys/sh/shc/hpost/
  hposth/mkd/rm/cp/mv/slp` are no-ops returning success values.
  Returns the previous state. The REPL replays prior entries under
  `hush(true)` (plus `seed(12345)`), so session side effects do not
  repeat; only the new entry runs for real.
- Stack guard: on POSIX, SIGSEGV/SIGBUS is caught on an alternate
  signal stack and reported as structured `R110` JSON with exit 1
  (deep recursion no longer segfaults). Windows keeps OS defaults.
- LSP: `textDocumentSync: 2` (incremental ranged edits; full-text
  changes still accepted) and `textDocument/definition` for
  document-local functions/methods/structs/interfaces/variables.
- String runtime: one-pass `sp`, first-byte-scan `cnt`, non-zeroed
  arena buffers where fully overwritten, manual `ts(int)`. The
  string benchmark goes 89 ms -> ~51 ms (1.31x CPython, was 0.74x).

## 15. v6.7 additions — sockets, futures, UTF-8, generics, LSP rename

- TCP sockets (POSIX; Windows stubs return -1): `tcplisten(port):i`
  binds/listens (port 0 = ephemeral; `tcpport(fd):i` reads the bound
  port), `tcpaccept(srv):i` blocks, `tcpacceptt(srv,ms):i` times out
  with `tcperr()=="timeout"`, `tcpconnect(host,port):i` resolves via
  getaddrinfo, `tcpsend(fd,data):i` sends all bytes, `tcprecv(fd,max):s`
  returns up to `max` bytes (`""` on close/error, `tcperr()=="closed"`
  for orderly close), `tcpclose(fd):b`, `tcperr():s` last socket error
  (`""` when ok; also mirrored into `fe()`). Error-as-value throughout:
  -1/`""`/`false`, never throws. Text semantics: NUL bytes truncate
  like every KSHANA string. Under `hush(true)` no socket is opened
  (-1 + `tcperr()`), `tcpsend` reports the full length. SIGPIPE is
  ignored once a listener is created. Example:
  `examples/webserver.ksh` (HTTP/1.1, `Connection: close`).
- Futures: `ui` is the future-of-int type (`aui` = array of futures).
  `fut(f,arg):ui` runs `$f(i):i` on a thread (the `spn` slot pool,
  max 256 live). `await(f):i` joins and consumes the future (a second
  await, or an invalid future, returns 0 with `fe()` set).
  `awaitt(f,ms):ai` polls and returns `[1,value]` or `[0,0]` on
  timeout (does not consume on timeout). `futdone(f):b` peeks without
  consuming (false after consumption). `futall(fs:aui):ai` awaits in
  order; `futrace(fs:aui):i` awaits the first to finish, the others
  keep running and stay awaitable. Under `hush(true)`, `fut` returns
  the invalid future -1.
- UTF-8: strings remain byte strings; `ulen(s):i` counts codepoints,
  `uat(s,i):s`/`ucode(s,i):i` index by codepoint (negative from the
  end; `""`/`-1` out of range), `uchr(cp):s` encodes one codepoint
  (`""` for invalid/surrogate/out-of-range), `uslice(s,lo,hi):s`
  slices by codepoint with clamping, `uvalid(s):b` is strict UTF-8
  validity (overlong forms and surrogates rejected). Invalid bytes
  decode as a single U+FFFD step so the other builtins never crash.
- Generics v1: `$name<T,U>(params):ret{body}` where type parameters
  are single Capital letters and may appear as `T`, `aT`, `mT`, `rT`,
  `uT`, ... in parameter/return/local annotations. Templates are
  monomorphized before analysis: each call site's type set produces
  one clone (`id__i`, `first__as`, `id__Point`), appended in discovery
  order, identically in both compilers (fixpoint intact). Type
  arguments are inferred syntactically from the arguments: literals,
  array/map literals, annotated variables/parameters, variables with
  a syntactic initializer type (`p:=Point{3,4}`), struct literals,
  index/slice/length, annotated function returns, known-return
  builtins, and nested generic calls. Conflicting or uninferred type
  parameters are compile errors with an annotate-the-argument hint.
  Templates that are never instantiated are removed without being
  type-checked. `kshana fmt` prints the template form unchanged.
- LSP: `textDocument/references`, `textDocument/prepareRename` and
  `textDocument/rename` join definition/completion/hover/symbols/
  formatting. Document-local whole-word occurrences, skipping string
  literals and `#` comments; rename rejects builtin/keyword/invalid
  new names and renaming a builtin. Capabilities advertise
  `referencesProvider` and `renameProvider.prepareProvider`.
- Docs site: `scripts/build_docs.py` renders `docs/*.md` plus
  README/SPEC/DESIGN-AI to static HTML in `docs/site/` with an
  examples gallery page generated from `examples/*.ksh`.

## 16. v6.8 additions — generics complete, string futures, TLS, SQLite, test, prof

- Generics: type arguments also infer from expected-type context
  (annotated assignment/return/argument, struct fields, array/map
  literals, `+` operands); unresolved generic calls defer across
  expansion rounds before erroring. Generic methods
  `$Type.name<T>(...)` clone per receiver+type set; generic structs
  `%Box<T>{v:T}` instantiate as `Box__i` etc. from literals
  (`Box{42}`), annotations (`Box<s>`, `aBox<i>`), generic function
  params/returns (`$unwrap<T>(x:Box<T>):T`), with methods
  `$Box<T>.get():T` cloned per instantiation and generic methods on
  generic structs (`$Box<T>.pick<U>(v:U):U`). Bare `Box` is not a
  complete type. Monomorphization identical in both compilers.
- String futures: `us` future-of-string (`aus` arrays);
  `futs(f,arg):us` runs `$f(s):s` on a thread (256 slots),
  `awaits` consumes, `awaitts(f,ms):as` returns `["1",value]` or
  `["0",""]`, `futdone` accepts `ui`/`us`, `futsall`/`futsrace`
  join all/first. `hush(true)` starts no thread.
- `hreq(method,url,body,headers:as):s`: generic HTTP via curl;
  method validated, CR/LF in headers rejected.
- `h2get/h2post/h2req/h2ver/h2last` (v8.42): HTTP/2 client via
  `curl --http2`, strict negotiation (see HTTP table).
- TLS (POSIX; Windows stubs error): OpenSSL loaded via dlopen
  (libssl.so.3/.so/.1.1/.dylib), no link-time dependency, missing
  library is -1/`""`/`false` + `tlserr()` (mirrored to `fe()`).
  `tlslisten(port,cert_pem,key_pem):i`, `tlsaccept/tlsacceptt`,
  `tlsconnect`/`tlsconnectv` (default CA paths, peer + hostname
  verification — verify-by-default since v7.0), `tlsconnecti`
  (explicit insecure opt-out, self-signed dev servers only), `tlssend`,
  `tlsrecv`, `tlsclose`, `tlsport`, `tlserr`. 64 handle slots.
  `hush(true)` opens nothing.
- SQLite (POSIX; Windows stubs error): libsqlite3 via dlopen
  (libsqlite3.so.0/.so/.dylib). `sqlopen(path):i` (`":memory:"`),
  `sqlexec(db,sql):b`, `sqlquery(db,sql):as` (tab-joined text rows,
  NULL = ""), `sqlclose`, `sqlerr`. Parameter binding (v7.0):
  `sqlexecp(db,sql,params:as):b` / `sqlqueryp(db,sql,params:as):as`
  bind `?` placeholders as TEXT via `sqlite3_bind_text` — values are
  never spliced into SQL (injection-safe); placeholder/param count
  mismatch is `false`/`[]` + `sqlerr()`. 64 handle slots. `stdlib/kkv.ksh` is a pure-KSHANA
  file-backed KV store needing no library.
- `assert(cond):b` / `assertm(cond,msg):b`: false raises catchable
  `R112` with the message (`ex()`); no-op under `hush(true)`.
  `kshana test [file|dir]` discovers `*_test.ksh`/`test_*.ksh`
  recursively (skipping `.git`), runs each `$test_*()` in try/catch,
  prints `<path>: PASS/FAIL <test>` + `test: X passed, Y failed`,
  `--json` supported, exit 0 only if some passed and none failed.
  Files without `$test_*` run as-is (top-level asserts count once);
  top-level code runs once before the tests.
- Profiling: `kshana prof` / `--prof` wraps each function, reports
  `prof: <name> calls=<n> total_ms=<x>` (inclusive, sorted desc) to
  stderr at exit, `main` included; `exit()` may omit main total.
  `--coverage` reports statement-line coverage
  `coverage: hit/total lines (pct%)` + up to 50 uncovered lines
  (lines >99999 ignored; not branch coverage).

## 17. v6.9 additions — external-report fixes

- Bool values print as `true`/`false` everywhere (print, `ts`,
  arrays/maps, debugger); `sach`/`jhooth` remain accepted input
  literals (legacy syntax).
- Variables and parameters may shadow builtin names (`mv:=5`);
  call position `name(...)` still resolves to the builtin, and
  `$function` definitions may not reuse builtin names (E205).
- String `s += x` uses a capacity-doubling builder when `s`
  provably never aliases (no copy in/out, return, container store,
  non-read-only call argument, parameter, loop variable, or
  cross-function reference); otherwise copy semantics as before.
  Array backing buffers are malloc/realloc/free on growth; other
  allocations remain arena-freed at exit.
- `--check-overflow`: int `+`/`-`/`*` and `+=`/`-=`/`*=` raise
  catchable `R113` on overflow (default wraps, `-fwrapv`).
  `--release`: `--fast` plus unchecked indexing (negative index
  adjusts; out-of-bounds is undefined behaviour). Default bounds
  check is an inline unsigned comparison.
- `sorted(a)` returns a sorted copy (ai/af/as/ab); `sortcmp(a,cmp)`
  sorts ai/af/as in place with `$cmp(x,y):i` and returns `a`
  (`sort(a)` remains in-place void).
- `jparse(json):i` validates once and returns a handle (-1 + `fe()`
  on invalid), `jgeth(h,path):s` looks up, `jfree(h):b` releases.
  HTTP request bodies are passed to curl on stdin
  (`--data-binary @-`), not argv.
- W201 reports the declaration line (including loop variables);
  `_` is a discard variable that never warns; top-level loop
  counters do not trigger W205. Build/run temp files are always
  cleaned up (binary cache excluded).

## 18. v7.0 additions — multi-error, safe defaults, merge sort, bigint

- **Multi-error reporting**: the analyzer recovers at statement
  boundaries and reports up to 20 errors in one pass (deduplicated).
  Text output lists every error with its hint plus `(N errors)`;
  `--json-errors` emits `{"ok":false,"error":{...first...},
  "errors":[{...},...]}` (`error` kept for backward compatibility).
  LSP publishDiagnostics carries all of them. Parse errors and
  collect-phase errors (duplicate definitions, struct/interface
  problems) are still single. The two compilers may report different
  counts (the self-hosted analyzer also continues inside a statement);
  the first error is the same.
- **TLS verify by default (breaking)**: `tlsconnect` now verifies CA
  + hostname like `tlsconnectv` (kept as an alias). The old
  no-verify behaviour is `tlsconnecti` — explicit insecure opt-out.
- **SQLite parameter binding**: `sqlexecp`/`sqlqueryp` (section 16).
- **`sortcmp` is a stable merge sort**: O(N log N) comparator calls
  (was insertion sort). Equal elements keep their relative order.
- **Bigint stdlib**: `stdlib/kbig.ksh` (pure KSHANA, decimal-string
  representation, base-1e9 limbs): `kbadd/kbsub/kbmul/kbneg/kbabs/
  kbcmp/kbpow(a,n:i)/kbfact(n)/kbvalid`. (Division: v7.1.)
- **Playground** synced: bool prints `true`/`false`, `sorted`,
  `sortcmp`, generic function/struct syntax subset (type arguments
  parsed; the interpreter is dynamic).

## 19. v7.1 additions — stdlib expansion, self-compile speed

All additions are pure-KSHANA importable modules in `stdlib/`; no
syntax or builtin changes. Headers in each file are the API contract.

- **Bigint division**: `kbig` gains `kbdiv/kbmod/kbdivmod`
  (truncated, C-style signs, `a == kbdiv(a,b)*b + kbmod(a,b)`),
  `kbgcd`, `kbpowmod`. Division by zero throws.
- **Decimal/money** (`kdec`, on kbig): exact decimal strings;
  `kdadd/kdsub/kdmul` exact, `kddiv(a,b,scale)`/`kdround` half-up
  on magnitude, `kdmoney` Indian digit grouping.
- **Date/time** (`kdate`): epoch seconds + fixed tz offset minutes;
  ISO 8601 `ktparse` (validated), `ktformat/ktparts/ktadd/ktdiff/
  ktdiffdays/ktfmt`. No tz database/DST.
- **CSV/XML** (`kcsv`, `kxml`): RFC 4180 subset; XML subset with
  `%KXml` tree, entities/CDATA, no namespaces/DTD, non-reentrant
  parser cursor.
- **TOML/YAML subsets** (`kconf`): flat dotted-key `ms` maps;
  unsupported constructs (multiline strings, anchors, flow maps,
  `[[array-of-tables]]`) are documented and throw where detectable.
- **HTTP router** (`kweb`): interface handlers/middleware
  (`KHandler/KBefore/KAfter`), `:param`/`/*` patterns, query/header
  access via the `req` map, `krserve` socket server, `krhandle`
  pure dispatch. HTTP/1.1, Content-Length bodies, no TLS.
- **Query builder + ORM-lite** (`korm`): values always `?`-bound,
  identifiers validated and double-quoted; TEXT columns + integer
  `id`; `kqrunm` exact-value rows (v8.40).
- **Self-compile speed**: the self-hosted compiler validates source
  UTF-8 via the C `uvalid` builtin (identical strictness);
  `check self/cli.ksh` 1.85s -> 0.72s on the reference machine.
