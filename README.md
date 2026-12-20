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
a:af:=[];~!eof(){a<<rdf()}sort(a);!a,sum(a)/|a|,a[0],a[-1]
```

The same Fibonacci program in the legacy keyword syntax is 139 characters;
in canonical KSHANA it is 61 — less than half.

Structs, modules, pattern matching and file I/O (v4) look like this
(full program in `examples/app.ksh`):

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
| `kshana repl` / `install` / `--debug` | REPL, packages, trace | `self/bootstrap.sh` | fixpoint test |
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
runtime dependency beyond libc. JSON access uses dotted paths
(`jget(j,"choices.0.text")`); `jobj` values that are already valid
non-string JSON (`"42"`, `"true"`, `"{...}"`) are embedded raw, everything
else is quoted/escaped.

Legacy keyword syntax (Hinglish, English, and Unicode aliases) still
compiles for backward compatibility, but it is non-canonical; `kshana fmt`
rewrites any alias form into the canonical symbol form.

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
  to stderr and puts the call stack into runtime-error JSON. Tracking is
  compiled in only for `--debug`/`??` programs — always-on tracking
  measured fib(35) 24ms -> ~300ms, so normal builds pay nothing.
- **`--strict-canonical`**: `--canonical` plus single-quote strings,
  `++`/`--`, `->`, and number underscores rejected.
- **Formatter** preserves comments (own line before the next statement)
  and stays idempotent over the whole corpus.

## Quick start

Requirements: any C compiler (`cc`/`gcc`/`clang`). **Python is not needed** —
the compiler ships as a single generated C file, `release/kshana.c`
(the KSHANA-written compiler from `self/`, emitted as C), and one command
builds the native `kshana-bin` (292 KB on linux-x86_64):

```bash
./install.sh                          # build ./kshana-bin, no Python
./kshana-bin run examples/data.ksh    # compile + run immediately
./install.sh --prefix ~/.local        # optional: install as ~/.local/bin/kshana
./kshana build demo.ksh               # build a native binary (./demo)
./kshana build demo.ksh -o myapp      # choose the binary name
./kshana check --canonical --json-errors file.ksh   # verifier, JSON errors
./kshana run --json file.ksh          # structured output + exit code
./kshana run --no-cache file.ksh      # binary cache band (default: cache on)
./kshana fmt file.ksh                 # rewrite to canonical form (-w in place)
./kshana check --strict file.ksh      # unused/unreachable/missing-return = error
./kshana repl                         # interactive REPL (state, expr prints)
./kshana install user/repo            # package -> ~/.kshana/packages/repo
./kshana run --debug file.ksh         # line/function trace + error stack
./kshana run examples/app.ksh         # structs + modules + file I/O demo
./demo                                # run the binary directly, no Python needed
```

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

- [docs/TUTORIAL.md](docs/TUTORIAL.md) — learn KSHANA end to end
- [docs/SYMBOLS.md](docs/SYMBOLS.md) — every symbol in depth
- [docs/CHEATSHEET.md](docs/CHEATSHEET.md) — one-page builtin reference
- [docs/grammar/](docs/grammar/README.md) — GBNF grammar + JSON schema for
  constrained generation (llama.cpp-style)
- [docs/examples-real2/](docs/examples-real2/README.md) — real programs:
  a log file processor and a static web server (verified on v6.0.0)
- [playground/index.html](playground/index.html) — browser playground
  (JavaScript subset interpreter, not the full compiler; open the file)
- [vscode-kshana/](vscode-kshana/README.md) — VS Code extension source
  (syntax highlighting + snippets; build the `.vsix` with `vsce package`)
- [termux/kshana/](termux/kshana/SUBMIT.md) — Termux package files
  (`build.sh` + submission guide; not yet submitted upstream)

## Benchmarks

Measured on the development machine; see `bench/` to reproduce.

**Runtime** — `fib(35)` recursion, a workload the compiler cannot optimize
away:

| | Time |
|---|---:|
| KSHANA native | **23.1 ms** |
| Python | **1.58 s** |
| Speedup | **~68x** |

A loop-sum benchmark (`1..100,000,000`) runs in 0.84 ms natively versus
9.70 s in Python, but `gcc -O2` optimizes that particular loop toward a
closed form, so the 68x figure above is the honest estimate of native-code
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
python3 tests-symbol/run_tests.py        # 35 canonical tests (structs, match, modules, v6, maps, ...)
python3 tests-symbol/run_fmt_tests.py    # 43 formatter idempotence checks
python3 tests-symbol/run_v6_tests.py     # 13 REPL/package/strict/debug/HTTP-header checks
python3 self/compare_lexer.py            # KSHANA lexer vs Python lexer, token-for-token
python3 self/compare_expr.py             # KSHANA expression parser vs Python parser
python3 self/compare_ast.py             # KSHANA parser vs Python parser, AST-for-AST
self/bootstrap.sh                        # fixpoint: KSHANA compiler compiles itself
python3 self/run_self_tests.py /tmp/kshana-stage1  # all suites under the self-compiler
python3 tests-symbol/run_v4_tests.py     # 8 strict/JSON-error/import-cycle checks
```

Every test program is compiled to a native binary and verified against its
expected output. Latest run (v6.1.0): **8/8 legacy, 35/35 canonical,
43/43 formatter, 8/8 v4, 13/13 v6, lexer 71/71, expr 23/23, AST 71/71,
fixpoint identical (Python/stage1/stage2 emit byte-identical C, 13,365
lines), 114/114 under the self-compiler with emit-c byte-identical 65/65,
tutorial examples 20/20 re-run**. fib(35) is unchanged at ~24ms on the
development machine (call-stack tracking is opt-in, see above).

**v5.2.0** — Termux/Android fixes (temp files under `$TMPDIR`, default C
compiler `$CC` or first of `cc`/`gcc`/`clang`, `--cc` overrides), plus
**binary caching** and **incremental compilation**. The cache key is a hash
of the generated C (imports are already expanded into it, so any source or
module change changes the key) plus the C compiler and version: an
unchanged program reuses the cached binary with no C compile at all, and a
changed program recompiles only the user-code translation unit while the
~1000-line runtime is reused as a cached object file. Cache lives in
`$KSHANA_CACHE_DIR` or `$TMPDIR/kshana-cache`; disable with `--no-cache` or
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

- No classes/inheritance (structs have methods since v6, but no vtables).
  Maps have string keys only; `sort` is primitive arrays only.
- Memory is arena-allocated and freed at process exit — no per-object
  free during the run, so long-running servers would grow.
- String indexing and case mapping are byte/ASCII-based, not
  Unicode-codepoint-based.
- Integer overflow wraps (defined, `-fwrapv`); division/modulo by zero is
  a structured R103 error, catchable with `??{ }:{ }`.
- Threads: spawn is `(int)->int` only and channels carry ints. Lock/
  channel handles are plain ints (max 256 each); multi-lock ordering
  deadlock can still block. Racing on shared mutable state without a
  lock/channel is undefined.
- The package manager has no version resolution or lockfile; the REPL
  reruns the session per entry, so earlier side effects repeat.
- `sort` works on primitive arrays only, not nested arrays or arrays of
  structs.

## Roadmap

1. Result/option type; generic channel values
2. LLVM backend (direct LLVM IR instead of C)
3. MCP server so agents can call the compiler as a structured tool
4. Package versions/lockfile; KSHANA playground inside the Intelli AI app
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
vscode-kshana/            VS Code extension source (highlighting + snippets)
termux/                   Termux package files (build.sh + submission guide)
```

## License

MIT — see [LICENSE](LICENSE).
