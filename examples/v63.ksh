# v6.3 demo: rdb exact-byte read is the LSP framing primitive;
# `kshana lsp` (diagnostics/hover/completion/symbols/formatting) and
# `kshana debug` / `--break` (breakpoints/step/next/print) are CLI
# features -- try: kshana debug examples/v63.ksh  (then: b 6, c, p x, c)
$fib(n:i):i{?n<2{^n};^fib(n-1)+fib(n-2)}
x:=fib(10)
!x
!rdb(0)==""
