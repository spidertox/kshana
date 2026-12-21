# v8.34: pure-KSHANA Bloom filter kbloom
&"../stdlib/kbloom.ksh"
b:=kblnew(1024,7)
@w:["apple","banana","kshana"]{b.add(w)}
!b.has("apple"),b.has("zebra"),b.count()
