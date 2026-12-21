# v8.25: pure-KSHANA seeded PRNG krand
&"../stdlib/krand.ksh"
krseed(42)
!krint(1,100),krint(1,100),krint(1,100)
krseed(7)
!krshuffle([1,2,3,4,5,6,7,8])
