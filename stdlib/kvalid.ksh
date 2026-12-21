# kvalid.ksh — input validators in pure KSHANA (v8.21.0).
# Import:  &"stdlib/kvalid.ksh"       (path relative to your file)
# Pragmatic checks (not full RFC): good enough for form/API
# validation, documented limits in each function.
# API:
#   kvemail(s):b    one @, dotted domain, no spaces/empty parts
#   kvurl(s):b      http:// or https:// + dotted host
#   kvipv4(s):b     four 0-255 octets, no leading zeros (except 0)
#   kvuuid(s):b     8-4-4-4-12 hex groups
#   kvphonein(s):b  Indian mobile: optional +91/91/0, 10 digits 6-9
#   kvslug(s):b     lowercase letters/digits/single hyphens
$kvemail(s:s):b{
?has(s," "){^false}
parts:=sp(s,"@")
?|parts|!=2{^false}
local:=parts[0]
domain:=parts[1]
?|local|==0|||domain|==0{^false}
?local[0]=="."||local[|local|-1]=="."{^false}
?has(local,"..")||has(domain,".."){^false}
labels:=sp(domain,".")
?|labels|<2{^false}
@l:labels{
?|l|==0{^false}
@i:0..|l|-1{
c:=l[i]
?!alp(c)&&!dig(c)&&c!="-"{^false}
}
}
tld:=labels[|labels|-1]
?|tld|<2{^false}
@i:0..|tld|-1{?!alp(tld[i]){^false}}
^true
}
$kvurl(s:s):b{
rest:=""
?pre(s,"https://"){rest:=s[8:]}
:?pre(s,"http://"){rest:=s[7:]}
:{^false}
?|rest|==0||has(rest," "){^false}
host:=sp(rest,"/")[0]
host:=sp(host,":")[0]
?host=="localhost"{^true}
labels:=sp(host,".")
?|labels|<2{^false}
@l:labels{?|l|==0{^false}}
^true
}
$kvipv4(s:s):b{
parts:=sp(s,".")
?|parts|!=4{^false}
@p:parts{
?|p|==0|||p|>3{^false}
?|p|>1&&p[0]=="0"{^false}
@i:0..|p|-1{?!dig(p[i]){^false}}
?ti(p)>255{^false}
}
^true
}
$kvhex(c:s):b{
?dig(c){^true}
l:=lo(c)
^l>="a"&&l<="f"
}
$kvuuid(s:s):b{
?|s|!=36{^false}
@i:0..35{
?i==8||i==13||i==18||i==23{
?s[i]!="-"{^false}
}:{
?!kvhex(s[i]){^false}
}
}
^true
}
$kvphonein(s:s):b{
t:=rep(rep(s," ",""),"-","")
?pre(t,"+91"){t:=t[3:]}
:?pre(t,"91")&&|t|==12{t:=t[2:]}
:?pre(t,"0")&&|t|==11{t:=t[1:]}
?|t|!=10{^false}
?t[0]<"6"||t[0]>"9"{^false}
@i:0..9{?!dig(t[i]){^false}}
^true
}
$kvslug(s:s):b{
?|s|==0{^false}
?s[0]=="-"||s[|s|-1]=="-"{^false}
?has(s,"--"){^false}
@i:0..|s|-1{
c:=s[i]
?!(c>="a"&&c<="z")&&!dig(c)&&c!="-"{^false}
}
^true
}
