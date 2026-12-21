# v8.22: pure-KSHANA ANSI colors kcolor
&"../stdlib/kcolor.ksh"
kcolforce(true)
!hex(kcol("hi","red"))
!kstrip(kcol("hello","green bold"))
kcolforce(false)
!kcol("plain","red")
