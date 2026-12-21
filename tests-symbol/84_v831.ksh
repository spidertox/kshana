# v8.31: pure-KSHANA expression evaluator kexpr
&"../stdlib/kexpr.ksh"
v:mf:={"x":3.0,"y":4.0}
!kxeval("1+2*3",v),kxeval("2**3**2",v),kxeval("sqrt(x*x+y*y)",v)
