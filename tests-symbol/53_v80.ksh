# v8.0: bigint limb division (Knuth D) + Karatsuba mul
&"../stdlib/kbig.ksh"
a:=rpt("123456789",100)
b:=rpt("987654321",50)
q:=kbdiv(a,b)
!|q|,kbadd(kbmul(q,b),kbmod(a,b))==a
!kbdiv("-100","7"),kbmod("-100","7"),kbdiv("100","-7"),kbmod("100","-7")
!kbmul(rpt("9",40),rpt("9",40))==rpt("9",39)+"8"+rpt("0",39)+"1"
!kbgcd("1071","462"),kbpowmod("4",13,"497")
!kbdiv("5","9"),kbmod("5","9"),kbdiv("0","9")
