# kpath.ksh — POSIX path helpers in pure KSHANA (v8.24.0).
# Import:  &"stdlib/kpath.ksh"        (path relative to your file)
# Complements builtins base/dir/ext (those stay builtins).
# API:
#   kpnorm(p):s        normalize: collapse //, ., .. (no fs access)
#   kpjoin(a,b):s      join; absolute b wins
#   kpabs(p):b         starts with /
#   kprel(from,to):s   relative path from dir `from` to `to`
#                      (both normalized first; same style assumed)
#   kpstem(p):s        basename without extension
$kpnorm(p:s):s{
abs:=|p|>0&&p[0]=="/"
parts:as:=[]
@seg:sp(p,"/"){
?seg==""||seg=="."{~~}
?seg==".."{
?|parts|>0&&parts[|parts|-1]!=".."{
parts:=parts[:|parts|-1]
}:?!abs{
parts<<".."
}
}:{
parts<<seg
}
}
out:=jn(parts,"/")
?abs{^"/"+out}
?out==""{^"."}
^out
}
$kpjoin(a:s,b:s):s{
?|b|>0&&b[0]=="/"{^kpnorm(b)}
?a==""{^kpnorm(b)}
^kpnorm(a+"/"+b)
}
$kpabs(p:s):b{^|p|>0&&p[0]=="/"}
$kprel(from:s,to:s):s{
f:=kpnorm(from)
t:=kpnorm(to)
?f==t{^"."}
fp:as:=[]
?f!="."&&f!="/"{fp=sp(f,"/")}
tp:as:=[]
?t!="."&&t!="/"{tp=sp(t,"/")}
# strip leading empty from absolute split
?|fp|>0&&fp[0]==""{fp:=fp[1:]}
?|tp|>0&&tp[0]==""{tp:=tp[1:]}
common:=0
~common<|fp|&&common<|tp|&&fp[common]==tp[common]{common+=1}
parts:as:=[]
@k:common..|fp|-1{parts<<".."}
@k:common..|tp|-1{parts<<tp[k]}
?|parts|==0{^"."}
^jn(parts,"/")
}
$kpstem(p:s):s{
b:=base(p)
e:=ext(p)
?e==""{^b}
^b[:|b|-|e|-1]
}
