# Changelog

All notable changes to KSHANA. Format follows
[Keep a Changelog](https://keepachangelog.com/); versioning follows the
semver policy in [docs/RELEASING.md](docs/RELEASING.md).

History before v6.5.0 was reconstructed in v6.5.0 from README.md, SPEC.md,
DESIGN-AI.md and SELF-HOSTING.md (the project did not keep a changelog
before that), so early entries summarize what those documents record
rather than quoting per-commit history. Dates are given only where the
project record states them.

## [8.65.0] - 2026-12-26

String/JSON/sort performance (production Phases 1-3), both
compilers, identical emitted C. `|expr|`/`len(expr)` evaluate
the operand exactly once (the old `(expr ? expr->len : 0)`
form ran calls like `sp(...)`/`jkeys(...)` twice). JSON key
lookup compares the raw key slice and only decodes escaped
keys; JSON string decode has a no-escape memcpy fast path
(duplicate keys still last-wins). `sort(ai)` is a 4x16-bit
LSD radix sort (insertion sort under 128, qsort fallback on
malloc failure); `sort(af/as/ab)` is an inline introsort
(median-of-3 Hoare partition, insertion sort under 25, qsort
past the depth limit). Comparators no longer subtract, fixing
a wrong-order bug when int arrays held near-LLONG_MAX/
LLONG_MIN values. Nonzero literal divisors emit C `/`/`%`
directly; the bounds-check fast path skips the unchecked-flag
load in range (out-of-bounds still a clean R101 error).
Measured (big benchmark median, this machine): string10k
0.054s -> 0.024s (Python 0.038s), json20k 0.079s -> 0.028s
(Python 0.072s), sort300k 0.066s -> 0.009s (Python 0.200s),
collatz200k 0.247s -> 0.074s, matrix150 0.025s -> 0.024s.

## [8.64.0] - 2026-12-22

MQTT client + Redis pub/sub/cluster (maturity/ecosystem):
stdlib/kmqtt.ksh (60th module) implements an MQTT 3.1.1
client in pure KSHANA over the TCP/TLS byte builtins —
CONNECT (clean session, username/password, keepalive,
CONNACK refusal codes), PUBLISH QoS 0/1 with PUBACK wait
(interleaved incoming publishes queue for kmqttnext),
SUBSCRIBE/SUBACK (128 refusal keeps the session),
UNSUBSCRIBE, PINGREQ/PINGRESP, DISCONNECT, TLS option,
soft kmqttnext timeout. No QoS 2, no last-will, no MQTT 5.
stdlib/kredis.ksh gains pub/sub (PUBLISH, SUBSCRIBE/
PSUBSCRIBE confirmations, UNSUBSCRIBE/PUNSUBSCRIBE,
kredisnext with soft timeout and message queueing during
other commands) and cluster redirects: cluster mode
(kredisconnectcluster/kredisconnectclustertls, enable
before kredisauth so credentials can be re-sent) retries a
MOVED/ASK error exactly once — ASK sends ASKING and keeps
the original session, MOVED adopts the new node.
Pipelines and (p)subscribe are not redirect-retried; no
slot-map cache. Offline fake-MQTT broker and fake-Redis
pub/sub + two-node cluster oracles with self-signed cert,
both compilers.

## [8.63.0] - 2026-12-22

tlsrecvbt builtin + Redis client (maturity/ecosystem):
`tlsrecvbt(handle,max,ms):ai` raw TLS byte receive with
timeout in both compilers (POSIX poll + Winsock2 select +
WASI stub, `[]` + `tlserr()="timeout"`), closing the v8.62
kftp limit — FTPS data reads now time out per chunk instead
of blocking until EOF (slow-data fake-FTP oracle).
stdlib/kredis.ksh (59th module) implements a Redis client in
pure KSHANA over the TCP/TLS byte builtins — RESP2
encode/parse (RESP3 null/bool/double/map/set/push
flattened), AUTH, PING, SET/SETEX/GET (binary-safe),
DEL/EXISTS, EXPIRE/TTL, INCR/INCRBY, HSET/HGET/HGETALL,
LPUSH/RPUSH/LRANGE/LLEN, SELECT, generic krediscmd,
kredispipeline (error replies drained, session stays in
sync), TLS option. No pub/sub, no cluster redirects.
Offline stateful fake-Redis oracle with self-signed cert
(plain, TLS, wrong password, silent timeout) plus direct
tlsrecvbt loopback, under both compilers. Regression suite
run_v863_tests.py.

## [8.62.0] - 2026-12-22

FTP client (ecosystem/runtime-in-KSHANA): stdlib/kftp.ksh
(58th module) implements FTP in pure KSHANA over the existing
TCP/TLS builtins — multiline replies, FEAT discovery,
USER/PASS login, TYPE I/A, EPSV/PASV passive data channels
(control-host connect, bounce protection), LIST/MLSD/NLST
parsing, binary RETR/STOR, DELE/RMD/MKD/CWD/PWD, SIZE/MDTM,
explicit AUTH TLS + PBSZ/PROT P via the v8.59 tlsstart upgrade
and implicit FTPS. No new runtime builtin. Passive only, no
REST/APPE. Offline fake-FTP oracle with self-signed cert
(plain, PASV fallback, AUTH TLS, implicit TLS, error paths)
under both compilers. Regression suite run_v862_tests.py.

## [8.61.0] - 2026-12-22

POP3 client (ecosystem/runtime-in-KSHANA): stdlib/kpop3.ksh
(57th module) implements POP3 in pure KSHANA over the existing
TCP/TLS builtins — greeting + APOP timestamp capture, CAPA
discovery, USER/PASS and APOP (md5 digest) auth, STAT/LIST/
UIDL, RETR/TOP with multiline dot-unstuffing, DELE/NOOP/RSET/
QUIT, STLS via the v8.59 tlsstart upgrade (capabilities
re-fetched inside TLS) and implicit TLS. No new runtime
builtin. No AUTH (SASL), no PIPELINING. Offline fake-POP3
oracle with self-signed cert (plain, APOP, STLS, implicit TLS,
error paths) under both compilers. Regression suite
run_v861_tests.py.

## [8.60.0] - 2026-12-22

IMAP client (ecosystem/runtime-in-KSHANA): stdlib/kimap.ksh
(56th module) implements IMAP in pure KSHANA over the existing
TCP/TLS builtins — greeting/capability discovery, quoted LOGIN,
SELECT/EXAMINE state, SEARCH/UID SEARCH, FETCH/UID FETCH with
literal ({n}) parsing for headers/body, STORE/UID STORE flags,
EXPUNGE, LIST, APPEND literal, NOOP/CLOSE/LOGOUT, STARTTLS via
the v8.59 tlsstart upgrade (capabilities re-fetched inside TLS)
and implicit TLS. No new runtime builtin. No IDLE, no
AUTHENTICATE. Offline fake-IMAP oracle with self-signed cert
(plain, STARTTLS, implicit TLS, error paths) under both
compilers. Regression suite run_v860_tests.py.

## [8.59.0] - 2026-12-22

SMTP client (ecosystem/runtime-in-KSHANA): stdlib/ksmtp.ksh (55th
module) implements SMTP in pure KSHANA over TCP/TLS — multiline
reply parsing, EHLO extension/AUTH discovery with HELO fallback,
AUTH PLAIN (initial response) and AUTH LOGIN, MAIL/RCPT/DATA
with dot-stuffing, per-recipient accepted/rejected, CRLF
injection guards, ksmmsg header builder, one-shot
ksmsend/ksmsend2 (plain/starttls/starttls-i/tls/tls-i modes).
New builtins in both compilers: tlsstart(fd,host):i and
tlsstarti(fd,host):i upgrade a connected TCP fd to client TLS
(verify-by-default / explicit insecure; fd ownership moves to
the TLS handle, closed on failure) — the missing piece for
STARTTLS. Offline fake-SMTP oracle with self-signed cert
(plain, AUTH credential asserts, STARTTLS, implicit TLS, error
paths) under both compilers. Regression suite
run_v859_tests.py.

## [8.58.0] - 2026-12-22

DNS maturity (EDNS0 + TCP fallback): closed the two limits v8.57
shipped with. stdlib/kdns.ksh now advertises EDNS0 at 1232 bytes in
kdquery/kdresolve (OPT pseudo-record, kdbuild2 with size clamped
512..4096), retries once without EDNS0 on FORMERR, and retries a
TC (truncated) answer over TCP with the 2-byte length prefix and
exact-length reassembly; kdquery2 exposes EDNS size + fallback
switch, kdquerytcp goes straight over TCP, results carry via_tcp
and the server edns_size, extended rcode bits fold into rcode, TXT
spaces print readably (SPF). New builtin in both compilers:
tcprecvbt(fd,max,ms):ai raw byte receive with timeout (POSIX poll,
Winsock2 select, WASI stub; [] + tcperr()="timeout"). Offline fake
DNS oracle (UDP+TCP same port: >512-byte TXT, TC over split-chunk
TCP, FORMERR retry) under both compilers. Regression suite
run_v858_tests.py.

## [8.57.0] - 2026-12-21

UDP builtins + pure-KSHANA DNS client (runtime-in-KSHANA /
ecosystem): the runtime had TCP/TLS sockets but no UDP, so DNS was
impossible. Added udpconnect/udpbind/udpsendb/udpsendto/udprecvb/
udpclose/udperr to both compilers (POSIX + Winsock2 + WASI stub,
hush-aware, error-as-value; udprecvb polls with a timeout, one send
is one datagram). stdlib/kdns.ksh (54th module) implements the DNS
wire codec in KSHANA: kdquery/kdresolve with caller timeout/retry,
stray-ID packets ignored, A/AAAA/CNAME/MX/TXT + authority/additional
sections, compression pointers must point backwards (loops error),
NXDOMAIN/malformed as error values; no EDNS0, no TCP fallback (TC
flag surfaced). Offline fake-DNS-server oracle under both compilers.
Regression suite run_v857_tests.py.

## [8.56.0] - 2026-12-21

Release readiness (maturity): audited ci/release.yml by simulating
every step locally as a GitHub runner would run it (build flags,
smoke, zip package, checksums, notes path, workflow-dispatch input
and tag-push paths), plus fresh-extract and install.sh --prefix
simulations. Found and fixed: the release zip lacked stdlib/ and
LICENSE (the LICENSE copy was masked by `|| true`; no LICENSE file
existed), so stdlib imports failed from an extracted release; any
version string was accepted (mislabelled assets, generated-notes
fallback, shell interpolation of the input); build jobs held
contents:write; dispatch releases would tag the default-branch head.
Now: MIT LICENSE in repo and zips, strict vX.Y.Z == compiler VERSION
+ notes-file validation, version via env, stdlib/ packaged and
smoke-tested on each OS, least-privilege permissions, --verify-tag /
--target $GITHUB_SHA, exactly-4-assets + checksum verification.
scripts/release_audit.py mirrors the workflow locally; install.sh
argument parsing fixed (--help no build, unknown flags exit 2,
relative --prefix caller-relative); cross-release zip carries
stdlib/ + LICENSE; five invalid-YAML CI step names quoted.
Regression suite run_v856_tests.py.

## [8.55.0] - 2026-12-21

AI-agent error ergonomics (maturity): audited 116 agent-mistake
programs through both compilers' check --json-errors (wrong sigil,
= vs :=, missing return, type mismatch, unknown builtin/field/
method, wrong arity, import path, reserved name, string/int mix,
array index type, other-language names, multi-error). Fixed, both
compilers with identical parsed JSON: E999 bare-return/void-result
now E203 with canonical hints; unknown field/method list the
struct's fields/methods with did-you-mean (incl. prefix matches);
other-language names (str/int/append/length/null/True/...) hint the
canonical form; calling a variable no longer suggests itself;
import hints give canonical forms (no std: prefix) plus nearby
.ksh files; expected/got derived for semantic errors; got types
named in index/condition/string+ messages; errors[] always present
(self compiler single errors too); canonical violations are one
multi-error JSON object; --strict JSON gains error/errors and all
warnings carry hints; cascade "unknown type" errors suppressed;
specific-before-generic classification (arg-type, index-non-array,
missing-paren codes/hints now agree). New docs/AGENT-QUICKSTART.md
(one page: spec load order, canonical rules, traps, error-JSON
repair loop). Regression suite run_v855_tests.py is the
error-snapshot oracle (both compilers, identical parsed JSON).

## [8.54.0] - 2026-12-21

Cold-start / first-run speed (maturity performance): profiled the
v8.53 cold first run (3.65s; warm 18ms, changed-with-cached-runtime
146ms, --no-cache 310ms) -- ~3.4s was cc -O2 optimising the whole
de-static'd runtime TU (376 functions, mostly unused) to build the
cached runtime object synchronously. Cold cache now compiles
single-TU with the static runtime dead-stripped by cc (~0.31s) and
warms the runtime object in a detached, nice'd, lock-guarded
background process (sleep 2 first, atomic rename, v8.50 cache keys
unchanged); both compilers. Measured same machine: cold 333ms
(~11x), warm 17ms, changed-immediately 322ms, changed-after-warm
144ms; install.sh 16.6s -> 13.1s same session. KSHANA_NO_WARM=1
opts out, KSHANA_WARM_SYNC=1 forces the old synchronous split
build, KSHANA_WARM_BG=1 forces background warming on single-core
(skipped there and on Windows by default). kshana doctor reports
runtime-cache warm/cold (+ JSON fields). Runtime slicing measured
and rejected (hello slice 56/423 functions, ~0.46s compile).
Regression suite run_v854_tests.py (12 checks per compiler +
install.sh smoke/warm simulation; stale-cache, lock, empty-entry,
cc-fingerprint cases).

## [8.53.0] - 2026-12-21

First-run experience (ecosystem maturity): simulated new-user
audit (fresh install ~13-17s, cold first run ~3.7s, warm ~18ms)
found stdlib imports broken outside the repo root
(&"stdlib/..." resolved only relative to the importing file;
installed/Termux share/kshana/stdlib never searched) -- now a
stdlib search path ($KSHANA_STDLIB, exe-relative stdlib/ and
../share/kshana/stdlib, ~/.kshana/stdlib,
~/.local/share/kshana/stdlib, ./stdlib) and install.sh --prefix
installs stdlib modules. New kshana doctor [--json] (version,
cc+version, curl, git, cache, packages, stdlib), full --help +
help <command> + version subcommand, unknown-command
did-you-mean, extra-argument/directory errors with hints,
cc-missing preflight with install instructions (was "report
this as a compiler bug"), data.ksh empty-stdin guard, README
quickstart + REGISTRY worked example re-verified by running
them (registry example ran publish from the wrong directory),
did-you-mean threshold raised (prnt no longer suggests csprng).
Regression suite run_v853_tests.py (12 checks per compiler +
install.sh prefix simulation).

## [8.52.0] - 2026-12-21

Production-grade security round 2: deep audit of the package
install/publish path and the HTTP router; every finding
reproduced on v8.51, fixed in both compilers, regression-tested
(run_v852_tests.py, 14 checks per compiler). Packages:
escaping symlinks reject installs (local copy no longer copies
link-target content; planted .kshana-meta.json symlink cannot
overwrite arbitrary files), publish refuses index.json
symlinks, pkg: entry/subpath symlink containment, manifest
name/version/entry validation, strict semver prerelease,
git-URL whitespace/:: rejection, plaintext http/git source
warnings, remote-index local-path rejection, registry-cache
origin verification, 4 MiB http index cap, lockfile entry
validation, random self-compiler temp names. Router: strict
request line (absolute-form rejected), token header names, no
obs-fold/space-before-colon/control values, digits-only
Content-Length, exact chunked Transfer-Encoding (duplicates/
unknown -> 400), validated chunk trailers, header-count cap,
431 oversized headers, kr_readtimeout default 30000 ms
(slowloris), krstaticpath/krstaticfile contained static
serving. REGISTRY.md worked publish->install example.
Docs/Termux/Intelli plugin synced (plugin v1.61.0).

## [8.51.0] - 2026-12-21

String/stdlib performance round 2 (maturity priority 2):
large workloads measured first (kcsv/kxml/kconf/kjson/
split-join-replace/sort on the dev machine), slowest spots
fixed. Returned string accumulators (out+=...; ^out) now use
the capacity-doubling builder, sealed on return so callers
copy on first append and can never mutate through an alias
(20k-row report 2699ms -> 3ms; kcsvwrite 20k rows was
OOM-killed, now 13ms). Builder table hash-indexed with
tombstone compaction (was 1024-entry linear scan per
append/seal). String length cache 8 -> 64 slots, mixed hash
(8 slots self-evicted on parser workloads: kxml 1.08MB parse
2767ms -> ~50ms). kcsvparse segment/ord hot path (200k-char
quoted field OOM -> 1ms; 20k-row parse 105ms -> 31ms),
kcsvwrite joins parts once. kxml ord()+cached-length hot
path, kxstringify/kxtext join parts (stringify 186ms ->
44ms). Already fast, unchanged: TOML/YAML 2k sections
~18ms, kjson 20k objects ~110ms, split/join/replace/count
0.5MB ~0-2ms, sort 500k ints 109ms. No API changes.
examples/README.md categorized index added. Docs/Termux/
Intelli plugin synced (plugin v1.60.0).

## [8.50.0] - 2026-12-21

Pure-KSHANA stdlib khkdf: HKDF key derivation (RFC 5869)
extract+expand with HMAC-SHA-256/SHA-512 over byte arrays,
reusing kjwt/kotp machinery; khkdf/khkdfx/khkdf512,
khkdfextract(x)/khkdfexpand(x), text wrappers
khkdfstr/khkdfhex/khkdfhex512, khkdfhashlen/khkdfmaxlen/
khkdfvalidalgo. Empty salt = HashLen zero bytes, empty info
allowed (RFC defaults); len 1..255*HashLen (8160/16320);
SHA1 not offered; programmer errors throw "khkdf: ...".
HKDF adds no entropy and has no work factor — ikm must
already be strong, passwords go through kpass. Verified
against RFC 5869 SHA-256 vectors + Python hmac/hashlib
oracle on both compilers. Docs/Termux/Intelli plugin
synced (plugin v1.59.0). Maturity audit fixes: build-cache
SHA-256 key (cc version fingerprint + flags + mode tags +
OS/arch), per-user ~/.cache/kshana default (0700), --keep-c
on cache hits, empty-entry rebuild; string length cache
(s[i]/ord/slice/|s| were O(n^2) on large inputs) + kjson
hot-path rewrite (50k-string parse 4.8s -> 0.03s); WS
permessage-deflate inflated-size cap at kw_maxmsg (zip
bomb), zinf cap checked before allocating.

## [8.49.0] - 2026-12-21

CSPRNG builtin: csprng(n):ai / csprnghex(n):s /
csprngb64(n):s (n 1..1048576) from the OS secure source
only — getrandom(2) Linux/Android (/dev/urandom fallback
if the syscall is unavailable), getentropy macOS/BSD,
/dev/urandom other POSIX, BCryptGenRandom Windows
(bcrypt.dll runtime-loaded), WASI random_get. Failure is
error-as-value ([]/"" + fe()) with NO weak fallback;
hush(true) suppresses. Closes the "no CSPRNG builtin"
limitation from kjwt/kotp/kpass; stdlib helpers
kpassnewsalt/kpasshashnew, kotpnewsecret/kotpnewsecretx,
kjwtnewsecret generate salts/secrets and throw if the
CSPRNG is unavailable. Playground JS interpreter lists the
builtins unsupported (WASM build has them). Docs/Termux/
Intelli plugin synced (plugin v1.58.0).

## [8.48.0] - 2026-12-21

Pure-KSHANA stdlib kpass: PBKDF2-HMAC-SHA256 password
hashing (RFC 8018) reusing kjwt's byte-array SHA-256/HMAC
machinery, with HMAC-midstate + byte-XOR-table fast
iteration; PHC-style encoded records
($pbkdf2-sha256$i=<iters>$<salt-b64>$<hash-b64>, standard
base64 no padding, canonical, 5,000,000-iteration DoS cap
enforced on verify), constant-time verify that never
throws, parse/needs-rehash, caller-timed calibration plus
kpassmeasure. Salt is caller-supplied (no CSPRNG builtin);
pure-KSHANA speed cannot reach OWASP's 600,000-iteration
native guidance in reasonable time — calibrate, and prefer
native argon2id/bcrypt/PBKDF2 for high-value storage.
Docs/Termux/Intelli plugin synced (plugin v1.57.0).

## [8.47.0] - 2026-12-21

Pure-KSHANA stdlib kotp: HOTP (RFC 4226) + TOTP (RFC 6238)
one-time passwords with SHA-1, SHA-256 (reused from kjwt)
and SHA-512 (hi/lo 32-bit word pairs) implemented in KSHANA
over byte arrays; base32 secrets normalized (lowercase,
spaces, hyphens, optional padding), digits 6/8, configurable
period, windowed verification that never throws and returns
the matched step/counter for replay protection and HOTP
resync, otpauth:// provisioning URLs, caller-supplied now.
No secret generation (no CSPRNG builtin).
Docs/Termux/Intelli plugin synced (plugin v1.56.0).

## [8.46.0] - 2026-12-21

Pure-KSHANA stdlib kjwt: JWT HS256 sign/verify (SHA-256+HMAC
implemented in KSHANA over byte arrays — the sha256() builtin
cannot do HMAC because strings truncate at NUL; strict
base64url, alg pinned to HS256 so none/RS256/lowercase/missing
are rejected, typ/crit checked, constant-time signature
compare, exp/nbf/iat must be numbers and are validated
against a caller-supplied now + leeway, error-as-value Kjwt
result with payload handed out only on success, unverified
kjwtpeek for kid routing, kjwtsignkid; HS256 only, no JWK).
Docs/Termux/Intelli plugin synced (plugin v1.55.0).

## [8.45.0] - 2026-12-21

Pure-KSHANA stdlib kcron: cron expression parser + next-run
calculator (5/6 fields, lists/ranges/steps, JAN-DEC/SUN-SAT
names, dow 7 = Sunday, ? in dom/dow, @yearly/@annually/
@monthly/@weekly/@daily/@midnight/@hourly shortcuts, Vixie
dom/dow OR-vs-AND rule, leap years incl. century rule, month
lengths, caller-supplied epoch + fixed offset, impossible
dates throw after a 10-year search, invalid expressions throw
"kcron: ..." naming the field; @reboot/L/W/# unsupported).
Docs/Termux/Intelli plugin synced (plugin v1.54.0).

## [8.44.0] - 2026-12-21

TLS ALPN + HTTPS HTTP/2 server: opt-in runtime builtins
tlslistenh2 (server ALPN select callback, h2 > http/1.1, NOACK
fallback), tlsconnecth2/tlsconnecth2i (client offer,
verify-by-default / explicit insecure), tlsalpn(h) query; kweb
krservetlsh2/krservetlsh2fd/krservetlsh2conn/krservetlsh2pool
dispatch h2 vs HTTP/1.1 per connection on one TLS port,
kralpn() in handlers. Plain tlslisten/tlsconnect stay ALPN-free
(krservetls/wss unchanged). Docs/Termux/Intelli plugin synced
(plugin v1.53.0).

## [8.43.0] - 2026-12-21

HTTP/2 server (h2c prior-knowledge) on the kweb router:
krserveh2/krserveh2fd/krserveh2conn/krserveh2pool in pure KSHANA
(HPACK decode incl. Huffman + dynamic table, multiplexed streams,
flow control, CONTINUATION, trailers, PING/GOAWAY/RST, 100-continue,
header validation, kr_maxbody 413). WSS was already complete
(v7.5/v7.6) and is regression-tested. Cleartext h2c only (no ALPN).
Docs/Termux/Intelli plugin synced (plugin v1.52.0).

## [8.42.0] - 2026-12-21

HTTP/2 client builtins h2get/h2post/h2req/h2ver/h2last (curl
--http2, strict negotiation: HTTP/1.1 fallback is "" + fe() naming
the real version, never silently called HTTP/2).
Docs/Termux/Intelli plugin synced (plugin v1.51.0).

## [8.41.0] - 2026-12-21

Pure-KSHANA stdlib kmsgpack: MessagePack binary serialization
(kmenc/kmdec over byte arrays, KMsg value tree, all format
families incl. ext; error-as-value on invalid input).
Docs/Termux/Intelli plugin synced (plugin v1.50.0).

## [8.40.0] - 2026-12-21

ORM exact round-trip completion: `kqrunm` exact-value query-builder
rows + double-quoted identifiers (keyword table/column names work)
in `stdlib/korm.ksh`; VS Code gold clock marketplace icon
(extension v0.5.0).
Docs/Termux/Intelli plugin synced (plugin v1.49.0).

## [8.39.0] - 2026-12-21

LSP file-URI canonicalization in both servers (RFC 3986
percent-encoding/decoding, localhost authority, Windows drive
colon, invalid % kept literal).
Docs/Termux/Intelli plugin synced (plugin v1.48.0).

## [8.38.0] - 2026-12-21

Pure-KSHANA stdlib kret: retry policy + circuit breaker.
Docs/Termux/Intelli plugin synced (plugin v1.47.0).

## [8.37.0] - 2026-12-21

Pure-KSHANA stdlib krate: token bucket.
Docs/Termux/Intelli plugin synced (plugin v1.46.0).

## [8.36.0] - 2026-12-21

Pure-KSHANA stdlib kuf: union-find.
Docs/Termux/Intelli plugin synced (plugin v1.45.0).

## [8.35.0] - 2026-12-21

Pure-KSHANA stdlib kheap: priority queue.
Docs/Termux/Intelli plugin synced (plugin v1.44.0).

## [8.34.0] - 2026-12-21

Pure-KSHANA stdlib kbloom: Bloom filter.
Docs/Termux/Intelli plugin synced (plugin v1.43.0).

## [8.33.0] - 2026-12-21

Pure-KSHANA stdlib klru: LRU cache.
Docs/Termux/Intelli plugin synced (plugin v1.42.0).

## [8.32.0] - 2026-12-21

Pure-KSHANA stdlib ktrie: prefix trie autocomplete.
Docs/Termux/Intelli plugin synced (plugin v1.41.0).

## [8.31.0] - 2026-12-21

Pure-KSHANA stdlib kexpr: safe arithmetic evaluator.
Docs/Termux/Intelli plugin synced (plugin v1.40.0).

## [8.30.0] - 2026-12-21

Pure-KSHANA stdlib kgraph: BFS/DFS/path/topo/dijkstra.
Docs/Termux/Intelli plugin synced (plugin v1.39.0).

## [8.29.0] - 2026-12-21

Pure-KSHANA stdlib kvec: vector math + softmax.
Docs/Termux/Intelli plugin synced (plugin v1.38.0).

## [8.28.0] - 2026-12-21

Pure-KSHANA stdlib kmatrix: add/sub/mul/transpose/det/inv.
Docs/Termux/Intelli plugin synced (plugin v1.37.0).

## [8.27.0] - 2026-12-21

Pure-KSHANA stdlib kqueue: deque + ring buffer.
Docs/Termux/Intelli plugin synced (plugin v1.36.0).

## [8.26.0] - 2026-12-21

Pure-KSHANA stdlib kcase: snake/kebab/camel/Pascal/
SCREAMING/title conversion.
Docs/Termux/Intelli plugin synced (plugin v1.35.0).

## [8.25.0] - 2026-12-21

Pure-KSHANA stdlib krand: seeded PRNG, shuffle/sample.
Docs/Termux/Intelli plugin synced (plugin v1.34.0).

## [8.24.0] - 2026-12-21

Pure-KSHANA stdlib kpath: norm/join/rel/stem/abs.
Docs/Termux/Intelli plugin synced (plugin v1.33.0).

## [8.23.0] - 2026-12-20

Pure-KSHANA stdlib kprog: progress bar, ETA, spinner,
sparkline.
Docs/Termux/Intelli plugin synced (plugin v1.32.0).

## [8.22.0] - 2026-12-20

Pure-KSHANA stdlib kcolor: ANSI colors, NO_COLOR/tty
detection, strip.
Docs/Termux/Intelli plugin synced (plugin v1.31.0).

## [8.21.0] - 2026-12-20

Pure-KSHANA stdlib kvalid: email/url/ipv4/uuid/phone-in/slug.
Docs/Termux/Intelli plugin synced (plugin v1.30.0).

## [8.20.0] - 2026-12-20

Pure-KSHANA stdlib kcrc: CRC32/Adler32 checksums, kxor.
Docs/Termux/Intelli plugin synced (plugin v1.29.0).

## [8.19.0] - 2026-12-20

Pure-KSHANA stdlib kbase: base32 + base58 codecs.
Docs/Termux/Intelli plugin synced (plugin v1.28.0).

## [8.18.0] - 2026-12-20

Pure-KSHANA stdlib ktmpl: HTML escape/unescape,
{{template}} rendering (escaped by default).
Docs/Termux/Intelli plugin synced (plugin v1.27.0).

## [8.17.0] - 2026-12-20

Pure-KSHANA stdlib kfmt: human bytes, commas, percent,
fixed decimals.
Docs/Termux/Intelli plugin synced (plugin v1.26.0).

## [8.16.0] - 2026-12-20

Pure-KSHANA stdlib ktable: ASCII + Markdown tables.
Docs/Termux/Intelli plugin synced (plugin v1.25.0).

## [8.15.0] - 2026-12-20

Pure-KSHANA stdlib kglob: *, **, ?, character classes.
Docs/Termux/Intelli plugin synced (plugin v1.24.0).

## [8.14.0] - 2026-12-20

Pure-KSHANA stdlib kdiff: LCS line diff + stats.
Docs/Termux/Intelli plugin synced (plugin v1.23.0).

## [8.13.0] - 2026-12-20

Pure-KSHANA stdlib ksemver: parse/compare/range-satisfy.
Docs/Termux/Intelli plugin synced (plugin v1.22.0).

## [8.12.0] - 2026-12-20

Pure-KSHANA stdlib kurl: percent encode/decode, URL parse,
query map, URL build.
Docs/Termux/Intelli plugin synced (plugin v1.21.0).

## [8.11.0] - 2026-12-20

Pure-KSHANA stdlib ktime: duration parse/format, relative
time, exponential backoff with deterministic jitter.
Docs/Termux/Intelli plugin synced (plugin v1.20.0).

## [8.10.0] - 2026-12-20

Pure-KSHANA stdlib kenv: .env parsing, typed config,
env fallback, kerequire checks.
Docs/Termux/Intelli plugin synced (plugin v1.19.0).

## [8.9.0] - 2026-12-20

Pure-KSHANA stdlib kstats: mean/median/mode/variance/sd/
percentile/correlation/linear regression/z-score.
Docs/Termux/Intelli plugin synced (plugin v1.18.0).

## [8.8.0] - 2026-12-20

Pure-KSHANA stdlib kds: KSet, KHeap (min-heap), KLRU cache.
Docs/Termux/Intelli plugin synced (plugin v1.17.0).

## [8.7.0] - 2026-12-20

Pure-KSHANA stdlib: kcli (CLI parsing) + klog (leveled
logging, stderr + optional file, KSHANA_LOG env).
Docs/Termux/Intelli plugin synced (plugin v1.16.0).

## [8.6.0] - 2026-12-20

kbpowmod Montgomery reduction for gcd(m,1e9)=1 moduli;
division fallback otherwise. Fuzz-verified vs pow().
Docs/Termux/Intelli plugin synced (plugin v1.15.0).

## [8.5.0] - 2026-12-20

Playground subset: sha1/sha256/md5, unicode builtins,
assert/assertm, jparse/jgeth/jfree, memstat family stubs;
28_crypto now matches native byte-identically (49/49 node
tests). Docs/Termux/Intelli plugin synced (plugin v1.14.0).

## [8.4.0] - 2026-12-20

LSP multi-diagnostics: self-hosted server publishes all
lex/parse errors (parity with Python server + analyzer).
Docs/Termux/Intelli plugin synced (plugin v1.13.0).

## [8.3.0] - 2026-12-20

Owned-buffer registry: array backing buffers and string-builder
buffers are sequence-registered; `memreset` frees those
registered after the mark (pre-mark buffers survive), registry
compacts, `memstat()` gains `owned_buffers`/`owned_bytes`.
Docs/Termux/Intelli plugin synced (plugin v1.12.0).

## [8.2.0] - 2026-12-20

Parse multi-error recovery in both compilers: statement-boundary
sync (top level + blocks), one error per statement, cap 20,
text + `--json-errors`. Docs/Termux/Intelli plugin synced
(plugin v1.11.0).

## [8.1.0] - 2026-12-20

Lexer multi-error collection in both compilers: per-line
recovery, cap 20, dedupe, text + `--json-errors` list, first
error unchanged. Docs/Termux/Intelli plugin synced (plugin
v1.10.0).

## [8.0.0] - 2026-12-20

Bigint at scale: `stdlib/kbig.ksh` division rewritten as Knuth
Algorithm D over base-1e9 limbs (was decimal long division),
multiplication Karatsuba above 32 limbs. Measured: 900/450-digit
div 70 ms -> 0.15 ms; 5,400/2,700-digit div 2.6 ms (old code
OOM); 27,000-digit div 60 ms, square 199 ms. Fuzz vs Python
bigint 67 seeded cases both compilers. No API change. Docs/
Termux/Intelli plugin synced (plugin v1.9.0).

## [7.9.0] - 2026-12-20

Router streaming/binary/timeout. New builtins
`tcprecvt(fd,max,ms)` / `tlsrecvt(handle,max,ms)` (timeout =
`""` + err `"timeout"`; poll/select/stub per platform).
`stdlib/kweb.ksh`: `%%KChunkSource{next():s}` streaming via
`krstream`/`krssestream`/`krsse` (chunked frames pulled live,
disconnect stops, KAfter skipped for stream/binary),
`krbytesresp(code,ctype,bytes:ai)` NUL-safe binary body, and
`kr_readtimeout` slowloris guard on all router reads. Docs/
Termux/Intelli plugin synced (plugin v1.8.0).

## [7.8.0] - 2026-12-20

WASM compiler + playground. Runtime `__wasi__` guards (both
compilers): subprocess/socket/signal/dlopen builtins degrade to
error-as-value on WASI, own regex engine, try/catch cannot catch
(structured R110 exit). `scripts/build_wasm.py` builds
`playground/kshana.wasm` (wasm32-wasi, zig cc, 615,872 bytes at
-Os; build artifact, not committed). Playground Check/Fmt/Emit C
buttons run the real compiler via `playground/kshana-wasm.js`
minimal WASI shim with in-memory files; Run remains the JS subset
interpreter. Verified under node through the shim (version,
check ok/error, fmt, emit-c). Docs/Termux/Intelli plugin synced
(plugin v1.7.0).

## [7.7.0] - 2026-12-20

Windows regex + arena reuse. `rxm/rxf/rxr` work on Windows via an
embedded Thompson-NFA (Pike VM) regex engine used where POSIX
`regex.h` is absent: leftmost-longest, REG_NEWLINE semantics,
bracket/POSIX classes, `{m,n}`, alternation, groups, GNU
`\s \S \w \W \b \B \< \>`; no backreferences. Verified
against glibc `regcomp` (92/93 standalone cases, corpus program
byte-identical output with `-DKSHANA_OWN_REGEX`, both compilers)
and cross-compiled to a Windows PE with zig (compile-verified;
real-Windows run still pending). Arena: `memreset` caches freed
standard 1 MiB chunks (max 8) for reuse and compacts the debug
registry. `kbpow` negative exponent throws. Docs/Termux/Intelli
plugin synced (plugin v1.6.0).

## [7.6.0] - 2026-12-20

Websocket negotiation + zlib + round-trip fixes. New builtins
`zdef/zinf` (raw DEFLATE via dlopen libz, error-as-value) and
`zdefl/zinfl` (sync-flush/partial forms). `stdlib/kws.ksh`
negotiates subprotocols (`kw_protocols`, `kwconnectp`,
`kw_negproto()`) and permessage-deflate (RFC 7692, RSV1,
no-context-takeover), verified against a raw Python zlib client.
ORM reads hex-encode values so tab/newline round-trip; self-hosted
LSP percent-encodes workspace URIs. Docs stale-claim sweep.
Both compilers, fixpoint intact.
Full notes: `docs/releases/v7.6.0.md`.

## [7.5.0] - 2026-12-20

Wss + Windows sockets + migration + testing stdlib.
`stdlib/kws.ksh` gains wss server/client (`kwservetls/kwconnects/
kwconnectsi`) over new raw-byte TLS builtins `tlssendb/tlsrecvb`
and a websocket thread pool (`kwservepool/kwservetlspool`).
Windows: real Winsock2 sockets (lazy WSAStartup, `-lws2_32` added
by the compiler), TLS/SQLite via LoadLibraryA/GetProcAddress;
zig cc x86_64-windows-gnu compile-verified, real-Windows run
pending. `kshana migrate [--check] [--write] [--json]` rewrites
legacy/non-canonical source to canonical form (verified, `.bak`
backup); W210 deprecation warnings for legacy Hinglish +
`sach/jhooth` in `check`/`--strict`. New stdlib `kprop.ksh`
(property-based testing with shrinking) and `ksnap.ksh` (snapshot
testing). Benchmark regression gate `bench/regression.py` +
`bench/baseline.json`, wired into CI. Docs/tutorial/Termux/
Intelli plugin synced to v7.5.0. Both compilers, fixpoint intact.
Full notes: `docs/releases/v7.5.0.md`.

## [7.4.0] - 2026-12-20

Websocket + arena safety + workspace tooling + real app.
`stdlib/kws.ksh` RFC 6455 server/client over new raw-byte socket
builtins `tcpsendb/tcprecvb` (ai 0-255, NUL-safe) and `sha1()`.
Arena debug: `KSHANA_MEM_DEBUG=1` header magic + tail canary +
registry, `memreset` poisons freed bytes, `memcheck()` JSON.
LSP workspace-wide symbols/references/rename/definition.
Formatter config `.kshana-fmt.json` + `--fmt-*` flags; lint
W206-W209. `examples/todo_api.ksh` complete REST app (router +
SQLite + bearer auth). `scripts/cross_release.py` cross-platform
release artifacts + checksums + zip (binaries not committed).
Self compiler now also accepts absolute-path imports (parity fix).
Both compilers, fixpoint intact.
Full notes: `docs/releases/v7.4.0.md`.

## [7.3.0] - 2026-12-20

Server + memory + platforms. `kweb` router: thread pool
(`krservepool/krservepoolfd/krservetlspool/krservetlspoolfd`,
bounded channel queue, per-connection keep-alive) and chunked
transfer (request decode with extensions/trailers, `krchunked`
response, 100-continue, chunked+CL 400 guard, oversize 413).
Arena: `memmark`/`memreset` scoped chunk reclamation,
`memstat` JSON, `KSHANA_MEM_REPORT=1` exit leak report;
`tlsset`/`tlsget` thread-local slots. Cross-compile with zig cc:
Windows x86_64 PE + macOS x86_64/arm64 Mach-O + aarch64-linux-musl
ELF from `release/kshana.c` (compile-verified, not run on target
OS); fixed unguarded `WIFEXITED` found by the Windows build.
Termux package v7.3.0 (stdlib/docs installed, install simulated).
Both compilers, fixpoint intact.
Full notes: `docs/releases/v7.3.0.md`.

### Added
- Builtins: `memmark/memreset/memstat`, `tlsset/tlsget`.
- `kweb`: `krservepool*` thread pool, chunked decode/encode,
  `krdechunk/krhexnum/krhexval`, 100-continue.
- Examples: `examples/v73.ksh`, `examples/router_pool.ksh`;
  canonical test 46, `tests-symbol/run_v73_tests.py`.

## [7.2.0] - 2026-12-20

Performance + platform: maps get an open-addressing hash index in
both codegens (insertion order unchanged) and the analyzer's name
tables/used-sets become hash lookups with a de-duplicated inference
walk — self-hosted `check self/cli.ksh` 0.52s -> 0.31s, `emit-c`
1.15s -> 0.74s (medians, same machine). Router gains keep-alive
(pipelining, 100 req/conn cap) + TLS (`krservetls`), body cap and
CRLF-safe headers; ORM gains typed columns; YAML gains anchors/
aliases/merge keys/flow/block scalars, TOML gains [[array-of-
tables]]/inline tables/multiline strings, XML gains namespaces.
Package registry is now hosted-format: git-based index
(`docs/REGISTRY.md`), `kshana publish`, `kshana graph`
(tree/DOT/JSON). Agent token suite: 20 validated programs vs Python,
approx-BPE estimate 0.79x total (labeled estimate, not tiktoken).
Security re-audit of router/ORM/TLS/SQLite/XML/YAML surfaces with
injection tests. Both compilers, fixpoint intact.
Full notes: `docs/releases/v7.2.0.md`.

### Added
- `kweb`: keep-alive, `krservetls/krservetlsfd`, `kr_maxbody`.
- `korm`: `kormtable2/kormtypes/kormgeti/kormgetf/kormgetb`,
  `kqwherei/kqwheref`, insert/update type validation.
- `kconf`: YAML anchors/aliases/`<<` merge/flow/block scalars;
  TOML `[[tables]]`, inline tables, multiline strings, multiline
  arrays. `kxml`: `kxprefix/kxlname/kxns/kxfindlocal/kxfindallns`.
- CLI: `publish` + `graph` commands; hosted registry index
  (file/dir/HTTP/git) via `--index`/`$KSHANA_REGISTRY`.
- `bench/token_suite.py` (20 programs), `examples/v72.ksh`,
  canonical test 45, `tests-symbol/run_v72_tests.py` (12 checks).

### Fixed
- Map lookup was a linear strcmp scan (now hash-indexed);
  analyzer inference re-walked nested blocks per statement and
  warnings scanned used-names linearly per variable.

## [7.1.0] - 2026-12-20

Stdlib expansion (pure KSHANA): bigint div/mod/gcd/powmod, exact
decimal/money, complete date/time with fixed tz offsets, CSV/XML,
TOML/YAML subsets, HTTP router framework with middleware, query
builder + ORM-lite over SQLite. Self-compile 2.6x faster
(`validutf8` -> C `uvalid`). Fuzz 50,000 + 3,000x3 cases, 0 bugs.
Both compilers, fixpoint intact.
Full notes: `docs/releases/v7.1.0.md`.

### Added
- `kbig`: `kbdiv/kbmod/kbdivmod/kbgcd/kbpowmod`.
- `stdlib/kdec.ksh`, `kdate.ksh`, `kcsv.ksh`, `kxml.ksh`,
  `kconf.ksh`, `kweb.ksh`, `korm.ksh`; `examples/v71.ksh`,
  `examples/router.ksh`; canonical test 44,
  `tests-symbol/run_v71_tests.py` (12 checks, both compilers).

### Fixed
- Self-hosted compiler `check` on its own source: 1.85s -> 0.72s
  (UTF-8 validation via the C `uvalid` builtin, same strictness).

## [7.0.0] - 2026-12-20

Multi-error reporting, safe TLS default (breaking), SQLite param
binding, merge-sort `sortcmp`, bigint stdlib, playground sync,
benchmark refresh. Both compilers, fixpoint intact.
Full notes: `docs/releases/v7.0.0.md`.

### Breaking
- `tlsconnect` verifies CA + hostname by default (like
  `tlsconnectv`, kept as alias); old no-verify behaviour is now
  `tlsconnecti` (explicit insecure).

### Added
- Multi-error analyzer reporting (up to 20, statement recovery):
  text list, `--json-errors` `errors:[...]` (`error` kept), LSP
  diagnostics list.
- `sqlexecp(db,sql,params:as)` / `sqlqueryp(db,sql,params:as)` —
  SQLite `?` parameter binding (injection-safe).
- `stdlib/kbig.ksh` bigint (add/sub/mul/cmp/pow/fact; no division).
- Playground: `sorted`, `sortcmp`, generics subset, bool docs sync.
- Canonical test 43, `tests-symbol/run_v70_tests.py` (18 checks,
  both compilers), `bench/builder.ksh`, `bench/sortcmp.ksh`.

### Fixed
- `sortcmp` stable merge sort O(N log N) (was insertion O(N^2)).
- Formatter `|a| || ...` spacing (emitted unlexable `|||`) — both.
- Self-hosted analyzer: generic method on generic struct
  (`$Box<T>.pick<U>`) expands again (missing `*` global decl).

## [6.9.0] - 2026-12-20

External AI testing report: all P0-P3 items verified against v6.8.0,
valid ones fixed in both compilers, fixpoint intact.

### Fixed
- String concat O(N^2): owned-variable `s += x` uses a
  capacity-doubling builder (alias analysis; local 100k concats
  17.9 s -> ~3 ms wall).
- Temp-file leakage in self-hosted CLI build/run (cleanup on all
  paths, unique temp names).
- Array backing buffers malloc/realloc/free on growth.
- Bool prints `true`/`false` (input `sach`/`jhooth` still accepted).
- Variables may shadow builtin names (`mv:=5`); W201 real line +
  `_` discard; W205 excludes top-level loop counters; `absp` hint.
- Bounds check inline fast-path; gcc warning noise silenced;
  redundant fallback return skipped; dead concat OOM branch removed.

### Added
- `--check-overflow` (catchable R113), `--release` (fast +
  unchecked indexing).
- `sorted(a)` copy, `sortcmp(a,cmp)` comparator sort.
- `jparse/jgeth/jfree` JSON handle; HTTP bodies via curl stdin.
- Canonical test 42, `tests-symbol/run_v69_tests.py` (44 checks,
  both compilers).

## [6.8.0] - 2026-12-20

Generics complete, string futures, TLS, SQLite, test framework,
profiling/coverage. Both compilers, fixpoint intact.

### Added
- Generics: return-context (expected-type) inference, generic methods
  `$Point.pick<T>(v:T):T`, generic structs `%Box<T>{v:T}` with
  clone methods and generic methods on generic structs.
- String futures `futs/awaits/awaitts/futsall/futsrace`, `us`/`aus`
  types; `examples/async_http.ksh` parallel fetch.
- `hreq(method,url,body,headers)` generic HTTP via curl.
- TLS builtins `tlslisten/tlsaccept/tlsacceptt/tlsconnect/
  tlsconnectv/tlssend/tlsrecv/tlsclose/tlsport/tlserr` — OpenSSL via
  runtime dlopen, no link dependency; `examples/tls_echo.ksh`.
- SQLite builtins `sqlopen/sqlexec/sqlquery/sqlclose/sqlerr` —
  libsqlite3 via runtime dlopen; `stdlib/kkv.ksh` pure-KSHANA
  file-backed KV store.
- `assert`/`assertm` builtins (catchable R112) + `kshana test`
  discovery runner (`*_test.ksh`/`test_*.ksh`, `$test_*` functions,
  `--json`); `examples/math_test.ksh`.
- `kshana prof` / `--prof` per-function calls + inclusive ms;
  `--coverage` statement-line coverage with uncovered lines.
- Canonical test 41, `tests-symbol/run_v68_tests.py` (42 checks,
  both compilers), `examples/v68.ksh`.

## [6.7.0] - 2026-12-20

Sockets, futures, Unicode, generics. Both compilers, fixpoint intact.

### Added
- TCP socket builtins `tcplisten/tcpaccept/tcpacceptt/tcpconnect/
  tcpsend/tcprecv/tcpclose/tcpport/tcperr` (error-as-value, ephemeral
  ports, `examples/webserver.ksh` HTTP server on a real socket).
- Futures over `spn`: `fut(f,arg):ui`, `await`, `awaitt`, `futdone`,
  `futall(aui)`, `futrace(aui)`; `ui` future-of-int type.
- UTF-8 codepoint builtins `ulen/uat/ucode/uchr/uslice/uvalid`
  (Hindi text tested).
- Generic functions `$id<T>(x:T):T` — monomorphization in both
  compilers, syntactic type-argument inference.
- LSP `references`/`prepareRename`/`rename`; VS Code extension v0.4.0.
- Docs site generator `scripts/build_docs.py` (static HTML +
  examples gallery in `docs/site/`).
- Canonical test 40, `tests-symbol/run_v67_tests.py` (41 checks).

## [6.6.0] - 2026-12-20

Closing the remaining known gaps. Both compilers, fixpoint intact.

### Added
- `--fast` mode (build/run/emit-c): inline + tail-call, approximate
  stack traces. fib(35) 73 ms default (exact traces) -> 24 ms fast.
- String channels `chnews/chsends/chrecvs/chsendts/chrecvts`
  (wrong-kind operation = `R111`).
- Int-key maps `n<value>` (`ni/ns/nai/nPoint`, `{1:"a"}` infers `ns`,
  `mkeys` returns `ai`).
- `hush(b):b` dry-run builtin; REPL replays the session under
  `hush(true)` so output/side effects no longer repeat per entry.
- LSP incremental sync (kind 2) + `textDocument/definition`;
  VS Code extension v0.3.0.
- Stack guard: deep recursion reports structured `R110` (exit 1)
  instead of segfaulting (POSIX alternate signal stack).
- Canonical test 39, `tests-symbol/run_v66_tests.py` (44 checks,
  both compilers), `examples/v66.ksh`.

### Changed
- String runtime: one-pass `sp`, first-byte-scan `cnt`, non-zeroed
  arena buffers where fully overwritten, manual `ts(int)`.
  String benchmark 89 ms -> ~51 ms (1.31x CPython, was 0.74x).

## [6.5.0] - 2026-12-20

Release process, playground, runtime-in-KSHANA and community files.
No language syntax changes; the compiler version string is the only
compiler change, in both compilers, fixpoint intact.

### Added
- Release process: this CHANGELOG, semver policy + tag guide
  (`docs/RELEASING.md`), GitHub release-notes draft
  (`docs/releases/v6.5.0.md`), and `scripts/check_version.py`, which
  fails if any version string in the repo disagrees with the compiler.
- Playground (`playground/index.html`) grown from a small subset to most
  of the language: nested arrays, string-key maps, structs, methods,
  embedding, interfaces (dispatch by concrete type), Result
  (`ok/bad/orelse/map/then/must`), pattern match, try/catch
  (`??{}:{}`/`thr`/`ex`), `**`, higher-order `map/flt/red`, and the pure
  builtins (math, string, JSON, base64/hex, char, path-string, seeded
  random, time). 26 of the 38 canonical test programs now produce
  byte-identical output to the native compiler; the rest need
  stdin/file/modules/threads/locks/crypto/HTTP and fail with an honest
  subset error. Tests: `node playground/test_playground.js` (44 checks).
  Compiling the real compiler to WebAssembly was attempted and is not
  possible in the current build environment (clang has a wasm32 target
  but no WASI sysroot/Emscripten; the compiler C needs libc, pthreads
  and `popen`) — evidence in `playground/README.md`.
- Runtime-in-KSHANA stdlib modules, importable like any module:
  `stdlib/kjson.ksh` (full JSON parser/serializer returning a `KJson`
  value tree: `kjparse/kjvalid/kjget/kjstr/kjnum/kjkeys/kjstringify/
  kjesc`, plus methods) and `stdlib/kstr.ksh` (`kslev` Levenshtein,
  `ksslug`, `kswords`, `kswrap`, `kscenter`, `kstrunc`, `ksrevwords`).
  Compared against the C builtins in canonical test
  `tests-symbol/38_stdlib_kshana.ksh`; demo in
  `examples/stdlib_kshana.ksh`. What stays in C and why:
  `docs/RUNTIME-KSHANA.md`.
- Community: `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, root
  `SECURITY.md` (links the audit/trust model in `docs/SECURITY.md`),
  and GitHub issue/PR templates.

### Changed
- Canonical test suite is now 38 programs (was 37); formatter suite 46.

## [6.4.0] - 2026-12-20

Hardening release: fuzzing, sanitizers, security audit, benchmarks, CI.

### Added
- Seeded mutation fuzz harness (`tests-symbol/fuzz_compiler.py`):
  20,000 cases through the Python compiler and 2,400 through the
  self-hosted compiler under ASan/UBSan, zero crashes/hangs after fixes.
- Public benchmark suite in `bench/` with output-verified table
  (fib(35) 74 ms, sort 200k 44 ms, json 72 ms, string 89 ms — slower
  than CPython there, stated plainly — thread 73 ms).
- Complete GitHub Actions workflow in `ci/github-actions.yml` (all
  suites on gcc+clang, fixpoint, fuzz smoke, ASan/UBSan job). It is
  inert until the repo owner moves it to `.github/workflows/ci.yml`
  (automation lacks write permission there); guide in `ci/README.md`.
- LLVM backend feasibility assessment (`docs/LLVM.md`): not built;
  `CC=clang` already runs generated C through LLVM.

### Fixed
- `hex("")` returned unterminated garbage; `rpt()`/`padl()`/`padr()`
  size overflow was a heap overflow (now R102); arena zero-fills.
- Deep nesting segfault/hang: nesting capped at depth 1000 with
  structured error E105 in both compilers.
- Int literals above int64 max and `1e999` are E105 (was invalid C /
  silent saturation); invalid UTF-8/NUL source is a clean E100 in both
  compilers; lex errors carry identical message+code from both.
- Security (`docs/SECURITY.md`): HTTP builtins speak http/https only
  (`file://` blocked, redirects included), POST bodies starting with
  `@` sent literally, CR/LF headers rejected; package names, git
  URLs/refs, locked commits and GitHub shorthand validated; `pkg:`
  imports cannot escape the packages directory.
- Performance: self-hosted compiler lexer/AST O(n²) paths fixed
  (`check self/cli.ksh` ~750–1460 ms → ~410–510 ms); runtime `sp()`
  single shared buffer, `jn()` memcpy cursor.

### Breaking
- `hget`/`hpost`/`hcode` on non-http/https URLs now fail; nesting
  deeper than 1000 and out-of-range numeric literals are compile errors.

## [6.3.0] - 2026-12-20

LSP server, interactive debugger, platform portability pass.

### Added
- `kshana lsp`: stdio JSON-RPC language server in both compilers
  (diagnostics with stable codes+hints, hover for all 147 builtins,
  completion, document symbols, formatting; full-document sync,
  byte-offset positions). VS Code extension became a dependency-free
  LSP client. New builtin `rdb(n)` exact-byte stdin read.
- Interactive debugger: `kshana debug`, `run --break <line|fn>`,
  `KSHANA_DBG`/`KSHANA_BREAK` env for built binaries; commands
  `b/clear/info/c/s/n/p/vars/bt/q/help` over per-frame variable tables
  registered by `--debug` codegen in both compilers.
- Windows portability guards in generated C (regex error stub,
  `mkdir`/`realpath`/`localtime`/`sysconf`/`HOME`/`TEMP` fallbacks,
  `.exe` naming), `_XOPEN_SOURCE`/`_DARWIN_C_SOURCE` feature macros,
  portable line reader replacing POSIX `getline`. macOS/Windows remain
  untested (audit only) — platform matrix in README.

## [6.2.0] - 2026-12-20

Embedding, interfaces, Result, always-on stack trace, real packages.

### Added
- Struct embedding `%Dog{+Animal,breed:s}`: flattened fields, promoted
  fields/methods (own method wins, ambiguous promotion is an error),
  implicit `Dog` → `Animal` conversion, `d.Animal` read/write.
- Interfaces `%%Shape{area():i}` with compile-time-verified implements
  `%Rect:Shape{...}`; concrete values box anywhere a Shape is expected
  (`aShape`, `mShape`, params, returns); dispatch is a generated
  switch; nil interface method call is catchable R109.
- Result type `r<elem>` (`ri`, `rs`, `rPoint`, …): `ok(v)`/`bad("msg")`,
  read-only `.ok/.val/.err`, `.orelse/.map/.then/.must` (R108).
- Always-on stack trace: runtime-error JSON always carries `"stack"`,
  `trace()` returns it; frame-pointer walk, zero per-call
  instrumentation (fib(35) 75 ms vs 24 ms no-trace vs 156 ms old
  per-call tracking).
- Package manager: semver constraints (`@^1.2.0`, `@~1.2`, `@>=1,<2`,
  `@1.2.x`), branch pins, `kshana.json` manifest with transitive deps,
  `kshana.lock` lockfile (`install --locked`), local registry index
  (`kshana-index.json`), `install/list/remove/update`.

## [6.1.0] - 2026-12-20

Nested arrays, string-key maps, locks and channels.

### Added
- Recursive composite type spelling `a<elem>` / `m<value>`: `aai`,
  `aas`, `aaPoint`, `mi`, `mai`, `mPoint`, `mmi`, … Literal, index,
  assign, push, length, iterate, print, equality, slice and
  write-through chains (`a[0][1]:=v`, `h["a"]<<9`) all compose.
- Maps: string keys, insertion-order iteration/print, `+` merge
  (right wins), key-based equality, `mhas/mdel/mkeys/mget`; missing
  key is catchable R104.
- Locks `lnew/lock/unlock/ltry` on error-checking pthreads mutexes
  (misuse is catchable R106, not a silent deadlock).
- Channels `chnew(cap)` (0 = rendezvous), `chsend/chrecv`, timed
  `chsendt/chrecvt`, `chclose` (closed is R107). Int values.
- Try/catch, `fe()`, RNG and call-stack state became per-thread.

## [6.0.0]

Methods, try/catch, threads, packages, REPL, bigger stdlib.

### Added
- Struct methods `$Point.dist()` with implicit `self`.
- Try/catch `??{ }:{ }` with `thr("msg")`/`ex()`; index errors (R101)
  and division by zero (R103) became structured, catchable errors.
- Concurrency `spn(f,arg)`/`join(h)` on real pthreads, `nproc`, `slp`.
- Stdlib: trig/log/exp, `clamp`, `**` power operator, string
  pad/repeat/reverse/count/capitalize/title, file size/mtime/abs-path,
  HTTP with custom headers (`hgeth/hposth/hhead`), SHA-256/MD5 (own C
  code), base64, hex, UUID, `rln/tty/out` interactive I/O.
- `kshana repl` (stateful; reruns the session per entry).
- Packages, first version: `kshana install user/repo` into
  `~/.kshana/packages/`, `&"pkg:name"` imports, `list/remove`
  (no version resolution yet — that arrived in 6.2.0).
- `kshana run --debug` line/function trace; `--strict-canonical`;
  formatter preserves comments and is idempotent over the corpus.

## [5.2.0]

### Added
- Binary caching and incremental compilation: cache key is a hash of
  the generated C plus C compiler and version; unchanged programs skip
  the C compile entirely, changed programs reuse the cached runtime
  object. `$KSHANA_CACHE_DIR` or `$TMPDIR/kshana-cache`; `--no-cache` /
  `KSHANA_NO_CACHE=1` disables.
- Termux/Android fixes (prepared as 5.1.2, shipped here): temp files
  under `$TMPDIR`, default C compiler `$CC` or first of
  `cc`/`gcc`/`clang`, `--cc` overrides.

## [5.1.1]

### Fixed
- Five compiler bugs found by a 768-program stress test (768/768
  passed after fixes), in both compilers, fixpoint re-verified after
  each: `idx()` segfault/wrong result when the array variable was
  named `a`; augmented index assignment evaluating its index twice;
  user symbols colliding with runtime names (now mangled
  `ku_`/`kf_`/`ks_`); signed-overflow UB (defined wrap via `-fwrapv`);
  empty `as` array literal emitted with the wrong C type.

## [5.1.0]

Agent standard library and no-Python release path.

### Added
- Agent stdlib, all error-as-value (`fe()` holds the last I/O error):
  JSON `js/jget/jnum/jarr/jkeys/jesc/jobj` (dotted paths), HTTP
  `hget/hpost/hcode` via curl, time/random `now/today/date/clock/rnd/
  rndi/seed`, POSIX regex `rxm/rxf/rxr`, shell capture `sh/shc`, paths
  `ls/mkd/rm/cp/mv/isd/base/dir/ext`.
- No-Python release: `release/kshana.c` (the KSHANA-written compiler
  emitted as single-file C) + `install.sh` builds the native binary
  with any C compiler. Python remains only in `bootstrap/` as
  seed/history.

## [5.0.0]

Self-hosting complete.

### Added
- The whole compiler — lexer, parser, analyzer, C codegen, formatter,
  CLI — written in KSHANA (`self/cli.ksh` plus libraries), with the
  bootstrap fixpoint verified: Python seed, stage1 and stage2 emit
  byte-identical C (`self/bootstrap.sh`).
- Builtins the compiler itself needed: `sys(cmd)`, `pid()`, `cwd()`,
  `env(name)`. Runtime arena became a bump allocator over 1 MB chunks.

## [4.1.0]

Self-hosting Stage 1: lexer and expression parser in KSHANA, verified
token-for-token / AST-for-AST against the Python compiler. Added
`args()`, `err(s)`, `ord/chr`, `alp/dig/aln/spc`, and `*name`
writable-global declaration.

## [4.0.0]

Structs, modules, match, file I/O, arena, strict mode.

### Added
- Structs `%Name{f:i}`, `Name{v}`, `p.f`, `aName` arrays of structs
  (value types, fieldwise equality; no methods yet).
- Modules `&"mod.ksh"`: include-once, import cycles are E206;
  `kshana fmt` inlines imports.
- Pattern matching `?=x{1{}:{}}`, literal patterns only.
- File I/O as values: `fr/fw/fa/fx/fe`.
- Higher-order `map/flt/red` taking a `$function` name; string ops
  `up/lo/tr/has/pre/suf/rep`; `idx`; constants `pi/tau/eu`.
- Arena allocator (all allocations tracked, freed at exit, OOM is
  structured R102), replacing the v3 leak-everything runtime.
- Warnings W201–W205 with `--strict` turning them into errors.

## [3.0.0]

Canonical symbol syntax. The language was redesigned around AI coding
agents: ASCII sigils (`$ ^ ? @ ~ !`), one spelling per construct
enforced by `kshana check --canonical` (E104 with the canonical
replacement as hint), structured JSON errors with stable codes
(E100–E104, E201–E205, E900–E901) and did-you-mean hints, a static
verifier before execution, and `kshana fmt` rewriting any alias form
(legacy Hinglish/English/Unicode, still supported) into canonical
form. Core builtins: arrays/slices/push, `sort/rev/sum/pop/sp/jn`,
math, conversions, stdin input `rd/rdi/rdf/eof`. Measured on the data
demo: 111 chars / ~87 approx-BPE tokens vs Python's 202 / ~111.
Compiles through C to a native binary (`gcc -O2`).

[6.6.0]: https://github.com/spidertox/kshana/releases/tag/v6.6.0
[6.5.0]: https://github.com/spidertox/kshana/releases/tag/v6.5.0
[6.4.0]: https://github.com/spidertox/kshana/releases/tag/v6.4.0
[6.3.0]: https://github.com/spidertox/kshana/releases/tag/v6.3.0
[6.2.0]: https://github.com/spidertox/kshana/releases/tag/v6.2.0
[6.1.0]: https://github.com/spidertox/kshana/releases/tag/v6.1.0
[6.0.0]: https://github.com/spidertox/kshana/releases/tag/v6.0.0
[5.2.0]: https://github.com/spidertox/kshana/releases/tag/v5.2.0
[5.1.1]: https://github.com/spidertox/kshana/releases/tag/v5.1.1
[5.1.0]: https://github.com/spidertox/kshana/releases/tag/v5.1.0
[5.0.0]: https://github.com/spidertox/kshana/releases/tag/v5.0.0
[4.1.0]: https://github.com/spidertox/kshana/releases/tag/v4.1.0
[4.0.0]: https://github.com/spidertox/kshana/releases/tag/v4.0.0
[3.0.0]: https://github.com/spidertox/kshana/releases/tag/v3.0.0
