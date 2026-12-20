# kconf.ksh — TOML / YAML subset parsers in pure KSHANA (v7.2.0).
# Import:  &"stdlib/kconf.ksh"         (path relative to your file)
# Both return a flat ms map with dotted keys, values as strings:
#   ktoml("[server]\nport=8080\nhost=\"x\"")  -> {"server.port":"8080",
#                                                "server.host":"x"}
#   kyaml("server:\n  port: 8080\n")         -> same shape
# TOML subset: [section] and [a.b], [[array-of-tables]] -> name.0.key,
# key = value, dotted keys, "basic" and 'literal' strings (basic
# escapes \" \\ \n \t), multiline """basic""" and '''literal'''
# strings, inline tables {a=1, b={c=2}} flattened to dotted keys,
# arrays [1, "x"] kept raw (may span lines), ints/floats/bools/dates
# kept as written, # comments.
# YAML subset: indentation maps (any consistent indent), key: value,
# nested key: blocks, "- item" lists (keys become name.0, name.1;
# list of maps "- name: x" -> name.0.name), 'single'/"double" quoted
# scalars, flow maps/lists {a: 1, b: [x, y]} flattened, block scalars
# | literal / > folded with -/+ chomping, anchors &name + aliases
# *name (scalar or whole block), merge key <<: *name, # comments,
# true/false/null kept as written. No tags (rejected), no complex
# keys, no multi-document streams beyond a leading ---.
# Malformed lines throw (catchable ??{ }:{ }).

$kcstripcomment(line:s):s{
# cut at # outside quotes
inq:=""
i:=0
~i<|line|{
c:=line[i]
?inq!=""{
?c==inq{inq:=""}
}:?c=="\""||c=="'"{
inq:=c
}:?c=="#"{
^tr(line[:i])
}
i+=1
}
^tr(line)
}
$kcunquote(v:s):s{
?|v|>=2&&v[0]=="\""&&v[|v|-1]=="\""{
inner:=v[1:|v|-1]
out:=""
i:=0
~i<|inner|{
?inner[i]=="\\"&&i+1<|inner|{
n:=inner[i+1]
?=n{
"n"{out+="\n"}
"t"{out+="\t"}
"r"{out+="\r"}
:{out+=n}
}
i+=2
}:{
out+=inner[i]
i+=1
}
}
^out
}
?|v|>=2&&v[0]=="'"&&v[|v|-1]=="'"{
^rep(v[1:|v|-1],"''","'")
}
^v
}
# split on sep at bracket depth 0, outside quotes
$kcsplit(s:s,sep:s):as{
out:as:=[]
inq:=""
depth:=0
start:=0
i:=0
~i<|s|{
c:=s[i]
?inq!=""{
?c==inq{inq:=""}
}:?c=="\""||c=="'"{
inq:=c
}:?c=="["||c=="{"{
depth+=1
}:?c=="]"||c=="}"{
depth-=1
}:?depth==0&&c==sep{
out<<s[start:i]
start:=i+1
}
i+=1
}
out<<s[start:]
^out
}
# TOML inline table / YAML flow map+list flattening (recursive).
# mode "toml": pairs k=v ; mode "yaml": pairs k: v
$kcflow(out:ms,prefix:s,val:s,mode:s){
*kc_depth
kc_depth+=1
?kc_depth>64{kc_depth-=1;thr("kconf: flow nesting too deep (64)")}
val:=tr(val)
?pre(val,"{")&&suf(val,"}"){
inner:=tr(val[1:|val|-1])
?|inner|==0{kc_depth-=1;^}
@pair:kcsplit(inner,","){
?mode=="toml"{
eq:=0
~eq<|pair|&&pair[eq]!="="{eq+=1}
?eq>=|pair|{thr("kconf: bad inline table entry '"+tr(pair)+"'")}
k:=tr(pair[:eq])
parts:as:=[]
@p:sp(k,"."){parts<<kcunquote(tr(p))}
kcflow(out,prefix+"."+jn(parts,"."),tr(pair[eq+1:]),mode)
}:{
colon:=kcfindcolon(pair)
?colon<0{thr("kconf: bad flow map entry '"+tr(pair)+"'")}
kcflow(out,prefix+"."+kcunquote(tr(pair[:colon])),tr(pair[colon+1:]),mode)
}
}
kc_depth-=1
^
}
?pre(val,"[")&&suf(val,"]")&&mode=="yaml"{
inner:=tr(val[1:|val|-1])
?|inner|==0{kc_depth-=1;^}
idx:=0
@item:kcsplit(inner,","){
kcflow(out,prefix+"."+ts(idx),tr(item),mode)
idx+=1
}
kc_depth-=1
^
}
out[prefix]:=kcunquote(val)
kc_depth-=1
}
$ktoml(s:s):ms{
out:ms:={}
section:=""
arrcount:mi:={}
lines:=sp(s,"\n")
li:=0
~li<|lines|{
raw:=lines[li]
li+=1
line:=kcstripcomment(tr(raw))
?|line|==0{~~}
?pre(line,"[["){
?!suf(line,"]]"){thr("kconf: bad TOML array-of-tables '"+line+"'")}
name:=tr(line[2:|line|-2])
idx:=mget(arrcount,name,0)
arrcount[name]:=idx+1
section:=name+"."+ts(idx)
~~
}
?line[0]=="["{
?line[|line|-1]!="]"{thr("kconf: bad TOML section '"+line+"'")}
section:=tr(line[1:|line|-1])
~~
}
eq:=0
~eq<|line|&&line[eq]!="="{eq+=1}
?eq>=|line|{thr("kconf: bad TOML line '"+line+"'")}
key:=tr(line[:eq])
val:=tr(line[eq+1:])
parts:as:=[]
@p:sp(key,"."){parts<<kcunquote(tr(p))}
full:=jn(parts,".")
?section!=""{full:=section+"."+full}
# multiline strings
?pre(val,"\"\"\"")||pre(val,"'''"){
q:=val[:3]
body:=val[3:]
~!has(body,q)&&li<|lines|{
body+="\n"+lines[li]
li+=1
}
? !has(body,q){thr("kconf: unterminated multiline string")}
end:=0
~body[end:end+3]!=q{end+=1}
body:=body[:end]
?pre(body,"\n"){body:=body[1:]}
?q=="\"\"\""{
out[full]:=kcunquote("\""+rep(rep(body,"\\","\\\\"),"\"","\\\"")+"\"")
}:{
out[full]:=body
}
~~
}
# array spanning lines: join until brackets balance
?pre(val,"["){
depth:=0
@ci:0..|val|-1{
?val[ci]=="["{depth+=1}
?val[ci]=="]"{depth-=1}
}
~depth>0&&li<|lines|{
nxt:=kcstripcomment(tr(lines[li]))
li+=1
val+=" "+nxt
@ci2:0..|nxt|-1{
?nxt[ci2]=="["{depth+=1}
?nxt[ci2]=="]"{depth-=1}
}
}
}
?pre(val,"{"){
kcflow(out,full,val,"toml")
}:{
out[full]:=kcunquote(val)
}
}
^out
}
# --- YAML -----------------------------------------------------------
# stack of [indent, prefix] kept as parallel arrays
ky_ind:ai:=[]
ky_pre:as:=[]
ky_anchors:ms:={}
ky_copies:i:=0
kc_depth:i:=0
# copy anchor target (scalar at key, or block under key.) to dest
$kyalias(out:ms,anchors:ms,dest:s,name:s,merge:b){
*ky_copies
? !mhas(anchors,name){thr("kconf: unknown YAML anchor '*"+name+"'")}
src:=anchors[name]
?mhas(out,src){
?merge{
? !mhas(out,dest){out[dest]:=out[src]}
}:{
out[dest]:=out[src]
}
}
@k:out{
?pre(k,src+"."){
ky_copies+=1
?ky_copies>10000{thr("kconf: YAML alias expansion too large (10000)")}
nk:=dest+k[|src|:]
?merge{
? !mhas(out,nk){out[nk]:=out[k]}
}:{
out[nk]:=out[k]
}
}
}
}
# value assignment with anchor/alias/flow handling.
# Returns anchor name to bind to a following block, or "".
$kyvalue(out:ms,anchors:ms,dest:s,val:s):s{
val:=tr(val)
?pre(val,"&"){
sp1:=0
~sp1<|val|&&val[sp1]!=" "{sp1+=1}
aname:=val[1:sp1]
rest:=tr(val[sp1:])
?|rest|==0{
anchors[aname]:=dest
^aname
}
anchors[aname]:=dest
kyvalue(out,anchors,dest,rest)
^""
}
?pre(val,"*"){
kyalias(out,anchors,dest,tr(val[1:]),false)
^""
}
?pre(val,"!"){thr("kconf: YAML tags not supported")}
?pre(val,"{")||pre(val,"["){
kcflow(out,dest,val,"yaml")
^""
}
out[dest]:=kcunquote(val)
^""
}
$kyaml(s:s):ms{
*ky_ind
*ky_pre
*ky_anchors
out:ms:={}
ky_ind:ai:=[-1]
ky_pre:as:=[""]
ky_anchors:ms:={}
*ky_copies
ky_copies:=0
listcount:mi:={}
lines:=sp(s,"\n")
li:=0
~li<|lines|{
raw:=lines[li]
li+=1
?tr(raw)==""{~~}
?pre(tr(raw),"#"){~~}
?tr(raw)=="---"{~~}
?tr(raw)=="..."{!!}
indent:=0
~indent<|raw|&&raw[indent]==" "{indent+=1}
?indent<|raw|&&raw[indent]=="\t"{thr("kconf: YAML tabs not supported")}
line:=kcstripcomment(tr(raw))
?|line|==0{~~}
~|ky_ind|>1&&indent<=ky_ind[|ky_ind|-1]{
ky_ind:=ky_ind[:|ky_ind|-1]
ky_pre:=ky_pre[:|ky_pre|-1]
}
prefix:=ky_pre[|ky_pre|-1]
dest:=""
val:=""
isblock:=false
?pre(line,"- ")||line=="-"{
item:=tr(line[1:])
idx:=mget(listcount,prefix,0)
listcount[prefix]:=idx+1
base:=prefix+ts(idx)
?|item|==0{
ky_ind<<indent
ky_pre<<base+"."
~~
}
colon:=kcfindcolon(item)
?colon>0&&!pre(item,"{")&&!pre(item,"["){
k:=tr(item[:colon])
v:=tr(item[colon+1:])
?|v|>0{
kyvalue(out,ky_anchors,base+"."+k,v)
}
ky_ind<<indent
ky_pre<<base+"."
~~
}
dest:=base
val:=item
}:{
colon:=kcfindcolon(line)
?colon<0{thr("kconf: bad YAML line '"+line+"'")}
key:=kcunquote(tr(line[:colon]))
val:=tr(line[colon+1:])
?key=="<<"{
?!pre(val,"*"){thr("kconf: YAML merge key needs an alias")}
kyalias(out,ky_anchors,prefix[:|prefix|-1],tr(val[1:]),true)
~~
}
?|val|==0{
ky_ind<<indent
ky_pre<<prefix+key+"."
~~
}
?pre(val,"&")&&kcfindcolon(val)<0&&!has(val," "){
ky_anchors[val[1:]]:=prefix+key
ky_ind<<indent
ky_pre<<prefix+key+"."
~~
}
dest:=prefix+key
}
# block scalar | or > (optional -/+ chomping) at dest
?val=="|"||val==">"||val=="|-"||val==">-"||val=="|+"||val==">+"{
folded:=val[0]==">"
chomp:=""
?|val|>1{chomp:=val[1]}
block:as:=[]
bindent:=-1
~li<|lines|{
braw:=lines[li]
?tr(braw)==""{
block<<""
li+=1
~~
}
bind:=0
~bind<|braw|&&braw[bind]==" "{bind+=1}
?bind<=indent{!!}
?bindent<0{bindent:=bind}
?bind<bindent{!!}
block<<braw[bindent:]
li+=1
}
~|block|>0&&block[|block|-1]==""{block:=block[:|block|-1]}
text:=""
?folded{
@bi:0..|block|-1{
?block[bi]==""{
text+="\n"
}:{
?bi>0&&block[bi-1]!=""{text+=" "}
text+=block[bi]
}
}
}:{
text:=jn(block,"\n")
}
?chomp!="+"&&|block|>0{text+="\n"}
?chomp=="-"&&suf(text,"\n"){text:=text[:|text|-1]}
out[dest]:=text
~~
}
kyvalue(out,ky_anchors,dest,val)
}
^out
}
# colon that separates key/value: followed by space or end, outside quotes
$kcfindcolon(line:s):i{
inq:=""
i:=0
~i<|line|{
c:=line[i]
?inq!=""{
?c==inq{inq:=""}
}:?c=="\""||c=="'"{
inq:=c
}:?c==":"&&(i+1>=|line| || line[i+1]==" "){
^i
}
i+=1
}
^-1
}
