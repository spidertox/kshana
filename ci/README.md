# CI (GitHub Actions)

The GitHub Actions workflows live in `.github/workflows/`:

- `.github/workflows/ci.yml` — test suites through v8.65 on `gcc` and
  `clang`, the benchmark regression gate (`bench/regression.py`,
  thresholds in `bench/baseline.json`), self-hosted compiler suites with
  emit-c parity, bootstrap fixpoint check, seeded fuzz smoke run, and a
  separate `ASan/UBSan` job.
- `.github/workflows/release.yml` — multi-OS native release builds and
  GitHub Release publishing (see below).

They run on every push to `main` and on pull requests. No secrets are
needed; CI uses only `actions/checkout` and `actions/setup-python`.

## Run the same checks locally

```sh
./install.sh
python3 tests/run_tests.py
python3 tests-symbol/run_tests.py
KSHANA_BIN=$PWD/kshana-bin python3 tests-symbol/run_v64_tests.py
python3 self/run_self_tests.py $PWD/kshana-bin
sh self/bootstrap.sh
KSHANA_BIN=$PWD/kshana-bin python3 tests-symbol/fuzz_compiler.py \
    --cases 3000 --self-cases 200 --seed 12345
```

## Release workflow (`.github/workflows/release.yml`)

`.github/workflows/release.yml` publishes a GitHub Release with
native binaries. It builds `release/kshana.c` on real GitHub
runners (Linux x86_64, Windows x86_64, macOS arm64, macOS x86_64),
smoke-tests each binary on that OS (reported version equals the
tag, `fib(20)=6765`, and a `&"stdlib/kjson.ksh"` import from the
packaged layout), zips binary + `stdlib/` + `README.md` + `LICENSE`
per platform with `SHA256SUMS.txt`, and creates (or updates) the
release with notes from `docs/releases/<version>.md`. The version
must be strict `vX.Y.Z`, equal the compiler `VERSION`, and have a
notes file, or the workflow fails before publishing. No secrets are
needed; it uses the built-in `GITHUB_TOKEN`, read-only for build
jobs and `contents: write` only for the publish job. Audit the
workflow locally any time with
`python3 scripts/release_audit.py` (mirrors every step).

Publish a release either way:

- **Actions** tab → **Release** → **Run workflow** → enter the
  version (for example `v8.65.0`) → **Run workflow**, or
- push a tag: `git tag v8.65.0 && git push origin v8.65.0`.

The release appears under the repo's **Releases** with one zip per
platform (binary + `stdlib/` + `README.md` + `LICENSE`) plus
`SHA256SUMS.txt`. Keep `stdlib/` beside the extracted binary so
`&"stdlib/..."` imports resolve.
