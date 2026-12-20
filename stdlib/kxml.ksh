# kxml.ksh — XML parse/serialize in pure KSHANA (v7.2.0).
# Import:  &"stdlib/kxml.ksh"          (path relative to your file)
# Subset: elements, attributes ('"' or '\''), text, self-closing tags,
# comments <!-- -->, processing instructions <?..?>, CDATA, the five
# predefined entities + numeric &#65; / &#x41;. Namespaces: prefix
# kept in name (p:tag), xmlns/xmlns:p stay in attrs; kxprefix/
# kxlname/kxns/kxfindlocal/kxfindalllocal resolve them (kxns looks at
# the node's own xmlns declarations; use kxfindallns(root,uri,local)
# for inherited scope). DOCTYPE with internal subset is skipped,
# entities declared there are NOT expanded (unknown entity throws --
# billion-laughs safe), nesting capped at 256. Malformed input throws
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
kx_depth:i:=0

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
brackets:=0
~end<|kx_src|{
?kx_src[end]=="["{brackets+=1}
?kx_src[end]=="]"{brackets-=1}
?kx_src[end]==">"&&brackets<=0{!!}
end+=1
}
kx_pos:=end+1
^true
}
^false
}
$kxelement():KXml{
*kx_pos
*kx_depth
kx_depth+=1
?kx_depth>256{kxerr("nesting too deep (256)")}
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
kx_depth-=1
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
kx_depth-=1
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
*kx_depth
kx_depth:=0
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

# --- namespaces -------------------------------------------------------
$kxprefix(n:KXml):s{
colon:=0
~colon<|n.name|&&n.name[colon]!=":"{colon+=1}
?colon<|n.name|{^n.name[:colon]}
^""
}
$kxlname(n:KXml):s{
colon:=0
~colon<|n.name|&&n.name[colon]!=":"{colon+=1}
?colon<|n.name|{^n.name[colon+1:]}
^n.name
}
# namespace URI from the node's own xmlns declarations ("" if none)
$kxns(n:KXml):s{
p:=kxprefix(n)
?p==""{^mget(n.attrs,"xmlns","")}
^mget(n.attrs,"xmlns:"+p,"")
}
$kxfindlocal(n:KXml,local:s):aKXml{
out:aKXml:=[]
@kid:n.kids{?kxlname(kid)==local{out<<kid}}
^out
}
$kxfindalllocal(n:KXml,local:s):aKXml{
out:aKXml:=[]
@kid:n.kids{
?kxlname(kid)==local{out<<kid}
@deep:kxfindalllocal(kid,local){out<<deep}
}
^out
}
# descendants (incl. root) in namespace uri with local name,
# tracking inherited xmlns scope
$kxfindallns(n:KXml,uri:s,local:s):aKXml{
scope:ms:={}
out:aKXml:=[]
kxns_walk(n,scope,uri,local,out)
^out
}
$kxns_walk(n:KXml,scope:ms,uri:s,local:s,out:aKXml){
saved:ms:={}
had:mi:={}
@k:n.attrs{
?k=="xmlns"||pre(k,"xmlns:"){
?mhas(scope,k){had[k]:=1;saved[k]:=scope[k]}
scope[k]:=n.attrs[k]
}
}
p:=kxprefix(n)
ns:=""
?p==""{ns:=mget(scope,"xmlns","")}:{ns:=mget(scope,"xmlns:"+p,"")}
?ns==uri&&kxlname(n)==local{out<<n}
@kid:n.kids{kxns_walk(kid,scope,uri,local,out)}
@k:n.attrs{
?k=="xmlns"||pre(k,"xmlns:"){
?mhas(had,k){scope[k]:=saved[k]}:{mdel(scope,k)}
}
}
}
