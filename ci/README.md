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
