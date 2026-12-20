## What and why

<!-- One paragraph. Link the issue if there is one. -->

## Checklist

- [ ] Both compilers changed (`self/*.ksh` **and** `bootstrap/compiler.py`), or this PR touches neither
- [ ] `sh self/bootstrap.sh` — FIXPOINT OK (byte-identical emitted C)
- [ ] `release/kshana.c` regenerated if the compiler changed (`./kshana-bin emit-c self/cli.ksh > release/kshana.c`)
- [ ] Tests pass: canonical, formatter, v4/v6/v6.2/v6.3/v6.4 suites (see CONTRIBUTING.md)
- [ ] New behavior has a canonical test (`tests-symbol/NN_*.ksh` + `.expected`)
- [ ] `node playground/test_playground.js` passes (MATCH/UNSUPPORTED lists updated if needed)
- [ ] `python3 scripts/check_version.py` passes
- [ ] SPEC.md / docs/CHEATSHEET.md / README updated if behavior changed, limitations stated plainly
- [ ] CHANGELOG.md entry added (or noted here for the maintainer)

## Test output

<!-- Paste the suite summaries, not full logs. -->
