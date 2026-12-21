# v853.ksh — v8.53 demo: first-run experience.
# The import below is the point: &"stdlib/kstr.ksh" used to resolve
# only relative to this file (examples/stdlib/ does not exist), so
# stdlib imports broke outside the repo root and for installed
# binaries. Now the stdlib search path finds it ($KSHANA_STDLIB,
# exe-relative stdlib/ and ../share/kshana/stdlib, ~/.kshana/stdlib,
# ~/.local/share/kshana/stdlib, ./stdlib). Also new in v8.53:
# `kshana doctor`, `kshana help <command>`, `kshana version`,
# did-you-mean for unknown commands, and a clear error when no C
# compiler is installed -- exercised in run_v853_tests.py.
&"stdlib/kstr.ksh"
!"hello",40+2
!"slug:",ksslug("First Run Experience!")
!"did-you-mean distance rn->run:",kslev("rn","run")
!"doctor checks: cc curl git cache packages stdlib"
