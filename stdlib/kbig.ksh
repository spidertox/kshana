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
# limb multiply: schoolbook below 32 limbs, Karatsuba above (v8.0)
$kbmulschool(la:ai,lb:ai):ai{
r:ai:=[]
@k:0..|la|+|lb|-1{r<<0}
@i:0..|la|-1{
carry:=0
@j:0..|lb|-1{
v:=r[i+j]+la[i]*lb[j]+carry
r[i+j]:=v%1000000000
carry:=v/1000000000
}
k:=i+|lb|
~carry>0{
v:=r[k]+carry
r[k]:=v%1000000000
carry:=v/1000000000
k+=1
}
}
^r
}
$kbaddlimbs(la:ai,lb:ai):ai{
r:ai:=[]
carry:=0
k:=0
~k<|la| || k<|lb| || carry>0{
v:=carry
?k<|la|{v+=la[k]}
?k<|lb|{v+=lb[k]}
r<<v%1000000000
carry:=v/1000000000
k+=1
}
^r
}
# requires la >= lb as numbers
$kbsublimbs(la:ai,lb:ai):ai{
r:ai:=[]
borrow:=0
k:=0
~k<|la|{
v:=la[k]-borrow
?k<|lb|{v-=lb[k]}
?v<0{v+=1000000000;borrow:=1}:{borrow:=0}
r<<v
k+=1
}
^r
}
$kbmullimbs(la:ai,lb:ai):ai{
?|la|<32|||lb|<32{^kbmulschool(la,lb)}
half:=|la|/2
?|lb|/2>half{half:=|lb|/2}
a0:=la[:half]
a1:=la[half:]
b0:=lb[:half]
b1:=lb[half:]
?|a0|==0{a0:=[0]}
?|b0|==0{b0:=[0]}
z0:=kbmullimbs(a0,b0)
z2:=kbmullimbs(a1,b1)
z1:=kbsublimbs(kbsublimbs(kbmullimbs(kbaddlimbs(a0,a1),kbaddlimbs(b0,b1)),z0),z2)
r:ai:=[]
@k:0..|la|+|lb|+1{r<<0}
@i:0..|z0|-1{r[i]+=z0[i]}
@i:0..|z1|-1{r[i+half]+=z1[i]}
@i:0..|z2|-1{r[i+2*half]+=z2[i]}
carry:=0
@k:0..|r|-1{
v:=r[k]+carry
r[k]:=v%1000000000
carry:=v/1000000000
}
^r
}
$kbmul(a:s,b:s):s{aa:=kbabs(a);ab:=kbabs(b);?aa=="0"||ab=="0"{^"0"}la:=kblimbs(aa);lb:=kblimbs(ab);r:=kbmullimbs(la,lb);~|r|>1&&r[|r|-1]==0{r:=r[:|r|-1]}out:=kbstr(r);na:=|a|>0&&a[0]=="-";nb:=|b|>0&&b[0]=="-";?na!=nb{^"-"+out}^out}
$kbpow(a:s,n:i):s{?n<0{thr("kbpow: negative exponent")}r:="1";base:=a;e:=n;~e>0{?e%2==1{r:=kbmul(r,base)}e:=e/2;?e>0{base:=kbmul(base,base)}}^r}
$kbfact(n:i):s{r:="1";@k:2..n{r:=kbmul(r,ts(k))}^r}
# --- v7.1: division / mod / gcd (truncated division, C-style: the
# quotient rounds toward zero, the remainder takes the dividend's sign,
# so a == kbdiv(a,b)*b + kbmod(a,b) always holds). Division by zero
# throws (catchable with ??{ }:{ }).
#   kbdivmod(a,b):as  [quotient, remainder]
#   kbdiv(a,b):s      kbmod(a,b):s     kbgcd(a,b):s (always >= 0)
#   kbpowmod(a,n,m):s a^n mod m (n>=0, m>0), result in [0,m)
# --- v8.0: limb division (Knuth Algorithm D, base 1e9) replaces
# decimal long division. Normalization makes the quotient-digit
# estimate off by at most 2; the correction loop + add-back step
# handle the rest. Single-limb divisor has a fast path.
$kbtrim(l:ai):ai{~|l|>1&&l[|l|-1]==0{l:=l[:|l|-1]}^l}
$kbmulsmall(l:ai,d:i):ai{
r:ai:=[]
carry:=0
@k:0..|l|-1{v:=l[k]*d+carry;r<<v%1000000000;carry:=v/1000000000}
~carry>0{r<<carry%1000000000;carry:=carry/1000000000}
^kbtrim(r)
}
$kbdivsmall(l:ai,d:i):ai{
r:ai:=[]
rem:=0
k:=|l|-1
~k>=0{cur:=rem*1000000000+l[k];r:= [cur/d]+r;rem:=cur%d;k-=1}
^kbtrim(r)
}
$kbdivmodabs(a:s,b:s):as{
?kbcmpabs(a,b)<0{^[ "0",a ]}
u0:=kblimbs(a)
v0:=kblimbs(b)
?|v0|==1{
q:ai:=[]
rem:=0
k:=|u0|-1
~k>=0{cur:=rem*1000000000+u0[k];q:=[cur/v0[0]]+q;rem:=cur%v0[0];k-=1}
^[kbstr(kbtrim(q)),ts(rem)]
}
n:=|v0|
m:=|u0|-n
d:=1000000000/(v0[n-1]+1)
u:=kbmulsmall(u0,d)
v:=kbmulsmall(v0,d)
~|u|<|u0|+1{u<<0}
q:ai:=[]
@k:0..m{q<<0}
j:=m
~j>=0{
num:=u[j+n]*1000000000+u[j+n-1]
qhat:=num/v[n-1]
rhat:=num%v[n-1]
~qhat>=1000000000||qhat*v[n-2]>1000000000*rhat+u[j+n-2]{
qhat-=1
rhat+=v[n-1]
?rhat>=1000000000{!!}
}
borrow:=0
carry:=0
@i:0..n-1{
p:=qhat*v[i]+carry
carry:=p/1000000000
sub:=u[j+i]-(p%1000000000)-borrow
?sub<0{sub+=1000000000;borrow:=1}:{borrow:=0}
u[j+i]:=sub
}
sub:=u[j+n]-carry-borrow
?sub<0{
u[j+n]:=sub+1000000000
qhat-=1
carry2:=0
@i:0..n-1{
s2:=u[j+i]+v[i]+carry2
? s2>=1000000000{s2-=1000000000;carry2:=1}:{carry2:=0}
u[j+i]:=s2
}
u[j+n]+=carry2
}:{u[j+n]:=sub}
q[j]:=qhat
j-=1
}
reml:=kbdivsmall(kbtrim(u[:n]),d)
^[kbstr(kbtrim(q)),kbstr(reml)]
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
# --- v8.6: Montgomery reduction for kbpowmod when gcd(m,1e9)=1
# (m not divisible by 2 or 5). R = B^k, B=1e9, k=|m limbs|.
# REDC replaces a full Knuth-D division per multiply with k
# multiply-add passes. Even / multiple-of-5 moduli fall back
# to the division path below (same result, slower).
$kbminv(a:i):i{
# inverse of a modulo 1e9 (gcd(a,1e9)=1) via extended Euclid;
# returns x with a*x = 1 (mod 1e9), 0<=x<1e9
oldr:=a
r:=1000000000
olds:=1
s:=0
~r!=0{
q:=oldr/r
tmp:=r
r:=oldr-q*r
oldr:=tmp
tmp:=s
s:=olds-q*s
olds:=tmp
}
x:=olds%1000000000
?x<0{x+=1000000000}
^x
}
$kbredc(t:ai,ml:ai,mp:i):ai{
# t < R*m, |t| <= 2k+1 limbs; returns t*R^-1 mod m, k limbs
k:=|ml|
~|t|<2*k+2{t<<0}
@i:0..k-1{
u:=(t[i]*mp)%1000000000
carry:=0
@j:0..k-1{
v:=t[i+j]+u*ml[j]+carry
t[i+j]:=v%1000000000
carry:=v/1000000000
}
idx:=i+k
~carry>0{
v:=t[idx]+carry
t[idx]:=v%1000000000
carry:=v/1000000000
idx+=1
}
}
r:=t[k:]
~|r|<k{r<<0}
r:=r[:k+1]
# if r >= m subtract m once (r < 2m by REDC bound)
ge:=true
?r[k]==0{
ge:=true
i:=k-1
~i>=0{
?r[i]<ml[i]{ge:=false;!!}
?r[i]>ml[i]{!!}
i-=1
}
}
?ge{
borrow:=0
@i:0..k-1{
v:=r[i]-ml[i]-borrow
?v<0{v+=1000000000;borrow:=1}:{borrow:=0}
r[i]:=v
}
}
^r[:k]
}
$kbmontmul(x:ai,y:ai,ml:ai,mp:i):ai{
^kbredc(kbmullimbs(x,y),ml,mp)
}
$kbpowmod(a:s,n:i,m:s):s{
?kbcmp(m,"0")<=0{thr("kbpowmod: modulus must be positive")}
?n<0{thr("kbpowmod: negative exponent")}
base:=kbmod(a,m)
?base[0]=="-"{base:=kbadd(base,m)}
?m=="1"{^"0"}
ml:=kblimbs(m)
lastd:=ti(m[|m|-1:])
?lastd%2==1&&lastd!=5{
k:=|ml|
mp:=(1000000000-kbminv(ml[0]))%1000000000
r2:=kblimbs(kbmod("1"+rpt("0",18*k),m))
bl:=kblimbs(base)
~|bl|<k{bl<<0}
bm:=kbredc(kbmullimbs(bl,r2),ml,mp)
one:ai:=[1]
~|one|<k{one<<0}
rm:=kbredc(kbmullimbs(one,r2),ml,mp)
e:=n
~e>0{
?e%2==1{rm:=kbmontmul(rm,bm,ml,mp)}
e:=e/2
?e>0{bm:=kbmontmul(bm,bm,ml,mp)}
}
out:=kbredc(rm,ml,mp)
^kbstr(kbtrim(out))
}
r:=kbmod("1",m)
e:=n
~e>0{
?e%2==1{r:=kbmod(kbmul(r,base),m)}
e:=e/2
?e>0{base:=kbmod(kbmul(base,base),m)}
}
^r
}
