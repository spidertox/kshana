# Security model & v6.4.0 audit

KSHANA is designed for AI coding agents, so the trust boundary matters:
a `.ksh` program is **code**, not data. Running an untrusted program is
running untrusted code — `sh()`/`sys()` (shell), `fr()`/`fw()` (files)
and the HTTP builtins are deliberate agent capabilities, equivalent to
Python's `os.system`/`open`. There is no sandbox. What v6.4.0 hardened
is everything where *data* (URLs, package names, specs, source bytes)
could escape into a capability the author did not write.

## Audit results (v6.4.0)

### HTTP builtins (`hget`/`hpost`/`hcode`/`hgeth`/`hposth`/`hhead`, HTTP/2 `h2get`/`h2post`/`h2req`/`h2ver` since v8.42)
Implemented as a `curl` subprocess with every argument single-quote
escaped (`kshana_shq`) — shell injection through URL/body/headers was
already impossible and is regression-tested. Fixed in v6.4.0:

- **Protocol allowlist**: `hget("file:///etc/passwd")` used to return
  the file. All HTTP builtins now pass
  `--proto '=http,https' --proto-redir '=http,https'` (redirects to
  `file://` are also blocked) and `-g` (no URL globbing).
- **Body file disclosure**: `--data-binary "@/path"` made curl send a
  local file as the POST body. Now `--data-raw`, so `@...` is literal.
- **Header injection**: headers containing CR/LF are rejected with
  `fe() == "invalid header (CR/LF)"` instead of reaching curl.

### Package manager (`install`/`update`/`remove`, `pkg:` imports)
- Package names must match `[A-Za-z0-9][A-Za-z0-9._-]*` with no `..`:
  `../evil`, `..\..\evil`, `-oProxyCommand=...` are rejected in
  install/update/remove and in dependency specs from `kshana.json`,
  the registry index, and the lockfile.
- Git URLs: leading `-` (option injection into `git clone`/
  `ls-remote`), `ext::`/`fd::` command transports, and non-allowlisted
  schemes are rejected; `--` separates options from the URL; branch
  refs are validated; locked commits must be hex.
- GitHub shorthand `user/repo` parts are charset-validated.
- `&"pkg:name/sub"` imports are contained inside
  `~/.kshana/packages/name/` — `pkg:../../etc/passwd` and
  `pkg:foo/../../bar.ksh` no longer escape. (Plain relative imports
  like `&"../lib.ksh"` remain allowed: the importing file's author
  wrote that path explicitly.)

### Compiler robustness (fuzz + ASan/UBSan)
- Nesting depth limit 1000 (expression/block/unary/postfix/operator
  chains) with structured error **E105** — previously ~10k nested
  parens segfaulted the self-hosted compiler and ~20k operator chains
  hung/OOMed both compilers.
- Int literals > 9223372036854775807 and non-finite float literals
  (`1e999`) are E105 errors — previously they generated invalid C
  (`ku_x = inf;`) or silently saturated, differently per compiler.
- Invalid UTF-8 / NUL bytes in source are a clean E100 in both
  compilers — previously a Python traceback, and the self-hosted
  compiler silently truncated the file at the first NUL.
- Runtime: `hex("")` returned unterminated garbage (ASan-found);
  `rpt()`/`padl()`/`padr()` size multiplication could overflow into a
  heap overflow (ASan-confirmed) — now structured R102. The arena
  allocator zero-fills and rejects absurd sizes.

### What is intentionally not restricted
- `sh`/`sys`/`shc`: shell by design. Quote untrusted data yourself.
- `fr`/`fw`/`fa`/`rm`/`cp`/`mv`: filesystem by design.
- `env()`: environment read by design.
- Build cache: since v8.50 the default dir is per-user
  `~/.cache/kshana` (0700) and the key is SHA-256 over generated C +
  cc name/version fingerprint + flags + mode tags + OS/arch +
  version, so a hostile local user cannot pre-plant a binary in a
  shared temp dir and a compiler upgrade cannot serve stale
  binaries. `KSHANA_CACHE_DIR` overrides; `--no-cache` disables. Since v8.55 import errors list nearby .ksh filenames from the importing file's own directory (local diagnostic only, no file contents). Since v8.54 the runtime object is warmed by a detached background process writing only inside that same per-user cache dir (lock dir + atomic rename, no new trust surface; `KSHANA_NO_WARM=1` disables it).

## v7.2 re-audit (router / ORM / TLS / SQLite / XML / YAML)

New-surface audit with injection tests (`tests-symbol/
run_v72_tests.py`, both compilers):

- Router: response-splitting via `krredirect`/content-type CRLF is
  stripped; duplicate differing `Content-Length` (request smuggling)
  -> 400; body over `kr_maxbody` (1 MiB default) -> 413; bad
  content-length/request line -> 400; header block capped at 64 KiB;
  keep-alive capped at 100 requests/connection. Handler exceptions
  still become 500, not a dead server. TLS serving uses the same
  dispatch; `tlsconnect` verify-by-default unchanged.
- ORM/SQLite: values are always `?`-bound (injection payloads are
  stored as text / match nothing); table/column identifiers are
  charset-validated including `kormtable2` specs; operators are
  whitelisted; typed columns reject non-numeric int/float values
  before binding. Column types come from a fixed whitelist.
- XML: DOCTYPE internal subsets are skipped and declared entities
  are never expanded (unknown entity throws — no billion-laughs /
  XXE); nesting capped at 256.
- YAML: alias expansion capped at 10,000 copied entries and flow
  nesting at 64 (anchor-bomb guard); tags rejected.
- Registry: publish validates name/semver/entry, rejects unsafe
  source/registry git URLs (`ext::` etc.), and refuses re-publishing
  a version with a different commit.

## Verification
`tests-symbol/run_v64_tests.py` (70 checks, both compilers),
`tests-symbol/fuzz_compiler.py` (seeded mutation fuzzing; 20,000
Python-compiler cases and 2,400 self-compiler cases under ASan/UBSan
with zero crashes/hangs at v6.4.0), and the ASan/UBSan CI job in
`ci/github-actions.yml`.

## v8.50 maturity audit (cache / string perf / WS deflate)

- Build cache: source/module changes were already safe (imports are
  expanded into the generated C that keys the cache), but the key
  used a dual-polynomial hash over C + cc *name* + version + fast
  only, the default dir was shared `$TMPDIR/kshana-cache`
  (pre-plantable by another local user), `--keep-c` on a cache hit
  wrote no `.c` file (self compiler, reproduced), and an
  empty/corrupt entry was served forever. All fixed: SHA-256 key
  with cc `--version` fingerprint, exact flags, mode tags
  (debug/fast/prof/coverage/check-overflow/release) and OS/arch;
  per-user `~/.cache/kshana` (0700); keep-c on hits; empty entries
  rebuilt. Regression tests in `run_v850_tests.py` (both compilers,
  incl. cross-compiler cache sharing verified manually).
- String/stdlib performance: `s[i]`, `ord(s,i)`, `s[a:b]` and `|s|`
  each `strlen()`d the whole string, so char loops over large
  inputs were O(n^2) (kjson parsing 50k strings: 4.8 s). Runtime
  now has a validated thread-local length cache (invalidated on
  `memreset`/builder append) and kjson's hot path uses
  `ord()` + cached length + slice segments: same parse 0.03 s,
  5k-object parse 1.60 s -> 0.014 s, string-index loop
  468 ms -> 9 ms (dev machine, native binaries).
- WebSocket permessage-deflate: inflated messages were not capped
  at `kw_maxmsg` — a 1 MiB compressed frame could inflate toward
  the 256 MiB `zinf` cap and reach the handler (zip bomb). Server
  now closes 1009 over the cap, client recv caps fragment and
  inflated size, and `zinf` checks its cap before allocating the
  doubled buffer. Regression test in `run_v850_tests.py`.
- Re-verified already-fixed: router caps/smuggling guards (v7.2),
  TLS verify-by-default with explicit `*i` insecure opt-outs,
  SQLite/ORM `?`-binding + identifier validation, package-name /
  git-URL / `pkg:` containment (v6.4), CSPRNG no-weak-fallback
  (v8.49). Stale LSP hover text claiming `tlsconnect` does not
  verify was corrected in the self compiler.

## v8.52 package + router audit (security round 2)

Scope: package install/publish/registry/lockfile and the
`stdlib/kweb.ksh` HTTP router. Each finding below was reproduced
against v8.51 (both compilers where applicable) before fixing;
regression coverage is `tests-symbol/run_v852_tests.py`
(14 checks per compiler, offline).

### Package path — fixed

- **Escaping symlinks in packages.** A local-directory install
  copied symlink *target content* into the package (a link to a
  secret file arrived as a readable copy); a git package could
  plant `.kshana-meta.json` as a symlink and the installer's
  meta write overwrote the target file. Installs now scan the
  installed tree and reject any symlink resolving outside the
  package dir (internal links are allowed, not recursed into);
  the meta write also unlinks a non-regular meta path first.
- **Publish index symlink.** `publish` wrote through a planted
  registry `index.json` symlink, overwriting its target with
  registry JSON. Now refused.
- **`pkg:` symlink escape.** Entry files and subpath imports
  followed symlinks out of the package. Both are now contained
  by resolved-path checks in both compilers.
- **Manifest not validated on install.** Name mismatch, non-
  semver version, and `entry: "../../etc/passwd"` were accepted.
  All three are now errors; publish validates entry too.
- **Loose semver.** Prerelease accepted anything
  (`1.0.0-../../evil`, `1.0.0-rc 1` published fine). Prerelease
  is now dot-separated `[0-9A-Za-z-]` identifiers, numeric
  parts <= 9 digits (self-compiler `ti()` parity).
- **Git URL injection surface.** Leading `-`, `ext::`/`fd::`,
  `--` separation, ref and locked-commit validation were already
  in place; now whitespace/control anywhere and any `::`
  command transport are also rejected.
- **Plaintext sources were silent.** `http://`/`git://` package
  and index sources (MITM can substitute code) now warn loudly;
  localhost is exempt, intranet registries keep working.
- **Remote index -> local path.** An http/git-hosted index could
  name a local directory as a package source, copying arbitrary
  local dirs into `~/.kshana/packages`. Remote indexes must use
  git/GitHub sources; local index files may still use local
  paths (authored by the user, the documented dev workflow).
- **Registry cache poisoning.** The git-registry cache slot
  (`~/.kshana/registry/<sha256[:16]>`) was pulled/read without
  checking what was there. A planted symlink or a foreign repo
  (origin mismatch) is now ignored.
- **Unbounded http index** (`resp.read()`): capped at 4 MiB.
- **Lockfile tampering.** `--locked` now validates every entry
  (name, ref, hex commit, semver version) before installing;
  `_write_lock` drops invalid preserved entries.
- **Predictable temp names** in the self compiler (git tag/clone
  scratch, publish clone dir): now include `csprnghex(8)`.
- Tar/zip slip: not applicable — packages are git clones or
  directory copies, no archive extraction in the install path.

### Router — fixed

- **Content-Length ambiguity.** `5abc`, `0x5`, `5, 5` were
  parsed as 5/0/5 (`ti()` prefix parsing) — classic smuggling
  fodder behind a proxy. Digits only now, else 400.
- **Header-line ambiguity.** Space-before-colon was accepted,
  no-colon lines silently ignored, obs-fold accepted, control
  bytes in values accepted. Header names must be RFC tokens,
  every line must have a colon, values must be printable/tab.
- **Transfer-Encoding ambiguity.** Any value containing
  "chunked" (`xchunked`) was treated as chunked; duplicate TE
  silently overwrote (chunked+identity -> body dropped, chunk
  bytes reparsed as the next request); unknown codings were
  ignored. TE must now be exactly `chunked`, once, else 400.
- **Request line.** Bad versions (`HTTP/9.9`) and absolute-form
  targets were accepted. Exactly `METHOD /path HTTP/1.0|1.1`
  (or `OPTIONS *`) now.
- **Slowloris.** `kr_readtimeout` defaulted to off; now
  30000 ms per read (0 still disables). Per-read bound, not a
  total deadline — a drip slower than that still holds a
  connection; pool workers bound the blast radius.
- **Oversized headers** were dropped silently; now 431.
  Header count capped at 100 (400). Chunk trailers validated.
- **Static files.** There was no static helper, so apps joining
  `req["*"]` (URL-decoded) onto a root could traverse.
  `krstaticpath`/`krstaticfile` now provide decoded,
  dot-segment-resolved, symlink-contained serving.
- Response splitting: `krcleanhdr` now strips all control
  bytes (was CR/LF only); redirect Location space-encodes;
  SSE data strips CR. Handler-returned raw responses remain
  the app's responsibility.

### Already safe — disposition (re-verified, unchanged)

- Chunked + Content-Length together -> 400; duplicate
  differing Content-Length -> 400; duplicate identical CL
  accepted (RFC-conformant); chunk extensions accepted;
  `kr_maxbody` caps CL and chunked bodies (413).
- `X-HTTP-Method-Override` is not honored; routing uses the
  wire method only.
- Package names (`../evil`, reserved Windows names now too),
  GitHub shorthand, branch refs, locked commits: validated.
- HTTP/2 server header validation/content-length checks
  (v8.43) unchanged; `kr_readtimeout` still does not apply to
  h2 connections (no timed byte-recv builtin) — documented
  limit, pool + GOAWAY are the mitigations there.
- Local manifest/lockfile dependency specs may still name
  local directories (monorepo workflow); that path is authored
  in files the user chose to install from, and escaping
  symlinks inside such packages are still rejected.

## v8.53 first-run audit (stdlib search path)

`&"stdlib/..."` imports now fall back to a search path
($KSHANA_STDLIB, exe-relative stdlib/ and
../share/kshana/stdlib, ~/.kshana/stdlib,
~/.local/share/kshana/stdlib, ./stdlib) when the relative path
does not exist. Trust notes: the relative-to-file path still
wins, so existing programs are unaffected; $KSHANA_STDLIB and
the exe-relative dirs are operator/installer-controlled;
./stdlib (cwd) is last and only consulted for stdlib/ imports
that would otherwise fail — running a program from an
untrusted directory could load that directory's stdlib/
modules, the same trust level as running ./kshana or a
relative import from there. Resolved targets must stay inside
the candidate stdlib directory (symlink containment checked).
