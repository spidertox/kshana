# krand.ksh — seeded PRNG + sampling in pure KSHANA (v8.25.0).
# Import:  &"stdlib/krand.ksh"        (path relative to your file)
# xorshift64* style generator on 63-bit state (KSHANA int is
# signed 64; state kept positive). Deterministic per seed:
# same seed -> same sequence, both compilers, every platform.
# NOT cryptographic: for secrets use the csprng/csprnghex/
# csprngb64 builtins (v8.49, OS secure random). Builtin
# seed/rnd/rndi stay for quick use;
# krand is for reproducible tests/games/simulations.
# API:
#   krseed(n:i)          set seed (0 -> fixed nonzero)
#   krnext():i           next raw value in [0, 2^63)
#   krint(lo,hi):i       inclusive range
#   krfloat():f          [0,1)
#   krchoice(a:as):s     random element ("" if empty)
#   krshuffle(a:ai):ai   shuffled copy (Fisher-Yates)
#   krsample(a:ai,k:i):ai  k distinct elements, order random
kr_state:i:=88172645463325252
$krseed(n:i){
*kr_state
kr_state:=n%9223372036854775807
?kr_state<=0{kr_state:=-kr_state+1}
# warm up
@k:0..7{krnext()}
}
$krnext():i{
*kr_state
x:=kr_state
# xorshift with arithmetic shifts (division = right shift
# for positive values; left shift masked to 63 bits)
x:=kxor63(x,x/4096)
x:=kxor63(x,(x*33554432)%9223372036854775807)
x:=kxor63(x,x/134217728)
kr_state:=x
?kr_state<=0{kr_state:=88172645463325252}
^kr_state
}
$kxor63(a:i,b:i):i{
out:=0
bit:=1
@k:0..62{
ba:=(a/bit)%2
bb:=(b/bit)%2
?ba!=bb{out+=bit}
bit*=2
}
^out
}
$krint(lo:i,hi:i):i{
?hi<lo{
t:=lo
lo:=hi
hi:=t
}
^lo+krnext()%(hi-lo+1)
}
$krfloat():f{
^krnext()*1.0/9223372036854775807.0
}
$krchoice(a:as):s{
?|a|==0{^""}
^a[krint(0,|a|-1)]
}
$krshuffle(a:ai):ai{
b:ai:=[]
@v:a{b<<v}
i:=|b|-1
~i>0{
j:=krint(0,i)
t:=b[i]
b[i]:=b[j]
b[j]:=t
i-=1
}
^b
}
$krsample(a:ai,k:i):ai{
?k>|a|{k:=|a|}
?k<0{k:=0}
^krshuffle(a)[:k]
}
