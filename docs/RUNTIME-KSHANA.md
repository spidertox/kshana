# Runtime in KSHANA — what moved, what stays in C, and why

The KSHANA runtime is C code emitted into every program (arena
allocator, string/array/map operations, JSON, HTTP, regex, crypto,
threads, …). Since v5.0.0 the *compiler* is written in KSHANA; v6.5.0
asks the same question about the *runtime*: which parts can be KSHANA
library modules that programs import, and which must stay C?

## What moved (v6.5.0): `stdlib/`

Two importable modules, pure KSHANA, no compiler changes:

```kshana
&"stdlib/kjson.ksh"     # path relative to your file
&"stdlib/kstr.ksh"
n:=kjparse("{\"addr\":{\"city\":\"Patna\"}}")
!n.get("addr.city").str(),kslev("kitten","sitting"),ksslug("Hello World!")
```

- **`stdlib/kjson.ksh`** — a complete JSON parser/serializer. Unlike
  the C builtins (`js/jget/jnum/jkeys`, which re-scan the text per
  call and return strings), it builds a real value tree
  `KJson{kind,num,str,arr,obj}` you can walk, mutate and re-serialize:
  `kjparse/kjvalid/kjget/kjstr/kjnum/kjkeys/kjstringify/kjesc`,
  constructors `kjnull/kjbool/kjint/kjfloat/kjstrv/kjarrv/kjobjv`, and
  methods `node.get(path)/str()/num()/keys()/stringify()/isok()`.
  Handles `\uXXXX` escapes including surrogate pairs (encoded to UTF-8
  by hand), rejects trailing commas, leading-zero numbers, bad
  literals and trailing garbage, caps nesting at 200.
- **`stdlib/kstr.ksh`** — string utilities the C runtime does not
  provide: `kslev` (Levenshtein distance), `ksslug`, `kswords`
  (whitespace-run split), `kswrap` (word wrap), `kscenter`, `kstrunc`,
  `ksrevwords`.

Verification: canonical test `tests-symbol/38_stdlib_kshana.ksh`
compares the KSHANA JSON module against the C builtins in-program
(`kjvalid==js`, `kjget…str()==jget`, `kjnum==jnum`, `kjkeys==jkeys`,
`kjesc==jesc` on a shared corpus, round-trip `stringify` re-validated
by `js()`), and pins `kstr` outputs. It runs under both compilers and
through the formatter like every canonical test. Demo:
`examples/stdlib_kshana.ksh`.

### Honest costs

- **Speed**: measured on the dev machine, 2,000 × parse+`get("addr.city")`
  on a small document: KSHANA module ≈ 54 ms total (~27 µs/op) vs C
  `jget` ≈ 4 ms (~2 µs/op) — about **13x slower**. Byte-wise string
  indexing and recursive descent over a global cursor are the reasons.
  Use the C builtins on hot paths; use the module when you want a tree.
- **Numbers**: stored as floats, so `kjstr(kjparse("2.50"))` is
  `"2.5"` where `jget` returns the raw text `"2.50"`, `1e3` becomes
  `1000`, and integers above 2^53 lose precision. The C builtins
  preserve the raw number text.
- **Reentrancy**: the parser uses global cursor state (`kj_src`,
  `kj_pos`), so it is not thread-safe and `kjparse` cannot be nested
  inside a parse. The value tree itself is ordinary data.
- Import is textual inclusion (include-once), so importing `kjson`
  adds its functions to your program; name collisions with your own
  `kj*`/`ks*`/`KJson` symbols are compile errors (E205), as with any
  module.

## What stays in C, and why

| Runtime part | Why it cannot (or should not) be a KSHANA module |
|---|---|
| Arena allocator, array/map/string storage | It *is* the memory model. KSHANA values are C structs/pointers; there is no address-of, pointer arithmetic or manual allocation in the language to build it from. |
| Print formatting (`%.15g` floats, struct/map printing) | Needs libc `printf` float formatting; a KSHANA reimplementation would be a float-to-decimal algorithm with correctness risk for zero user benefit. |
| File/process I/O (`fr/fw/sh/sys`), `args/env/cwd/pid` | Direct syscalls / `popen` / `exec`. The language has no FFI, by design (one spelling, no unsafe escape hatch). |
| HTTP (`hget`…, HTTP/2 `h2get`…) | Shells out to `curl` for TLS/HTTP2; a pure-KSHANA TLS/HTTP2 stack is out of scope and would be a security liability. |
| Regex (`rxm/rxf/rxr`) | POSIX ERE via libc `regex.h`. A backtracking engine in KSHANA is *possible* but would change dialect/perf and invite ReDoS differences; not worth it. |
| Threads, locks, channels (`spn/join/lnew/chnew`) | pthreads primitives; the synchronization itself cannot be expressed in the language it synchronizes. |
| Stack trace (`trace()`, error JSON `"stack"`) | Walks the C frame-pointer chain; only generated C knows the frame layout. |
| SHA-256/MD5, base64/hex, UUID | Pure computation, so *possible* in KSHANA — but crypto in a byte-indexed interpreted-by-C language would be far slower, and hand-rolled crypto invites timing/correctness bugs. The C versions are already small and audited. Base64/hex could move if a use case appears. |
| Time/random (`now/clock/rnd`) | `clock_gettime` and the PRNG state are process/OS state; `seed/rnd` algorithm could be KSHANA but determinism is currently guaranteed by the C implementation. |
| String/array primitives (`sp/jn/sort/up/lo/…`) | These are the substrate modules like `kstr` are built *on*. Moving them into KSHANA would need lower-level byte access than the language exposes, and would slow every program. |

The pattern: **pure functions over KSHANA values can move** (JSON tree
walking, string algorithms, CSV parsing, template rendering, …);
**anything touching memory layout, the OS, other threads, or libc
formatting cannot**, because the language deliberately has no FFI or
unsafe operations. That is a design choice, not an oversight: the
same absence that keeps agent-generated code safe to verify is what
keeps the runtime's bottom layer in C.

## Future candidates (pure, feasible)

CSV/TSV parsing, INI/TOML-lite config parsing, a template engine,
semver comparison (the package manager's constraint logic, exposed),
and a `kmath` module (statistics: mean/median/stdev/percentile).
Each would follow the `kjson` pattern: importable module, compared
against a reference in a canonical test, honest perf note.
