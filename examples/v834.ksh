# v834.ksh — v8.34 demo: kbloom Bloom filter in pure KSHANA.
&"../stdlib/kbloom.ksh"
b:=kblnew(8192,7)
@i:0..999{b.add("user"+ts(i))}
!"user42 seen:",b.has("user42"),"user9999 seen:",b.has("user9999"),"count:",b.count()
