# ksemver.ksh — semantic versions in pure KSHANA (v8.13.0).
# Import:  &"stdlib/ksemver.ksh"      (path relative to your file)
# Versions: [v]MAJOR[.MINOR[.PATCH]][-prerelease][+build]
# Missing minor/patch = 0. Build metadata ignored in compare.
# Prerelease < release; numeric ids compare numerically and
# sort before alphanumeric; shorter prerelease < longer.
# API:
#   ksvparse(v):ai     [major,minor,patch] or [] if invalid
#   ksvvalid(v):b
#   ksvcmp(a,b):i      -1/0/1 (throws on invalid)
#   ksvsat(v,range):b  range: "1.2.3" exact, "^1.2" caret,
#                      "~1.2.3" tilde, ">=1.2 <2.0" comparator
#                      set (space = AND), "*" any, "1.2.x" wildcard
$ksvnum(s:s):i{
?|s|==0{^-1}
@i:0..|s|-1{?!dig(s[i]){^-1}}
^ti(s)
}
$ksvcore(v:s):as{
# returns [core, prerelease] or [] invalid shape
t:=tr(v)
?|t|>0&&t[0]=="v"{t:=t[1:]}
# strip build
plus:=-1
@i:0..|t|-1{?t[i]=="+"&&plus<0{plus:=i}}
?plus>=0{t:=t[:plus]}
dash:=-1
@i:0..|t|-1{?t[i]=="-"&&dash<0{dash:=i}}
pre:=""
?dash>=0{
pre:=t[dash+1:]
t:=t[:dash]
?|pre|==0{^[]}
}
^[t,pre]
}
$ksvparse(v:s):ai{
parts:=ksvcore(v)
?|parts|==0{^[]}
segs:=sp(parts[0],".")
?|segs|<1|||segs|>3{^[]}
out:ai:=[0,0,0]
@i:0..|segs|-1{
n:=ksvnum(segs[i])
?n<0{^[]}
out[i]:=n
}
^out
}
$ksvvalid(v:s):b{^|ksvparse(v)|==3}
$ksvprecmp(a:s,b:s):i{
?a==""&&b==""{^0}
?a==""{^1}
?b==""{^-1}
as:=sp(a,".")
bs:=sp(b,".")
i:=0
~i<|as|&&i<|bs|{
an:=ksvnum(as[i])
bn:=ksvnum(bs[i])
?an>=0&&bn>=0{
?an<bn{^-1}
?an>bn{^1}
}:?an>=0{
^-1
}:?bn>=0{
^1
}:{
?as[i]<bs[i]{^-1}
?as[i]>bs[i]{^1}
}
i+=1
}
?|as|<|bs|{^-1}
?|as|>|bs|{^1}
^0
}
$ksvcmp(a:s,b:s):i{
pa:=ksvparse(a)
pb:=ksvparse(b)
?|pa|!=3|||pb|!=3{thr("ksemver: invalid version")}
@i:0..2{
?pa[i]<pb[i]{^-1}
?pa[i]>pb[i]{^1}
}
^ksvprecmp(ksvcore(a)[1],ksvcore(b)[1])
}
$ksvsatone(v:s,range:s):b{
r:=tr(range)
?r=="*"||r=="x"||r==""{^true}
# wildcard 1.2.x / 1.x
?pre(r,"^"){
base:=r[1:]
p:=ksvparse(base)
?|p|!=3{^false}
?ksvcmp(v,base)<0{^false}
pv:=ksvparse(v)
?p[0]>0{^pv[0]==p[0]}
?p[1]>0{^pv[0]==0&&pv[1]==p[1]}
^pv[0]==0&&pv[1]==0&&pv[2]==p[2]
}
?pre(r,"~"){
base:=r[1:]
p:=ksvparse(base)
?|p|!=3{^false}
?ksvcmp(v,base)<0{^false}
pv:=ksvparse(v)
segs:=sp(ksvcore(base)[0],".")
?|segs|>=2{^pv[0]==p[0]&&pv[1]==p[1]}
^pv[0]==p[0]
}
ops:as:=[">=","<=",">","<","="]
@op:ops{
?pre(r,op){
base:=tr(r[|op|:])
c:=ksvcmp(v,base)
?op==">="{^c>=0}
?op=="<="{^c<=0}
?op==">"{^c>0}
?op=="<"{^c<0}
^c==0
}
}
# wildcard or exact
segs:=sp(ksvcore(r)[0],".")
wild:=false
@seg:segs{?seg=="x"||seg=="X"||seg=="*"{wild:=true}}
?wild{
pv:=ksvparse(v)
@i:0..|segs|-1{
?segs[i]!="x"&&segs[i]!="X"&&segs[i]!="*"{
?pv[i]!=ksvnum(segs[i]){^false}
}
}
^true
}
^ksvcmp(v,r)==0
}
$ksvsat(v:s,range:s):b{
?!ksvvalid(v){^false}
# space-separated comparator set = AND (but ^/~ single)
parts:as:=[]
cur:=""
@i:0..|range|{
?i==|range| || range[i]==" "{
?cur!=""{parts<<cur;cur:=""}
}:{
cur+=range[i]
}
}
?|parts|==0{^true}
@part:parts{
?!ksvsatone(v,part){^false}
}
^true
}
