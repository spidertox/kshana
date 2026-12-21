# KSHANA Playground

Serve this folder over http (or open `index.html` for the subset
interpreter only). Run is a JavaScript **interpreter for a large
subset** of KSHANA; Check/Fmt/Emit C run the real compiler as
WebAssembly (below). The page says which is which.

## The real compiler in WebAssembly (v7.8)

Check / Fmt / Emit C run the **real compiler**: `release/kshana.c`
compiled to `wasm32-wasi` with zig cc (`scripts/build_wasm.py`,
615,872 bytes at `-Os`), driven through `kshana-wasm.js`, a
minimal WASI preview1 shim with in-memory files. Type checking,
the canonical verifier, structured errors and C emission are
exact. Build and serve:

```bash
python3 scripts/build_wasm.py     # needs zig; writes playground/kshana.wasm
python3 -m http.server -d playground 8000
```

`kshana.wasm` is a build artifact, not committed. WASI preview1
has no subprocesses, sockets, signals or dlopen, so in the WASM
build `sh/sys/hget/tls/sql/zdef` and the socket builtins return
error-as-value, regex uses the own NFA engine, try/catch cannot
catch (`thr()` exits with structured R110 — zig-musl has no
setjmp runtime), and `run`/`build` do not work (they need a C
compiler subprocess). That is why Run still uses the JS subset
interpreter below. Verified under node through the shim:
`--version`, check ok, check structured error, fmt, emit-c
(`tests-symbol/run_v78_tests.py`).

## What the Run subset covers

Variables, functions, struct methods, structs with embedding,
interfaces (dispatch by concrete type; the implements-clause is parsed
but not verified here), Result (`ok/bad/orelse/map/then/must`,
`.ok/.val/.err`, nil result), nested arrays, string-key maps
(`mhas/mdel/mkeys/mget`, merge, key equality), pattern match,
try/catch (`??{}:{}`/`thr`/`ex`/`trace()`), `**`, for-range/for-each
(including map keys)/while, print/break/continue/exit, higher-order
`map/flt/red`, and the pure builtins: math (incl. trig/log10/clamp),
string (incl. pad/repeat/reverse/count/capitalize/title), JSON
(`js/jget/jnum/jarr/jkeys/jesc/jobj`), base64/hex/UUID, char
classification, path-string ops (`base/dir/ext`), seeded random, time.

Semantics follow SPEC.md where the subset overlaps: int division
truncates, int64 wrap on `+ - *`, negative index counts from the end,
bool prints `sach`/`jhooth`, struct assignment copies (array fields
shared), method `self` is a copy, embedding conversion on annotated
assignment/parameter/return, map/struct/Result print formats match the
native compiler.

## What it does not cover

Modules (`&"..."`), stdin (`rd/rdi/rdf/eof/rdb`), file/HTTP/shell/
process I/O, threads/locks/channels, SHA-256/MD5, the type checker and
canonical verifier. Regex uses the JS RegExp dialect instead of POSIX
ERE (replacement `&`/`\&` semantics are matched; pattern syntax mostly
overlaps). A step cap (5M) stops runaway loops, so the 100M-iteration
canonical loop test cannot run here. Error messages carry line:col but
not the compiler's stable codes/hints.

## Tests

```bash
node playground/test_playground.js
```

Extracts the interpreter from `index.html` and runs it under node:
26 canonical test programs must produce byte-identical output to their
native `.expected` files, 11 must fail with the honest subset error,
plus 8 focused cases (fib, nested+maps, embedding, Result+try, match,
JSON, power/int-division, exit code) — 44 checks. The two canonical
programs not in either list are `02_loop_sum` (step cap, above) and
`23_time_random` (wall clock / RNG sequence).
