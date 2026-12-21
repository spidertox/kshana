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
- Build cache in `$TMPDIR/kshana-cache`: keyed by content hash; a
  hostile local user who can write your temp dir can poison it, same
  as most compiler caches. Use `KSHANA_CACHE_DIR` or `--no-cache` on
  shared machines.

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
