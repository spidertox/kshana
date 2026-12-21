# v818.ksh — v8.18 demo: ktmpl template in pure KSHANA.
&"../stdlib/ktmpl.ksh"
v:ms:={"name":"Krishna","lang":"KSHANA"}
!ktrender("Hello {{name}}, welcome to {{lang}}!",v)
