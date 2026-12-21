# v8.14: pure-KSHANA line diff kdiff
&"../stdlib/kdiff.ksh"
a:as:=["one","two","three"]
b:as:=["one","2","three","four"]
@l:kdlines(a,b){!l}
!kdstat(a,b)
