# kbig.ksh — arbitrary-precision integers in pure KSHANA (v7.0.0).
# Import:  &"stdlib/kbig.ksh"          (path relative to your file)
# Representation: canonical decimal string ("0", "-123", "999...").
# Internally base-1e9 limbs in ai arrays; limb products fit in int64
# (1e9*1e9 + carries < 2^63), so no overflow. First version: add/sub/
# mul/cmp/pow-by-int; v7.1 adds div/mod/gcd/powmod (below).
# API:
#   kbadd(a,b):s   a + b          kbsub(a,b):s   a - b
#   kbmul(a,b):s   a * b          kbneg(a):s     -a
#   kbabs(a):s     |a|            kbcmp(a,b):i   -1 / 0 / 1
#   kbpow(a,n):s   a^n (n:int>=0) kbfact(n):s    n!
#   kbvalid(a):b   canonical decimal string?
$kbvalid(a:s):b{?|a|==0{^false}i:=0;?a[0]=="-"{i:=1;?|a|==1{^false}}~i<|a|{?!dig(a[i]){^false}i+=1}^true}
$kbneg(a:s):s{?a=="0"{^"0"}?a[0]=="-"{^a[1:]}^"-"+a}
$kbabs(a:s):s{?|a|>0&&a[0]=="-"{^a[1:]}^a}
# limbs little-endian base 1e9 from abs decimal string
$kblimbs(a:s):ai{r:ai:=[];e:=|a|;~e>0{b:=e-9;?b<0{b:=0}r<<ti(a[b:e]);e:=b}~|r|>1&&r[|r|-1]==0{r:=r[:|r|-1]}^r}
$kbstr(l:ai):s{?|l|==0{^"0"}out:=ts(l[|l|-1]);k:=|l|-2;~k>=0{part:=ts(l[k]);out+=rpt("0",9-|part|)+part;k-=1}^out}
$kbcmpabs(a:s,b:s):i{la:=kblimbs(a);lb:=kblimbs(b);?|la|!=|lb|{?|la|>|lb|{^1}^-1}k:=|la|-1;~k>=0{?la[k]!=lb[k]{?la[k]>lb[k]{^1}^-1}k-=1}^0}
$kbcmp(a:s,b:s):i{na:=|a|>0&&a[0]=="-";nb:=|b|>0&&b[0]=="-";?na&&!nb{^-1}?!na&&nb{^1}c:=kbcmpabs(kbabs(a),kbabs(b));?na{^-c}^c}
$kbaddabs(a:s,b:s):s{la:=kblimbs(a);lb:=kblimbs(b);r:ai:=[];carry:=0;k:=0;~k<|la| || k<|lb| || carry>0{v:=carry;?k<|la|{v+=la[k]}?k<|lb|{v+=lb[k]}r<<v%1000000000;carry:=v/1000000000;k+=1}^kbstr(r)}
# requires |a| >= |b|, both abs strings
$kbsubabs(a:s,b:s):s{la:=kblimbs(a);lb:=kblimbs(b);r:ai:=[];borrow:=0;k:=0;~k<|la|{v:=la[k]-borrow;?k<|lb|{v-=lb[k]}?v<0{v+=1000000000;borrow:=1}:{borrow:=0}r<<v;k+=1}~|r|>1&&r[|r|-1]==0{r:=r[:|r|-1]}^kbstr(r)}
$kbadd(a:s,b:s):s{na:=|a|>0&&a[0]=="-";nb:=|b|>0&&b[0]=="-";aa:=kbabs(a);ab:=kbabs(b);?na==nb{r:=kbaddabs(aa,ab);?na&&r!="0"{^"-"+r}^r}c:=kbcmpabs(aa,ab);?c==0{^"0"}?c>0{r:=kbsubabs(aa,ab);?na{^"-"+r}^r}r:=kbsubabs(ab,aa);?nb{^"-"+r}^r}
$kbsub(a:s,b:s):s{^kbadd(a,kbneg(b))}
$kbmul(a:s,b:s):s{aa:=kbabs(a);ab:=kbabs(b);?aa=="0"||ab=="0"{^"0"}la:=kblimbs(aa);lb:=kblimbs(ab);r:ai:=[];@k:0..|la|+|lb|-1{r<<0}@i:0..|la|-1{carry:=0;@j:0..|lb|-1{v:=r[i+j]+la[i]*lb[j]+carry;r[i+j]:=v%1000000000;carry:=v/1000000000}k:=i+|lb|;~carry>0{v:=r[k]+carry;r[k]:=v%1000000000;carry:=v/1000000000;k+=1}}~|r|>1&&r[|r|-1]==0{r:=r[:|r|-1]}out:=kbstr(r);na:=|a|>0&&a[0]=="-";nb:=|b|>0&&b[0]=="-";?na!=nb{^"-"+out}^out}
$kbpow(a:s,n:i):s{?n<0{^"0"}r:="1";base:=a;e:=n;~e>0{?e%2==1{r:=kbmul(r,base)}e:=e/2;?e>0{base:=kbmul(base,base)}}^r}
$kbfact(n:i):s{r:="1";@k:2..n{r:=kbmul(r,ts(k))}^r}
# --- v7.1: division / mod / gcd (truncated division, C-style: the
# quotient rounds toward zero, the remainder takes the dividend's sign,
# so a == kbdiv(a,b)*b + kbmod(a,b) always holds). Division by zero
# throws (catchable with ??{ }:{ }).
#   kbdivmod(a,b):as  [quotient, remainder]
#   kbdiv(a,b):s      kbmod(a,b):s     kbgcd(a,b):s (always >= 0)
#   kbpowmod(a,n,m):s a^n mod m (n>=0, m>0), result in [0,m)
$kbdivmodabs(a:s,b:s):as{
?kbcmpabs(a,b)<0{^[ "0",a ]}
rem:="0"
q:=""
@i:0..|a|-1{
rem:=rem+a[i]
~|rem|>1&&rem[0]=="0"{rem:=rem[1:]}
d:=0
~kbcmpabs(rem,b)>=0{rem:=kbsubabs(rem,b);d+=1}
q+=ts(d)
}
~|q|>1&&q[0]=="0"{q:=q[1:]}
^[q,rem]
}
$kbdivmod(a:s,b:s):as{
?kbabs(b)=="0"{thr("kbdiv: division by zero")}
r:=kbdivmodabs(kbabs(a),kbabs(b))
q:=r[0]
rem:=r[1]
na:=|a|>0&&a[0]=="-"
nb:=|b|>0&&b[0]=="-"
?na!=nb&&q!="0"{q:="-"+q}
?na&&rem!="0"{rem:="-"+rem}
^[q,rem]
}
$kbdiv(a:s,b:s):s{^kbdivmod(a,b)[0]}
$kbmod(a:s,b:s):s{^kbdivmod(a,b)[1]}
$kbgcd(a:s,b:s):s{
x:=kbabs(a)
y:=kbabs(b)
~y!="0"{t:=kbmod(x,y);x:=y;y:=t}
^x
}
$kbpowmod(a:s,n:i,m:s):s{
?kbcmp(m,"0")<=0{thr("kbpowmod: modulus must be positive")}
?n<0{thr("kbpowmod: negative exponent")}
base:=kbmod(a,m)
?base[0]=="-"{base:=kbadd(base,m)}
r:=kbmod("1",m)
e:=n
~e>0{
?e%2==1{r:=kbmod(kbmul(r,base),m)}
e:=e/2
?e>0{base:=kbmod(kbmul(base,base),m)}
}
^r
}
