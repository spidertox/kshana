# Contributing to KSHANA

KSHANA is a programming language designed exclusively for AI coding
agents. That shapes every contribution rule below: the metrics are
total tokens from intent to working code, generation accuracy from a
short spec, and native execution speed — not human ergonomics.
Read [DESIGN-AI.md](DESIGN-AI.md) before proposing syntax.

## Ground rules

- **One spelling per construct.** New syntax gets exactly one canonical
  ASCII-sigil form. Aliases exist only as legacy compatibility and must
  be rejected by `check --canonical` with the canonical replacement as
  the hint.
- **Both compilers, always.** The compiler exists twice: the Python
  seed (`bootstrap/compiler.py`, history/reference) and the real,
  self-hosted compiler (`self/*.ksh`). Any language or CLI change must
  land in both and keep the bootstrap fixpoint byte-identical
  (`sh self/bootstrap.sh`). A change that only works in one compiler
  is not done.
- **Structured errors.** New failures get a stable code
  (E1xx lex/parse, E2xx semantic, E9xx backend/file, R1xx runtime),
  file/line/col, and a concrete hint an agent can act on without a
  human. Error codes never change meaning (see
  [docs/RELEASING.md](docs/RELEASING.md)).
- **Error-as-value stdlib.** File/JSON/HTTP/regex/path builtins return
  `""`/`0`/`false`/empty and set `fe()`; they do not throw. Catchable
  runtime errors (`??{}:{}`) are for programming errors (index, div by
  zero, map key, lock misuse, …).
- **Honest docs.** Limitations are stated plainly in README/SPEC/
  CHEATSHEET in the same change that introduces them. Benchmarks state
  their method. "Untested" is a valid and respected status.

## Build and test

```bash
./install.sh                                   # build ./kshana-bin (no Python needed)
./kshana-bin --version
python3 tests/run_tests.py                     # legacy syntax
python3 tests-symbol/run_tests.py              # canonical programs vs .expected
python3 tests-symbol/run_fmt_tests.py          # formatter idempotence
python3 tests-symbol/run_v4_tests.py
python3 tests-symbol/run_v6_tests.py
KSHANA_BIN=$PWD/kshana-bin python3 tests-symbol/run_v62_tests.py
KSHANA_BIN=$PWD/kshana-bin python3 tests-symbol/run_v63_tests.py
KSHANA_BIN=$PWD/kshana-bin python3 tests-symbol/run_v64_tests.py
node playground/test_playground.js             # playground subset vs .expected
python3 scripts/check_version.py               # version strings consistent
sh self/bootstrap.sh                           # FIXPOINT OK (required)
python3 self/run_self_tests.py /tmp/kshana-stage1   # suites under self-compiler
```

New language behavior needs a canonical test program
(`tests-symbol/NN_name.ksh` + `.expected`) — the suite runs under both
compilers and through the formatter, so it covers parity for free.
Playground-visible behavior should also keep
`node playground/test_playground.js` green (add the program to its
MATCH list if the subset supports it, or to UNSUPPORTED if it must
fail honestly).

## Making a change

1. Open an issue first for syntax/builtin/CLI proposals: the sigil or
   name, the token cost, what it replaces, and the error codes. Small
   bug fixes can go straight to a PR.
2. Implement in `self/*.ksh` and mirror in `bootstrap/compiler.py`
   (or the reverse — but both, and `emit-c` output must stay
   byte-identical between them).
3. Regenerate `release/kshana.c`:
   `./kshana-bin emit-c self/cli.ksh > release/kshana.c`, rebuild with
   `./install.sh`, re-run the suites and the fixpoint.
4. Update SPEC.md, docs/CHEATSHEET.md, docs/TUTORIAL.md and README in
   the same PR when behavior changes. Update CHANGELOG.md under an
   "Unreleased" heading if one exists, else note it in the PR.
5. Keep the diff scoped. Adjacent problems you notice belong in a
   separate issue/PR, named as follow-ups.

## Code style

- KSHANA code (compiler, stdlib, examples) is canonical form:
  `./kshana-bin fmt -w file.ksh` and `check --canonical` clean.
  Builtin names are reserved — variables cannot be named `out`, `cp`,
  `lo`, `dir`, `idx`, … (E205 will tell you).
- Python seed: standard library only, single file, no new dependencies.
- Playground: single HTML file, no build step, no external assets;
  the interpreter stays DOM-free so node can test it.

## Security

Do not open a public issue for a vulnerability. See
[SECURITY.md](SECURITY.md). Note the trust model first: KSHANA
programs are not sandboxed — `sh()`/`fr()`/`fw()` are deliberate
capabilities (docs/SECURITY.md).

## License

By contributing you agree your contributions are licensed under the
MIT License (see LICENSE).
