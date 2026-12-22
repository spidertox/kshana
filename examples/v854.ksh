# v854.ksh — v8.54 demo: cold-start / first-run speed.
# Before: a cold cache blocked the first run ~3.65s while cc -O2
# optimised the whole de-static'd runtime TU (376 functions, most
# unused) to build the cached runtime object synchronously.
# Now: cold compiles single-TU with the static runtime
# dead-stripped by cc (~0.31s, like --no-cache) and warms the
# runtime object in a detached, nice'd, lock-guarded background
# process, so the next changed program takes the ~0.15s
# incremental path. Warm cache hits were already ~18ms.
# KSHANA_NO_WARM=1 opts out; KSHANA_WARM_SYNC=1 forces the old
# synchronous split build; `kshana doctor` reports whether the
# runtime cache is warm. Exercised in run_v854_tests.py.
!"cold-start: first run no longer waits for the runtime object"
$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}
!"fib(20):",fib(20)
!"doctor: runtime cache warm/cold is reported"
