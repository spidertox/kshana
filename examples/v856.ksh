# v856.ksh — v8.56 demo: release readiness.
# The release workflow is audited locally before its first GitHub run:
# scripts/release_audit.py simulates every step (version validation for
# both the workflow_dispatch input and the tag path, build flags,
# version/fib/stdlib smoke, zip package, fresh extract, checksums).
# The packaged zip now carries stdlib/ + LICENSE beside the binary, so
# &"stdlib/..." imports work from an extracted release with no repo.
&"stdlib/kjson.ksh"
!"release-ready: version, stdlib and LICENSE travel with the binary"
!kjvalid("{}"),kjparse("{\"a\":42}").get("a").num()
$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}
!fib(20)
