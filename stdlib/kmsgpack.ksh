# kmsgpack.ksh — MessagePack binary serialization in pure KSHANA
# (v8.41.0). Import: &"stdlib/kmsgpack.ksh" (path relative to file)
#
# Encoded form is a byte array (ai, each 0-255), NOT a string:
# KSHANA strings are C strings and cannot hold a NUL byte
# (chr(0) == ""), while MessagePack payloads contain 0x00 routinely
# (e.g. int 256 = cd 01 00). This is the same bytes-end-to-end
# pattern kws.ksh uses for websocket frames. kmhex/kmunhex convert
# to/from hex text when a string form is needed (files, logs, JSON).
#
# Value tree: KMsg{kind,ival,fval,str,bytes,arr,obj}
#   kind -1 = error (str = message)   0 = nil      1 = bool (ival 0/1)
#   kind  2 = int (ival, int64)       3 = float (fval; ival = 32/64 width)
#   kind  4 = str (str)               5 = bin (bytes)
#   kind  6 = array (arr)             7 = map (obj, string keys)
#   kind  8 = ext (ival = type -128..127, bytes = payload)
# API:
#   kmnil() kmbool(b) kmint(i) kmfloat(f) kmfloat32(f) kmstr(s)
#   kmbin(bytes:ai) kmarr(a:aKMsg) kmmap(m:mKMsg) kmext(type,bytes)
#   kmenc(node):ai      canonical smallest encoding; [] on error
#                       (error node anywhere in the tree, bad byte
#                       value, ext type out of range)
#   kmdec(bytes:ai):KMsg  strict: kind==-1 on invalid/truncated/
#                       trailing input, never crashes
#   kmdeclen(bytes):i   bytes consumed by first value, -1 on error
#                       (streaming: slice and decode the rest)
#   kmhex(bytes):s / kmunhex(s):ai / kmhexok(s):b
#   kmget(node,path):KMsg  dotted path "a.b.0.c", kind==-1 if missing
#   kmkeys(node):as        map keys in insertion order
#   methods: node.enc() node.isok() node.get(path) node.keys()
#
# Coverage: positive/negative fixint, uint/int 8/16/32/64,
# float32/64 (encode width from constructor/decode, default 64;
# float32 encode rounds to nearest, ties to even), fixstr/str8/16/32,
# bin8/16/32, fixarray/array16/32, fixmap/map16/32, true/false/nil,
# fixext1/2/4/8/16 + ext8/16/32. Encoding always picks the smallest
# representation. Nesting is capped at 200 on decode.
#
# Honest limitations (type-system driven, all error-as-value):
#   - uint64 values above 2^63-1 do not fit KSHANA's int64 and
#     decode as kind==-1; kmint covers the full int64 range.
#   - Map keys must be strings; other key types decode as kind==-1.
#   - A str payload containing a NUL byte, or invalid UTF-8,
#     decodes as kind==-1 (KSHANA strings cannot hold NUL; use bin
#     for arbitrary bytes). Duplicate map keys: last value wins.
#   - NaN encodes as the canonical quiet NaN (payload/sign lost);
#     -0.0 keeps its sign. The decoder cursor is global state, so
#     kmdec is not thread-safe and cannot be nested (same as kjson).
%KMsg{kind:i,ival:i,fval:f,str:s,bytes:ai,arr:aKMsg,obj:mKMsg}
km_src:ai:=[]
km_pos:i:=0
km_depth:i:=0
km_encerr:b:=false
km_norma:f:=0.0
km_norme:i:=0
$km_err(msg:s):KMsg{^KMsg{-1,0,0.0,msg,[],[],{}}}
$kmnil():KMsg{^KMsg{0,0,0.0,"",[],[],{}}}
$kmbool(v:b):KMsg{?v{^KMsg{1,1,0.0,"",[],[],{}}}^KMsg{1,0,0.0,"",[],[],{}}}
$kmint(v:i):KMsg{^KMsg{2,v,0.0,"",[],[],{}}}
$kmfloat(v:f):KMsg{^KMsg{3,64,v,"",[],[],{}}}
$kmfloat32(v:f):KMsg{^KMsg{3,32,v,"",[],[],{}}}
$kmstr(v:s):KMsg{^KMsg{4,0,0.0,v,[],[],{}}}
$kmbin(v:ai):KMsg{^KMsg{5,0,0.0,"",v,[],{}}}
$kmarr(v:aKMsg):KMsg{^KMsg{6,0,0.0,"",[],v,{}}}
$kmmap(v:mKMsg):KMsg{^KMsg{7,0,0.0,"",[],[],v}}
$kmext(t:i,v:ai):KMsg{^KMsg{8,t,0.0,"",v,[],{}}}
$km_ubytes(v:i,n:i):ai{
tmp:ai:=[]
@i:0..n-1{tmp<<v%256;v:=v/256}
out:ai:=[]
i:=n-1
~i>=0{out<<tmp[i];i-=1}
^out
}
$km_fdiv256(v:i):i{
q:=v/256
?v<0&&v%256!=0{q-=1}
^q
}
$km_sbytes(v:i,n:i):ai{
tmp:ai:=[]
@i:0..n-1{tmp<<((v%256)+256)%256;v:=km_fdiv256(v)}
out:ai:=[]
i:=n-1
~i>=0{out<<tmp[i];i-=1}
^out
}
$km_cat(out:ai,part:ai):ai{@b:part{out<<b}^out}
$km_strhdr(n:i):ai{
?n<32{^[160+n]}
?n<=255{^km_cat([217],km_ubytes(n,1))}
?n<=65535{^km_cat([218],km_ubytes(n,2))}
^km_cat([219],km_ubytes(n,4))
}
$km_binhdr(n:i):ai{
?n<=255{^km_cat([196],km_ubytes(n,1))}
?n<=65535{^km_cat([197],km_ubytes(n,2))}
^km_cat([198],km_ubytes(n,4))
}
$km_arrhdr(n:i):ai{
?n<16{^[144+n]}
?n<=65535{^km_cat([220],km_ubytes(n,2))}
^km_cat([221],km_ubytes(n,4))
}
$km_maphdr(n:i):ai{
?n<16{^[128+n]}
?n<=65535{^km_cat([222],km_ubytes(n,2))}
^km_cat([223],km_ubytes(n,4))
}
$km_exthdr(n:i):ai{
?n==1{^[212]}
?n==2{^[213]}
?n==4{^[214]}
?n==8{^[215]}
?n==16{^[216]}
?n<=255{^km_cat([199],km_ubytes(n,1))}
?n<=65535{^km_cat([200],km_ubytes(n,2))}
^km_cat([201],km_ubytes(n,4))
}
$km_intenc(v:i):ai{
?v>=0{
?v<128{^[v]}
?v<=255{^km_cat([204],km_ubytes(v,1))}
?v<=65535{^km_cat([205],km_ubytes(v,2))}
?v<=4294967295{^km_cat([206],km_ubytes(v,4))}
^km_cat([207],km_ubytes(v,8))
}
?v>=-32{^[256+v]}
?v>=-128{^km_cat([208],km_sbytes(v,1))}
?v>=-32768{^km_cat([209],km_sbytes(v,2))}
?v>=-2147483648{^km_cat([210],km_sbytes(v,4))}
^km_cat([211],km_sbytes(v,8))
}
$km_norm(a:f){
*km_norma,km_norme
e:=0
~a>=2.0{a:=a/2.0;e+=1}
~a<1.0{a:=a*2.0;e-=1}
km_norma:=a
km_norme:=e
}
$km_sign(f:f):i{
?f<0.0{^1}
?f==0.0&&1.0/f<0.0{^1}
^0
}
$km_f64enc(f:f):ai{
sign:=km_sign(f)
biased:=0
mant:=0
?f!=f{
biased:=2047
mant:=2251799813685248
}:?f>0.0&&1.0/f==0.0||f<0.0&&1.0/f==0.0{
biased:=2047
}:?f!=0.0{
a:=f
?a<0.0{a:=0.0-a}
km_norm(a)
e:=km_norme
?e+1023>=1{
biased:=e+1023
mant:=ti((km_norma-1.0)*pow(2.0,52.0))
}:{
mant:=ti(km_norma*pow(2.0,tf(e+1074)))
}
}
out:ai:=[203,sign*128+biased/16,(biased%16)*16+mant/281474976710656]
^km_cat(out,km_ubytes(mant%281474976710656,6))
}
$km_roundhe(x:f):i{
fl:=floor(x)
d:=x-fl
?d>0.5{fl+=1.0}
?d==0.5&&ti(fl)%2==1{fl+=1.0}
^ti(fl)
}
$km_f32enc(f:f):ai{
sign:=km_sign(f)
biased:=0
mant:=0
?f!=f{
biased:=255
mant:=4194304
}:?f>0.0&&1.0/f==0.0||f<0.0&&1.0/f==0.0{
biased:=255
}:?f!=0.0{
a:=f
?a<0.0{a:=0.0-a}
km_norm(a)
e:=km_norme
?e>127{
biased:=255
}:?e>=-126{
mant:=km_roundhe((km_norma-1.0)*pow(2.0,23.0))
?mant==8388608{mant:=0;e+=1}
?e>127{biased:=255;mant:=0}:{biased:=e+127}
}:{
x:=km_norma
k:=e+149
~k>0{x:=x*2.0;k-=1}
~k<0{x:=x/2.0;k+=1}
mant:=km_roundhe(x)
?mant==8388608{biased:=1;mant:=0}
}
}
out:ai:=[202,sign*128+biased/2,(biased%2)*128+mant/65536]
^km_cat(out,km_ubytes(mant%65536,2))
}
$km_bytesok(v:ai):b{
@b:v{?b<0||b>255{^false}}
^true
}
$km_enc(node:KMsg):ai{
*km_encerr
out:ai:=[]
?=node.kind{
-1{km_encerr:=true}
0{out<<192}
1{?node.ival!=0{out<<195}:{out<<194}}
2{out:=km_intenc(node.ival)}
3{?node.ival==32{out:=km_f32enc(node.fval)}:{out:=km_f64enc(node.fval)}}
4{
out:=km_strhdr(|node.str|)
@i:0..|node.str|-1{out<<ord(node.str[i])}
}
5{
?!km_bytesok(node.bytes){km_encerr:=true}:{out:=km_cat(km_binhdr(|node.bytes|),node.bytes)}
}
6{
out:=km_arrhdr(|node.arr|)
@v:node.arr{out:=km_cat(out,km_enc(v))}
}
7{
out:=km_maphdr(|node.obj|)
@k:mkeys(node.obj){
out:=km_cat(out,km_enc(kmstr(k)))
out:=km_cat(out,km_enc(node.obj[k]))
}
}
8{
?node.ival<-128||node.ival>127||!km_bytesok(node.bytes){km_encerr:=true}:{
out:=km_exthdr(|node.bytes|)
out:=km_cat(out,km_sbytes(node.ival,1))
out:=km_cat(out,node.bytes)
}
}
:{km_encerr:=true}
}
^out
}
$kmenc(node:KMsg):ai{
*km_encerr
km_encerr:=false
out:=km_enc(node)
?km_encerr{e:ai:=[];^e}
^out
}
$km_need(n:i):b{^km_pos+n<=|km_src|}
$km_u(n:i):i{
*km_src,km_pos
v:=0
@i:0..n-1{v:=v*256+km_src[km_pos];km_pos+=1}
^v
}
$km_i(n:i):i{
*km_src,km_pos
v:=km_src[km_pos]
km_pos+=1
?v>=128{v-=256}
@i:1..n-1{v:=v*256+km_src[km_pos];km_pos+=1}
^v
}
$km_scale(mant:i,e:i):f{
v:=tf(mant)
~e>0{v:=v*2.0;e-=1}
~e<0{v:=v/2.0;e+=1}
^v
}
$km_strval(n:i):KMsg{
*km_src,km_pos
?!km_need(n){^km_err("truncated str")}
s:=""
@i:0..n-1{
b:=km_src[km_pos+i]
?b==0{^km_err("str contains NUL byte (use bin)")}
s+=chr(b)
}
km_pos+=n
?!uvalid(s){^km_err("str is not valid UTF-8")}
^kmstr(s)
}
$km_binval(n:i):KMsg{
*km_src,km_pos
?!km_need(n){^km_err("truncated bin")}
out:ai:=[]
@i:0..n-1{out<<km_src[km_pos+i]}
km_pos+=n
^kmbin(out)
}
$km_extval(n:i):KMsg{
*km_src,km_pos
?!km_need(1+n){^km_err("truncated ext")}
t:=km_i(1)
out:ai:=[]
@i:0..n-1{out<<km_src[km_pos+i]}
km_pos+=n
^kmext(t,out)
}
$km_arrval(n:i):KMsg{
*km_depth
?!km_need(n){^km_err("truncated array")}
km_depth+=1
?km_depth>200{km_depth-=1;^km_err("nesting too deep")}
items:aKMsg:=[]
@i:0..n-1{
v:=km_value()
?v.kind<0{km_depth-=1;^v}
items<<v
}
km_depth-=1
^kmarr(items)
}
$km_mapval(n:i):KMsg{
*km_depth
?!km_need(2*n){^km_err("truncated map")}
km_depth+=1
?km_depth>200{km_depth-=1;^km_err("nesting too deep")}
obj:mKMsg:={}
@i:0..n-1{
k:=km_value()
?k.kind<0{km_depth-=1;^k}
?k.kind!=4{km_depth-=1;^km_err("map key must be a string")}
?!km_need(1){km_depth-=1;^km_err("truncated map")}
v:=km_value()
?v.kind<0{km_depth-=1;^v}
obj[k.str]:=v
}
km_depth-=1
^kmmap(obj)
}
$km_f32val():KMsg{
*km_src,km_pos
?!km_need(4){^km_err("truncated float32")}
b0:=km_src[km_pos]
b1:=km_src[km_pos+1]
mant:=(b1%128)*65536+km_src[km_pos+2]*256+km_src[km_pos+3]
km_pos+=4
biased:=(b0%128)*2+b1/128
?biased==255{
?mant!=0{^kmfloat32(0.0/0.0)}
?b0>=128{^kmfloat32(-1.0/0.0)}
^kmfloat32(1.0/0.0)
}
v:=0.0
?biased==0{v:=km_scale(mant,-149)}:{v:=km_scale(mant+8388608,biased-150)}
?b0>=128{v:=v*-1.0}
^kmfloat32(v)
}
$km_f64val():KMsg{
*km_src,km_pos
?!km_need(8){^km_err("truncated float64")}
b0:=km_src[km_pos]
b1:=km_src[km_pos+1]
mant:=b1%16
@i:2..7{mant:=mant*256+km_src[km_pos+i]}
km_pos+=8
biased:=(b0%128)*16+b1/16
?biased==2047{
?mant!=0{^kmfloat(0.0/0.0)}
?b0>=128{^kmfloat(-1.0/0.0)}
^kmfloat(1.0/0.0)
}
v:=0.0
?biased==0{v:=km_scale(mant,-1074)}:{v:=km_scale(mant+4503599627370496,biased-1075)}
?b0>=128{v:=v*-1.0}
^kmfloat(v)
}
$km_value():KMsg{
*km_src,km_pos
?!km_need(1){^km_err("unexpected end")}
b:=km_src[km_pos]
km_pos+=1
?b<128{^kmint(b)}
?b>=224{^kmint(b-256)}
?b<144{^km_mapval(b-128)}
?b<160{^km_arrval(b-144)}
?b<192{^km_strval(b-160)}
?=b{
192{^kmnil()}
193{^km_err("reserved byte 0xc1")}
194{^kmbool(false)}
195{^kmbool(true)}
196{?!km_need(1){^km_err("truncated bin8")}^km_binval(km_u(1))}
197{?!km_need(2){^km_err("truncated bin16")}^km_binval(km_u(2))}
198{?!km_need(4){^km_err("truncated bin32")}^km_binval(km_u(4))}
199{?!km_need(1){^km_err("truncated ext8")}^km_extval(km_u(1))}
200{?!km_need(2){^km_err("truncated ext16")}^km_extval(km_u(2))}
201{?!km_need(4){^km_err("truncated ext32")}^km_extval(km_u(4))}
202{^km_f32val()}
203{^km_f64val()}
204{?!km_need(1){^km_err("truncated uint8")}^kmint(km_u(1))}
205{?!km_need(2){^km_err("truncated uint16")}^kmint(km_u(2))}
206{?!km_need(4){^km_err("truncated uint32")}^kmint(km_u(4))}
207{
?!km_need(8){^km_err("truncated uint64")}
v:=0
@i:0..7{
d:=km_src[km_pos]
km_pos+=1
?v>(9223372036854775807-d)/256{^km_err("uint64 exceeds int64 range")}
v:=v*256+d
}
^kmint(v)
}
208{?!km_need(1){^km_err("truncated int8")}^kmint(km_i(1))}
209{?!km_need(2){^km_err("truncated int16")}^kmint(km_i(2))}
210{?!km_need(4){^km_err("truncated int32")}^kmint(km_i(4))}
211{?!km_need(8){^km_err("truncated int64")}^kmint(km_i(8))}
212{^km_extval(1)}
213{^km_extval(2)}
214{^km_extval(4)}
215{^km_extval(8)}
216{^km_extval(16)}
217{?!km_need(1){^km_err("truncated str8")}^km_strval(km_u(1))}
218{?!km_need(2){^km_err("truncated str16")}^km_strval(km_u(2))}
219{?!km_need(4){^km_err("truncated str32")}^km_strval(km_u(4))}
220{?!km_need(2){^km_err("truncated array16")}^km_arrval(km_u(2))}
221{?!km_need(4){^km_err("truncated array32")}^km_arrval(km_u(4))}
222{?!km_need(2){^km_err("truncated map16")}^km_mapval(km_u(2))}
223{?!km_need(4){^km_err("truncated map32")}^km_mapval(km_u(4))}
:{^km_err("invalid marker")}
}
}
$km_decinit(bytes:ai):b{
*km_src,km_pos,km_depth
?!km_bytesok(bytes){^false}
km_src:=bytes
km_pos:=0
km_depth:=0
^true
}
$kmdec(bytes:ai):KMsg{
?!km_decinit(bytes){^km_err("byte value out of range 0-255")}
?|bytes|==0{^km_err("empty input")}
v:=km_value()
?v.kind<0{^v}
?km_pos!=|bytes|{^km_err("trailing bytes")}
^v
}
$kmdeclen(bytes:ai):i{
?!km_decinit(bytes){^-1}
?|bytes|==0{^-1}
v:=km_value()
?v.kind<0{^-1}
^km_pos
}
$kmhex(bytes:ai):s{
?!km_bytesok(bytes){^""}
hx:="0123456789abcdef"
out:=""
@b:bytes{out+=hx[b/16]+hx[b%16]}
^out
}
$km_hexval(c:s):i{
?c>="0"&&c<="9"{^ord(c)-48}
?c>="a"&&c<="f"{^ord(c)-87}
?c>="A"&&c<="F"{^ord(c)-55}
^-1
}
$kmhexok(s:s):b{
?|s|%2!=0{^false}
@i:0..|s|-1{?km_hexval(s[i])<0{^false}}
^true
}
$kmunhex(s:s):ai{
out:ai:=[]
?!kmhexok(s){^out}
i:=0
~i<|s|{out<<km_hexval(s[i])*16+km_hexval(s[i+1]);i+=2}
^out
}
$kmget(node:KMsg,path:s):KMsg{
?path==""{^node}
cur:=node
@part:sp(path,"."){
?cur.kind==7{
?mhas(cur.obj,part){cur:=cur.obj[part]}:{^km_err("missing key: "+part)}
}:?cur.kind==6{
idxv:=ti(part)
?ts(idxv)!=part||idxv<0||idxv>=|cur.arr|{^km_err("missing index: "+part)}
cur:=cur.arr[idxv]
}:{^km_err("path into scalar: "+part)}
}
^cur
}
$kmkeys(node:KMsg):as{
?node.kind==7{^mkeys(node.obj)}
e:as:=[]
^e
}
$KMsg.enc():ai{^kmenc(self)}
$KMsg.isok():b{^self.kind>=0}
$KMsg.get(path:s):KMsg{^kmget(self,path)}
$KMsg.keys():as{^kmkeys(self)}
