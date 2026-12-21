# ktmpl.ksh — HTML escaping + {{template}} in pure KSHANA (v8.18.0).
# Import:  &"stdlib/ktmpl.ksh"       (path relative to your file)
# API:
#   ktesc(s):s          HTML-escape & < > " '
#   ktunesc(s):s        unescape named + numeric entities
#   ktrender(tpl,vars:ms):s
#     {{name}}  -> HTML-escaped value (missing -> "")
#     {{{name}}} -> raw value (no escaping)
#     {{! comment}} -> removed
$ktesc(s:s):s{
out:=""
@i:0..|s|-1{
c:=s[i]
?c=="&"{out+="&amp;"}
:?c=="<"{out+="&lt;"}
:?c==">"{out+="&gt;"}
:?c=="\""{out+="&quot;"}
:?c=="'"{out+="&#39;"}
:{out+=c}
}
^out
}
$ktunesc(s:s):s{
out:=""
i:=0
~i<|s|{
?s[i]=="&"{
semi:=-1
j:=i+1
~j<|s|&&j<i+12{
?s[j]==";"{semi:=j;!!}
j+=1
}
?semi>0{
ent:=s[i+1:semi]
?ent=="amp"{out+="&";i:=semi+1;~~}
?ent=="lt"{out+="<";i:=semi+1;~~}
?ent=="gt"{out+=">";i:=semi+1;~~}
?ent=="quot"{out+="\"";i:=semi+1;~~}
?ent=="apos"||ent=="#39"{out+="'";i:=semi+1;~~}
?|ent|>1&&ent[0]=="#"{
num:=ent[1:]
ok:=true
@k:0..|num|-1{?!dig(num[k]){ok:=false}}
?ok&&|num|>0{
out+=uchr(ti(num))
i:=semi+1
~~
}
}
}
}
out+=s[i]
i+=1
}
^out
}
$ktrender(tpl:s,vars:ms):s{
out:=""
i:=0
~i<|tpl|{
?i+1<|tpl|&&tpl[i]=="{"&&tpl[i+1]=="{"{
raw:=i+2<|tpl|&&tpl[i+2]=="{"
start:=i+2
?raw{start:=i+3}
close:="}}"
?raw{close:="}}}"}
# find close
end:=-1
j:=start
~j+|close|<=|tpl|{
?tpl[j:j+|close|]==close{end:=j;!!}
j+=1
}
?end<0{
out+=tpl[i:]
i:=|tpl|
~~
}
name:=tr(tpl[start:end])
?|name|>0&&name[0]=="!"{
name:=""
}:{
val:=mget(vars,name,"")
?raw{out+=val}:{out+=ktesc(val)}
}
i:=end+|close|
}:{
out+=tpl[i]
i+=1
}
}
^out
}
