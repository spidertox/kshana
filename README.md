<p align="center">
  <img src="logo.svg" alt="KSHANA logo" width="180">
</p>

<h1 align="center">KSHANA</h1>

<p align="center"><strong>A programming language designed exclusively for AI coding agents.</strong></p>

<p align="center">
  Symbol-dense ASCII syntax &middot; one spelling per construct &middot; structured JSON errors<br>
  static verifier before execution &middot; native speed (C &rarr; <code>gcc -O2</code>)
</p>

---

*Kshana* (क्षण) is Sanskrit for the smallest unit of time — a single instant.
That is the promise: work that takes minutes, done in an instant.

Every mainstream language was designed for human eyes: verbose keywords,
multiple spellings for the same construct, significant whitespace, and error
messages written for people. KSHANA is designed for the agent that actually
writes the code. The only metrics are **total tokens from intent to working
code** (spec loading + generation + error feedback + retries), **generation
accuracy from a short spec**, and **native execution speed**. Humans are not
the audience.

## Example

```kshana
$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}t:=0;@i:1..10{t+=fib(i)}!t
# stdin: numbers, one per line (e.g. printf '3\n1\n2\n' | kshana run file.ksh)
a:af:=[];~!eof(){a<<rdf()}sort(a);!a,sum(a)/|a|,a[0],a[-1]
```

The same Fibonacci program in the legacy keyword syntax is 139 characters;
in canonical KSHANA it is 61 — less than half.

Structs, modules, pattern matching and file I/O (v4) look like this
(full program in `examples/app.ksh`; all 99 examples are
indexed by category in [`examples/README.md`](examples/README.md)):

```kshana
&"mod/store.ksh"
$pending(t:Task):b{^!t.done}
tasks:=[Task{"design",true,30},Task{"code",false,90}]
!|flt(tasks,pending)|,"open tasks"
?=|tasks|{2{!"plan ready"}:{!"plan changed"}}
!fw("/tmp/plan.txt","ok"),fr("/tmp/plan.txt")
```

## Why

- **One spelling per construct, enforced by the parser.** `kshana check
  --canonical` rejects aliases with a stable error code and the canonical
  replacement as a hint. No decisions the model should not have to make.
- **ASCII sigils, not exotic glyphs.** Research on APL/BQN-style languages
  shows unique Unicode glyphs tokenize into multiple BPE tokens, so
  symbol-dense code can still be token-expensive. KSHANA's primary symbols
  are plain ASCII (`$ ^ ? @ ~ !`), which tokenizers handle cheaply. Unicode
  forms exist only as aliases.
- **Structured errors for repair loops.** Every failure carries a stable
  code (`E100`–`E104`, `E201`–`E205`, `E900`–`E901`), file/line/column,
  `expected`/`got`, and a concrete hint — including did-you-mean
  suggestions. `--json-errors` emits machine-readable JSON so an agent can
  fix its own code without a human in the loop.
- **Static verifier before execution.** Fixed-arity checks (including
  builtins), type inference, and semantic checks run before anything
  executes, so errors surface at compile time, not runtime.
- **Native speed.** KSHANA compiles through C to a native binary with
  `gcc -O2`. No interpreter, no runtime dependency.
- **A spec short enough to load once.** The whole canonical syntax fits in
  the table below; see [DESIGN-AI.md](DESIGN-AI.md) for the design and the
  research behind it, and [SPEC.md](SPEC.md) for the full grammar.

## Symbol table

| Symbol | Meaning | Symbol | Meaning |
|---|---|---|---|
| `$name(args){}` | function | `^expr` | return |
| `?cond{}:{}` | if / else | `@i:1..10{}` | for-range, inclusive |
| `~cond{}` | while | `!expr` | print |
| `x:=expr` | assign | `&& \|\| !` | and / or / not |
| `!!` / `~~` | break / continue | `^^code` | exit with code |
| `i f s b v` | int / float / string / bool / void | `#` | comment |
| `ai af as ab` | array types | `[1,2]` `a[i]` `a[lo:hi]` | literal / index / slice |
| `\|a\|` | length | `a<<v` push, `pop(a)` | append / pop |
| `@x:a{}` | for-each | `rd() rdi() rdf() eof()` | stdin input |
| `sort rev sum sp jn` | sort, reverse, sum, split, join | `abs min max sqrt pow floor ceil` | math builtins |
| `%Name{f:i}` | struct definition | `Name{1}` `p.f` | construct / field access |
| `aName` | array of struct | `&"mod.ksh"` | import module (include-once) |
| `?=x{1{}:{}}` | pattern match (literal patterns) | `map flt red idx` | higher-order array ops |
| `fr fw fa fx fe` | file read/write/append/exists/error | `up lo tr has rep pre suf` | string ops |
| `pi tau eu` | math constants | `--strict` | warnings become errors |
| `*name` | writable global declaration | `args() err(s)` | argv / stderr |
| `ord chr alp dig aln spc` | char codes + classification | `sys pid cwd env` | process / environment |
| `js jget jnum jarr jkeys jesc jobj` | JSON parse/build (dotted paths) | `hget hpost hcode` | HTTP via curl |
| `now today date clock rnd rndi seed` | time + random | `rxm rxf rxr` | POSIX regex match/find/replace |
| `sh shc` | shell capture / exit code | `ls mkd rm cp mv isd base dir ext` | path + file utils |
| `$Point.dist()` `p.dist()` | struct method (implicit `self`) | `??{ }:{ }` `thr ex` | try/catch + throw |
| `a**b` | power operator | `sin cos log exp atan2 hypot clamp sgn` | math (v6) |
| `padl padr rpt rvs cnt cap ttl` | string ops (v6) | `sha256 md5 b64e b64d hex unhex uuid` | crypto/encoding |
| `hgeth hposth hhead` | HTTP with headers | `spn join nproc slp` | pthreads |
| `aai aas aaName` | nested arrays (recursive `a<elem>`) | `mi mai mName` `{"k":1}` | string-key maps (recursive `m<value>`) |
| `mhas mdel mkeys mget` | map ops | `lnew lock unlock ltry` | errorcheck mutex locks |
| `chnew chsend chrecv chclose` | int channels (+ timed variants) | `&"pkg:name"` | package import |
| `%Dog{+Animal}` | struct embedding (composition) | `%%Shape{area():i}` | interface definition |
| `%Rect:Shape{...}` | implements (checked at compile time) | `aShape` | array of interface values |
| `ri` `ok(v)` `bad("msg")` | Result type (recursive `r<elem>`) | `r.orelse(d)` `r.map(f)` `r.then(f)` `r.must()` | Result ops |
| `trace()` | last error's stack trace string | `kshana install user/repo@^1.2.0` | semver packages + lockfile |
| `kshana repl` / `lsp` / `debug` | REPL, language server, interactive debugger | `self/bootstrap.sh` | fixpoint test |
| `self/` | **compiler written in KSHANA (v5)** | `release/kshana.c` | compiler as single-file C |

## Agent standard library (v5.1)

Real-world builtins for agent programs (full table + limits in
[SPEC.md](SPEC.md#8-v51-additions--agent-standard-library); demo in
`examples/agent_stdlib.ksh`). Everything is error-as-value: failure returns
`""`/`0`/`false`/empty and `fe()` holds the last I/O error message.

```kshana
resp:=hget("https://api.example.com/v1/status")   # needs curl + network
?js(resp){!jget(resp,"data.state"),jnum(resp,"data.count"),jarr(resp,"data.items")}
out:=jobj(["status","date"],["ok",today()]);!hpost("https://api.example.com/v1",out)
!rxf(sh("git log -1 --oneline"),"[0-9a-f]{7,}"),ls("."),base("/a/b/c.txt")
```

HTTP shells out to `curl` (30s timeout, redirects followed) — the only
runtime dependency beyond libc. HTTP/2 client builtins
(`h2get/h2post/h2req/h2ver/h2last`, v8.42) use `curl --http2` and are
strict: the body is returned only when HTTP/2 was actually negotiated;
on HTTP/1.1 fallback they return `""` and `fe()`/`h2last()` name the
real version (use `hget` etc. for the fallback). JSON access uses dotted paths
(`jget(j,"choices.0.text")`); `jobj` values that are already valid
non-string JSON (`"42"`, `"true"`, `"{...}"`) are embedded raw, everything
else is quoted/escaped.

Legacy keyword syntax (Hinglish, English, and Unicode aliases) still
compiles for backward compatibility, but it is non-canonical; `kshana fmt`
rewrites any alias form into the canonical symbol form.

## What's new in v8.65.0

String/JSON/sort performance round (production Phases 1-3),
measured on the big benchmark (same algorithm, median):
string10k 0.054s -> 0.024s (Python 0.038s), json20k 0.079s ->
0.028s (Python 0.072s), sort300k 0.066s -> 0.009s (Python
0.200s). The biggest bug was codegen: `|expr|`/`len(expr)`
emitted `(expr ? expr->len : 0)`, so `|sp(s,",")|` and
`|jkeys(j)|` ran the call twice; the operand is now evaluated
exactly once. JSON key lookup compares the raw key slice
instead of decoding every key through a per-char builder, and
string decode has a no-escape memcpy fast path (duplicate keys
still last-wins, escaped keys still match). `sort(ai)` is a
4x16-bit LSD radix sort (insertion sort under 128 elements,
qsort fallback if malloc fails); `sort(af/as/ab)` is an inline
introsort. The old int comparator subtracted its operands and
overflowed on extreme values, so sorting arrays containing
near-LLONG_MAX/LLONG_MIN values could return a wrong order —
fixed and regression-tested. Nonzero literal divisors emit the
C `/`/`%` operators directly, and in-range bounds checks no
longer load the unchecked flag (out-of-bounds still errors
cleanly). Both compilers emit identical C; full notes:
`docs/releases/v8.65.0.md`.

## What's new in v8.64.0

`stdlib/kmqtt.ksh` (60th module) is an MQTT 3.1.1 client in
pure KSHANA over the TCP/TLS byte builtins: CONNECT (clean
session, username/password, keepalive, CONNACK refusal codes),
PUBLISH QoS 0/1 (PUBACK wait; an incoming PUBLISH interleaved
before the PUBACK is queued for `kmqttnext`), SUBSCRIBE/
SUBACK (a 128 refusal keeps the session usable),
UNSUBSCRIBE, PINGREQ/PINGRESP, DISCONNECT, plain or TLS, and
a soft `kmqttnext` timeout that keeps the session usable.
`stdlib/kredis.ksh` gains pub/sub (`kredispublish`,
`kredissubscribe`/`kredispsubscribe` confirmations,
`kredisunsubscribe`/`kredispunsubscribe`, `kredisnext` with
soft timeout; messages arriving during another command are
queued) and cluster redirects: in cluster mode
(`kredisconnectcluster`, enable before `kredisauth`) a
MOVED/ASK error reply is retried exactly once against the
named node — ASK sends ASKING and keeps the original session,
MOVED adopts the new node, credentials are re-sent. No QoS 2,
no last-will, no MQTT 5, no slot-map cache. Verified offline
against a fake MQTT broker and a fake Redis pub/sub + two-node
cluster oracle with a self-signed cert (credential/keepalive
asserts, split QoS 1 delivery, interleaved publish, refused
subscription/CONNACK, MOVED/ASK retry asserts, one-retry
limit, silent timeouts), under both compilers. Full notes:
`docs/releases/v8.64.0.md`.

## What's new in v8.63.0

`tlsrecvbt(handle,max,ms):ai` (raw TLS byte receive with
timeout, `[]` + `tlserr()="timeout"`) joins both compilers —
the TLS twin of `tcprecvbt` — and `stdlib/kftp.ksh` data
reads use it, so an FTPS transfer whose data channel stalls
now times out instead of blocking until EOF. On top of the
byte builtins, `stdlib/kredis.ksh` (59th module) is a Redis
client in pure KSHANA: RESP2 encode/parse (RESP3
null/bool/double/map/set/push flattened), AUTH, PING,
SET/SETEX/GET (binary-safe `c.bytes:ai`), DEL/EXISTS,
EXPIRE/TTL, INCR/INCRBY, HSET/HGET/HGETALL,
LPUSH/RPUSH/LRANGE/LLEN, SELECT, generic `krediscmd`, and
`kredispipeline` (all replies drained, error replies do not
desync the session), plain or TLS. Sessions are values
(`c:=kredisget(c,"k")`), errors are values. No pub/sub, no
cluster redirects. Verified offline against a stateful fake
Redis oracle with a self-signed cert (NOAUTH gate, binary
payload, split-reply reassembly, WRONGTYPE session reuse,
pipeline, implicit TLS, wrong password, silent timeout),
a direct `tlsrecvbt` loopback test, and a slow-data FTPS
oracle, under both compilers. Full notes:
`docs/releases/v8.63.0.md`.

## What's new in v8.62.0

FTP client (ecosystem/runtime-in-KSHANA): `stdlib/kftp.ksh`
(58th module) speaks FTP in pure KSHANA over the TCP/TLS
builtins — multiline reply parsing, FEAT feature discovery,
USER/PASS login, TYPE I/A, passive data channels (EPSV first,
PASV fallback; the data connection always goes to the control
host, ignoring the PASV-advertised address), LIST/MLSD/NLST
entry parsing, binary RETR/STOR (`c.bytes:ai` is the exact
payload), DELE/RMD/MKD/CWD/CDUP/PWD, SIZE/MDTM, NOOP/QUIT.
Explicit FTPS rides the v8.59 `tlsstart(fd,host)` upgrade via
AUTH TLS + PBSZ 0 + PROT P, so the data channel is TLS too;
implicit FTPS uses `tlsconnect`/`tlsconnecti` with the same
PBSZ/PROT negotiation (a server rejecting PROT P fails the
connect rather than silently sending clear data). Sessions are
values (`c:=kftplist(c,"")`), errors are values
(`c.ok`/`c.err`/`c.code`). Passive mode only (no PORT/EPRT),
no REST/APPE. Verified offline against a fake FTP oracle with
a self-signed cert (plain full session with binary payload
asserts, EPSV-refused PASV fallback, AUTH TLS upgrade,
implicit TLS, 421 greeting, silent timeout, 530 PASS) under
both compilers. Full notes: `docs/releases/v8.62.0.md`.

## What's new in v8.61.0

POP3 client (ecosystem/runtime-in-KSHANA): `stdlib/kpop3.ksh`
(57th module) speaks POP3 in pure KSHANA over the TCP/TLS
builtins — greeting + APOP timestamp capture, CAPA capability
discovery, USER/PASS and APOP (md5 digest, password never
sent), STAT/LIST/UIDL, RETR/TOP with multiline dot-unstuffing,
DELE/NOOP/RSET/QUIT. STLS rides the v8.59 `tlsstart(fd,host)`
upgrade (pre-TLS capabilities discarded, CAPA re-run inside
TLS); implicit TLS uses `tlsconnect`/`tlsconnecti`. Sessions
are values (`c:=kpopstat(c)`), errors are values
(`c.ok`/`c.err`/`c.status`). No AUTH (SASL) extension, no
PIPELINING. Verified offline against a fake POP3 oracle with a
self-signed cert (plain full session, APOP digest assert, STLS
upgrade, implicit TLS, -ERR greeting, silent timeout, -ERR
PASS) under both compilers. Full notes:
`docs/releases/v8.61.0.md`.

## What's new in v8.60.0

IMAP client (ecosystem/runtime-in-KSHANA): `stdlib/kimap.ksh`
(56th module) speaks IMAP in pure KSHANA over the TCP/TLS
builtins — greeting/capability discovery, quoted LOGIN,
SELECT/EXAMINE state, SEARCH/UID SEARCH, FETCH/UID FETCH with
literal (`{n}`) parsing for headers/body, STORE flags,
EXPUNGE, LIST, APPEND literal, LOGOUT. STARTTLS rides the
v8.59 `tlsstart(fd,host)` upgrade (pre-TLS capabilities
discarded, CAPABILITY re-run inside TLS); implicit TLS uses
`tlsconnect`/`tlsconnecti`. Sessions are values
(`c:=kimselect(c,"INBOX")`), errors are values
(`c.ok`/`c.err`/`c.status`). No IDLE, no AUTHENTICATE (LOGIN
only — use TLS). Verified offline against a fake IMAP oracle
with a self-signed cert (plain full session, STARTTLS upgrade,
implicit TLS, BYE greeting, silent timeout, NO login) under
both compilers. Full notes: `docs/releases/v8.60.0.md`.

## What's new in v8.59.0

SMTP client (ecosystem/runtime-in-KSHANA): `stdlib/ksmtp.ksh`
(55th module) speaks SMTP in pure KSHANA over the TCP/TLS
builtins — multiline reply parsing, EHLO extension and AUTH
mechanism discovery (HELO fallback for old servers), AUTH PLAIN
(initial response) and AUTH LOGIN, MAIL/RCPT/DATA with
dot-stuffing and per-recipient accepted/rejected lists,
CRLF-injection guards on envelope addresses and headers, and a
one-shot `ksmsend`/`ksmsend2` (modes `plain`, `starttls`,
`starttls-i`, `tls`, `tls-i`). STARTTLS needed one runtime
addition in both compilers: `tlsstart(fd,host):i` /
`tlsstarti(fd,host):i` upgrade an already-connected TCP fd to
client TLS (CA+hostname verify by default, explicit insecure
opt-out; fd ownership moves to the TLS handle and the fd is
closed on failure), which also unlocks IMAP/POP3 STARTTLS
later. Implicit TLS uses `tlsconnect`/`tlsconnecti`. Sessions
are values (`c:=ksmmail(c,from)`), errors are values
(`c.ok`/`c.err`/`c.code`). Verified offline against a fake SMTP
oracle with a self-signed cert (plain, AUTH PLAIN/LOGIN
credential asserts, dot-stuffed DATA assert, rejected recipient,
STARTTLS upgrade mid-session, implicit TLS, 554 greeting,
silent-server timeout, 535 auth failure) under both compilers.
Full notes: `docs/releases/v8.59.0.md`.

## What's new in v8.58.0

DNS maturity (EDNS0 + TCP fallback): the two limits v8.57 shipped
with are closed. `kdquery`/`kdresolve` now advertise EDNS0 at 1232
bytes (OPT pseudo-record), so big TXT/SPF answers fit over UDP
instead of truncating at the classic 512; a FORMERR answer retries
once without EDNS0 for old servers, and a TC (truncated) answer
retries over TCP with the 2-byte length prefix (RFC 1035 4.2.2),
reassembling split reads to the exact message length. `kdquery2`
exposes the knobs (EDNS size clamped 512..4096, fallback on/off),
`kdquerytcp` goes straight over TCP, and results carry `via_tcp`
and the server's `edns_size`; extended rcode bits from the OPT TTL
fold into `rcode`. That needed one runtime addition in both
compilers: `tcprecvbt(fd,max,ms):ai`, raw byte receive with timeout
(`[]` + `tcperr()="timeout"`; POSIX poll, Winsock2 select, WASI
stub), the byte twin of `tcprecvt`. Verified offline against a
local fake DNS oracle serving UDP and TCP on the same port
(>512-byte TXT over EDNS0, TC completed over TCP in split chunks,
FORMERR retry, TC surfaced with fallback off, direct TCP) under
both compilers. Full notes: `docs/releases/v8.58.0.md`.

## What's new in v8.57.0

UDP + DNS (runtime-in-KSHANA / ecosystem): the runtime had TCP/TLS
sockets but no UDP at all, so a DNS client was impossible. Seven UDP
builtins now exist in both compilers — `udpconnect(host,port):i`
(connected datagram socket), `udpbind(port):i`, `udpsendb(fd,bytes:ai):i`
(one send = one datagram), `udpsendto(fd,host,port,bytes:ai):i`,
`udprecvb(fd,max,ms):ai` (poll timeout, `[]` + `udperr()="timeout"`;
an empty datagram is `[]` with `udperr()==""`), `udpclose(fd):b`,
`udperr():s` — POSIX, Winsock2 and WASI-stub variants, hush-aware,
error-as-value like the TCP family. On top, `stdlib/kdns.ksh` (the
54th stdlib module) is a DNS client written in KSHANA itself:
`kdquery(server,port,name,qtype,timeout_ms,tries)` /
`kdresolve(server,name,qtype)` with caller-configured per-attempt
timeout and retry count, stray-ID packets ignored until the attempt
deadline, A/AAAA (RFC 5952 formatting)/CNAME/MX/TXT records plus
authority/additional sections, name-compression parsing with
backwards-only pointers (loops are errors, not hangs), NXDOMAIN and
malformed packets as error values. No EDNS0 and no TCP fallback: a
truncated (TC) answer returns `ok=true, tc=true` for the caller to
decide. Verified offline against a local fake DNS server (normal
records, NXDOMAIN, wrong-ID-then-right, truncated rdata, pointer
loop, dropped-first-query retry) under both compilers. Full notes:
`docs/releases/v8.57.0.md`.

## What's new in v8.56.0

Release readiness (maturity): `ci/release.yml` was audited by
simulating every step locally exactly as a GitHub runner would run it
(build flags, smoke, zip package, checksums, notes path, both the
workflow-dispatch version input and the tag-push path), plus a
fresh-extract run and `install.sh --prefix` simulation. The audit
found the release zip carried only the binary + README — the
`LICENSE` copy was masked by `|| true` and no LICENSE file existed
despite the README linking one — so `&"stdlib/..."` imports failed
from an extracted release; any version string was accepted (a typo
could label an 8.56.0 binary `v9.9.9`, missing notes silently fell
back to generated notes, and the input was interpolated into shell);
build jobs held `contents: write`; and a dispatch release would tag
the default-branch head instead of the dispatched commit. Fixed:
MIT `LICENSE` added; the workflow validates strict `vX.Y.Z` ==
compiler `VERSION` with `docs/releases/<version>.md` present, passes
the version through the environment, packages `stdlib/` + `LICENSE`
beside the binary, smokes version/fib/stdlib-import on each OS, uses
least-privilege permissions, `--verify-tag` on tag push and
`--target $GITHUB_SHA` on dispatch, and verifies exactly 4 assets +
checksums before publishing. `scripts/release_audit.py` mirrors the
workflow locally; `install.sh` now parses arguments (`--help` exits
without building, unknown flags exit 2, a relative `--prefix` is
caller-relative); the cross-release zip carries `stdlib/` +
`LICENSE` too, and five invalid-YAML step names in
`ci/github-actions.yml` (unquoted colons) are quoted. Full notes: `docs/releases/v8.56.0.md`.

## What's new in v8.55.0

AI-agent error ergonomics (maturity): an audit of 116 agent-mistake
programs (wrong sigil, `=` vs `:=`, missing return, type mismatch,
unknown builtin/field/method, wrong arity, import path, reserved
name, string/int mix, array index type, other-language names,
multi-error) through both compilers' `check --json-errors` found the
errors an agent could not fix in one retry — bare-`^` return and
void-result were E999 with a generic hint, unknown field/method gave
no did-you-mean and no field/method list, `str`/`int`/`append`/
`length`/`null` hinted "define it", calling a variable suggested
itself, `&"std:json"` hinted "relative path", `expected`/`got` were
empty for almost every semantic error, canonical violations printed
one JSON object per violation, `--strict` JSON had no
`error`/`errors` fields, and the self compiler added cascade
"unknown type" errors. All fixed in both compilers with identical
parsed JSON (114/116 audit cases byte-equal after parsing; the two
exceptions are a legacy-`def` parser-recovery difference and
exe-relative stdlib lookup): specific-before-generic error
classification, per-character unknown-char hints, `expected`/`got`
derivation, alias hints with the canonical form, field/method lists,
import canonical-form + nearby-`.ksh` hints, got types in messages,
`errors[]` always present, one multi-error JSON object, warning
hints. New one-page [docs/AGENT-QUICKSTART.md](docs/AGENT-QUICKSTART.md):
spec load order, canonical rules, other-language traps, and how to
read the error JSON. Full notes: `docs/releases/v8.55.0.md`.

## What's new in v8.54.0

Cold-start / first-run speed (maturity performance): profiling the
v8.53 cold first run (3.65s; warm hit 18ms, changed program with a
cached runtime object 146ms, `--no-cache` 310ms, `emit-c` 3ms)
showed ~3.4s was `cc -O2` optimising the whole de-static'd runtime
translation unit (376 functions, most unused by the program) to
build the cached runtime object *synchronously*. The same program
as one TU with the static runtime dead-stripped by cc compiles in
~0.31s, so a cold cache now does exactly that and warms the runtime
object in a detached, nice'd, lock-guarded background process
(atomic rename; the v8.50 cache keys — generated C + cc
name/version fingerprint + flags + platform + version + mode — are
unchanged). Measured after, same machine: **cold 333ms (was
3,653ms, ~11x), warm 17ms, changed-immediately 322ms,
changed-after-warm 144ms, `--no-cache` 322ms**; `install.sh`
16.6s -> 13.1s in the same session (its smoke run was a cold run).
`KSHANA_NO_WARM=1` opts out, `KSHANA_WARM_SYNC=1` forces the old
synchronous split build, `KSHANA_WARM_BG=1` forces background
warming on single-core machines (skipped there and on Windows by
default, where cold is still single-TU fast). `kshana doctor`
reports runtime-cache warm/cold. Runtime slicing was measured and
rejected: even hello needs 56/423 runtime functions (~0.46s to
compile the slice, worse than single-TU). Full notes:
`docs/releases/v8.54.0.md`.

## What's new in v8.53.0

First-run experience (ecosystem maturity): a simulated new user's
first 10 minutes — fresh-directory `./install.sh` (~13-17s), first
program (cold run ~3.7s while the runtime object compiles, warm
~18ms, `--no-cache` ~0.3s), a typo, a package install, copy-pasting
docs examples — found and fixed: **stdlib imports broke outside the
repo root** (`&"stdlib/kjson.ksh"` resolved only relative to the
importing file; installed binaries and Termux's
`share/kshana/stdlib` were never searched). Now there is a stdlib
search path: relative path first, then `$KSHANA_STDLIB`, exe-relative
`stdlib/` and `../share/kshana/stdlib`, `~/.kshana/stdlib`,
`~/.local/share/kshana/stdlib`, `./stdlib`; `install.sh --prefix`
installs the stdlib modules alongside the binary. New
**`kshana doctor [--json]`** checks version, C compiler (+version),
curl, git, cache dir writability, packages and the stdlib search
path in one place. `--help` lists every command with a first-run
path, `kshana help <command>` explains one command, `kshana version`
works, unknown commands suggest the intended one (`rn` -> `run`),
extra arguments and directory-as-file are clear errors with hints,
and a missing C compiler now says how to install one instead of
"report this as a compiler bug". `examples/data.ksh` no longer
crashes on empty stdin, the README quickstart and
`docs/REGISTRY.md` worked example were re-verified by running them
(the registry example previously ran `publish` from the wrong
directory), and did-you-mean no longer suggests `csprng` for
`prnt`. Full notes: `docs/releases/v8.53.0.md`.

## What's new in v8.52.0

Production-grade security round 2 (maturity priority): a deep audit of
the package install/publish path and the HTTP router, every finding
reproduced on v8.51 first, then fixed in both compilers with
regression tests (`tests-symbol/run_v852_tests.py`, 14 checks per
compiler). **Packages:** a symlink inside a package that resolves
outside it now rejects the install — before, a local install silently
copied the link target's content (e.g. a secret file) into the
package, and a git package could plant `.kshana-meta.json` as a
symlink so the installer's meta write overwrote an arbitrary file;
`publish` likewise refuses a planted registry `index.json` symlink.
`&"pkg:name"` entry and subpath imports are symlink-contained.
Manifest name/version/entry are validated on install (name must
match, version must be strict semver — `1.0.0-../../evil` no longer
publishes — entry must be a relative in-package path). Git URLs with
whitespace/control or any `::` command transport are rejected;
plaintext `http://`/`git://` package/index sources warn loudly
(localhost exempt); a remote registry index cannot point at a local
path; the registry git cache verifies its origin before pulling
(cache-poisoning guard); http indexes are capped at 4 MiB; lockfile
entries are validated before `--locked` installs. **Router:**
request parsing is strict — exactly `METHOD /path HTTP/1.0|1.1`
(absolute-form rejected), token header names, no obs-fold or
space-before-colon, no control bytes in values, digits-only
`Content-Length` (`5abc`/`0x5`/`5, 5` were accepted as 5/0/5),
`Transfer-Encoding` must be exactly `chunked` (duplicates and
unknown codings -> 400; `xchunked` was treated as chunked), chunk
trailers validated, >100 headers -> 400, oversized header block ->
431, and `kr_readtimeout` now defaults to 30000 ms per read
(slowloris; was off). New `krstaticpath(root,path)` /
`krstaticfile(root,path)` give contained static-file serving
(decoded dot-segments + symlink containment). Already safe and
kept: chunked+CL -> 400, duplicate differing CL -> 400, body caps,
chunk extensions, and `X-HTTP-Method-Override` is not honored.
`docs/REGISTRY.md` gained a worked publish->install example.
Full notes: `docs/releases/v8.52.0.md`.

## What's new in v8.51.0

String/stdlib performance round 2 (maturity priority 2, measured on
large workloads first, then the slowest spots fixed). The natural
accumulator pattern `out+="..."; ^out` was quadratic: returning a
string disqualified it from the capacity-doubling builder, so every
append copied the whole string (20k-row report: 2699ms; `kcsvwrite`
of 20k rows was OOM-killed). Returned accumulators now use the
builder and are **sealed on return** — the caller copies on first
append, so a returned string can never be mutated through an alias
(20k rows: 3ms, `kcsvwrite` 20k rows: 13ms). The builder table is
hash-indexed with tombstone compaction (was a 1024-entry linear
scan per append/seal). The v8.50 string length cache grew from 8
to 64 slots with a mixed hash: parser workloads alternating
`ord(bigsrc)` with `ord(small)` evicted the big input every call
and re-`strlen`ed megabytes per char. `kcsvparse` is segment/`ord`
based (a 200k-char quoted field went from OOM to 1ms; 20k-row
1.09MB parse 105ms -> 31ms), `kxml` got the same hot-path treatment
(10k-item 1.08MB parse 2767ms -> ~50ms, stringify 186ms -> 44ms),
and `kcsvwrite`/`kxstringify`/`kxtext` join parts once. Already
fast and unchanged: TOML/YAML (2k sections ~18ms), kjson (20k
objects ~110ms), split/join/replace/count on 0.5MB (~0-2ms), sort
(500k ints 109ms). No API changes. Also new: `examples/README.md`,
a categorized index of all examples (start-here, real programs,
per-version demos) so a new user finds the right example fast.
Full notes: `docs/releases/v8.51.0.md`.

## What's new in v8.50.0

`stdlib/khkdf.ksh` — HKDF key derivation (RFC 5869) in pure KSHANA: extract+expand with HMAC-SHA-256 (default) or HMAC-SHA-512 over byte arrays, reusing the kjwt/kotp byte machinery (kjwt SHA-256/HMAC, kotp SHA-512 hi/lo pairs + `ko_hmac` dispatch). `khkdf(ikm,salt,info,n)`, `khkdfx(algo,...)`, `khkdf512`, `khkdfextract(x)`/`khkdfexpand(x)` for PRK reuse across info strings, text wrappers `khkdfstr`/`khkdfhex`/`khkdfhex512`, `khkdfhashlen`/`khkdfmaxlen`/`khkdfvalidalgo`. Empty salt means HashLen zero bytes and empty info is allowed, exactly as RFC 5869 prescribes; `n` is 1..255*HashLen (8160 SHA-256, 16320 SHA-512, one-byte expand counter); SHA1 is deliberately not offered. Programmer errors throw `khkdf: ...` (empty ikm, unknown algo, byte out of range, n out of range, PRK shorter than HashLen). Honest limits: HKDF adds no entropy and has no work factor — ikm must already be strong (`csprng(32)`, ECDH shared secret); passwords go through kpass/PBKDF2. Distinct `info` strings give independent subkeys from one PRK — that domain separation is the point, use it. Verified byte-for-byte against the RFC 5869 SHA-256 vectors and a Python `hmac`/`hashlib` oracle (both hashes, empty salt/info, L boundaries) on both compilers.
Maturity audit fixes in the same release (user assessment: core is solid, maturity is the gap): **build cache** — SHA-256 key over generated C + cc name/`--version` fingerprint + exact flags + mode tags + OS/arch + version (was a dual-polynomial hash over C+cc-name+version+fast, so a compiler upgrade or a shared cache dir across arches could serve a stale/wrong binary), default dir moved from shared `$TMPDIR/kshana-cache` to per-user `~/.cache/kshana` (0700, another local user cannot pre-plant a binary), `--keep-c` on a cache hit now writes the `.c` (self compiler bug, reproduced), empty/corrupt entries are rebuilt; source/module changes were already safe because imports expand into the keyed C. **String performance** — `s[i]`/`ord(s,i)`/`s[a:b]`/`|s|` each `strlen()`d the whole string, making char loops over large inputs O(n^2); a validated thread-local length cache (invalidated on `memreset`/builder append) plus a kjson hot-path rewrite (`ord()` + cached length + slice segments) takes kjson parsing 50k strings from 4.8s to 0.03s and a 5k-object parse from 1.60s to 0.014s on the dev machine. **WebSocket security** — permessage-deflate inflated messages are now capped at `kw_maxmsg` (server closes 1009; a 1 MiB compressed frame could previously inflate toward the 256 MiB `zinf` cap and reach the handler), client recv caps fragment+inflated size, and `zinf` checks its cap before allocating. Full disposition in `docs/SECURITY.md` (v8.50 maturity audit).
Full notes:
`docs/releases/v8.50.0.md`.

## What's new in v8.49.0

CSPRNG builtin — the limitation repeated since kjwt/kotp/kpass ("no CSPRNG builtin, bring your own salt/secret") is closed. `csprng(n):ai` returns n OS secure random bytes, `csprnghex(n):s` / `csprngb64(n):s` the same bytes as hex/base64 text (n 1..1048576). Sources: `getrandom(2)` on Linux/Android (falling back to `/dev/urandom` only if the syscall is unavailable), `getentropy` on macOS/BSD, `/dev/urandom` on other POSIX, `BCryptGenRandom` on Windows (bcrypt.dll loaded at runtime, system-preferred RNG, no link dependency), WASI `random_get` in the playground/WASM build. Failure is error-as-value (`[]`/`""` + `fe()`) — there is deliberately **no weak fallback**: `rnd()`/time/xorshift are never substituted. `hush(true)` suppresses it like other side-effect builtins (`[]`/`""` + `fe()`). Stdlib helpers now generate what they used to ask for: `kpassnewsalt()`/`kpasshashnew(password,iters)`, `kotpnewsecret()`/`kotpnewsecretx(n)`, `kjwtnewsecret()`. The JS playground interpreter lists the three builtins as unsupported (the WASM compiler build has them via WASI `random_get`). Tests check shape/contract and that repeated draws differ; entropy quality is the OS CSPRNG's job and is not measured here.
Full notes:
`docs/releases/v8.49.0.md`.

## What's new in v8.48.0

`stdlib/kpass.ksh` — password hashing (PBKDF2-HMAC-SHA256, RFC 8018) in pure KSHANA, reusing kjwt's byte-array SHA-256/HMAC machinery with HMAC-midstate + byte-XOR-table fast iteration (~0.12 ms/iteration on the dev machine). PHC-style encoded records `$pbkdf2-sha256$i=<iters>$<salt-b64>$<hash-b64>` (standard base64, no padding, canonical; iteration cap 5,000,000 as a DoS guard on verify), `kpasshash/kpasshashx/kpassderive`, constant-time `kpassverify` that never throws, `kpassparse` error-as-value, `kpassneedsrehash`, and calibration helpers `kpasscalibrate` (caller-timed) / `kpassmeasure(targetms)`. Salt is caller-supplied (no CSPRNG builtin — 16+ bytes from a CSPRNG outside KSHANA). Honest limit: pure-KSHANA SHA-256 cannot reach OWASP's 600,000-iteration native guidance in reasonable time (~a minute here), so calibrate to the device and prefer a native argon2id/bcrypt/PBKDF2 for high-value storage when the platform offers one.
Full notes:
`docs/releases/v8.48.0.md`.

## What's new in v8.47.0

`stdlib/kotp.ksh` — HOTP/TOTP one-time passwords (RFC 4226/6238) in pure KSHANA: SHA-1, SHA-256 (reused from kjwt) and SHA-512 (hi/lo 32-bit word pairs) implemented over byte arrays, base32 secrets with authenticator-style normalization (lowercase/spaces/hyphens/optional padding), 6/8 digits, configurable period, windowed verification with matched-step/counter return for replay protection and HOTP resync, and `otpauth://` provisioning URLs. Verification never throws and scans the whole window; generation throws `kotp: ...` on programmer error. No secret generation (no CSPRNG builtin — encode caller bytes with `kotpb32enc`).
Full notes:
`docs/releases/v8.47.0.md`.

## What's new in v8.46.0

`stdlib/kjwt.ksh` — JWT HS256 sign/verify in pure KSHANA: HS256 sign/verify with pure-KSHANA SHA-256+HMAC over byte arrays (strings cannot carry the NUL bytes HMAC feeds back into the hash, so the sha256() builtin cannot do this), strict base64url, alg-confusion protection (only HS256; none/RS256 rejected), constant-time signature compare, exp/nbf/iat validation against a caller-supplied now plus leeway, error-as-value Kjwt result, unverified kjwtpeek for kid routing, kjwtsignkid.
Full notes:
`docs/releases/v8.46.0.md`.

## What's new in v8.45.0

`stdlib/kcron.ksh` — cron expression parser + next-run
calculator in pure KSHANA: 5-field (`min hour dom month dow`)
and 6-field (leading seconds) expressions, `*`, lists, ranges,
steps (`*/n`, `a-b/n`, `a/n`), `JAN`-`DEC` / `SUN`-`SAT` names
(case-insensitive, also in ranges/lists), dow 0 and 7 both
Sunday, `?` in dom/dow, and the `@yearly`/`@annually`/
`@monthly`/`@weekly`/`@daily`/`@midnight`/`@hourly` shortcuts.
`kcronparse(expr):Kcron`, `kcronvalid(expr):b`,
`kcronnext(expr,epoch,off):i` (first fire strictly after the
caller-supplied epoch at a fixed offset in minutes east of UTC,
the kdate model — no tz database/DST), `kcronnextp` for a
pre-parsed schedule, `kcronnextn(expr,epoch,off,n):ai`,
`kcronmatch(expr,epoch,off):b` and `kcrondesc(expr):s`
(expanded form). The dom/dow rule is standard Vixie cron: both
restricted = OR, one star field = AND (so `0 0 */2 * 1` is odd
Mondays). Leap years (including the 2100 century rule) and
month lengths are exact; impossible dates (`0 0 30 2 *`) throw
after a 10-year search instead of looping forever, and invalid
expressions throw `kcron: ...` naming the field. `@reboot`,
`L`/`W`/`#` extensions and wrapped ranges are clear errors,
never silent guesses. Sleeping and running the job stay the
caller's job (`slp()` + your code). Verified against an
independent Python datetime brute-force oracle (34 next-run
cases, 23 invalid expressions) on both compilers.
Full notes: `docs/releases/v8.45.0.md`.

## What's new in v8.44.0

TLS ALPN + HTTPS HTTP/2 server. The TLS runtime gains opt-in
ALPN: `tlslistenh2(port,cert,key)` (server select callback —
h2 preferred over http/1.1, no overlap falls back to HTTP/1.1
instead of failing the handshake), `tlsconnecth2(host,port)`
(client offer, CA+hostname verify by default),
`tlsconnecth2i(host,port)` (explicit insecure, self-signed dev
only) and `tlsalpn(h):s` (negotiated protocol). On the kweb
router, `krservetlsh2(port,cert,key,maxconn)`,
`krservetlsh2fd(srv,maxconn)`, `krservetlsh2conn(cli,budget)`
and `krservetlsh2pool(port,cert,key,maxconn,workers)` serve one
TLS port: ALPN h2 clients get HTTP/2, http/1.1/no-ALPN clients
get the HTTP/1.1 router, same handlers; `kralpn()` tells the
handler which protocol the connection negotiated. ALPN is
opt-in — plain `tlslisten`/`tlsconnect` stay ALPN-free, so
`krservetls` and wss (`kwservetls`) are unchanged, and cert
verification defaults are untouched. Verified offline with a
self-signed cert: curl `--http2` https (GET/POST/200000B/201),
curl `--http1.1` fallback, a raw ssl oracle (server preference,
no-ALPN, unknown-ALPN NOACK), KSHANA client builtins against a
Python ALPN server (verify-reject + h2 offer), and a mixed
h2+1.1 pool — both compilers. Limits: no server push, no h2c
Upgrade, text request bodies, `krstream` collected before
sending, `kr_readtimeout` does not apply to h2 connections.
Full notes: `docs/releases/v8.44.0.md`.

## What's new in v8.43.0

HTTP/2 server (h2c prior-knowledge) on the kweb router:
`krserveh2(port,maxconn)`, `krserveh2fd(srv,maxconn)`,
`krserveh2conn(cli,budget)` and thread-pool
`krserveh2pool(port,maxconn,workers)` in `stdlib/kweb.ksh` — same
handlers/middleware/`:param` routes as HTTP/1.1. Pure KSHANA:
client preface, SETTINGS, HPACK decode (static+dynamic table,
Huffman), multiplexed streams, DATA flow control both ways,
CONTINUATION, trailers, PING/GOAWAY/RST, `Expect: 100-continue`,
header validation, `kr_maxbody` cap (413). Verified offline with
curl `--http2-prior-knowledge`, the node http2 client and a
hand-built raw-frame oracle (both compilers). Secure WebSocket
needed no work: wss client/server with verify-by-default already
shipped in v7.5 (+ permessage-deflate in v7.6) and is re-tested
here. Limits at the time: cleartext h2c only (https HTTP/2 via
ALPN added in v8.44), no server push,
no h2c Upgrade, text request bodies, `krstream` responses are
collected before sending. Full notes: `docs/releases/v8.43.0.md`.

## What's new in v8.42.0

HTTP/2 client: `h2get(url):s`, `h2post(url,body):s` (JSON),
`h2req(method,url,body,headers:as):s`, `h2ver(url):s` (probe:
`"2"`/`"1.1"`/`"1.0"`) and `h2last():s` (version of the last `h2*`
request on this thread). Implemented over `curl --http2` (https:
ALPN; http: h2c Upgrade), same 30s/redirect/proto-allowlist rules as
`hget`. Strict negotiation: if the server falls back to HTTP/1.1,
`h2get` returns `""` and `fe()` says `http/2 not negotiated: server
used HTTP/1.1 ...` — HTTP/1.1 is never silently reported as HTTP/2.
Verified offline against a hand-built h2c Upgrade server in the test
suite (both compilers) and manually against a public https endpoint
(ALPN `2`). Needs a curl built with HTTP/2 (nghttp2); without it the
builtins fail with a clear `fe()`. (HTTP/2 server added in v8.43.)
Full notes: `docs/releases/v8.42.0.md`.

## What's new in v8.41.0

`stdlib/kmsgpack.ksh` — MessagePack binary serialization in pure
KSHANA: `KMsg` value tree (nil/bool/int/float32/float64/str/bin/
array/string-key map/ext), `kmenc/kmdec` with canonical smallest
encodings and error-as-value on invalid/truncated input. Encoded
form is a byte array (`ai`), not a string — KSHANA strings cannot
hold NUL bytes, MessagePack payloads contain them routinely.
uint64 above int64 max and non-string map keys decode as errors.
Full notes: `docs/releases/v8.41.0.md`.

## What's new in v8.40.0

ORM exact round-trip completion (`stdlib/korm.ksh`). Investigation:
`kormfind/kormall/kormwhere` tab/newline round-trip was already
fixed in v7.6 (hex-encoded reads). The remaining gaps were the
query builder — raw `kqrun` rows are tab-joined, so tab/newline
values corrupted them — and SQLite keyword table/column names
(`order`, `select`, `from`, ...) failing because generated SQL did
not quote identifiers. v8.40 adds `kqrunm(db,q):ams` (exact values,
one map per row) and double-quotes every generated identifier;
external tables with weird column names (`my col`, `quo"te`) also
read exactly. VS Code extension gets the gold clock marketplace
icon (extension v0.5.0, generated by
`scripts/make_vscode_icon.py`).
Full notes: `docs/releases/v8.40.0.md`.

## What's new in v8.39.0

LSP file-URI canonicalization in both language servers: RFC 3986
percent-encoding/decoding (space, `#`, `?`, `%`, `+`, `:`, Hindi
UTF-8 paths), `file://localhost` authority, Windows drive URIs
(`file:///C:/...`), invalid `%` sequences kept literal, and
open-document override matching the workspace scan even when the
client sends a non-canonical URI. Remote/UNC authorities remain
unsupported. Full notes: `docs/releases/v8.39.0.md`.

## What's new in v8.38.0

`stdlib/kret.ksh` — retry policy + circuit breaker in pure KSHANA: exponential backoff with deterministic seeded jitter and a closed/open/half-open breaker, caller-supplied time (delayfor/recordfail/shouldretry/nextdelay, allowcall/mode/waituntil).
Full notes:
`docs/releases/v8.38.0.md`.

## What's new in v8.37.0

`stdlib/krate.ksh` — token bucket in pure KSHANA: rate limiter with caller-supplied time (allow/allowcost/tokens), deterministic and testable.
Full notes:
`docs/releases/v8.37.0.md`.

## What's new in v8.36.0

`stdlib/kuf.ksh` — union-find in pure KSHANA: disjoint set with path compression and union by size (union/find/connected/components/size).
Full notes:
`docs/releases/v8.36.0.md`.

## What's new in v8.35.0

`stdlib/kheap.ksh` — priority queue in pure KSHANA: min-heap with int priority and string payload (add/pop/peek/size/empty).
Full notes:
`docs/releases/v8.35.0.md`.

## What's new in v8.34.0

`stdlib/kbloom.ksh` — Bloom filter in pure KSHANA: probabilistic set, no false negatives, double hashing over a bit array (add/has/count/fill).
Full notes:
`docs/releases/v8.34.0.md`.

## What's new in v8.33.0

`stdlib/klru.ksh` — LRU cache in pure KSHANA: capacity-bounded
string-to-string cache, get/put promote, LRU eviction,
keys in LRU-to-MRU order. Full notes:
`docs/releases/v8.33.0.md`.

## What's new in v8.32.0

`stdlib/ktrie.ksh` — prefix trie in pure KSHANA for
autocomplete: add/has/hasprefix/complete (sorted)/size,
node-pool representation. Full notes:
`docs/releases/v8.32.0.md`.

## What's new in v8.31.0

`stdlib/kexpr.ksh` — safe arithmetic expression evaluator
in pure KSHANA: recursive descent, variables, functions,
right-assoc `**`, catchable errors, no eval. Full notes:
`docs/releases/v8.31.0.md`.

## What's new in v8.30.0

`stdlib/kgraph.ksh` — graph algorithms in pure KSHANA:
BFS, DFS, shortest unweighted path, topological sort
(cycle → empty), Dijkstra over `"a>b"` weighted edges,
reachable set. Full notes: `docs/releases/v8.30.0.md`.

## What's new in v8.29.0

`stdlib/kvec.ksh` — float vector math in pure KSHANA:
add/sub/scale, dot, norm, unit, distance, cosine
similarity, 3D cross, lerp, stable softmax. Full notes:
`docs/releases/v8.29.0.md`.

## What's new in v8.28.0

`stdlib/kmatrix.ksh` — small dense matrices in pure
KSHANA: add/sub/mul, matrix-vector, transpose,
determinant and inverse via Gaussian elimination with
partial pivoting. Full notes: `docs/releases/v8.28.0.md`.

## What's new in v8.27.0

`stdlib/kqueue.ksh` — string deque (amortized O(1) ends
with compaction) and fixed-capacity ring buffer in pure
KSHANA, verified against Python `collections.deque`.
Full notes: `docs/releases/v8.27.0.md`.

## What's new in v8.26.0

`stdlib/kcase.ksh` — identifier case conversion in pure
KSHANA: snake/kebab/camel/Pascal/SCREAMING/title with
acronym-aware word splitting (`HTTPServer` → http+server).
Full notes: `docs/releases/v8.26.0.md`.

## What's new in v8.25.0

`stdlib/krand.ksh` — seeded PRNG in pure KSHANA:
deterministic per seed across compilers/platforms,
`krint`/`krfloat`/`krchoice`/`krshuffle`/`krsample`.
Not cryptographic. Full notes: `docs/releases/v8.25.0.md`.

## What's new in v8.24.0

`stdlib/kpath.ksh` — POSIX path helpers in pure KSHANA:
normalize, join, relative path, stem, is-absolute.
Verified against Python `posixpath`. Full notes:
`docs/releases/v8.24.0.md`.

## What's new in v8.23.0

`stdlib/kprog.ksh` — progress bars, ETA, spinner frames
and unicode sparklines in pure KSHANA. Full notes:
`docs/releases/v8.23.0.md`.

## What's new in v8.22.0

`stdlib/kcolor.ksh` — ANSI terminal colors in pure
KSHANA: named styles (`red bold`, `bgblue white`),
`NO_COLOR` and non-tty detection, `kstrip` to remove
escapes, `kcolforce` override. Full notes:
`docs/releases/v8.22.0.md`.

## What's new in v8.21.0

`stdlib/kvalid.ksh` — pragmatic input validators in pure
KSHANA: email, URL, IPv4, UUID, Indian mobile, slug.
Limits are documented per function (not full RFC). Full
notes: `docs/releases/v8.21.0.md`.

## What's new in v8.20.0

`stdlib/kcrc.ksh` — CRC32 and Adler-32 checksums in pure
KSHANA (arithmetic XOR emulation, table built at import),
plus a `kxor` helper. Verified against Python `zlib`.
Full notes: `docs/releases/v8.20.0.md`.

## What's new in v8.19.0

`stdlib/kbase.ksh` — base32 (RFC 4648) and base58
(Bitcoin alphabet) codecs in pure KSHANA, byte-wise and
UTF-8 safe, with validity checks. Verified against
Python `base64` and known base58 vectors. Full notes:
`docs/releases/v8.19.0.md`.

## What's new in v8.18.0

`stdlib/ktmpl.ksh` — HTML escaping and `{{template}}`
rendering in pure KSHANA: `{{name}}` escaped by default,
`{{{name}}}` raw, `{{! comment}}` removed, missing keys
empty. Verified against Python `html.escape`. Full
notes: `docs/releases/v8.18.0.md`.

## What's new in v8.17.0

`stdlib/kfmt.ksh` — number formatting in pure KSHANA:
human bytes (`kfbytes`/`kfparsebytes`, binary vs decimal
units distinguished), thousands commas, percent, and
fixed-decimal rounding. Full notes:
`docs/releases/v8.17.0.md`.

## What's new in v8.16.0

`stdlib/ktable.ksh` — ASCII and Markdown table rendering
in pure KSHANA (`ktrender`, `ktmd`), column widths by
codepoint length, short rows padded. Full notes:
`docs/releases/v8.16.0.md`.

## What's new in v8.15.0

`stdlib/kglob.ksh` — glob matching in pure KSHANA: `*`
(no slash crossing), `**` (crosses slashes), `?`, and
`[a-z]`/`[!a-z]` classes, plus `kgfilter`/`kgany`.
Single-segment cases verified against Python `fnmatch`.
Full notes: `docs/releases/v8.15.0.md`.

## What's new in v8.14.0

`stdlib/kdiff.ksh` — LCS line diff in pure KSHANA:
`kdlines`/`kdtext` with `  `/`- `/`+ ` prefixes, `kdstat`
counts, `kdsame`. Reconstruction (same+added = target) is
property-tested against Python `difflib` counts. Full
notes: `docs/releases/v8.14.0.md`.

## What's new in v8.13.0

`stdlib/ksemver.ksh` — semantic versions in pure KSHANA:
parse/validate, precedence compare (prerelease rules,
build metadata ignored), and range satisfaction (exact,
caret, tilde, comparator sets, wildcards). The semver.org
precedence chain is test-verified. Full notes:
`docs/releases/v8.13.0.md`.

## What's new in v8.12.0

`stdlib/kurl.ksh` — URL handling in pure KSHANA:
percent-encode/decode, `kuparse` (scheme/host/port/path/
query/fragment), `kuquery` query-string map, `kubuild`
with sorted encoded params. Verified against Python
`urllib`. Full notes: `docs/releases/v8.12.0.md`.

## What's new in v8.11.0

`stdlib/ktime.ksh` — durations and retry backoff in pure
KSHANA: `ktdur("1h30m")` to milliseconds, `ktfmt` back
(round-trip verified), `ktago` relative time, and
`ktbackoff` exponential backoff with deterministic jitter.
Full notes: `docs/releases/v8.11.0.md`.

## What's new in v8.10.0

`stdlib/kenv.ksh` — `.env` parsing and typed config in
pure KSHANA: comments, `export` prefix, quoted values with
escapes, inline comments, override order, env fallback,
typed `keint`/`kebool`, and `kerequire` startup checks.
Full notes: `docs/releases/v8.10.0.md`.

## What's new in v8.9.0

`stdlib/kstats.ksh` — statistics in pure KSHANA: mean,
median, mode, population/sample variance, standard
deviation, percentile (linear interpolation), Pearson
correlation, least-squares linear regression, z-score.
Empty input and zero variance throw catchable errors.
Full notes: `docs/releases/v8.9.0.md`.

## What's new in v8.8.0

`stdlib/kds.ksh` — data structures in pure KSHANA: string
set with union/inter/diff, int min-heap (add/pop/peek),
and an LRU string cache with eviction. State lives in
array/map fields so methods mutate the caller's structure.
Full notes: `docs/releases/v8.8.0.md`.

## What's new in v8.7.0

Two more pure-KSHANA stdlib modules (runtime-in-KSHANA):
`stdlib/kcli.ksh` — CLI parsing (`--name value`,
`--name=value`, `--flag`, short clusters `-abc`, `-o=value`,
`--` separator, positionals, unknown-option detection,
usage text) and `stdlib/klog.ksh` — leveled logging to
stderr with optional file mirror and `KSHANA_LOG` env
override. Full notes: `docs/releases/v8.7.0.md`.

## What's new in v8.6.0

Montgomery `kbpowmod`. When `gcd(m, 1e9) = 1` (modulus not
divisible by 2 or 5), `stdlib/kbig.ksh` uses Montgomery
reduction (REDC over base-1e9 limbs) instead of a full
Knuth-D division per multiply; other moduli keep the
division path with identical results. Measured: 300-digit
modulus, exponent 100000 in 0.47s; 30-case fuzz vs Python
`pow()` exact on both compilers. Full notes:
`docs/releases/v8.6.0.md`.

## What's new in v8.5.0

Playground subset expansion. The browser Run interpreter now
includes pure-JS `sha1`/`sha256`/`md5` (exact native output),
unicode builtins (`ulen/uat/ucode/uchr/uslice/uvalid`),
`assert`/`assertm`, JSON handles (`jparse/jgeth/jfree`), and
`memmark/memreset/memstat/memcheck` stubs; canonical
`28_crypto` moved from unsupported to byte-identical match
(49/49 playground node tests). Full notes:
`docs/releases/v8.5.0.md`.

## What's new in v8.4.0

LSP multi-diagnostics. The self-hosted language server now
publishes every lex/parse error as diagnostics (the Python
server already did via multi-error), matching analyzer
multi-diagnostics — a bad file underlines all its errors in
the editor at once, with codes and hints. Full notes:
`docs/releases/v8.4.0.md`.

## What's new in v8.3.0

Arena reset reclaims owned buffers. Array backing buffers and
string-builder buffers (malloc/realloc, previously leaked until
exit) are now registered (while a mark is active) with a sequence
number; `memreset`
frees those registered after the mark and compacts the
registry, and `memstat()` reports `owned_buffers`/
`owned_bytes`. Buffers registered before the mark are never
freed by reset. Contract, same as arena pointers: a buffer
first allocated after the mark must not be used after reset —
grow pre-mark arrays before marking if they must survive.
Verified: 30 mark/reset rounds building 5,000-element arrays
and 6,400-char strings leave no registered buffers alive. Full notes: `docs/releases/v8.3.0.md`.

## What's new in v8.2.0

Parse multi-error. The parser now recovers at statement
boundaries (top level and inside blocks) and reports every bad
statement in one pass — one error per statement, cap 20,
deduped, text and `--json-errors` alike, identical first
errors from both compilers. With lexer (v8.1) and analyzer
(v7) multi-error, a single `kshana check` now surfaces lexical,
parse and semantic problems together instead of one retry per
error. Full notes: `docs/releases/v8.2.0.md`.

## What's new in v8.1.0

Lexer multi-error. The lexer now recovers per line and reports
every bad line in one pass (cap 20, deduped), in both compilers,
text and `--json-errors` alike — joining the analyzer's v7
multi-error. First error, codes and hints are unchanged; a
single bad line produces exactly the old output. Parse errors
are still single (statement recovery is next). Full notes:
`docs/releases/v8.1.0.md`.

## What's new in v8.0.0

Bigint at scale. `stdlib/kbig.ksh` division is now Knuth
Algorithm D over base-1e9 limbs (normalization, quotient-digit
correction, add-back; single-limb fast path) instead of decimal
long division, and multiplication is Karatsuba above 32 limbs
(schoolbook below). Measured on the development machine:
900-digit / 450-digit division 70 ms -> 0.15 ms; 5,400-digit /
2,700-digit division 2.6 ms (the old code ran out of memory
there); 27,000-digit division 60 ms and 27,000-digit square
199 ms, identity `a == q*b + r` verified. Fuzzed against
Python bigint (67 seeded cases incl. signs/edges, both
compilers). No API change. Full notes: `docs/releases/v8.0.0.md`.

## What's new in v7.9.0

Router streaming, binary responses, slowloris guard. New
builtins `tcprecvt(fd,max,ms):s` / `tlsrecvt(handle,max,ms):s`
receive with a timeout (`""` + `tcperr()`/`tlserr()` =
`"timeout"`; poll on POSIX, select on Windows, stub on WASI;
TLS timeout is socket-level, OpenSSL-buffered plaintext is not
visible to poll). `stdlib/kweb.ksh` gains streaming responses:
`%%KChunkSource{next():s}` + `krstream(code,ctype,src)` /
`krssestream(src)` + `krsse(data)` — the server pulls chunks
and sends chunked frames as they arrive, disconnect stops the
pull, KAfter is skipped for stream/binary (chunk-source state
must live in an array/map field or global, since method `self`
is a copy). Binary responses via `krbytesresp(code,ctype,
bytes:ai)` (NUL-safe, `tcpsendb`/`tlssendb`). `kr_readtimeout`
(ms, default off) bounds every router socket read, dropping
slowloris clients. Both compilers, fixpoint intact.
Full notes: `docs/releases/v7.9.0.md`.

## What's new in v7.8.0

The real compiler in the browser. `release/kshana.c` now builds
for `wasm32-wasi` (zig cc, `scripts/build_wasm.py`, ~616 KB at
`-Os`): the runtime gained `__wasi__` guards — no subprocesses,
sockets, signals or dlopen in WASI preview1, so those builtins
degrade to error-as-value, regex uses the own NFA engine, and
try/catch cannot catch there (`thr()` exits with structured
R110; the compiler itself does not use try). The playground's
new Check / Fmt / Emit C buttons run that WASM compiler through
a minimal in-memory WASI shim (`playground/kshana-wasm.js`), so
type checking, canonical verification, structured errors and C
emission in the browser are exact; Run still uses the JS subset
interpreter (native `run`/`build` need a C compiler subprocess).
Verified under node through the shim: `--version`, check ok,
check structured error, fmt, emit-c. `kshana.wasm` is a build
artifact, not committed. Both compilers, fixpoint intact.
Full notes: `docs/releases/v7.8.0.md`.

## What's new in v7.7.0

Windows regex + arena reuse. `rxm/rxf/rxr` now work on Windows:
where POSIX `regex.h` is absent the runtime embeds KSHANA's own
Thompson-NFA (Pike VM) regex engine — leftmost-longest like POSIX,
REG_NEWLINE semantics, classes/POSIX classes, `{m,n}`, alternation,
groups, and the GNU extensions `\s \S \w \W \b \B \< \>`
that glibc accepts (no backreferences). Forced on Linux via
`-DKSHANA_OWN_REGEX` it matches `regcomp` output on the test corpus
(92/93 standalone cases; the one difference is `\1`). The arena
caches freed standard 1 MiB chunks (max 8) across `memreset`, so
mark/reset loops reuse pages instead of malloc/free churn, and the
debug registry compacts on reset. `kbpow` with a negative exponent
throws instead of silently returning `"0"`. Both compilers,
fixpoint intact. Full notes: `docs/releases/v7.7.0.md`.

## What's new in v7.6.0

Websocket negotiation + zlib + round-trip fixes. New builtins
`zdef/zinf(bytes:ai):ai` (raw DEFLATE via dlopen libz,
error-as-value) and `zdefl/zinfl(bytes,flag)` (sync-flush /
partial-inflate forms for RFC 7692). `stdlib/kws.ksh` now
negotiates subprotocols (`kw_protocols` server allow-list,
`kwconnectp` client offer, `kw_negproto()`) and
permessage-deflate (`kw_deflate` server opt-in, RSV1 frames,
no-context-takeover; verified against a raw Python zlib client).
ORM reads hex-encode values in SQL, so tab/newline in TEXT values
round-trip exactly (NULL still reads as `""`). The self-hosted
LSP percent-encodes workspace URIs (space/`#`/Hindi paths match
the client's encoded URI). Stale limitation claims in README,
CHEATSHEET, SPEC, DESIGN-AI and TUTORIAL refreshed. Both
compilers, fixpoint intact.
Full notes: `docs/releases/v7.6.0.md`.

## What's new in v7.5.0

Wss + Windows sockets + migration + testing stdlib. Websocket gains
TLS: `kwservetls/kwservetlsfd` wss server, `kwconnects` (verify) /
`kwconnectsi` (explicit insecure) wss client over new raw-byte TLS
builtins `tlssendb/tlsrecvb`, plus a thread pool
(`kwservepool/kwservetlspool`, workers 1..64, bounded queue; handler
concurrency with thread-local handshake leftovers). Windows sockets
are a real Winsock2 implementation (lazy WSAStartup, compiler adds
`-lws2_32` on Windows) and TLS/SQLite load via
LoadLibraryA/GetProcAddress there — zig cc x86_64-windows-gnu
compile-verified, not yet run on a real Windows machine.
`kshana migrate [--check] [--write] [--json]` rewrites legacy/
non-canonical code to canonical form (verified before writing,
`.bak` backup); deprecated spellings (legacy Hinglish, `sach/jhooth`)
now warn W210 in `check` and fail `--strict`. New stdlib:
`kprop.ksh` property-based testing (seeded generators, edge cases,
shrinking to minimal counterexamples) and `ksnap.ksh` snapshot
testing with line diffs. Benchmark regression gate
`bench/regression.py` + `bench/baseline.json` thresholds, wired into
CI. Docs/tutorial/Termux/Intelli plugin synced to v7.5.0. Both
compilers, fixpoint intact.
Full notes: `docs/releases/v7.5.0.md`.

## What's new in v7.4.0

Websocket + arena safety + workspace tooling + a real app. New
`stdlib/kws.ksh` is an RFC 6455 websocket server/client
(`kwserve/kwconnect`, masked/fragmented/ping-pong/close, protocol
errors close 1002) over new NUL-safe raw-byte socket builtins
`tcpsendb/tcprecvb` and a `sha1()` builtin for the accept key.
Arena debug mode: `KSHANA_MEM_DEBUG=1` adds per-allocation header
magic + tail canary + registry, `memreset` poisons freed bytes
(0xDD), and `memcheck()` reports violations as JSON (off = zero
cost). The language server is workspace-wide: `workspace/symbol`,
multi-file references/rename, cross-file definition (disk scan of
the initialize root, open docs override). Formatter config:
`.kshana-fmt.json` (`indent/expand/max_line/final_newline`) plus
`--fmt-expand/--fmt-indent/--fmt-max-line` flags; new lint rules
W206-W209 (duplicate match case, constant condition,
self-assignment, no-op arithmetic). `examples/todo_api.ksh` is a
complete REST app: kweb router + SQLite (parameterized) +
bearer-token auth + JSON + validation, pool-served with a db lock.
Release artifacts: `scripts/cross_release.py` builds
linux-x86_64/linux-arm64/windows-x86_64/macos-x86_64/macos-arm64
binaries + SHA256SUMS + zip from `release/kshana.c` (binaries are
not committed; cross builds compile-verified only). Both
compilers, fixpoint intact.
Full notes: `docs/releases/v7.4.0.md`.

## What's new in v7.3.0

Server + memory + platforms. The `kweb` router gains a thread pool
(`krservepool(port,maxconn,workers)`, bounded channel queue,
keep-alive per connection; handlers run concurrently) and chunked
transfer encoding (chunked request bodies decoded with extensions/
trailers, `krchunked()` responses, `Expect: 100-continue`,
chunked+Content-Length rejected as a smuggling guard). Arena memory
gains scoped reset: `memmark()`/`memreset(mark)` free whole chunks
after a mark for bounded long-running loops, `memstat()` reports
JSON stats, and `KSHANA_MEM_REPORT=1` prints a leak report at exit;
`tlsset`/`tlsget` are thread-local string slots. Platforms, honestly:
the whole compiler (`release/kshana.c`) now cross-compiles with
`zig cc` to a Windows x86_64 PE executable and macOS x86_64/arm64
Mach-O binaries (a real unguarded `WIFEXITED` in `kshana_capture`
was found and fixed by the Windows build), plus a static
aarch64-linux-musl ELF. These binaries are compile-verified only —
not run on Windows/macOS/Android hardware. Termux packaging updated
to v7.3.0 (`termux/kshana/build.sh`, stdlib + docs installed;
install simulated with clang + fake PREFIX, device test pending).
Both compilers, fixpoint intact.
Full notes: `docs/releases/v7.3.0.md`.

## What's new in v7.2.0

Performance + platform. Maps now carry an open-addressing hash index
in both codegens (insertion/iteration order unchanged) and the
analyzer's inference/warnings use hash lookups instead of linear
scans and repeated subtree walks: self-hosted `check self/cli.ksh`
0.52s -> 0.31s, `emit-c` 1.15s -> 0.74s (medians). The HTTP router
gains keep-alive with pipelining, TLS serving (`krservetls`), a body
cap and CRLF-safe response headers; the ORM gains typed columns
(`kormtable2` with int/float/bool/text/blob + NOT NULL/UNIQUE,
validated on insert/update); YAML gains anchors/aliases/merge keys/
flow/block scalars, TOML gains `[[array-of-tables]]`/inline tables/
multiline strings, XML gains namespace resolution. Packages: hosted
git-based registry format (`docs/REGISTRY.md`), `kshana publish`,
and `kshana graph` (tree/DOT/JSON). Agent token suite
(`bench/token_suite.py`): 20 validated programs vs Python,
approx-BPE estimate 0.79x total, median 0.78x — an estimate with
stated assumptions, not a tiktoken measurement. Security re-audit
of the new router/ORM/TLS/SQLite/XML/YAML surface with injection
tests. Both compilers, fixpoint intact.
Full notes: `docs/releases/v7.2.0.md`.

## What's new in v7.1.0

Stdlib expansion (pure KSHANA, importable): bigint division/mod/gcd/
powmod (`kbig`), exact decimal + Indian-format money (`kdec`),
complete date/time with fixed tz offsets (`kdate`: ISO parse/format/
add/diff), CSV + XML (`kcsv`/`kxml`), TOML/YAML subset parsers
(`kconf`), an HTTP router framework with interface handlers and
middleware on the socket server (`kweb`, `examples/router.ksh`), and
a query builder + ORM-lite over SQLite with `?`-bound values and
validated identifiers (`korm`). Compiler self-compile profiled:
`validutf8` now uses the C `uvalid` builtin (was 44% of check time;
`check self/cli.ksh` 1.85s -> 0.72s). Fuzz: 50,000 Python-compiler
cases + 3,000x3 self-compiler cases, 0 bugs. Both compilers,
fixpoint intact. Full notes: `docs/releases/v7.1.0.md`.

## What's new in v7.0.0

Multi-error reporting, safe-by-default TLS (**breaking**:
`tlsconnect` now verifies certificates; `tlsconnecti` is the
explicit insecure opt-out), SQLite `?` parameter binding, stable
merge-sort `sortcmp`, pure-KSHANA bigint stdlib, playground sync
(bool `true`/`false`, `sorted`/`sortcmp`, generics subset) and a
refreshed benchmark suite (string builder 100k concats ~2.1 ms,
sortcmp 200k reversed ~13.5 ms). Both compilers, fixpoint intact.
Full notes: `docs/releases/v7.0.0.md`.

## What's new in v6.8.0

Generics complete, string futures, TLS, SQLite, test framework,
profiling/coverage. Both compilers, fixpoint intact.
Full notes: `docs/releases/v6.8.0.md`.

- **Generics complete**: return-context inference (`xs:as:=empty()`,
  `$mk():ai{^empty()}`, annotated arguments — expected type flows into
  generic calls, deferred across expansion rounds), generic methods
  (`$Point.pick<T>(v:T):T`), generic structs (`%Box<T>{v:T}` with
  `Box{42}`, `c:Box<s>`, `aBox<i>`, methods `$Box<T>.get():T` and
  generic methods on them `$Box<T>.pick<U>(v:U):U`, generic functions
  over `Box<T>`). Monomorphized identically in both compilers.
- **String futures**: `futs(f,arg):us` starts `$f(s):s` on a thread;
  `awaits`, `awaitts(f,ms):as` (`["1",v]`/`["0",""]`), `futdone`
  (ui or us), `futsall(fs:aus):as`, `futsrace(fs:aus):s`.
  `examples/async_http.ksh` fetches URLs in parallel.
- **Generic HTTP**: `hreq(method,url,body,headers:as):s` — any method,
  body and headers via curl (joins `hget/hpost/hgeth/hposth/hhead`).
- **TLS/HTTPS**: `tlslisten(port,cert,key)`, `tlsaccept/tlsacceptt`,
  `tlsconnect` (no cert verify — dev/self-signed), `tlsconnectv`
  (CA + hostname verify), `tlssend/tlsrecv/tlsclose/tlsport/tlserr`.
  OpenSSL is loaded at runtime via `dlopen` (libssl.so.3/.so/.1.1,
  .dylib) — no link-time dependency; missing library = -1 +
  `tlserr()`. `examples/tls_echo.ksh`. POSIX; Windows stubs error.
- **SQLite**: `sqlopen(path)` (`":memory:"` ok), `sqlexec(db,sql)`,
  `sqlquery(db,sql):as` (rows, columns tab-joined, NULL = ""),
  `sqlclose`, `sqlerr()`. libsqlite3 via `dlopen`, error-as-value.
  No parameter binding yet — escape values yourself. `stdlib/kkv.ksh`
  is a no-library file-backed KV store in pure KSHANA.
- **Test framework**: `assert(cond)`/`assertm(cond,msg)` builtins
  (catchable `R112`), `kshana test [file|dir]` discovers
  `*_test.ksh`/`test_*.ksh` recursively, runs each `$test_*()` in a
  try/catch, PASS/FAIL per test + summary, `--json`, exit code.
  Files without `$test_*` run as-is (top-level asserts).
  `examples/math_test.ksh`.
- **Profiling/coverage**: `kshana prof file.ksh` (or `--prof`) prints
  per-function call counts + inclusive total_ms to stderr;
  `--coverage` prints statement-line coverage + uncovered lines.
  Both combine; `main` included.

## What's new in v6.7.0

Sockets, futures, Unicode, generics. Both compilers, fixpoint intact.
Full notes: `docs/releases/v6.7.0.md`.

- **TCP sockets**: `tcplisten(port)` (0 = ephemeral, read it back with
  `tcpport`), `tcpaccept`/`tcpacceptt(srv,ms)`, `tcpconnect(host,port)`,
  `tcpsend`, `tcprecv`, `tcpclose`, `tcperr()` — error-as-value
  (fd or -1), no exceptions. `examples/webserver.ksh` is a real HTTP
  server on a socket (`kshana run examples/webserver.ksh -- 8080`,
  then curl it; `/namaste` serves Hindi text). POSIX; Windows stubs
  return -1 with `tcperr()` set. `hush(true)` opens no sockets.
- **Futures**: `fut(f,arg):ui` starts `$f(i):i` on a thread (over
  `spn`); `await(f)` joins and consumes, `awaitt(f,ms)` returns
  `[1,value]`/`[0,0]`, `futdone(f)` peeks, `futall(fs:aui):ai` joins
  in order, `futrace(fs:aui)` joins the first to finish. `ui` is a
  real type (future-of-int); `aui` arrays of futures work everywhere
  arrays do.
- **UTF-8 codepoints**: `ulen` (codepoints, not bytes), `uat`,
  `ucode`, `uchr`, `uslice`, `uvalid`. Hindi text counts correctly:
  `ulen("नमस्ते")` is 6 while `|"नमस्ते"|` is 18 bytes. Invalid bytes
  decode as one U+FFFD step; `uvalid` is strict.
- **Generics v1**: `$id<T>(x:T):T{^x}`, `$first<T>(a:aT):T{^a[0]}`,
  `$pair<T,U>(...)` — monomorphized per call-site type set in both
  compilers (identical clones, fixpoint intact). Type arguments are
  inferred syntactically from literals, array/map literals, annotated
  or syntactically-typed variables, struct literals and nested
  generic calls; if inference fails the error says to annotate the
  argument. Uninstantiated templates are not type-checked.
- **LSP rename/references**: `textDocument/references`,
  `prepareRename` and `rename` (document-local, skips strings and
  comments, rejects builtin/keyword new names). VS Code extension
  v0.4.0 registers reference + rename providers.
- **Docs site**: `python3 scripts/build_docs.py` generates static
  HTML from `docs/*.md` + README/SPEC/DESIGN-AI into `docs/site/`,
  including an examples gallery (`examples.html`).

## What's new in v6.6.0

The remaining known gaps, closed. Both compilers, fixpoint intact.
Full notes: `docs/releases/v6.6.0.md`.

- **`--fast` mode**: `kshana --fast run/build/emit-c` drops frame
  pointers, the sibling-call ban and `noinline`, so user functions
  inline and tail-call. Measured fib(35): **73 ms default** (exact
  stack traces) → 44 ms (sibling calls only) → **24 ms `--fast`**
  (= the no-trace baseline). Default stays exact-trace because agents
  repair from traces; `--fast` trades trace fidelity (inlined/tail
  frames may merge) for speed and constant-stack tail recursion.
- **String speed**: one-pass `sp` split, first-byte-scan `cnt`,
  raw (non-zeroed) arena buffers for fully-overwritten strings,
  manual `ts(int)`. String benchmark **89 ms → ~51 ms, now 1.31x
  faster than CPython** (was 0.74x).
- **String channels**: `chnews/chsends/chrecvs/chsendts/chrecvts`
  (timed receive returns `["1",value]`/`["0",""]`); mixing int and
  string channel ops is structured `R111`. Struct channels are still
  not supported — send a serialized string.
- **Int-key maps**: `ni/ns/nf/nb/nai/nPoint` mirror `mi/...`
  (`m:ns:={1:"a"}`, `m[3]="c"`, `@k:m` yields int keys, `mkeys`
  returns `ai`). Literals infer the key kind; mixed keys are a
  compile error.
- **REPL without repeated side effects**: session replay now runs
  under the new `hush(true)` dry-run mode — prior `!`/`out`/`err`
  output is suppressed and side-effect builtins
  (`fw/fa/sys/sh/shc/hpost*/mkd/rm/cp/mv/slp`) are no-ops, so only
  the new entry executes for real. `hush(b):b` is also a normal
  builtin (returns the previous state).
- **LSP**: incremental sync (kind 2, ranged edits; full-text still
  accepted) and `textDocument/definition` (functions, methods,
  structs, interfaces, variables). VS Code extension v0.3.0 sends
  ranged changes and registers a definition provider.
- **Deep-recursion safety**: a SIGSEGV/SIGBUS guard on an alternate
  signal stack turns stack overflow into structured `R110` JSON
  (exit 1) instead of a segfault. POSIX only; `--fast` tail calls
  avoid the overflow for tail-recursive code.

## What's new in v6.5.0

Release process, a much bigger playground, runtime-in-KSHANA stdlib
modules, and community files. No language syntax changes; the only
compiler change is the version string, in both compilers, fixpoint
intact. Full notes: `docs/releases/v6.5.0.md`, history in
`CHANGELOG.md` (reconstructed back to v3.0.0).

- **Playground**: `playground/index.html` (single file, open it) now
  interprets most of the language in JavaScript — nested arrays, maps,
  structs, methods, embedding, interfaces, Result, match, try/catch,
  `**`, `map/flt/red`, and the pure builtins (math/string/JSON/
  base64/hex/char/random/time). 26 of the 38 canonical test programs
  produce byte-identical output to the native compiler; the rest need
  stdin/files/modules/threads/locks/crypto/HTTP and fail with an
  honest subset error. Compiling the real compiler to WebAssembly was
  attempted: clang has a wasm32 target in the build environment but no
  WASI sysroot/Emscripten, and the compiler C needs libc, pthreads and
  `popen` — evidence and subset scope in `playground/README.md`.
  Tests: `node playground/test_playground.js` (44 checks).
- **Runtime in KSHANA**: `stdlib/kjson.ksh` is a full JSON
  parser/serializer written in KSHANA (mutable `KJson` value tree,
  `kjparse`/`node.get("a.b.0")`/`node.stringify()`), and
  `stdlib/kstr.ksh` adds string utilities (`kslev`, `ksslug`,
  `kswords`, `kswrap`, …). Import them like any module
  (`&"stdlib/kjson.ksh"`). Compared against the C builtins in
  canonical test 38; demo in `examples/stdlib_kshana.ksh`. The KSHANA
  JSON module is ~13x slower than the C builtins and normalizes
  numbers (`2.50` → `2.5`); what stays in C and why (arena, I/O,
  threads, regex, crypto, stack trace) is in
  `docs/RUNTIME-KSHANA.md`.
- **Release process**: `CHANGELOG.md`, semver policy + tag guide in
  `docs/RELEASING.md`, release-notes drafts in `docs/releases/`, and
  `scripts/check_version.py`, which fails if any version string in the
  repo disagrees with the compiler's.
- **Community**: `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, root
  `SECURITY.md` (trust model + reporting; audit in
  `docs/SECURITY.md`), GitHub issue/PR templates.

## What's new in v6.4.0

A hardening release: fuzzing, sanitizers, a security audit, benchmarks
and CI — in both compilers, fixpoint intact. Details:
`docs/SECURITY.md`, `bench/README.md`, `docs/LLVM.md`, `ci/README.md`.
Tests: `tests-symbol/run_v64_tests.py` (70 checks, both compilers) and
`tests-symbol/fuzz_compiler.py` (seeded mutation fuzzing).

- **Fuzz + ASan/UBSan**: 20,000 mutated programs through the Python
  compiler and 2,400 through the self-hosted compiler under
  ASan/UBSan, zero crashes/hangs after fixes. Bugs found and fixed:
  `hex("")` returned unterminated garbage; `rpt()`/`padl()` size
  overflow was a heap overflow (now R102); ~10k nested parens segfaulted
  the self-hosted compiler and ~20k operator chains hung both —
  nesting is now capped at depth 1000 with structured error **E105**;
  int literals above int64 max and `1e999` are E105 instead of invalid
  C or silent saturation; invalid UTF-8/NUL source is a clean E100 in
  both compilers (was a traceback / silent truncation). Lex errors now
  carry the same message and code from both compilers. The arena
  allocator zero-fills.
- **Security**: HTTP builtins only speak http/https
  (`hget("file:///etc/passwd")` is blocked, redirects included), POST
  bodies starting with `@` are sent literally (no curl file read),
  CR/LF headers are rejected. Package names, git URLs/refs, locked
  commits and GitHub shorthand are validated (no `../`, `ext::`,
  option injection); `pkg:` imports cannot escape the packages
  directory. Shell quoting of curl arguments was already correct and
  is now regression-tested. `sh()`/`fr()` remain deliberate
  capabilities — see the trust model in `docs/SECURITY.md`.
- **Performance**: the self-hosted compiler's lexer was O(n²) on long
  lines and AST child access O(n²) for many-child nodes:
  `check self/cli.ksh` ~750–1460 ms → ~410–510 ms; a 5,000-element
  array literal ~800 ms → ~63 ms. Runtime `sp()` splits into one
  shared buffer and `jn()` no longer strcat-loops. Public bench suite
  in `bench/` (`run_bench.py` prints the table): fib(35) 74 ms (21x
  Python), sort 200k 44 ms, json 72 ms, string 89 ms (0.74x Python —
  honest), thread 73 ms.
- **LLVM**: assessed, not built — `CC=clang` already runs the
  generated C through LLVM with mixed results vs gcc (within ~20%);
  a direct IR backend would double codegen in both compilers.
  Evidence and the future plan: `docs/LLVM.md`.
- **CI**: a complete GitHub Actions workflow (all suites on gcc+clang,
  fixpoint, fuzz smoke, ASan/UBSan job) is ready in
  `ci/github-actions.yml`. It is not in `.github/workflows/` because
  the maintaining automation lacks write permission there (403);
  `ci/README.md` is the one-minute enable guide for the repo owner.
- **Breaking**: `hget`/`hpost`/`hcode` on `file://` (or any
  non-http/https URL) now fail; nesting deeper than 1000 and
  out-of-range numeric literals are compile errors.

## What's new in v6.3.0

An LSP server, a real interactive debugger, and a platform portability
pass — in both compilers, fixpoint intact. Tests:
`tests-symbol/run_v63_tests.py` (protocol + debugger + platform audit,
both compilers).

- **LSP**: `kshana lsp` is a stdio JSON-RPC language server:
  diagnostics from the real parser+analyzer (imports expanded, stable
  error codes + hints), hover (all 147 builtins documented, plus
  document symbols), completion (builtins/keywords/types/snippets/
  document symbols), document symbols, and formatting. Full-document
  sync; positions are byte offsets. The VS Code extension in
  `vscode-kshana/` is now an LSP client for it (no npm dependencies;
  `kshana.serverPath` setting).
- **Interactive debugger**: `kshana debug file.ksh` (or
  `kshana run --break 12 --break fib file.ksh`) stops at entry, then at
  line/function breakpoints. Commands on stdin, prompt on stderr:
  `b <line|fn>`, `clear`, `info`, `c`, `s` (step), `n` (next, over
  calls), `p <var>`, `vars`, `bt`, `q`, `help`. Variable values come
  from per-frame tables codegen registers in `--debug` builds
  (params+locals, globals in main). `kshana run --debug` still just
  traces; a `--debug` binary also honours `KSHANA_DBG=1` /
  `KSHANA_BREAK=12,fib` at runtime. New builtin `rdb(n):s` reads
  exactly n stdin bytes (the LSP framing primitive).
- **Platforms**: Windows portability guards in the generated C
  (own regex engine since v7.7, `mkdir`/`realpath`/`localtime`/`sysconf`/`HOME`/`TEMP`
  fallbacks, `.exe` output naming), `_XOPEN_SOURCE`/`_DARWIN_C_SOURCE`
  so clang no longer errors on implicit `realpath`, and POSIX
  `getline` replaced with a portable reader. Honest status below.

### Platform matrix (v7.7.0, honest)

| Platform | Status | Evidence |
|---|---|---|
| Linux x86_64, gcc | **tested** | full test suites + fixpoint |
| Linux, clang 23 | **tested** (simulates the macOS compiler family, not macOS) | whole compiler C builds with `-Werror=implicit-function-declaration`; LSP/debugger smoke |
| Termux/Android, clang | supported by design; install simulated, real device pending | `$TMPDIR` temp files, cc/gcc/clang detection; `install.sh --prefix $PREFIX` simulated with clang + fake PREFIX (fib smoke ok); Termux package prepared in `termux/` |
| macOS, clang (arm64/x86_64) | **compile-verified, not run** — no Mac available | zig cc cross-compiles x86_64 + arm64 Mach-O from `release/kshana.c` (v7.3+); POSIX APIs used exist on Darwin; real-Mac run pending |
| Windows, mingw-w64 gcc/clang | **compile-verified, not run** — no Windows machine here | zig cc cross-compiles x86_64 PE (compiler + programs); real Winsock2 sockets (v7.5), TLS/SQLite/zlib via LoadLibrary, own regex engine (v7.7); needs winpthreads; real-Windows run pending |
| Windows, MSVC / native cmd | **unsupported** | generated C uses GNU statement expressions; the CLI shells out with POSIX quoting, so use MSYS2/Git Bash |

## What's new in v6.2.0

Struct embedding + interfaces, a Result type, always-on stack traces, and
a real package manager — in both compilers, fixpoint (byte-identical
emitted C) intact. Demo in `examples/v62.ksh`; full semantics in
[SPEC.md](SPEC.md#11-v62-additions--embedding-interfaces-result-stack-trace-packages).

```kshana
%Animal{name:s,legs:i}
$Animal.speak():s{^self.name+" bolta hai"}
%Dog{+Animal,breed:s}                 # embedding: fields+methods promoted
%%Shape{area():i,name():s}            # interface (method set)
%Rect:Shape{w:i,h:i}                  # implements: verified at compile time
$Rect.area():i{^self.w*self.h}
$Rect.name():s{^"rect"}
shapes:aShape:=[Rect{3,4}]            # concrete values box into Shape
$divr(a:i,b:i):ri{?b==0{^bad("zero")};^ok(a/b)}   # Result type ri
!divr(10,2),divr(1,0).orelse(-1)      # ok(5) -1
```

- **Embedding (composition)**: `%Dog{+Animal,breed:s}` flattens Animal's
  fields in order (`Dog{"rex",4,"lab"}`), promotes fields and methods
  (own method wins; ambiguous promotion is a compile error), converts
  implicitly `Dog` → `Animal` where Animal is expected, and `d.Animal`
  reads/writes the embedded part. No vtables, no class hierarchy.
- **Interfaces**: `%%Shape{area():i}` declares a method set;
  `%Rect:Shape{...}` is verified at compile time (missing/mismatched
  methods are listed). Concrete structs box into interface values
  anywhere a Shape is expected (`aShape`, `mShape`, params, returns);
  dispatch is a generated switch. Interfaces can embed interfaces
  (`%%Sized{+Shape,perimeter():i}`). Calling a method on an empty
  (nil) interface value is catchable **R109**. Signature match is exact
  types — annotate interface methods.
- **Result**: recursive `r<elem>` (`ri`, `rs`, `rPoint`, `rai`, `rri`).
  `ok(v)` / `bad("msg")` construct (bad needs an expected-type context:
  annotation/return/parameter), read-only `.ok/.val/.err` (nil-safe),
  `.orelse(d)`, `.map(f)`, `.then(f)` (f: T → rU), `.must()` throws
  catchable **R108**. Prints as `ok(3)` / `bad("msg")`. Reference
  semantics like arrays/maps; default is a nil result.
- **Stack trace always on**: runtime-error JSON always carries
  `"stack":[...]` and `trace()` returns the last error's stack
  (`"main:1 > outer:3 > inner:1"`, line = function definition line) —
  no `--debug` or `??` needed. Implemented by walking the frame-pointer
  chain (zero per-call instrumentation; user functions are `noinline`
  and sibling-call optimization is off so frames are exact). Measured
  fib(35): 75ms vs 24ms without trace support vs 156ms for the old
  per-call tracking — always-on and 2.1x faster than the old opt-in.
- **Package manager**: semver constraints (`@^1.2.0`, `@~1.2`, `@>=1,<2`,
  `@1.2.x`, exact), branch pins (`#dev`), manifest `kshana.json` with
  transitive dependencies, lockfile `kshana.lock` (`install --locked`
  reproduces exact ref+commit), registry index `kshana-index.json`
  (bare names resolve through it; `--index` / `$KSHANA_INDEX` /
  `./kshana-index.json` / `~/.kshana/index.json`), and
  `install`/`list`/`remove`/`update` with versions shown.

## What's new in v6.1.0

Nested arrays, string-key maps, and locks/channels — in both compilers,
fixpoint (byte-identical emitted C) intact. Demo in `examples/v6.ksh`;
full semantics in [SPEC.md](SPEC.md#10-v61-additions--nested-arrays-maps-lockschannels).

```kshana
a:=[[1,2],[3,4]];a[0][1]:=9;a[1]<<6;!a
m:={"x":1};m["z"]:=3;!m,|m|,mget(m,"no",42)
lk:=lnew();lock(lk);unlock(lk)
ch:=chnew(2);chsend(ch,7);!chrecv(ch)
```

- **Nested arrays**: recursive type spelling `a<elem>` — `aai`, `aas`,
  `aaPoint`, `ami`. Literal/index/assign/push/length/iterate/print/
  equality/slice all compose; write-through chains (`a[0][1]:=v`,
  `a[0]<<v`, `a[0].x:=v`) and structured bounds errors (R101) included.
- **Maps**: recursive `m<value>` — `mi`, `ms`, `mai`, `mPoint`, `mmi`.
  String keys, insertion-order iteration/print, `+` merge (right wins),
  key-based equality, `mhas/mdel/mkeys/mget`; missing key is catchable
  R104. Empty map needs annotation: `m:mi:={}`.
- **Locks**: `lnew/lock/unlock/ltry` on error-checking pthreads mutexes —
  recursive lock / foreign unlock is catchable R106 instead of a silent
  deadlock. (Multi-lock ordering deadlock can still block; `ltry` is the
  escape hatch.)
- **Channels**: `chnew(cap)` (0 = rendezvous), `chsend/chrecv`, timed
  `chsendt/chrecvt` (false / `[0,0]` + `fe()` on timeout), `chclose`
  wakes everyone (senders R107, receivers drain then R107). Int values,
  matching `spn`'s `(int)->int` thread model.
- Try/catch, `fe()`, RNG and call-stack state are now per-thread.

## What's new in v6.0.0

Struct methods, try/catch, real threads, a package manager, a REPL, a
debug trace, and a much bigger stdlib — in both compilers, fixpoint
(byte-identical emitted C) intact. Full details + limits in
[SPEC.md](SPEC.md#9-v60-additions--methods-trycatch-concurrency-packages-repl);
demo in `examples/v6.ksh`.

```kshana
%Point{x:i,y:i}
$Point.dist2():i{^self.x*self.x+self.y*self.y}
p:=Point{3,4}
!p.dist2(),2**10,sha256("abc")
??{thr("boom")}:{!ex()}
$sq(n:i):i{slp(50);^n*n}
a:=spn(sq,7);b:=spn(sq,8);!join(a),join(b)
```

- **Methods**: `$Point.dist()` with implicit `self`, called as `p.dist()`.
  No inheritance — composition is the pattern.
- **Try/catch**: `??{ }:{ }` catches `thr("msg")`, index errors (R101) and
  division by zero (R103, now a structured error instead of a crash);
  `ex()` is the message. Uncaught errors are one JSON line with
  code/severity/message/line/stack.
- **Concurrency**: `spn(f,arg)`/`join(h)` on real pthreads for
  `$f(i):i` functions. (Locks/channels arrived in v6.1.0, above.)
- **Stdlib**: trig/log/exp, `clamp`, `**`, string pad/repeat/reverse/
  count/capitalize/title, file size/mtime/abs-path, HTTP with custom
  headers (`hgeth`/`hposth`/`hhead`), SHA-256/MD5 (own C code, no
  OpenSSL), base64, hex, UUID, `rln`/`tty`/`out` for interactive I/O.
- **REPL**: `kshana repl` — stateful, bare expressions print, errors
  don't kill the session (`:q`, `:reset`).
- **Packages**: `kshana install user/repo` clones into
  `~/.kshana/packages/`; `&"pkg:name"` imports it. `list`/`remove`
  included; no version resolution yet.
- **Debugger**: `kshana run --debug` traces every line + function entry
  to stderr. Since v6.3.0 `kshana debug` / `--break` adds interactive
  breakpoints, step/next, and variable printing (see above).
- **`--strict-canonical`**: `--canonical` plus single-quote strings,
  `++`/`--`, `->`, and number underscores rejected.
- **Formatter** preserves comments (own line before the next statement)
  and stays idempotent over the whole corpus.

## Quick start

Requirements: any C compiler (`cc`/`gcc`/`clang`). **Python is not needed** —
the compiler ships as a single generated C file, `release/kshana.c`
(the KSHANA-written compiler from `self/`, emitted as C), and one command
builds the native `kshana-bin` (~0.8 MB on linux-x86_64, first build
~13-17s). Every command below was run verbatim in the v8.53 first-run
audit:

```bash
./install.sh                          # build ./kshana-bin, no Python
./kshana-bin doctor                   # check cc/curl/git/cache/stdlib
./kshana-bin run examples/agent.ksh   # first program: prints 6765
echo '!"hello",40+2' > hello.ksh
./kshana-bin run hello.ksh            # hello 42
./kshana-bin check --canonical --json-errors hello.ksh   # verifier, JSON errors
./install.sh --prefix ~/.local        # optional: ~/.local/bin/kshana + stdlib
kshana doctor                         # same check for the installed binary
kshana --help                         # all commands; kshana help run for one
kshana version                        # Kshana 8.57.0
printf '3\n1\n2\n' | ./kshana-bin run examples/data.ksh   # stdin stats demo
./kshana build demo.ksh               # build a native binary (./demo)
./kshana build demo.ksh -o myapp      # choose the binary name
./kshana run --json file.ksh          # structured output + exit code
./kshana run --no-cache file.ksh      # binary cache band (default: cache on)
./kshana fmt file.ksh                 # rewrite to canonical form (-w in place)
./kshana check --strict file.ksh      # unused/unreachable/missing-return = error
./kshana repl                         # interactive REPL (state, expr prints)
./kshana install user/repo@^1.2.0     # semver package -> ~/.kshana/packages/repo
./kshana install                      # manifest deps (kshana.json) + write kshana.lock
./kshana install --locked             # reproduce lockfile exactly
./kshana update                       # re-resolve installed packages
./kshana run --debug file.ksh         # line/function trace + error stack
./kshana debug file.ksh               # interactive debugger (b/c/s/n/p/bt)
./kshana run --break 12 --break fib file.ksh  # debugger with breakpoints
./kshana lsp                          # language server (stdio JSON-RPC)
./kshana run examples/app.ksh         # structs + modules + file I/O demo
./demo                                # run the binary directly, no Python needed
```

Stdlib modules import from anywhere (v8.53): `&"stdlib/kjson.ksh"`
resolves relative to your file first, then `$KSHANA_STDLIB`,
exe-relative `stdlib/` and `../share/kshana/stdlib` (where
`install.sh --prefix` puts them), `~/.kshana/stdlib`,
`~/.local/share/kshana/stdlib`, and `./stdlib`. `kshana doctor`
shows which directory was found. Start-here examples, in order, are
indexed in [`examples/README.md`](examples/README.md).

Once built, the binary is a real native executable: running it needs
neither Python nor KSHANA, only the operating system. The `./kshana`
launcher uses `./kshana-bin` when present and only falls back to the
Python seed in `bootstrap/` (kept for history/reference) when it is not.
See [release/README.md](release/README.md).

### Termux (Android)

Termux has no `/tmp` and usually no `gcc` (it ships `clang`), so since
v5.1.2 (shipped in v5.2.0) the compiler writes its temp files under `$TMPDIR`
(`$PREFIX/tmp` on Termux, `/tmp` elsewhere) and picks the first C
compiler it finds among `cc`/`gcc`/`clang` (override with `$CC` or
`--cc`). Install:

```bash
pkg install clang git
git clone https://github.com/spidertox/kshana
cd kshana
./install.sh --prefix "$PREFIX"
kshana run examples/data.ksh
```

## Docs and tooling

- [docs/AGENT-QUICKSTART.md](docs/AGENT-QUICKSTART.md) — one page for AI agents: load order, canonical rules, error-JSON repair loop
- [docs/TUTORIAL.md](docs/TUTORIAL.md) — learn KSHANA end to end
- [docs/SYMBOLS.md](docs/SYMBOLS.md) — every symbol in depth
- [docs/CHEATSHEET.md](docs/CHEATSHEET.md) — one-page builtin reference
- [docs/grammar/](docs/grammar/README.md) — GBNF grammar + JSON schema for
  constrained generation (llama.cpp-style)
- [docs/examples-real2/](docs/examples-real2/README.md) — real programs:
  a log file processor and a static web server (verified on v6.0.0)
- [playground/index.html](playground/index.html) — browser playground
  (JavaScript subset interpreter, not the full compiler; open the file;
  scope + WASM attempt in [playground/README.md](playground/README.md))
- [stdlib/](docs/RUNTIME-KSHANA.md) — runtime-in-KSHANA modules
  (`kjson.ksh` JSON tree, `kstr.ksh` string utils) + what stays in C
- [CHANGELOG.md](CHANGELOG.md) — release history back to v3.0.0;
  [docs/RELEASING.md](docs/RELEASING.md) — semver policy + tag guide
- [CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) ·
  [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- [vscode-kshana/](vscode-kshana/README.md) — VS Code extension source
  (highlighting + snippets + LSP client for `kshana lsp`; build the
  `.vsix` with `vsce package`)
- [termux/kshana/](termux/kshana/SUBMIT.md) — Termux package files
  (`build.sh` + submission guide; not yet submitted upstream)

## Benchmarks

Measured on the development machine; see `bench/` to reproduce.

**Runtime** — `fib(35)` recursion, a workload the compiler cannot optimize
away:

| | Time |
|---|---:|
| KSHANA native | **75 ms** |
| Python | **1.58 s** |
| Speedup | **~21x** |

Since v6.2.0 the stack trace is always on (frame-pointer walk, user
functions `noinline`, sibling-call optimization off), which costs
fib(35) 24ms → 75ms on this machine; the old opt-in per-call tracking
measured 156ms for the same program, so always-on traces are 2.1x
cheaper than the previous mechanism. Recursion-heavy code pays the
most; straight-line code is unaffected.

A loop-sum benchmark (`1..100,000,000`) runs in 0.84 ms natively versus
9.70 s in Python, but `gcc -O2` optimizes that particular loop toward a
closed form, so the fib figure above is the honest estimate of native-code
speed.

**Token efficiency** — same data-processing program in both languages
(`bench/token_compare.py`):

| Variant | Characters | Approx. BPE tokens |
|---|---:|---:|
| KSHANA canonical | 111 | ~87 |
| Python | 202 | ~111 |

That is roughly **0.78x the tokens** and **0.55x the characters**. Note:
token counts are an approximate-BPE estimate with stated assumptions, not a
measured `tiktoken` count. The larger win on small programs is structural:
half the characters, no indentation, one spelling per construct, and errors
that do not burn retries.

## Architecture

```
.ksh source
    |
    v
Lexer            hand-written, indentation-aware (legacy) + sigil tokens
    |
    v
Parser           recursive descent, precedence climbing -> AST
    |
    v
Analyzer         scope collection, iterative type inference, semantic checks
    |
    v
C code generator AST -> C11 source
    |
    v
gcc -O2          native machine-code binary
```

The real compiler is written in KSHANA itself and lives in `self/`
(`self/cli.ksh` plus libraries). The original Python implementation in
`bootstrap/compiler.py` is kept only as history/reference. You do not need
it: `release/kshana.c` is the KSHANA-written compiler emitted as C, so any
C compiler builds the native binary directly, and KSHANA then compiles itself.
The seed compiler is one file, `bootstrap/compiler.py` (~3,250 lines, Python standard
library only). Runtime allocations go through an arena allocator that is
freed at process exit; out-of-memory is a structured `R102` error.

## Tests

```bash
python3 tests/run_tests.py               # 8 legacy-syntax tests
python3 tests-symbol/run_tests.py        # 48 canonical tests (structs, match, modules, v6, maps, stdlib, ...)
python3 tests-symbol/run_fmt_tests.py    # 55 formatter idempotence checks
node playground/test_playground.js       # 47 playground subset checks (node)
python3 scripts/check_version.py         # version strings consistent
python3 tests-symbol/run_v6_tests.py     # 13 REPL/package/strict/debug/HTTP-header checks
KSHANA_BIN=/tmp/kshana-stage1 python3 tests-symbol/run_v62_tests.py  # 54 embedding/iface/Result/trace/package checks (both compilers)
KSHANA_BIN=/tmp/kshana-stage1 python3 tests-symbol/run_v63_tests.py  # 50 LSP/debugger/platform checks (both compilers)
KSHANA_BIN=/tmp/kshana-stage1 python3 tests-symbol/run_v64_tests.py  # 70 fuzz-regression/security/memory checks (both compilers)
KSHANA_BIN=/tmp/kshana-stage1 python3 tests-symbol/run_v66_tests.py  # 44 fast/channels/int-maps/hush/LSP/guard checks (both compilers)
KSHANA_BIN=/tmp/kshana-stage1 python3 tests-symbol/run_v67_tests.py  # 41 sockets/futures/UTF-8/generics/LSP-rename/docs checks (both compilers)
KSHANA_BIN=/tmp/kshana-stage1 python3 tests-symbol/run_v68_tests.py  # 42 generics/string-futures/assert/test-framework/TLS/SQLite/hreq/prof checks (both compilers)
KSHANA_BIN=/tmp/kshana-stage1 python3 tests-symbol/run_v69_tests.py  # 44 external-report fix checks (both compilers)
KSHANA_BIN=/tmp/kshana-stage1 python3 tests-symbol/run_v70_tests.py  # 18 multi-error/SQLite-bind/TLS-verify/sortcmp/bigint checks (both compilers)
KSHANA_BIN=/tmp/kshana-stage1 python3 tests-symbol/run_v71_tests.py  # 12 checks (both compilers)
KSHANA_BIN=/tmp/kshana-stage1 python3 tests-symbol/run_v72_tests.py  # 12 checks (both compilers)
KSHANA_BIN=/tmp/kshana-stage1 python3 tests-symbol/run_v73_tests.py  # 26 arena-scope/router-pool/chunked/termux/cross checks (both compilers)
KSHANA_BIN=/tmp/kshana-stage1 python3 tests-symbol/run_v74_tests.py  # 76 websocket/arena-debug/LSP-workspace/fmt-config/lint/todo checks (both compilers)
KSHANA_BIN=/tmp/kshana-stage1 python3 tests-symbol/run_v75_tests.py  # 40 wss/ws-pool/windows/migrate/kprop/ksnap/bench-gate checks (both compilers)
python3 tests-symbol/fuzz_compiler.py --cases 5000  # seeded mutation fuzzing (add KSHANA_BIN + --self-cases for the self compiler)
python3 self/compare_lexer.py            # KSHANA lexer vs Python lexer, token-for-token
python3 self/compare_expr.py             # KSHANA expression parser vs Python parser
python3 self/compare_ast.py             # KSHANA parser vs Python parser, AST-for-AST
self/bootstrap.sh                        # fixpoint: KSHANA compiler compiles itself
python3 self/run_self_tests.py /tmp/kshana-stage1  # all suites under the self-compiler
python3 tests-symbol/run_v4_tests.py     # 8 strict/JSON-error/import-cycle checks
```

Every test program is compiled to a native binary and verified against its
expected output. Latest run (v8.65.0): **8/8 legacy, 118/118 canonical,
126/126 formatter, 8/8 v4, 13/13 v6, 54/54 v6.2 (both compilers),
50/50 v6.3 LSP/debugger/platform (both compilers),
70/70 v6.4 fuzz-regression/security/memory (both compilers),
44/44 v6.6, 41/41 v6.7, 42/42 v6.8, 44/44 v6.9, 18/18 v7.0,
12/12 v7.1, 12/12 v7.2, 26/26 v7.3, 76/76 v7.4, 40/40 v7.5,
18/18 v7.6, 8/8 v7.7 own-regex/arena-cache, 8/8 v7.8 WASM
compiler, 8/8 v7.9 recvt/kweb-stream/binary/slowloris, 6/6
v8.0 bigint fuzz, 10/10 v8.1 lexer multi-error, 14/14 v8.2 parse multi-error, 4/4 v8.3 owned-buffer registry, 8/8 v8.4 LSP
multi-diagnostics (both compilers), 5/5 v8.5 playground,
6/6 each v8.6-v8.24 and v8.26-v8.38 stdlib suites, 7/7 v8.25,
22/22 v8.39 LSP URI canonicalization (both compilers),
12/12 v8.40 ORM exact round-trip (both compilers),
6/6 v8.41 kmsgpack MessagePack oracle corpus (both compilers),
9/9 v8.42 HTTP/2 client offline h2c oracle (both compilers),
25/25 v8.43 HTTP/2 h2c server + WSS regression per compiler
(curl/node/raw-frame oracle, offline),
14/14 v8.44 TLS ALPN + HTTPS HTTP/2 server per compiler
(curl --http2/--http1.1 https + raw ssl oracle, offline),
7/7 v8.45 kcron cron parser + next-run per compiler
(Python datetime brute-force oracle, offline),
9/9 v8.46 kjwt JWT HS256 sign/verify per compiler
(Python hashlib/hmac oracle + jwt.io classic token, offline),
9/9 v8.47 kotp HOTP/TOTP per compiler
(RFC 4226/6238 vectors + Python hashlib/hmac oracle, offline),
8/8 v8.48 kpass PBKDF2 password hashing per compiler
(published vectors + Python hashlib.pbkdf2_hmac oracle, offline),
12/12 v8.49 CSPRNG builtin per compiler (shape/contract +
distinctness sanity, offline),
15/15 v8.50 khkdf HKDF + cache/string-perf/WS-deflate
maturity fixes per compiler (RFC 5869 vectors + Python
hmac/hashlib oracle, cache regression, slen/kjson
correctness, WS zip-bomb cap, offline),
6/6 v8.51 string/stdlib perf round 2 per compiler
(accumulator alias-safety probes, Python csv oracle, kxml
oracle/entities/errors, loose perf-smoke thresholds,
offline),
14/14 v8.52 package/router security round 2 per compiler
(symlink-escape installs, publish index symlink, remote-index
local source, cache poisoning, lockfile tamper, 20-case strict
router parsing over real sockets, slowloris, krstaticfile
containment, offline),
12/12 v8.53 first-run experience per compiler + install.sh
prefix simulation (doctor/help/version, did-you-mean, stdlib
search path, cc-missing, registry worked example, offline),
12/12 v8.54 cold-start per compiler + install.sh smoke/warm
simulation (cold 333ms was 3,653ms, bg runtime warm, stale-cache/
lock/empty-entry/cc-fingerprint regressions, offline),
49/49 v8.55 agent error ergonomics per compiler + cross-compiler
identical error JSON oracle + agent-quickstart doc check (100
checks total, offline),
18/18 v8.56 release readiness (workflow guards, version-validation
cases, install.sh arguments, packaged-layout extract + stdlib
import, both compilers, offline),
12/12 v8.57 UDP builtins + kdns DNS client (loopback UDP, fake-DNS
oracle: A/AAAA/MX/TXT/CNAME/NXDOMAIN/wrong-ID/malformed/retry,
both compilers, offline),
12/12 v8.58 kdns EDNS0 + TCP fallback + tcprecvbt (fake-DNS
UDP+TCP oracle, both compilers, offline),
26/26 v8.59 ksmtp SMTP client + tlsstart STARTTLS upgrade
(fake-SMTP oracle with self-signed cert: AUTH PLAIN/LOGIN,
dot-stuffing, STARTTLS, implicit TLS, error paths, both
compilers, offline),
22/22 v8.60 kimap IMAP client (fake-IMAP oracle with
self-signed cert: LOGIN/SELECT/SEARCH/FETCH literals/STORE/
EXPUNGE/APPEND, STARTTLS, implicit TLS, error paths, both
compilers, offline),
24/24 v8.61 kpop3 POP3 client (fake-POP3 oracle with
self-signed cert: USER/PASS + APOP digest, STAT/LIST/UIDL/
RETR dot-unstuffing/TOP/DELE/RSET, STLS, implicit TLS, error
paths, both compilers, offline),
24/24 v8.62 kftp FTP client (fake-FTP oracle with
self-signed cert: FEAT, USER/PASS, EPSV/PASV fallback,
LIST/MLSD/NLST, binary RETR/STOR, AUTH TLS + PROT P,
implicit FTPS, error paths, both compilers, offline),
21/21 v8.63 tlsrecvbt + kredis Redis client (fake-Redis
oracle with self-signed cert: AUTH, binary GET/SET,
HSET/HGETALL, LPUSH/LRANGE, pipeline, TLS, error paths;
tlsrecvbt loopback; slow-data FTPS timeout; both
compilers, offline),
25/25 v8.64 kmqtt MQTT client + kredis pub/sub/cluster
(fake-MQTT broker + fake-Redis pub/sub and two-node cluster
oracles with self-signed cert: QoS 0/1, SUBACK refusal,
MOVED/ASK one-retry, TLS, error paths; both compilers,
offline),
11/11 v8.65 string/JSON/sort performance (single-evaluation
length counter proof, extreme-value sort, sort fuzz across
thresholds for every element type, JSON escape/duplicate/
invalid cases, big-benchmark checksums; both compilers),
88/88 suite files total, fixpoint identical
(Python/stage1/stage2 emit byte-identical C, 31,875 lines),
440/440 under the self-compiler with emit-c byte-identical
309/309, lexer 314/314, expr 23/23, AST 314/314,
playground 49/49 under node,
version check clean**. Fuzzing (v6.4.0 campaign): 20,000 mutated programs through
the Python compiler, 2,400 through the self-hosted compiler under
ASan/UBSan, zero crashes/hangs; v6.6.0 smoke re-run 3,000 + 200x3,
zero bugs. fib(35) is ~75ms on the development machine with the
always-on stack trace, ~24ms with `--fast` (see Benchmarks).

**v5.2.0** — Termux/Android fixes (temp files under `$TMPDIR`, default C
compiler `$CC` or first of `cc`/`gcc`/`clang`, `--cc` overrides), plus
**binary caching** and **incremental compilation**. The cache key is a hash
of the generated C (imports are already expanded into it, so any source or
module change changes the key) plus the C compiler and version: an
unchanged program reuses the cached binary with no C compile at all, and a
changed program recompiles only the user-code translation unit while the
~1000-line runtime is reused as a cached object file. Cache lives in
`$KSHANA_CACHE_DIR` or per-user `~/.cache/kshana` (0700, v8.50; was `$TMPDIR/kshana-cache`); disable with `--no-cache` or
`KSHANA_NO_CACHE=1`. Measured on the development machine (small program):
cold 2.77s (one-time runtime object build), cache hit 0.016s, changed file
0.32s vs 0.48s with `--no-cache`; compiling the KSHANA compiler itself
(~9400 lines of C): cache hit 1.3s, changed 13.1s vs 16.7s `--no-cache`.
Function-level incremental compilation is not done — KSHANA emits one
translation unit per program, so the split is runtime vs user code.
Fixpoint re-verified.

**v5.1.2** — Termux/Android support (prepared, shipped in v5.2.0): temp files go to `$TMPDIR` instead of a
hardcoded `/tmp` (which does not exist on Android), and the default C
compiler is `$CC` or the first of `cc`/`gcc`/`clang` found (Termux ships
clang, not gcc). `--cc` still overrides. Fixpoint re-verified.

**v5.1.1** — a 768-program stress test (algorithms, JSON/data pipelines,
structs/modules, games, agent-style programs; 768/768 passed) found and fixed
5 compiler bugs in both compilers, fixpoint re-verified after each fix:
`idx()` segfault/wrong result when the array variable was named `a`;
augmented index assignment evaluating its index twice; user symbols colliding
with runtime names (now mangled `ku_`/`kf_`/`ks_`); signed-overflow UB
(`-fwrapv`, defined wrap semantics); empty `as` array literal emitted with the
wrong C type. Regression coverage: `tests-symbol/26_regressions.ksh`.

## Limitations

Stated plainly:

- No classes or class inheritance: composition is struct embedding
  (`%Dog{+Animal}`) plus interfaces (`%%Shape`, `%Rect:Shape`), both
  since v6.2. Interface signature match is exact types (annotate
  methods); there is no interface-to-interface conversion between
  different interfaces. Generics (`$id<T>`, `%Box<T>`, since
  v6.7/v6.8) infer type arguments syntactically plus expected-type
  context; uninstantiated templates are not type-checked.
- Maps have string or int keys; `sort`/`sorted`/`sortcmp` cover
  primitive arrays (sortcmp takes a comparator).
- Memory is arena-allocated, freed at exit or scoped with
  `memmark`/`memreset` (v7.3); array backing buffers are
  malloc/realloc and are not reclaimed by reset, and there is no
  GC — long-running servers should reset per request where safe.
- Core string indexing/case mapping are byte/ASCII-based; the
  `u*` builtins (ulen/uat/uslice/...) are codepoint-based.
- Integer overflow wraps (defined, `-fwrapv`); division/modulo by zero is
  a structured R103 error, catchable with `??{ }:{ }`.
- Threads: spawn is `(int)->int` (futures add string results) and
  channels carry ints or strings. Lock/
  channel handles are plain ints (max 256 each); multi-lock ordering
  deadlock can still block. Racing on shared mutable state without a
  lock/channel is undefined.
- The package manager resolves semver tags/branch pins with a lockfile
  and a local registry index file, but there is no hosted registry
  service yet (publish/graph to a local/HTTP/git registry index
  landed in v7.2); the self-hosted binary's manifest rewrite preserves
  name/version/entry/dependencies (unknown manifest fields are dropped).
  The REPL replays the session per entry under `hush()` dry-run, so
  earlier side effects do not repeat.
- Stack traces name the function and its definition line (not the call
  line); runtime/helper frames are skipped. Tail calls are not
  optimized (sibling-call optimization is off) so traces stay exact —
  deep tail recursion can overflow the C stack.
- `sort` works on primitive arrays only, not nested arrays or arrays of
  structs.

## Roadmap

1. Generic channel values
2. LLVM backend (direct LLVM IR instead of C)
3. MCP server so agents can call the compiler as a structured tool
4. Hosted package registry; KSHANA playground inside the Intelli AI app
5. Self-hosting: **done in v5.0.0** — the whole compiler (lexer, parser,
   analyzer, codegen, formatter, CLI) is written in KSHANA and passes the
   bootstrap fixpoint test; `bootstrap/compiler.py` is the seed/reference —
   see [SELF-HOSTING.md](SELF-HOSTING.md)

## Repository layout

```
self/                     THE compiler, written in KSHANA (cli.ksh + libraries, bootstrap.sh)
release/kshana.c          THE compiler as single-file C (build: ./install.sh, no Python)
install.sh                one-command native build + smoke test
kshana                    CLI launcher (uses ./kshana-bin, Python seed only as fallback)
logo.svg / logo-light.svg project logo (dark / light)
examples/                 example programs
tests/                    legacy-syntax tests + expected output + runner
tests-symbol/             canonical-syntax tests + formatter tests
bench/                    runtime and token benchmarks
SPEC.md                   language specification (grammar + semantics)
DESIGN-AI.md              design rationale and research
SELF-HOSTING.md           self-hosting stages, gaps, verification
bootstrap/                Python seed compiler + first prototype (history only)
docs/                     tutorial, symbols, cheatsheet, grammar (GBNF/schema), real examples
playground/               browser playground (JS subset interpreter, single HTML file)
stdlib/                   runtime-in-KSHANA modules (kjson, kweb router, kws websocket, korm, kbig, kcsv/kxml/kconf, kprop/ksnap, ...)
scripts/check_version.py  version-string consistency check
CHANGELOG.md              release history (v3.0.0 -> current)
vscode-kshana/            VS Code extension (highlighting + snippets + LSP client)
termux/                   Termux package files (build.sh + submission guide)
```

## License

MIT — see [LICENSE](LICENSE).
