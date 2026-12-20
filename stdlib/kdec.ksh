# kdec.ksh — exact decimal arithmetic + money formatting (v7.1.0).
# Import:  &"stdlib/kdec.ksh"          (path relative to your file)
# Representation: decimal string ("0", "-123.45", "1000"). All math is
# exact (built on kbig bigint), never float: kdadd("0.1","0.2")=="0.3".
# Results are normalized: no leading zeros, no trailing fraction zeros,
# "-0" becomes "0". Invalid input throws (catchable ??{ }:{ }).
# API:
#   kdvalid(a):b            kdneg/kdabs(a):s      kdcmp(a,b):i -1/0/1
#   kdadd/kdsub/kdmul(a,b):s   exact
#   kddiv(a,b,scale):s      a/b rounded half-up (on magnitude) to
#                           `scale` fraction digits, then normalized
#   kdround(a,scale):s      half-up to scale digits, normalized
#   kdfmt(a,scale):s        fixed decimals, exactly scale digits
#   kdmoney(a,cur):s        Indian digit grouping + 2 decimals,
#                           e.g. kdmoney("1234567.8","Rs ") = "Rs 12,34,567.80"
#   kdint(a):s              truncate toward zero to integer string
#   kdscale(a):i            fraction digits in the literal
&"kbig.ksh"

# parse -> [sign(""/"-"), digits(no dot, no leading zeros), scale]
$kdparse(a:s):as{
?|a|==0{thr("kdec: empty number")}
i:=0
sign:=""
?a[0]=="-"||a[0]=="+"{
?a[0]=="-"{sign:="-"}
i:=1
}
intp:=""
~i<|a|&&dig(a[i]){intp+=a[i];i+=1}
frac:=""
?i<|a|&&a[i]=="."{
i+=1
~i<|a|&&dig(a[i]){frac+=a[i];i+=1}
}
?i!=|a|{thr("kdec: invalid number '"+a+"'")}
?|intp|==0&&|frac|==0{thr("kdec: invalid number '"+a+"'")}
digits:=intp+frac
~|digits|>1&&digits[0]=="0"{digits:=digits[1:]}
?digits=="0"{sign:=""}
^[sign,digits,ts(|frac|)]
}
$kdvalid(a:s):b{
??{kdparse(a);^true}:{^false}
}
# render sign+digits at scale, normalized (trailing frac zeros trimmed)
$kdrender(sign:s,digits:s,scale:i):s{
~|digits|>1&&digits[0]=="0"{digits:=digits[1:]}
?digits=="0"{^"0"}
~scale>0&&|digits|>0&&digits[|digits|-1]=="0"{
digits:=digits[:|digits|-1]
scale-=1
}
?scale==0{^sign+digits}
~|digits|<=scale{digits:="0"+digits}
cut:=|digits|-scale
^sign+digits[:cut]+"."+digits[cut:]
}
$kdscale(a:s):i{^ti(kdparse(a)[2])}
$kdneg(a:s):s{
p:=kdparse(a)
?p[0]=="-"{^kdrender("",p[1],ti(p[2]))}
^kdrender("-",p[1],ti(p[2]))
}
$kdabs(a:s):s{
p:=kdparse(a)
^kdrender("",p[1],ti(p[2]))
}
# signed integer digits of a at a common scale (for add/sub/cmp)
$kdscaled(p:as,scale:i):s{
d:=p[1]+rpt("0",scale-ti(p[2]))
?d=="0"{^"0"}
^p[0]+d
}
$kdcmp(a:s,b:s):i{
pa:=kdparse(a)
pb:=kdparse(b)
scale:=max(ti(pa[2]),ti(pb[2]))
^kbcmp(kdscaled(pa,scale),kdscaled(pb,scale))
}
$kdadd(a:s,b:s):s{
pa:=kdparse(a)
pb:=kdparse(b)
scale:=max(ti(pa[2]),ti(pb[2]))
r:=kbadd(kdscaled(pa,scale),kdscaled(pb,scale))
sign:=""
?r[0]=="-"{sign:="-";r:=r[1:]}
^kdrender(sign,r,scale)
}
$kdsub(a:s,b:s):s{^kdadd(a,kdneg(b))}
$kdmul(a:s,b:s):s{
pa:=kdparse(a)
pb:=kdparse(b)
r:=kbmul(pa[1],pb[1])
sign:=""
?pa[0]!=pb[0]{sign:="-"}
^kdrender(sign,r,ti(pa[2])+ti(pb[2]))
}
$kdround(a:s,scale:i):s{
?scale<0{thr("kdec: negative scale")}
p:=kdparse(a)
cur:=ti(p[2])
?cur<=scale{^kdrender(p[0],p[1],cur)}
drop:=cur-scale
keep:=p[1][:|p[1]|-drop]
?|keep|==0{keep:="0"}
# half-up on magnitude: first dropped digit >= 5 rounds up
first:=p[1][|p[1]|-drop]
?first>="5"{keep:=kbadd(keep,"1")}
^kdrender(p[0],keep,scale)
}
$kddiv(a:s,b:s,scale:i):s{
?scale<0{thr("kdec: negative scale")}
pa:=kdparse(a)
pb:=kdparse(b)
?pb[1]=="0"{thr("kdec: division by zero")}
# value = A/B * 10^(sb-sa); want round(value * 10^scale)
shift:=scale+ti(pb[2])-ti(pa[2])
num:=pa[1]
den:=pb[1]
?shift>=0{num:=num+rpt("0",shift)}:{den:=den+rpt("0",-shift)}
qr:=kbdivmod(num,den)
q:=qr[0]
rem:=qr[1]
# half-up: 2*rem >= den rounds up
?kbcmp(kbmul(rem,"2"),den)>=0{q:=kbadd(q,"1")}
sign:=""
?pa[0]!=pb[0]{sign:="-"}
^kdrender(sign,q,scale)
}
$kdfmt(a:s,scale:i):s{
r:=kdround(a,scale)
p:=kdparse(r)
digits:=p[1]+rpt("0",scale-ti(p[2]))
~|digits|<=scale{digits:="0"+digits}
?scale==0{^p[0]+digits}
cut:=|digits|-scale
^p[0]+digits[:cut]+"."+digits[cut:]
}
$kdint(a:s):s{
p:=kdparse(a)
sc:=ti(p[2])
?sc==0{^p[0]+p[1]}
?|p[1]|<=sc{^"0"}
^p[0]+p[1][:|p[1]|-sc]
}
# Indian grouping: last 3 digits, then groups of 2 (12,34,567)
$kdgroup(intp:s):s{
?|intp|<=3{^intp}
tail:=intp[|intp|-3:]
head:=intp[:|intp|-3]
out:=""
~|head|>2{
out:=","+head[|head|-2:]+out
head:=head[:|head|-2]
}
^head+out+","+tail
}
$kdmoney(a:s,cur:s):s{
f:=kdfmt(a,2)
sign:=""
?f[0]=="-"{sign:="-";f:=f[1:]}
parts:=sp(f,".")
^sign+cur+kdgroup(parts[0])+"."+parts[1]
}
