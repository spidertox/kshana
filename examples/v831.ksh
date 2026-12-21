# v831.ksh — v8.31 demo: kexpr evaluator in pure KSHANA.
&"../stdlib/kexpr.ksh"
v:mf:={"price":499.0,"qty":3.0}
!"total:",kxeval("price*qty*1.18",v)
