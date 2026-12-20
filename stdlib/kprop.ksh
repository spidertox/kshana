# kprop.ksh — property-based testing (v7.5.0).
# Import:  &"stdlib/kprop.ksh"
# A property is a struct implementing KProp/KPropS; the runner feeds
# it edge cases first, then deterministic pseudo-random inputs
# (own LCG, seeded by kpseed — the global rnd() seed is untouched,
# so failures reproduce exactly from the reported seed). On failure
# the input is shrunk (ints: toward lo/0 by halving + binary search;
# strings: greedy char deletion) and kp_last holds the report.
#
#   %%KProp{check(n:i):b}        property over generated ints
#   %%KPropS{check(s:s):b}       property over generated strings
#   kpseed(n):i                  set generator seed (default 42)
#   kprun(name,p,cases,lo,hi):b  run int property, true = all pass
#   kpruns(name,p,cases,maxlen):b run string property
#   kp_last:s                    last report ("ok ..." / "FAIL ...")
#   kpint(lo,hi):i kpstr(maxlen):s kpbool():b
#   kparr(n,lo,hi):ai            generated int array
#   kpchoice(opts:as):s          generated pick from options
# Shrinking is heuristic: int binary search assumes failures are
# roughly monotonic between lo and the failing input; the shrunk
# value always still fails (verified before reporting).

%%KProp{check(n:i):b}
%%KPropS{check(s:s):b}

kp_state:i:=42
kp_seed:i:=42
kp_last:s:=""

$kpseed(n:i):i{
*kp_state,kp_seed
kp_seed:=n
kp_state:=n*2862933555777941757+3037000493
^n
}
$kpnext():i{
*kp_state
kp_state:=kp_state*6364136223846793005+1442695040888963407
^kp_state
}
$kpint(lo:i,hi:i):i{
?hi<lo{t:=lo;lo:=hi;hi:=t}
span:=hi-lo+1
v:=kpnext()%span
?v<0{v:=-v}
^lo+v
}
$kpbool():b{^kpint(0,1)==1}
$kpstr(maxlen:i):s{
alpha:="abcXYZ 09_-.@"
n:=kpint(0,maxlen)
out:=""
@k:0..n-1{out+=alpha[kpint(0,|alpha|-1)]}
^out
}
$kparr(n:i,lo:i,hi:i):ai{
out:ai:=[]
@k:0..n-1{out<<kpint(lo,hi)}
^out
}
$kpchoice(opts:as):s{
?|opts|==0{^""}
^opts[kpint(0,|opts|-1)]
}
$kpshrinkint(p:KProp,lo:i,hi:i,fail:i):i{
# candidates closer to zero first
@cand:[0,1,-1,lo,hi]{
?cand>=lo&&cand<=hi&&cand!=fail&&!p.check(cand){^cand}
}
# binary search smallest failing in [lo,fail] (heuristic, verified)
best:=fail
a:=lo
b:=fail
?b<a{t:=a;a:=b;b:=t}
~b-a>1{
mid:=a+(b-a)/2
?!p.check(mid){b:=mid;best:=mid}:{a:=mid}
}
?best!=fail&&!p.check(best){^best}
# halving toward zero
cur:=fail
~cur!=0{
half:=cur/2
?half==cur{!!}
?!p.check(half){cur:=half}:{!!}
}
^cur
}
$kprun(name:s,p:KProp,cases:i,lo:i,hi:i):b{
*kp_last,kp_seed
?hi<lo{t:=lo;lo:=hi;hi:=t}
edges:ai:=[lo,hi,0,1,-1,lo+1,hi-1]
run:=0
@e:edges{
?e>=lo&&e<=hi{
run+=1
?!p.check(e){
shrunk:=kpshrinkint(p,lo,hi,e)
kp_last:="FAIL "+name+" case "+ts(run)+" input="+ts(e)+" shrunk="+ts(shrunk)+" seed="+ts(kp_seed)
^false
}
}
}
@k:0..cases-1{
n:=kpint(lo,hi)
run+=1
?!p.check(n){
shrunk:=kpshrinkint(p,lo,hi,n)
kp_last:="FAIL "+name+" case "+ts(run)+" input="+ts(n)+" shrunk="+ts(shrunk)+" seed="+ts(kp_seed)
^false
}
}
kp_last:="ok "+name+" "+ts(run)+" cases seed="+ts(kp_seed)
^true
}
$kpshrinkstr(p:KPropS,fail:s):s{
cur:=fail
# greedy char deletion until no single deletion still fails
changed:=true
~changed&&|cur|>0{
changed:=false
i:=0
~i<|cur|{
cand:=cur[:i]+cur[i+1:]
?!p.check(cand){cur:=cand;changed:=true}:{i+=1}
}
}
^cur
}
$kpruns(name:s,p:KPropS,cases:i,maxlen:i):b{
*kp_last,kp_seed
edges:as:=["","a"," ","0","aa"]
run:=0
@e:edges{
run+=1
?!p.check(e){
shrunk:=kpshrinkstr(p,e)
kp_last:="FAIL "+name+" case "+ts(run)+" input=\""+e+"\" shrunk=\""+shrunk+"\" seed="+ts(kp_seed)
^false
}
}
@k:0..cases-1{
s:=kpstr(maxlen)
run+=1
?!p.check(s){
shrunk:=kpshrinkstr(p,s)
kp_last:="FAIL "+name+" case "+ts(run)+" input=\""+s+"\" shrunk=\""+shrunk+"\" seed="+ts(kp_seed)
^false
}
}
kp_last:="ok "+name+" "+ts(run)+" cases seed="+ts(kp_seed)
^true
}
