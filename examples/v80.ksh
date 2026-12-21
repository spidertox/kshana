# v80.ksh — v8.0 demo: bigint limb division + Karatsuba mul.
# Run: kshana run examples/v80.ksh
&"../stdlib/kbig.ksh"
a:=rpt("123456789",600)
b:=rpt("987654321",300)
t0:=clock()
q:=kbdiv(a,b)
!"div",|a|,"/",|b|,"digits -> q",|q|,"digits in",clock()-t0,"s"
t0:=clock()
m:=kbmul(a,a)
!"mul",|a|,"x",|a|,"->",|m|,"digits in",clock()-t0,"s"
!"identity:",kbadd(kbmul(q,b),kbmod(a,b))==a
