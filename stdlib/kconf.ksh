# kconf.ksh — TOML / YAML subset parsers in pure KSHANA (v7.1.0).
# Import:  &"stdlib/kconf.ksh"         (path relative to your file)
# Both return a flat ms map with dotted keys, values as strings:
#   ktoml("[server]\nport=8080\nhost=\"x\"")  -> {"server.port":"8080",
#                                                "server.host":"x"}
#   kyaml("server:\n  port: 8080\n")         -> same shape
# TOML subset: [section] and [a.b], key = value, dotted keys,
# "basic" and 'literal' strings (basic escapes \" \\ \n \t),
# ints/floats/bools kept as written, arrays [1, "x"] kept raw,
# # comments. No multiline strings, inline tables, dates-as-dates
# (kept raw), or [[array-of-tables]] (throws).
# YAML subset: indentation maps (any consistent indent), key: value,
# nested key: blocks, "- item" lists (keys become name.0, name.1;
# list of maps "- name: x" -> name.0.name), 'single'/"double" quoted
# scalars, # comments, true/false/null kept as written. No anchors,
# tags, multiline |/> blocks, or flow {} (flow kept raw as string).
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
$ktoml(s:s):ms{
out:ms:={}
section:=""
@raw:sp(s,"\n"){
line:=kcstripcomment(tr(raw))
?|line|==0{~~}
?pre(line,"[["){thr("kconf: TOML [[array-of-tables]] not supported")}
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
# dotted key parts may be quoted; strip quotes per part
parts:as:=[]
@p:sp(key,"."){parts<<kcunquote(tr(p))}
full:=jn(parts,".")
?section!=""{full:=section+"."+full}
out[full]:=kcunquote(val)
}
^out
}
# --- YAML -----------------------------------------------------------
# stack of [indent, prefix] kept as parallel arrays
ky_ind:ai:=[]
ky_pre:as:=[]
$kyaml(s:s):ms{
*ky_ind
*ky_pre
out:ms:={}
ky_ind:ai:=[-1]
ky_pre:as:=[""]
listcount:mi:={}
@raw:sp(s,"\n"){
?tr(raw)==""{~~}
?pre(tr(raw),"#"){~~}
?tr(raw)=="---"{~~}
indent:=0
~indent<|raw|&&raw[indent]==" "{indent+=1}
?indent<|raw|&&raw[indent]=="\t"{thr("kconf: YAML tabs not supported")}
line:=kcstripcomment(tr(raw))
?|line|==0{~~}
# pop stack to parent level
~|ky_ind|>1&&indent<=ky_ind[|ky_ind|-1]{
ky_ind:=ky_ind[:|ky_ind|-1]
ky_pre:=ky_pre[:|ky_pre|-1]
}
prefix:=ky_pre[|ky_pre|-1]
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
# "- key: value" starts a map inside the list item
colon:=kcfindcolon(item)
?colon>0{
k:=tr(item[:colon])
v:=tr(item[colon+1:])
?|v|>0{out[base+"."+k]:=kcunquote(v)}
ky_ind<<indent
ky_pre<<base+"."
~~
}
out[base]:=kcunquote(item)
~~
}
colon:=kcfindcolon(line)
?colon<0{thr("kconf: bad YAML line '"+line+"'")}
key:=kcunquote(tr(line[:colon]))
val:=tr(line[colon+1:])
?|val|==0{
ky_ind<<indent
ky_pre<<prefix+key+"."
}:{
out[prefix+key]:=kcunquote(val)
}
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
