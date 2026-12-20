# KSHANA Playground

Open `index.html` in a browser — single file, no server, no build step.
It is a JavaScript **interpreter for a large subset** of KSHANA, not
the full compiler, and the page says so.

## Why not the real compiler in WebAssembly?

That was tried first (v6.5.0). The build environment has clang 23 with
a `wasm32` target, so a bare module compiles:

```sh
echo 'int main(){return 42;}' > t.c
clang --target=wasm32 -nostdlib -Wl,--no-entry -Wl,--export-all t.c -o t.wasm  # OK, 871 bytes
```

But there is **no WASI sysroot and no Emscripten** in the environment,
and the KSHANA compiler C (`release/kshana.c`, ~18.5k lines) needs a
full libc, pthreads and `popen`:

```sh
clang --target=wasm32 -nostdlib -fsyntax-only release/kshana.c
# release/kshana.c:15:10: fatal error: 'stdio.h' file not found
clang --target=wasm32-wasi t2.c   # falls back to host headers, fails the same way
```

Vendoring a libc or porting the compiler to a freestanding subset was
out of scope for this release. If a WASI sysroot or Emscripten becomes
available, the path is: compile `release/kshana.c` to WASM, stub or
virtualize file/process I/O (`fr/fw/sh` cannot work in a browser tab),
and drive `emit-c`/`check` from the page — a compiler playground
rather than an interpreter. Until then, the interpreter below is what
actually runs, and its limits are stated on the page.

## What the subset covers (v6.5.0)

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
