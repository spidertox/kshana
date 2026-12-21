# kbloom.ksh — Bloom filter in pure KSHANA (v8.34.0).
# Import:  &"stdlib/kbloom.ksh"      (path relative to your file)
# Probabilistic set: no false negatives, small false-positive
# rate. Double hashing (two multiply-add hashes) over a bit array.
# API:
#   kblnew(nbits,k):KBloom   nbits>=8, k>=1 (clamped)
#   b.add(x)  b.has(x):b  b.count():i  b.fill():f 0..1 bits set
%KBloom{bits:ai,nb:ai,kk:ai,count:ai}
$kbhash1(x:s):i{
h:=2166136261
@i:0..|x|-1{h:=h*16777619+ord(x[i])}
^h
}
$kbhash2(x:s):i{
h:=5381
@i:0..|x|-1{h:=h*33+ord(x[i])}
?h%2==0{h+=1}
^h
}
$kblnew(nbits:i,k:i):KBloom{
?nbits<8{nbits:=8}
?k<1{k:=1}
bits:ai:=[]
@i:0..nbits-1{bits<<0}
^KBloom{bits,[nbits],[k],[0]}
}
$KBloom.pos(x:s,i:i):i{
p:=(kbhash1(x)+i*kbhash2(x))%self.nb[0]
?p<0{p+=self.nb[0]}
^p
}
$KBloom.add(x:s){
@i:0..self.kk[0]-1{self.bits[self.pos(x,i)]:=1}
self.count[0]+=1
}
$KBloom.has(x:s):b{
@i:0..self.kk[0]-1{?self.bits[self.pos(x,i)]==0{^false}}
^true
}
$KBloom.count():i{^self.count[0]}
$KBloom.fill():f{
set:=0
@i:0..self.nb[0]-1{set+=self.bits[i]}
^set/self.nb[0]
}
