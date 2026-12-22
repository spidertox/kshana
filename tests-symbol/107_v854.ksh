# v8.54: cold-start -- first run compiles single-TU and warms the
# cached runtime object in the background (lock-guarded, atomic
# rename, v8.50 cache keys unchanged). Covered in
# run_v854_tests.py; this canonical program pins the demo output.
!"cold-start",40+2
$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}
!fib(20)
!sp("cold warm changed"," ")
