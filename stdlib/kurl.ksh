# kurl.ksh — URL parse/build/encode in pure KSHANA (v8.12.0).
# Import:  &"stdlib/kurl.ksh"         (path relative to your file)
# API:
#   kuenc(s):s        percent-encode (unreserved kept, space=%20)
#   kudec(s):s        percent-decode (+ = space, query style)
#   kuparse(url):ms   {scheme,host,port,path,query,fragment}
#                     port "" if absent; path "/" default
#   kuquery(q):ms     "a=1&b=two+words" -> map (decoded)
#   kubuild(scheme,host,port,path,params:ms):s
#                     port "" omits; params encoded, keys sorted
$kuenc(s:s):s{
out:=""
@i:0..|s|-1{
c:=s[i]
?alp(c)||dig(c)||c=="-"||c=="_"||c=="."||c=="~"{
out+=c
}:{
h:=hex(c)
?|h|<2{h:="0"+h}
out+="%"+up(h)
}
}
^out
}
$kuhexval(c:s):i{
?dig(c){^ti(c)}
l:=lo(c)
?l>="a"&&l<="f"{^ord(l)-ord("a")+10}
^-1
}
$kudec(s:s):s{
out:=""
i:=0
~i<|s|{
?s[i]=="+"{
out+=" "
i+=1
}:?s[i]=="%"&&i+2<|s|&&kuhexval(s[i+1])>=0&&kuhexval(s[i+2])>=0{
out+=chr(kuhexval(s[i+1])*16+kuhexval(s[i+2]))
i+=3
}:{
out+=s[i]
i+=1
}
}
^out
}
$kufind(s:s,sub:s):i{
?|sub|>|s|{^-1}
@i:0..|s|-|sub|{
?s[i:i+|sub|]==sub{^i}
}
^-1
}
$kuparse(url:s):ms{
m:ms:={}
rest:=url
# fragment
h:=kufind(rest,"#")
?h>=0{
m["fragment"]:=rest[h+1:]
rest:=rest[:h]
}:{m["fragment"]:=""}
# query
q:=kufind(rest,"?")
?q>=0{
m["query"]:=rest[q+1:]
rest:=rest[:q]
}:{m["query"]:=""}
# scheme
sc:=kufind(rest,"://")
?sc>=0{
m["scheme"]:=rest[:sc]
rest:=rest[sc+3:]
}:{m["scheme"]:=""}
# host[:port] / path
slash:=kufind(rest,"/")
hostport:=rest
?slash>=0{
hostport:=rest[:slash]
m["path"]:=rest[slash:]
}:{m["path"]:="/"}
colon:=kufind(hostport,":")
?colon>=0{
m["host"]:=hostport[:colon]
m["port"]:=hostport[colon+1:]
}:{
m["host"]:=hostport
m["port"]:=""
}
^m
}
$kuquery(q:s):ms{
m:ms:={}
?|q|==0{^m}
@pair:sp(q,"&"){
?|pair|==0{~~}
eq:=kufind(pair,"=")
?eq>=0{
m[kudec(pair[:eq])]:=kudec(pair[eq+1:])
}:{
m[kudec(pair)]:=""
}
}
^m
}
$kubuild(scheme:s,host:s,port:s,path:s,params:ms):s{
out:=""
?scheme!=""{out+=scheme+"://"}
out+=host
?port!=""{out+=":"+port}
?path==""{path:="/"}
out+=path
?|params|>0{
keys:=mkeys(params)
sort(keys)
parts:as:=[]
@k:keys{parts<<kuenc(k)+"="+kuenc(params[k])}
out+="?"+jn(parts,"&")
}
^out
}
