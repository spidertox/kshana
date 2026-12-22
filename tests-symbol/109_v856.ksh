# v8.56: release readiness -- packaged layout smoke forms
# (stdlib import beside the binary, fib, version-shape data).
&"stdlib/kjson.ksh"
!"release",40+2
!kjvalid("{}"),kjparse("{\"a\":42}").get("a").num()
$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}
!fib(20)
v:="v8.56.0"
!v,|v|
