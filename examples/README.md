# KSHANA examples index

Run any example with `./kshana run examples/<file>.ksh` from the repo
root (or `kshana run ...` once installed). New here? Run
`./kshana-bin doctor` first (checks compiler/stdlib), then the
start-here list top to bottom — each was verified in the v8.53
first-run audit. The per-version demos at the bottom each show
exactly what that release added, newest last.

## Start here

| File | What it shows |
|---|---|
| [`namaste.ksh`](namaste.ksh) | First program (legacy keyword syntax) |
| [`agent.ksh`](agent.ksh) | Canonical symbol syntax in one line (fib) |
| [`demo.ksh`](demo.ksh) | Small tour: functions, loops, printing |
| [`data.ksh`](data.ksh) | Read numbers from stdin, sort, stats — `printf '3\n1\n2\n' \| ./kshana run examples/data.ksh` |
| [`app.ksh`](app.ksh) | Structs, modules (`mod/store.ksh`), pattern match, file I/O |
| [`math_test.ksh`](math_test.ksh) | Test framework: `kshana test examples/math_test.ksh` |

## Real programs

| File | What it shows |
|---|---|
| [`todo_api.ksh`](todo_api.ksh) | REST todo API: kweb router + SQLite + bearer auth |
| [`router.ksh`](router.ksh) | HTTP router framework (`stdlib/kweb.ksh`), port from argv |
| [`router_pool.ksh`](router_pool.ksh) | Multi-threaded router with thread pool |
| [`async_http.ksh`](async_http.ksh) | Fetch many URLs in parallel (string futures) |
| [`tls_echo.ksh`](tls_echo.ksh) | TLS echo server + client (needs OpenSSL runtime) |
| [`agent_stdlib.ksh`](agent_stdlib.ksh) | Agent workflow: JSON in, decide, JSON out |
| [`stdlib_kshana.ksh`](stdlib_kshana.ksh) | Pure-KSHANA stdlib modules (kjson/kstr) as imports |

## Per-version demos

Each `vNNN.ksh` is the demo shipped with that release -- the fastest
way to see a feature in working code. They are also run by the test
suites, so they always work with the current compiler.

| File | Release demo |
|---|---|
| [`v6.ksh`](v6.ksh) | KSHANA v6/v6.1 demo: methods, try/catch, crypto, concurrency, nested arrays, maps, locks/channels |
| [`v62.ksh`](v62.ksh) | KSHANA v6.2 demo: embedding, interfaces, Result, always-on stack trace |
| [`v63.ksh`](v63.ksh) | v6.3 demo: rdb exact-byte read is the LSP framing primitive; |
| [`v66.ksh`](v66.ksh) | KSHANA v6.6 demo: int-key maps, string channels, hush, --fast tail calls |
| [`v67.ksh`](v67.ksh) | KSHANA v6.7 demo: TCP sockets, futures (ui), UTF-8 codepoints, generics |
| [`v68.ksh`](v68.ksh) | KSHANA v6.8 demo: generic structs/methods, return-context inference, |
| [`v70.ksh`](v70.ksh) | KSHANA v7.0 demo: SQLite ? param binding, sortcmp merge sort, bigint. |
| [`v71.ksh`](v71.ksh) | v7.1 stdlib demo: bigint div/mod, decimal/money, date/time, |
| [`v72.ksh`](v72.ksh) | v7.2 demo: hash maps, YAML anchors/flow/block scalars, TOML |
| [`v73.ksh`](v73.ksh) | v7.3 demo: arena scoped reset + stats, thread-local slots. |
| [`v74.ksh`](v74.ksh) | v7.4.0 demo: sha1, arena debug check, raw byte sockets (kws frames), |
| [`v75.ksh`](v75.ksh) | v75.ksh — v7.5 demo: property-based + snapshot testing, raw TLS bytes. |
| [`v76.ksh`](v76.ksh) | v76.ksh — v7.6 demo: zlib builtins, websocket subprotocol + |
| [`v77.ksh`](v77.ksh) | v77.ksh — v7.7 demo: regex works on Windows too (own Thompson-NFA |
| [`v78.ksh`](v78.ksh) | v78.ksh — v7.8 demo: the compiler also builds for WASI/browser |
| [`v79.ksh`](v79.ksh) | v79.ksh — v7.9 demo: SSE streaming + binary response + read |
| [`v80.ksh`](v80.ksh) | v80.ksh — v8.0 demo: bigint limb division + Karatsuba mul. |
| [`v81.ksh`](v81.ksh) | v81.ksh — v8.1 demo: lexer reports every bad line in one pass. |
| [`v82.ksh`](v82.ksh) | v82.ksh — v8.2 demo: parse errors recover per statement. |
| [`v83.ksh`](v83.ksh) | v83.ksh — v8.3 demo: memreset now also frees owned malloc |
| [`v84.ksh`](v84.ksh) | v84.ksh — v8.4 demo: LSP publishes every lex/parse/analyzer |
| [`v85.ksh`](v85.ksh) | v85.ksh — v8.5 demo: playground Run subset now includes |
| [`v86.ksh`](v86.ksh) | v86.ksh — v8.6 demo: Montgomery kbpowmod. |
| [`v87.ksh`](v87.ksh) | v87.ksh — v8.7 demo: kcli argument parsing + klog levels. |
| [`v88.ksh`](v88.ksh) | v88.ksh — v8.8 demo: kds set/heap/LRU in pure KSHANA. |
| [`v89.ksh`](v89.ksh) | v89.ksh — v8.9 demo: kstats statistics in pure KSHANA. |
| [`v810.ksh`](v810.ksh) | v810.ksh — v8.10 demo: kenv .env config in pure KSHANA. |
| [`v811.ksh`](v811.ksh) | v811.ksh — v8.11 demo: ktime durations in pure KSHANA. |
| [`v812.ksh`](v812.ksh) | v812.ksh — v8.12 demo: kurl URL handling in pure KSHANA. |
| [`v813.ksh`](v813.ksh) | v813.ksh — v8.13 demo: ksemver in pure KSHANA. |
| [`v814.ksh`](v814.ksh) | v814.ksh — v8.14 demo: kdiff line diff in pure KSHANA. |
| [`v815.ksh`](v815.ksh) | v815.ksh — v8.15 demo: kglob matching in pure KSHANA. |
| [`v816.ksh`](v816.ksh) | v816.ksh — v8.16 demo: ktable ASCII table in pure KSHANA. |
| [`v817.ksh`](v817.ksh) | v817.ksh — v8.17 demo: kfmt number formatting in pure KSHANA. |
| [`v818.ksh`](v818.ksh) | v818.ksh — v8.18 demo: ktmpl template in pure KSHANA. |
| [`v819.ksh`](v819.ksh) | v819.ksh — v8.19 demo: kbase codecs in pure KSHANA. |
| [`v820.ksh`](v820.ksh) | v820.ksh — v8.20 demo: kcrc checksums in pure KSHANA. |
| [`v821.ksh`](v821.ksh) | v821.ksh — v8.21 demo: kvalid validators in pure KSHANA. |
| [`v822.ksh`](v822.ksh) | v822.ksh — v8.22 demo: kcolor ANSI colors in pure KSHANA. |
| [`v823.ksh`](v823.ksh) | v823.ksh — v8.23 demo: kprog progress in pure KSHANA. |
| [`v824.ksh`](v824.ksh) | v824.ksh — v8.24 demo: kpath helpers in pure KSHANA. |
| [`v825.ksh`](v825.ksh) | v825.ksh — v8.25 demo: krand seeded PRNG in pure KSHANA. |
| [`v826.ksh`](v826.ksh) | v826.ksh — v8.26 demo: kcase conversion in pure KSHANA. |
| [`v827.ksh`](v827.ksh) | v827.ksh — v8.27 demo: kqueue deque in pure KSHANA. |
| [`v828.ksh`](v828.ksh) | v828.ksh — v8.28 demo: kmatrix in pure KSHANA. |
| [`v829.ksh`](v829.ksh) | v829.ksh — v8.29 demo: kvec vector math in pure KSHANA. |
| [`v830.ksh`](v830.ksh) | v830.ksh — v8.30 demo: kgraph algorithms in pure KSHANA. |
| [`v831.ksh`](v831.ksh) | v831.ksh — v8.31 demo: kexpr evaluator in pure KSHANA. |
| [`v832.ksh`](v832.ksh) | v832.ksh — v8.32 demo: ktrie autocomplete in pure KSHANA. |
| [`v833.ksh`](v833.ksh) | v833.ksh — v8.33 demo: klru LRU cache in pure KSHANA. |
| [`v834.ksh`](v834.ksh) | v834.ksh — v8.34 demo: kbloom Bloom filter in pure KSHANA. |
| [`v835.ksh`](v835.ksh) | v835.ksh — v8.35 demo: kheap priority queue in pure KSHANA. |
| [`v836.ksh`](v836.ksh) | v836.ksh — v8.36 demo: kuf union-find in pure KSHANA. |
| [`v837.ksh`](v837.ksh) | v837.ksh — v8.37 demo: krate token bucket in pure KSHANA. |
| [`v838.ksh`](v838.ksh) | v838.ksh — v8.38 demo: kret retry + circuit breaker in pure KSHANA. |
| [`v839.ksh`](v839.ksh) | v839.ksh — v8.39 demo: LSP file-URI percent-encoding. |
| [`v840.ksh`](v840.ksh) | v840.ksh — v8.40 demo: ORM exact round-trip completion. |
| [`v841.ksh`](v841.ksh) | v841.ksh — v8.41 demo: MessagePack in pure KSHANA (kmsgpack). |
| [`v842.ksh`](v842.ksh) | v842.ksh — v8.42 demo: HTTP/2 client (h2get/h2ver/h2last). |
| [`v843.ksh`](v843.ksh) | v843.ksh — v8.43 demo: HTTP/2 server (h2c prior-knowledge) on the |
| [`v844.ksh`](v844.ksh) | v844.ksh — v8.44 demo: HTTPS HTTP/2 server (TLS ALPN) on the |
| [`v845.ksh`](v845.ksh) | v845.ksh — v8.45 demo: kcron cron expressions in pure KSHANA. |
| [`v846.ksh`](v846.ksh) | v846.ksh — v8.46 demo: kjwt JWT HS256 in pure KSHANA. |
| [`v847.ksh`](v847.ksh) | v847.ksh — v8.47 demo: kotp HOTP/TOTP in pure KSHANA. |
| [`v848.ksh`](v848.ksh) | v848.ksh — v8.48 demo: kpass PBKDF2 password hashing. |
| [`v849.ksh`](v849.ksh) | v849.ksh — v8.49 demo: CSPRNG builtin + stdlib secret helpers. |
| [`v850.ksh`](v850.ksh) | v850.ksh — v8.50 demo: HKDF key derivation (RFC 5869). |
| [`v851.ksh`](v851.ksh) | v851.ksh — v8.51 demo: string/stdlib performance round 2. |
| [`v852.ksh`](v852.ksh) | v852.ksh — v8.52 demo: package + router security round 2 (static-path containment, header cleaning, chunk trailers). |
| [`v853.ksh`](v853.ksh) | v853.ksh — v8.53 demo: first-run experience (stdlib search-path import, doctor/help). |
| [`v854.ksh`](v854.ksh) | v854.ksh — v8.54 demo: cold-start speed (single-TU cold run, background runtime warm). |
| [`v855.ksh`](v855.ksh) | v855.ksh — v8.55 demo: AI-agent error ergonomics (one JSON object, expected/got, canonical hints). |
| [`v856.ksh`](v856.ksh) | v856.ksh — v8.56 demo: release readiness (stdlib + LICENSE travel with the binary). |
| [`v857.ksh`](v857.ksh) | v857.ksh — v8.57 demo: UDP builtins + pure-KSHANA DNS client (kdns, offline packet parse). |
| [`v858.ksh`](v858.ksh) | v858.ksh — v8.58 demo: kdns EDNS0 query build + OPT response parse (TCP fallback on TC). |
| [`v859.ksh`](v859.ksh) | v859.ksh — v8.59 demo: ksmtp SMTP client reply parse + dot-stuffing (STARTTLS via tlsstart). |
| [`v860.ksh`](v860.ksh) | v860.ksh — v8.60 demo: kimap IMAP client capability/search parse + header lookup. |
| [`v864.ksh`](v864.ksh) | v864.ksh — v8.64 demo: kmqtt MQTT packet build/parse + kredis cluster redirect parse. |
| [`v865.ksh`](v865.ksh) | v865.ksh — v8.65 demo: single-eval length, radix/introsort, JSON fast paths. |
| [`v863.ksh`](v863.ksh) | v863.ksh — v8.63 demo: tlsrecvbt builtin + kredis Redis RESP encode/parse. |
| [`v862.ksh`](v862.ksh) | v862.ksh — v8.62 demo: kftp FTP client PASV/EPSV reply + LIST/MLSD line parse. |
| [`v861.ksh`](v861.ksh) | v861.ksh — v8.61 demo: kpop3 POP3 client greeting/APOP timestamp + dot-unstuffing parse. |
