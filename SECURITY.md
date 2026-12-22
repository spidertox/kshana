# Security Policy

## Trust model first

KSHANA is **not sandboxed**. A KSHANA program can read and write files
(`fr`/`fw`), run shell commands (`sh`/`sys`), and make HTTP requests —
deliberately, because its users are AI coding agents doing real work.
Only run KSHANA programs you trust, exactly as you would a shell
script or a Python file. The full trust model and the v6.4.0 audit
(HTTP protocol restrictions, package-name/URL validation, fuzzing and
sanitizer results) are in [docs/SECURITY.md](docs/SECURITY.md).

## Release integrity

Release assets are built by the GitHub Actions release workflow
(`ci/release.yml`) from `release/kshana.c` on each OS runner,
smoke-tested there (version, fib, stdlib import), and published with
`SHA256SUMS.txt` — verify downloads with `sha256sum -c
SHA256SUMS.txt`. The workflow only publishes a version equal to the
compiler `VERSION` with a committed notes file, and build jobs run
with a read-only token (only the publish job can write).

## Supported versions

Only the latest release receives security fixes. There are no
backports to older minor lines; upgrade to the newest tag.

| Version | Supported |
|---|---|
| latest 6.x | yes |
| older | no |

## Reporting a vulnerability

Please do not open a public issue for a security vulnerability.

- Preferred: GitHub private vulnerability reporting on
  [spidertox/kshana](https://github.com/spidertox/kshana)
  (Security tab → "Report a vulnerability"), if enabled.
- Otherwise: open an issue titled "security: private report request"
  with no details, and the maintainer ([@spidertox](https://github.com/spidertox))
  will arrange a private channel.

Include: the KSHANA version (`kshana --version`), platform and C
compiler, a minimal `.ksh` reproducer, and what you expected vs what
happened. Compiler crashes/hangs on hostile source, memory-safety bugs
in generated code, and escapes from the documented restrictions
(HTTP protocols, package path containment, shell quoting) are all in
scope. "A program I ran deleted my files with `rm()`" is the trust
model working as documented, not a vulnerability.

You can expect an acknowledgement within a few days. Fixes ship as a
patch (or minor, if behavior must break — see
[docs/RELEASING.md](docs/RELEASING.md)) with a **Breaking** note when
applicable, and the reporter is credited in the changelog unless they
prefer otherwise.
