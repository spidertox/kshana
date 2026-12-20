# kxml.ksh — XML parse/serialize in pure KSHANA (v7.1.0).
# Import:  &"stdlib/kxml.ksh"          (path relative to your file)
# Subset: elements, attributes ('"' or '\''), text, self-closing tags,
# comments <!-- -->, processing instructions <?..?>, CDATA, the five
# predefined entities + numeric &#65; / &#x41;. No namespaces/DTD
# validation (names with ':' are kept as-is). Malformed input throws
# (catchable ??{ }:{ }); kxvalid() probes without throwing.
# The parser uses a global cursor (like kjson): not reentrant /
# not thread-safe for concurrent parses.
# API:
#   %KXml{name:s,text:s,attrs:ms,kids:aKXml}
#   kxparse(s):KXml            root element; text = direct text,
#                              whitespace-trimmed, entities decoded
#   kxvalid(s):b
#   kxstringify(node):s        compact XML, escaped
#   kxfind(node,name):aKXml    direct children with that name
#   kxfindall(node,name):aKXml all descendants with that name
#   kxattr(node,name):s        attribute or ""
#   kxtext(node):s             all descendant text joined

%KXml{name:s,text:s,attrs:ms,kids:aKXml}
kx_src:s:=""
kx_pos:i:=0

$kxerr(msg:s):s{thr("kxml: "+msg+" at "+ts(kx_pos));^""}
$kxskipws():v{
*kx_pos
~kx_pos<|kx_src|&&spc(kx_src[kx_pos]){kx_pos+=1}
}
$kxstarts(p:s):b{
^kx_src[kx_pos:kx_pos+|p|]==p
}
$kxname():s{
*kx_pos
start:=kx_pos
~kx_pos<|kx_src|{
c:=kx_src[kx_pos]
?aln(c)||c=="_"||c=="-"||c=="."||c==":"{
kx_pos+=1
}:{
!!
}
}
?kx_pos==start{kxerr("expected name")}
^kx_src[start:kx_pos]
}
# decode entities in a raw text/attr chunk
$kxdecode(raw:s):s{
? !has(raw,"&"){^raw}
out:=""
i:=0
~i<|raw|{
?raw[i]=="&"{
semi:=i+1
~semi<|raw|&&raw[semi]!=";"&&semi-i<12{semi+=1}
?semi>=|raw| || raw[semi]!=";"{thr("kxml: bad entity")}
ent:=raw[i+1:semi]
?=ent{
"amp"{out+="&"}
"lt"{out+="<"}
"gt"{out+=">"}
"quot"{out+="\""}
"apos"{out+="'"}
:{
?pre(ent,"#x")||pre(ent,"#X"){
v:=0
@k:2..|ent|-1{
c:=ent[k]
?dig(c){v:=v*16+ti(c)}
:?c>="a"&&c<="f"{v:=v*16+ord(c)-87}
:?c>="A"&&c<="F"{v:=v*16+ord(c)-55}
:{thr("kxml: bad numeric entity")}
}
out+=uchr(v)
}:?pre(ent,"#"){
out+=uchr(ti(ent[1:]))
}:{
thr("kxml: unknown entity &"+ent+";")
}
}
}
i:=semi+1
}:{
out+=raw[i]
i+=1
}
}
^out
}
$kxesc(s:s):s{
r:=rep(s,"&","&amp;")
r:=rep(r,"<","&lt;")
r:=rep(r,">","&gt;")
r:=rep(r,"\"","&quot;")
^r
}
# skip <!-- comment -->, <?pi?>, <!DOCTYPE ...> at cursor; true if skipped
$kxskipmisc():b{
*kx_pos
?kxstarts("<!--"){
end:=kx_pos+4
~end+2<|kx_src|&&kx_src[end:end+3]!="-->"{end+=1}
kx_pos:=end+3
^true
}
?kxstarts("<?"){
end:=kx_pos+2
~end+1<|kx_src|&&kx_src[end:end+2]!="?>" {end+=1}
kx_pos:=end+2
^true
}
?kxstarts("<!"){
end:=kx_pos+2
~end<|kx_src|&&kx_src[end]!=">"{end+=1}
kx_pos:=end+1
^true
}
^false
}
$kxelement():KXml{
*kx_pos
?kx_pos>=|kx_src| || kx_src[kx_pos]!="<"{kxerr("expected '<'")}
kx_pos+=1
name:=kxname()
attrs:ms:={}
kids:aKXml:=[]
text:=""
~true{
kxskipws()
?kxstarts("/>"){
kx_pos+=2
^KXml{name,tr(text),attrs,kids}
}
?kx_pos<|kx_src|&&kx_src[kx_pos]==">"{
kx_pos+=1
!!
}
aname:=kxname()
kxskipws()
aval:=""
?kx_pos<|kx_src|&&kx_src[kx_pos]=="="{
kx_pos+=1
kxskipws()
?kx_pos>=|kx_src| || (kx_src[kx_pos]!="\""&&kx_src[kx_pos]!="'"){
kxerr("attribute value must be quoted")
}
q:=kx_src[kx_pos]
kx_pos+=1
start:=kx_pos
~kx_pos<|kx_src|&&kx_src[kx_pos]!=q{kx_pos+=1}
?kx_pos>=|kx_src|{kxerr("unterminated attribute")}
aval:=kxdecode(kx_src[start:kx_pos])
kx_pos+=1
}
attrs[aname]:=aval
}
# content until matching close tag
~true{
?kx_pos>=|kx_src|{kxerr("unterminated element <"+name+">")}
?kxstarts("</"){
kx_pos+=2
cname:=kxname()
kxskipws()
?kx_pos>=|kx_src| || kx_src[kx_pos]!=">"{kxerr("bad close tag")}
kx_pos+=1
?cname!=name{kxerr("mismatched close </"+cname+"> for <"+name+">")}
^KXml{name,tr(text),attrs,kids}
}
?kxstarts("<![CDATA["){
end:=kx_pos+9
start:=end
~end+2<|kx_src|&&kx_src[end:end+3]!="]]>"{end+=1}
text+=kx_src[start:end]
kx_pos:=end+3
}:?kx_src[kx_pos]=="<"{
?!kxskipmisc(){
kids<<kxelement()
}
}:{
start:=kx_pos
~kx_pos<|kx_src|&&kx_src[kx_pos]!="<"{kx_pos+=1}
text+=kxdecode(kx_src[start:kx_pos])
}
}
}
$kxparse(s:s):KXml{
*kx_src
*kx_pos
kx_src:=s
kx_pos:=0
kxskipws()
~kxskipmisc(){kxskipws()}
root:=kxelement()
kxskipws()
~kxskipmisc(){kxskipws()}
?kx_pos<|kx_src|{kxerr("trailing content after root element")}
^root
}
$kxvalid(s:s):b{
??{kxparse(s);^true}:{^false}
}
$kxstringify(n:KXml):s{
out:="<"+n.name
@k:n.attrs{out+=" "+k+"=\""+kxesc(n.attrs[k])+"\""}
?|n.kids|==0&&n.text==""{^out+"/>"}
out+=">"+kxesc(n.text)
@kid:n.kids{out+=kxstringify(kid)}
^out+"</"+n.name+">"
}
$kxfind(n:KXml,name:s):aKXml{
out:aKXml:=[]
@kid:n.kids{?kid.name==name{out<<kid}}
^out
}
$kxfindall(n:KXml,name:s):aKXml{
out:aKXml:=[]
@kid:n.kids{
?kid.name==name{out<<kid}
@deep:kxfindall(kid,name){out<<deep}
}
^out
}
$kxattr(n:KXml,name:s):s{^mget(n.attrs,name,"")}
$kxtext(n:KXml):s{
out:=n.text
@kid:n.kids{
t:=kxtext(kid)
?|t|>0{
?|out|>0{out+=" "}
out+=t
}
}
^out
}
