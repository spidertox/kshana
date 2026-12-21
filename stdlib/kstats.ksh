# kstats.ksh — statistics in pure KSHANA (v8.9.0).
# Import:  &"stdlib/kstats.ksh"       (path relative to your file)
# Input is af (float array); empty input throws (catchable).
# API:
#   kstmean(a):f      kstmedian(a):f     kstmode(a):f
#   kstvar(a):f       population variance
#   kstvars(a):f      sample variance (n-1; throws if n<2)
#   kstsd(a):f        population standard deviation
#   kstmin/kstmax(a):f
#   kstpct(a,p):f     percentile p in [0,100], linear interpolation
#   kstcorr(x,y):f    Pearson correlation (throws on zero variance)
#   kstlinreg(x,y):af [slope, intercept] least squares
#   kstzscore(a,v):f  (v-mean)/sd (throws if sd=0)
$kstneed(a:af){
?|a|==0{thr("kstats: empty input")}
}
$kstmean(a:af):f{
kstneed(a)
s:=0.0
@v:a{s+=v}
^s/|a|
}
$kstsorted(a:af):af{
b:af:=[]
@v:a{b<<v}
sort(b)
^b
}
$kstmedian(a:af):f{^kstpct(a,50.0)}
$kstpct(a:af,p:f):f{
kstneed(a)
?p<0.0{p:=0.0}
?p>100.0{p:=100.0}
b:=kstsorted(a)
?|b|==1{^b[0]}
rank:=p/100.0*(|b|-1)
lo:=ti(floor(rank))
frac:=rank-lo
?lo>=|b|-1{^b[|b|-1]}
^b[lo]+frac*(b[lo+1]-b[lo])
}
$kstmode(a:af):f{
kstneed(a)
b:=kstsorted(a)
best:=b[0]
bestn:=1
cur:=b[0]
curn:=1
@i:1..|b|-1{
?b[i]==cur{
curn+=1
}:{
cur:=b[i]
curn:=1
}
?curn>bestn{
bestn:=curn
best:=cur
}
}
^best
}
$kstvar(a:af):f{
m:=kstmean(a)
s:=0.0
@v:a{s+=(v-m)*(v-m)}
^s/|a|
}
$kstvars(a:af):f{
?|a|<2{thr("kstats: sample variance needs n>=2")}
m:=kstmean(a)
s:=0.0
@v:a{s+=(v-m)*(v-m)}
^s/(|a|-1)
}
$kstsd(a:af):f{^sqrt(kstvar(a))}
$kstmin(a:af):f{
kstneed(a)
m:=a[0]
@v:a{?v<m{m:=v}}
^m
}
$kstmax(a:af):f{
kstneed(a)
m:=a[0]
@v:a{?v>m{m:=v}}
^m
}
$kstcorr(x:af,y:af):f{
?|x|!=|y|{thr("kstats: length mismatch")}
mx:=kstmean(x)
my:=kstmean(y)
num:=0.0
dx:=0.0
dy:=0.0
@i:0..|x|-1{
num+=(x[i]-mx)*(y[i]-my)
dx+=(x[i]-mx)*(x[i]-mx)
dy+=(y[i]-my)*(y[i]-my)
}
?dx==0.0||dy==0.0{thr("kstats: zero variance")}
^num/sqrt(dx*dy)
}
$kstlinreg(x:af,y:af):af{
?|x|!=|y|{thr("kstats: length mismatch")}
mx:=kstmean(x)
my:=kstmean(y)
num:=0.0
den:=0.0
@i:0..|x|-1{
num+=(x[i]-mx)*(y[i]-my)
den+=(x[i]-mx)*(x[i]-mx)
}
?den==0.0{thr("kstats: zero variance")}
slope:=num/den
^[slope,my-slope*mx]
}
$kstzscore(a:af,v:f):f{
sd:=kstsd(a)
?sd==0.0{thr("kstats: zero variance")}
^(v-kstmean(a))/sd
}
