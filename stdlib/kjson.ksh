# kjson.ksh — JSON parser/serializer written in KSHANA itself (v6.5.0).
# Import:  &"stdlib/kjson.ksh"        (path relative to your file)
# This is the runtime-in-KSHANA proof: the same job the C runtime does in
# js()/jget()/jnum()/jkeys()/jesc(), done as an importable KSHANA module.
# It is slower than the C builtins (recursive descent over a global
# cursor; v8.50 hot path uses ord()+cached length+slice segments,
# NOT s[i]/|s| per char -- both strlen the whole input, O(n^2));
# prefer the builtins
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
kj_len:i:=0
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
$kj_ws(){*kj_src,kj_len,kj_pos;~kj_pos<kj_len{c:=ord(kj_src,kj_pos);?c==32||c==9||c==10||c==13{kj_pos+=1}:{!!}}}
$kj_peek():i{*kj_src,kj_len,kj_pos;?kj_pos>=kj_len{^-1}^ord(kj_src,kj_pos)}
$kj_hexval(c:i):i{?c>=48&&c<=57{^c-48}?c>=97&&c<=102{^c-87}?c>=65&&c<=70{^c-55}^-1}
$kj_utf8(codep:i):s{
?codep<128{^chr(codep)}
?codep<2048{^chr(192+codep/64)+chr(128+codep%64)}
?codep<65536{^chr(224+codep/4096)+chr(128+(codep/64)%64)+chr(128+codep%64)}
^chr(240+codep/262144)+chr(128+(codep/4096)%64)+chr(128+(codep/64)%64)+chr(128+codep%64)}
$kj_hex4():i{*kj_src,kj_len,kj_pos;?kj_pos+4>kj_len{^-1}v:=0;@i:0..3{h:=kj_hexval(ord(kj_src,kj_pos+i));?h<0{^-1}v:=v*16+h}kj_pos+=4;^v}
$kj_string():s{*kj_src,kj_len,kj_pos,kj_strerr;kj_strerr:=false;kj_pos+=1;acc:="";seg:=kj_pos;~kj_pos<kj_len{c:=ord(kj_src,kj_pos);?c==34{acc+=kj_src[seg:kj_pos];kj_pos+=1;^acc}?c==92{
acc+=kj_src[seg:kj_pos];kj_pos+=1
?kj_pos>=kj_len{kj_strerr:=true;^""}
e:=ord(kj_src,kj_pos);kj_pos+=1
?e==34{acc+="\""}:?e==92{acc+="\\"}:?e==47{acc+="/"}:?e==98{acc+=chr(8)}:?e==102{acc+=chr(12)}:?e==110{acc+="\n"}:?e==114{acc+="\r"}:?e==116{acc+="\t"}:?e==117{
codep:=kj_hex4();?codep<0{kj_strerr:=true;^""}
?codep>=55296&&codep<=56319{?kj_pos+1<kj_len&&ord(kj_src,kj_pos)==92&&ord(kj_src,kj_pos+1)==117{kj_pos+=2;los:=kj_hex4();?los>=56320&&los<=57343{codep:=65536+(codep-55296)*1024+(los-56320)}:{kj_strerr:=true;^""}}:{kj_strerr:=true;^""}}
acc+=kj_utf8(codep)}:{kj_strerr:=true;^""}
seg:=kj_pos
}:{?c<32{kj_strerr:=true;^""}kj_pos+=1}}kj_strerr:=true;^""}
$kj_number():KJson{*kj_src,kj_pos;start:=kj_pos;?kj_peek()==45{kj_pos+=1}
?kj_peek()==48{kj_pos+=1}:{~kj_peek()>=48&&kj_peek()<=57{kj_pos+=1}}
?kj_peek()==46{kj_pos+=1;?!(kj_peek()>=48&&kj_peek()<=57){^kj_err("bad number")}~kj_peek()>=48&&kj_peek()<=57{kj_pos+=1}}
?kj_peek()==101||kj_peek()==69{kj_pos+=1;?kj_peek()==43||kj_peek()==45{kj_pos+=1}?!(kj_peek()>=48&&kj_peek()<=57){^kj_err("bad number")}~kj_peek()>=48&&kj_peek()<=57{kj_pos+=1}}
txt:=kj_src[start:kj_pos];?txt==""||txt=="-"{^kj_err("bad number")}^KJson{2,tf(txt),"",[],{}}}
$kj_literal(word:s,node:KJson):KJson{*kj_src,kj_pos;?kj_src[kj_pos:kj_pos+|word|]==word{kj_pos+=|word|;^node}^kj_err("bad literal")}
$kj_value():KJson{*kj_depth,kj_strerr;kj_ws();c:=kj_peek();?c<0{^kj_err("unexpected end")}
kj_depth+=1;?kj_depth>200{kj_depth-=1;^kj_err("nesting too deep")}
r:=kjnull()
?c==123{r:=kj_object()}:?c==91{r:=kj_array()}:?c==34{s:=kj_string();?kj_strerr{r:=kj_err("bad string")}:{r:=kjstrv(s)}}:?c==116{r:=kj_literal("true",kjbool(true))}:?c==102{r:=kj_literal("false",kjbool(false))}:?c==110{r:=kj_literal("null",kjnull())}:?c==45||(c>=48&&c<=57){r:=kj_number()}:{r:=kj_err("unexpected character")}
kj_depth-=1;^r}
$kj_array():KJson{*kj_pos;kj_pos+=1;items:aKJson:=[];kj_ws();?kj_peek()==93{kj_pos+=1;^kjarrv(items)}
~true{v:=kj_value();?v.kind<0{^v}items<<v;kj_ws();?kj_peek()==44{kj_pos+=1}:?kj_peek()==93{kj_pos+=1;^kjarrv(items)}:{^kj_err("expected , or ] in array")}}}
$kj_object():KJson{*kj_pos,kj_strerr;kj_pos+=1;obj:mKJson:={};kj_ws();?kj_peek()==125{kj_pos+=1;^kjobjv(obj)}
~true{kj_ws();?kj_peek()!=34{^kj_err("object key must be a string")}k:=kj_string();?kj_strerr{^kj_err("bad string")}kj_ws();?kj_peek()!=58{^kj_err("expected : in object")}kj_pos+=1;v:=kj_value();?v.kind<0{^v}obj[k]:=v;kj_ws();?kj_peek()==44{kj_pos+=1}:?kj_peek()==125{kj_pos+=1;^kjobjv(obj)}:{^kj_err("expected , or } in object")}}}
$kjparse(src:s):KJson{*kj_src,kj_len,kj_pos,kj_depth;kj_src:=src;kj_len:=|src|;kj_pos:=0;kj_depth:=0;v:=kj_value();?v.kind<0{^v}kj_ws();?kj_pos!=kj_len{^kj_err("trailing characters")}^v}
$kjvalid(src:s):b{^kjparse(src).kind>=0}
$kjget(node:KJson,path:s):KJson{?path==""{^node}cur:=node;@part:sp(path,"."){?cur.kind==5{?mhas(cur.obj,part){cur:=cur.obj[part]}:{^kj_err("missing key: "+part)}}:?cur.kind==4{idxv:=ti(part);?ts(idxv)!=part||idxv<0||idxv>=|cur.arr|{^kj_err("missing index: "+part)}cur:=cur.arr[idxv]}:{^kj_err("path into scalar: "+part)}}^cur}
$kjesc(v:s):s{n:=|v|;?n==0{^""}acc:="";seg:=0;@i:0..n-1{o:=ord(v,i);?o==34||o==92||o==10||o==13||o==9||o<32{acc+=v[seg:i];?o==34{acc+="\\\""}:?o==92{acc+="\\\\"}:?o==10{acc+="\\n"}:?o==13{acc+="\\r"}:?o==9{acc+="\\t"}:{hx:="0123456789abcdef";acc+="\\u00"+hx[o/16]+hx[o%16]}seg:=i+1}}acc+=v[seg:n];^acc}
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
