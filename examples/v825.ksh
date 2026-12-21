# v825.ksh — v8.25 demo: krand seeded PRNG in pure KSHANA.
&"../stdlib/krand.ksh"
krseed(42)
!"dice:",krint(1,6),krint(1,6),krint(1,6)
