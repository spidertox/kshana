# kjson.ksh — JSON parser/serializer written in KSHANA itself (v6.5.0).
# Import:  &"stdlib/kjson.ksh"        (path relative to your file)
# This is the runtime-in-KSHANA proof: the same job the C runtime does in
# js()/jget()/jnum()/jkeys()/jesc(), done as an importable KSHANA module.
# It is slower than the C builtins (string indexing is byte-wise and the
# parser is recursive descent over a global cursor); prefer the builtins
# for hot paths, use this when you want a real value tree you can walk,
# mutate and re-serialize.
#
# Value tree: KJson{kind,num,str,arr,obj}
#   kind -1 = error (str = message)   0 = null    1 = bool (num 0/1)
#   kind  2 = number (num)            3 = string  4 = array  5 = object
# API:
#   kjparse(s):KJson        parse; kind==-1 on invalid JSON
#   kjvalid(s):b            like js(s)
#   kjget(node,path):KJson  dotted path "a.b.0.c"; kind==-1 if missing
#   kjstr(node):s           scalar as string, like jget (arr/obj -> JSON)
#   kjnum(node):f           like jnum
#   kjkeys(node):as         object keys in insertion order, like jkeys
#   kjstringify(node):s     compact JSON text
#   kjesc(s):s              JSON string escaping, like jesc
#   kjnull() kjbool(b) kjint(i) kjfloat(f) kjstrv(s) kjarrv(a) kjobjv(m)
#   methods: node.get(path) node.str() node.num() node.keys()
#            node.stringify() node.isok()
# Differences from the C builtins (honest): numbers are stored as floats,
# so kjstr(kjparse("2.50")) is "2.5" where jget returns the raw "2.50",
# and integers above 2^53 lose precision. Nesting is capped at 200.
%KJson{kind:i,num:f,str:s,arr:aKJson,obj:mKJson}
kj_src:s:=""
kj_pos:i:=0
kj_depth:i:=0
kj_strerr:b:=false
$kj_err(msg:s):KJson{^KJson{-1,0.0,msg,[],{}}}
$kjnull():KJson{^KJson{0,0.0,"",[],{}}}
$kjbool(v:b):KJson{?v{^KJson{1,1.0,"",[],{}}}^KJson{1,0.0,"",[],{}}}
$kjint(v:i):KJson{^KJson{2,tf(v),"",[],{}}}
$kjfloat(v:f):KJson{^KJson{2,v,"",[],{}}}
$kjstrv(v:s):KJson{^KJson{3,0.0,v,[],{}}}
$kjarrv(v:aKJson):KJson{^KJson{4,0.0,"",v,{}}}
$kjobjv(v:mKJson):KJson{^KJson{5,0.0,"",[],v}}
$kj_ws(){*kj_src,kj_pos;~kj_pos<|kj_src|{c:=kj_src[kj_pos];?c==" "||c=="\t"||c=="\n"||c=="\r"{kj_pos+=1}:{!!}}}
$kj_peek():s{*kj_src,kj_pos;?kj_pos>=|kj_src|{^""}^kj_src[kj_pos]}
$kj_hexval(c:s):i{?c>="0"&&c<="9"{^ord(c)-48}?c>="a"&&c<="f"{^ord(c)-87}?c>="A"&&c<="F"{^ord(c)-55}^-1}
$kj_utf8(codep:i):s{
?codep<128{^chr(codep)}
?codep<2048{^chr(192+codep/64)+chr(128+codep%64)}
?codep<65536{^chr(224+codep/4096)+chr(128+(codep/64)%64)+chr(128+codep%64)}
^chr(240+codep/262144)+chr(128+(codep/4096)%64)+chr(128+(codep/64)%64)+chr(128+codep%64)}
$kj_hex4():i{*kj_src,kj_pos;?kj_pos+4>|kj_src|{^-1}v:=0;@i:0..3{h:=kj_hexval(kj_src[kj_pos+i]);?h<0{^-1}v:=v*16+h}kj_pos+=4;^v}
$kj_string():s{*kj_src,kj_pos,kj_strerr;kj_strerr:=false;kj_pos+=1;acc:="";~kj_pos<|kj_src|{c:=kj_src[kj_pos];kj_pos+=1;?c=="\""{^acc}?c=="\\"{
?kj_pos>=|kj_src|{kj_strerr:=true;^""}
e:=kj_src[kj_pos];kj_pos+=1
?e=="\""{acc+="\""}:?e=="\\"{acc+="\\"}:?e=="/"{acc+="/"}:?e=="b"{acc+=chr(8)}:?e=="f"{acc+=chr(12)}:?e=="n"{acc+="\n"}:?e=="r"{acc+="\r"}:?e=="t"{acc+="\t"}:?e=="u"{
codep:=kj_hex4();?codep<0{kj_strerr:=true;^""}
?codep>=55296&&codep<=56319{?kj_pos+1<|kj_src|&&kj_src[kj_pos]=="\\"&&kj_src[kj_pos+1]=="u"{kj_pos+=2;los:=kj_hex4();?los>=56320&&los<=57343{codep:=65536+(codep-55296)*1024+(los-56320)}:{kj_strerr:=true;^""}}:{kj_strerr:=true;^""}}
acc+=kj_utf8(codep)}:{kj_strerr:=true;^""}
}:{?ord(c)<32{kj_strerr:=true;^""}acc+=c}}kj_strerr:=true;^""}
$kj_number():KJson{*kj_src,kj_pos;start:=kj_pos;?kj_peek()=="-"{kj_pos+=1}
?kj_peek()=="0"{kj_pos+=1}:{~kj_peek()>="0"&&kj_peek()<="9"&&kj_peek()!=""{kj_pos+=1}}
?kj_peek()=="."{kj_pos+=1;?!(kj_peek()>="0"&&kj_peek()<="9"){^kj_err("bad number")}~kj_peek()>="0"&&kj_peek()<="9"&&kj_peek()!=""{kj_pos+=1}}
?kj_peek()=="e"||kj_peek()=="E"{kj_pos+=1;?kj_peek()=="+"||kj_peek()=="-"{kj_pos+=1}?!(kj_peek()>="0"&&kj_peek()<="9"){^kj_err("bad number")}~kj_peek()>="0"&&kj_peek()<="9"&&kj_peek()!=""{kj_pos+=1}}
txt:=kj_src[start:kj_pos];?txt==""||txt=="-"{^kj_err("bad number")}^KJson{2,tf(txt),"",[],{}}}
$kj_literal(word:s,node:KJson):KJson{*kj_src,kj_pos;?kj_src[kj_pos:kj_pos+|word|]==word{kj_pos+=|word|;^node}^kj_err("bad literal")}
$kj_value():KJson{*kj_depth,kj_strerr;kj_ws();c:=kj_peek();?c==""{^kj_err("unexpected end")}
kj_depth+=1;?kj_depth>200{kj_depth-=1;^kj_err("nesting too deep")}
r:=kjnull()
?c=="{"{r:=kj_object()}:?c=="["{r:=kj_array()}:?c=="\""{s:=kj_string();?kj_strerr{r:=kj_err("bad string")}:{r:=kjstrv(s)}}:?c=="t"{r:=kj_literal("true",kjbool(true))}:?c=="f"{r:=kj_literal("false",kjbool(false))}:?c=="n"{r:=kj_literal("null",kjnull())}:?c=="-"||(c>="0"&&c<="9"){r:=kj_number()}:{r:=kj_err("unexpected character")}
kj_depth-=1;^r}
$kj_array():KJson{*kj_pos;kj_pos+=1;items:aKJson:=[];kj_ws();?kj_peek()=="]"{kj_pos+=1;^kjarrv(items)}
~true{v:=kj_value();?v.kind<0{^v}items<<v;kj_ws();?kj_peek()==","{kj_pos+=1}:?kj_peek()=="]"{kj_pos+=1;^kjarrv(items)}:{^kj_err("expected , or ] in array")}}}
$kj_object():KJson{*kj_pos,kj_strerr;kj_pos+=1;obj:mKJson:={};kj_ws();?kj_peek()=="}"{kj_pos+=1;^kjobjv(obj)}
~true{kj_ws();?kj_peek()!="\""{^kj_err("object key must be a string")}k:=kj_string();?kj_strerr{^kj_err("bad string")}kj_ws();?kj_peek()!=":"{^kj_err("expected : in object")}kj_pos+=1;v:=kj_value();?v.kind<0{^v}obj[k]:=v;kj_ws();?kj_peek()==","{kj_pos+=1}:?kj_peek()=="}"{kj_pos+=1;^kjobjv(obj)}:{^kj_err("expected , or } in object")}}}
$kjparse(src:s):KJson{*kj_src,kj_pos,kj_depth;kj_src:=src;kj_pos:=0;kj_depth:=0;v:=kj_value();?v.kind<0{^v}kj_ws();?kj_pos!=|kj_src|{^kj_err("trailing characters")}^v}
$kjvalid(src:s):b{^kjparse(src).kind>=0}
$kjget(node:KJson,path:s):KJson{?path==""{^node}cur:=node;@part:sp(path,"."){?cur.kind==5{?mhas(cur.obj,part){cur:=cur.obj[part]}:{^kj_err("missing key: "+part)}}:?cur.kind==4{idxv:=ti(part);?ts(idxv)!=part||idxv<0||idxv>=|cur.arr|{^kj_err("missing index: "+part)}cur:=cur.arr[idxv]}:{^kj_err("path into scalar: "+part)}}^cur}
$kjesc(v:s):s{acc:="";?|v|==0{^""}@i:0..|v|-1{c:=v[i];o:=ord(c);?c=="\""{acc+="\\\""}:?c=="\\"{acc+="\\\\"}:?c=="\n"{acc+="\\n"}:?c=="\r"{acc+="\\r"}:?c=="\t"{acc+="\\t"}:?o<32{hx:="0123456789abcdef";acc+="\\u00"+hx[o/16]+hx[o%16]}:{acc+=c}}^acc}
$kjstringify(node:KJson):s{?=node.kind{-1{^""}0{^"null"}1{?node.num!=0.0{^"true"}^"false"}2{^ts(node.num)}3{^"\""+kjesc(node.str)+"\""}4{parts:as:=[];@v:node.arr{parts<<kjstringify(v)}^"["+jn(parts,",")+"]"}5{parts:as:=[];@k:mkeys(node.obj){parts<<"\""+kjesc(k)+"\":"+kjstringify(node.obj[k])}^"{"+jn(parts,",")+"}"}:{^""}}}
$kjstr(node:KJson):s{?=node.kind{-1{^""}0{^"null"}1{?node.num!=0.0{^"true"}^"false"}2{^ts(node.num)}3{^node.str}:{^kjstringify(node)}}}
$kjnum(node:KJson):f{?node.kind==2{^node.num}?node.kind==3{^tf(node.str)}^0.0}
$kjkeys(node:KJson):as{?node.kind==5{^mkeys(node.obj)}e:as:=[];^e}
$KJson.get(path:s):KJson{^kjget(self,path)}
$KJson.str():s{^kjstr(self)}
$KJson.num():f{^kjnum(self)}
$KJson.keys():as{^kjkeys(self)}
$KJson.stringify():s{^kjstringify(self)}
$KJson.isok():b{^self.kind>=0}
