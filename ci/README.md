# CI (GitHub Actions)

`github-actions.yml` in this directory is a complete, ready-to-use
GitHub Actions workflow: all test suites (legacy, canonical, formatter,
v4, v6, v6.2, v6.3, v6.4, v7.5) on gcc **and** clang, the benchmark
regression gate (`bench/regression.py`, thresholds in
`bench/baseline.json`), the self-hosted
compiler suites with emit-c parity, the bootstrap fixpoint check, a
seeded fuzz smoke run, and a separate ASan/UBSan job (canonical + v6.4
suites and self-compiler fuzzing under sanitizers).

## Why is it in `ci/` and not `.github/workflows/`?

The automation that maintains this repo (the Muse GitHub App) does not
have permission to write under `.github/workflows/` — GitHub returns
403 for that path. So the workflow is committed here, inert, until a
human moves it.

## Enable it (one minute, repo owner)

Option A — GitHub web UI:

1. Open this file (`ci/github-actions.yml`) on GitHub, copy its contents.
2. **Actions** tab → **New workflow** → **set up a workflow yourself**.
3. Name it `ci.yml`, paste, commit to `main`.

Option B — local git:

```sh
mkdir -p .github/workflows
git mv ci/github-actions.yml .github/workflows/ci.yml
git commit -m "ci: enable GitHub Actions"
git push
```

Then check the **Actions** tab: two jobs (`suites (gcc)`,
`suites (clang)`) plus `ASan/UBSan` should run on every push to
`main` and on pull requests. No secrets are needed; the workflow only
uses `actions/checkout` and `actions/setup-python`.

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

## Release workflow (`release.yml`)

`release.yml` in this directory publishes a GitHub Release with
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

Enable it the same way as CI — move the file once (the Muse
GitHub App cannot write under `.github/workflows/`, 403):

Option A — GitHub web UI:

1. Open `ci/release.yml` on GitHub, copy its contents.
2. **Actions** tab → **New workflow** → **set up a workflow yourself**.
3. Name it `release.yml`, paste, commit to `main`.

Option B — local git:

```sh
mkdir -p .github/workflows
git mv ci/release.yml .github/workflows/release.yml
git commit -m "ci: enable release workflow"
git push
```

Then publish a release either way:

- **Actions** tab → **Release** → **Run workflow** → enter the
  version (for example `v8.64.0`) → **Run workflow**, or
- push a tag: `git tag v8.64.0 && git push origin v8.64.0`.

The release appears under the repo's **Releases** with one zip per
platform (binary + `stdlib/` + `README.md` + `LICENSE`) plus
`SHA256SUMS.txt`. Keep `stdlib/` beside the extracted binary so
`&"stdlib/..."` imports resolve.
