# kjwt.ksh — JWT HS256 sign/verify in pure KSHANA (v8.46.0).
# Import:  &"stdlib/kjwt.ksh"        (path relative to your file)
#
# Why not the sha256() builtin? KSHANA strings are NUL-truncated
# text, and HMAC feeds raw bytes back into the hash: the ipad/
# opad XOR blocks and the inner digest routinely contain 0x00
# (any secret byte 0x36/0x5c, ~12% of random digests), which a
# string cannot carry. So SHA-256 itself is implemented here
# over byte arrays (ai 0-255), arithmetic bitwise emulation
# (KSHANA has no bitwise operators, same approach as kcrc).
# kjwtsha256hex() cross-checks byte-identical against the
# sha256() builtin for text inputs in the v8.46 test suite.
# It is slower than the C builtin; JWTs are small, that is fine.
#
# Security rules enforced by kjwtverify (never optional):
#   - alg must be exactly "HS256". "none", "RS256", "hs256",
#     a missing alg, or a non-string alg are all rejected
#     before any signature work (alg-confusion protection).
#   - typ, when present, must be "JWT" (case-insensitive).
#   - signature must decode to exactly 32 bytes and is
#     compared in constant time (full 32-byte scan, no early
#     exit; only the length check branches early, and length
#     is not secret).
#   - exp/nbf/iat, when present, must be JSON numbers
#     (NumericDate); a string exp is rejected, not coerced.
#     exp: now must be < exp (+leeway). nbf: now >= nbf
#     (-leeway). iat: not in the future (+leeway).
#   - empty secret is rejected on both sign and verify.
#   - strict base64url: A-Za-z0-9-_ only, no padding, no
#     whitespace, length % 4 != 1. Header/payload must be
#     JSON objects. On any failure payload/header come back
#     empty — unverified claims are never handed out.
# The caller supplies `now` (epoch seconds) so verification
# is deterministic and testable; pass now() at the call site.
# Verification failure is error-as-value (Kjwt.ok/err), never
# a throw. Signing with a non-object payload or empty secret
# is a programmer error and throws "kjwt: ...".
#
# API:
#   kjwtsign(payload,secret):s        header {"alg":"HS256",
#                                     "typ":"JWT"}; payload is
#                                     a JSON object string
#   kjwtsignkid(payload,secret,kid):s same + "kid" header
#   kjwtverify(token,secret,now):Kjwt leeway 0
#   kjwtverifyl(token,secret,now,leeway):Kjwt
#     Kjwt{ok:b,payload:s,header:s,err:s} — payload/header are
#     the decoded JSON strings, only when ok is true
#   kjwtpeek(token):Kjwt              UNVERIFIED decode for
#     debugging/routing (e.g. reading kid before choosing a
#     key). ok=true means only "structurally decodable";
#     err always carries the UNVERIFIED warning. Never make
#     an authorization decision from peek output.
#   kjwthmacsha256(secret,msg):ai     raw 32-byte HMAC
#   kjwtnewsecret():s  fresh 32-byte secret as 64 hex chars
#                      (csprng builtin, v8.49)
#   kjwtsha256hex(s):s                pure-KSHANA SHA-256 hex
#   kjwtb64url(s):s                   base64url, no padding
#   kjwtb64urldec(s):s                "" on invalid input
#   kjwtb64urlvalid(s):b
# Limits: HS256 only (no RS256/ES256/EdDSA, no JWK/JWKS, no
# crit header extensions — a crit header is rejected), secret
# and payload are text (UTF-8 bytes are hashed as-is; a secret
# containing NUL cannot be expressed as a KSHANA string).
&"kjson.ksh"
%Kjwt{ok:b,payload:s,header:s,err:s}
kjw_k:ai:=[1116352408,1899447441,3049323471,3921009573,961987163,1508970993,2453635748,2870763221,3624381080,310598401,607225278,1426881987,1925078388,2162078206,2614888103,3248222580,3835390401,4022224774,264347078,604807628,770255983,1249150122,1555081692,1996064986,2554220882,2821834349,2952996808,3210313671,3336571891,3584528711,113926993,338241895,666307205,773529912,1294757372,1396182291,1695183700,1986661051,2177026350,2456956037,2730485921,2820302411,3259730800,3345764771,3516065817,3600352804,4094571909,275423344,430227734,506948616,659060556,883997877,958139571,1322822218,1537002063,1747873779,1955562222,2024104815,2227730452,2361852424,2428436474,2756734187,3204031479,3329325298]
kjw_pow2:ai:=[1,2,4,8,16,32,64,128,256,512,1024,2048,4096,8192,16384,32768,65536,131072,262144,524288,1048576,2097152,4194304,8388608,16777216,33554432,67108864,134217728,268435456,536870912,1073741824,2147483648,4294967296]
# 32-bit XOR / AND emulated arithmetically, bit by bit
$kjw_xor(a:i,b:i):i{
out:=0
bit:=1
@k:0..31{
?((a/bit)%2)!=((b/bit)%2){out+=bit}
bit*=2
}
^out
}
$kjw_and(a:i,b:i):i{
out:=0
bit:=1
@k:0..31{
?((a/bit)%2)==1&&((b/bit)%2)==1{out+=bit}
bit*=2
}
^out
}
$kjw_rotr(x:i,n:i):i{^x/kjw_pow2[n]+(x%kjw_pow2[n])*kjw_pow2[32-n]}
$kjw_bytes(s:s):ai{
out:ai:=[]
?|s|>0{@i:0..|s|-1{out<<ord(s,i)}}
^out
}
$kjw_str(b:ai):s{
out:=""
@x:b{?x==0{^out}out+=chr(x)}
^out
}
# SHA-256 over a byte array -> 32 digest bytes
$kjw_sha256(msg:ai):ai{
h:ai:=[1779033703,3144134277,1013904242,2773480762,1359893119,2600822924,528734635,1541459225]
m:ai:=[]
@x:msg{m<<x}
bitlen:=|msg|*8
m<<128
~(|m|%64)!=56{m<<0}
# 64-bit big-endian bit length (messages here are far below 2^29 bytes)
@i:0..3{m<<0}
m<<bitlen/16777216%256
m<<bitlen/65536%256
m<<bitlen/256%256
m<<bitlen%256
blk:=0
~blk<|m|{
w:ai:=[]
@i:0..15{w<<m[blk+4*i]*16777216+m[blk+4*i+1]*65536+m[blk+4*i+2]*256+m[blk+4*i+3]}
@i:16..63{
x:=w[i-15]
y:=w[i-2]
s0:=kjw_xor(kjw_xor(kjw_rotr(x,7),kjw_rotr(x,18)),x/8)
s1:=kjw_xor(kjw_xor(kjw_rotr(y,17),kjw_rotr(y,19)),y/1024)
w<<(w[i-16]+s0+w[i-7]+s1)%4294967296
}
a:=h[0];b:=h[1];c:=h[2];d:=h[3];e:=h[4];f:=h[5];g:=h[6];hh:=h[7]
@i:0..63{
bs1:=kjw_xor(kjw_xor(kjw_rotr(e,6),kjw_rotr(e,11)),kjw_rotr(e,25))
ch:=kjw_xor(kjw_and(e,f),kjw_and(4294967295-e,g))
t1:=(hh+bs1+ch+kjw_k[i]+w[i])%4294967296
bs0:=kjw_xor(kjw_xor(kjw_rotr(a,2),kjw_rotr(a,13)),kjw_rotr(a,22))
maj:=kjw_xor(kjw_xor(kjw_and(a,b),kjw_and(a,c)),kjw_and(b,c))
t2:=(bs0+maj)%4294967296
hh:=g;g:=f;f:=e;e:=(d+t1)%4294967296;d:=c;c:=b;b:=a;a:=(t1+t2)%4294967296
}
h[0]:=(h[0]+a)%4294967296;h[1]:=(h[1]+b)%4294967296
h[2]:=(h[2]+c)%4294967296;h[3]:=(h[3]+d)%4294967296
h[4]:=(h[4]+e)%4294967296;h[5]:=(h[5]+f)%4294967296
h[6]:=(h[6]+g)%4294967296;h[7]:=(h[7]+hh)%4294967296
blk+=64
}
out:ai:=[]
@i:0..7{
out<<h[i]/16777216%256
out<<h[i]/65536%256
out<<h[i]/256%256
out<<h[i]%256
}
^out
}
$kjwtsha256hex(s:s):s{
d:=kjw_sha256(kjw_bytes(s))
tab:="0123456789abcdef"
out:=""
@x:d{out+=tab[x/16]+tab[x%16]}
^out
}
# HMAC-SHA256 (RFC 2104) over byte arrays
$kjw_hmac(key:ai,msg:ai):ai{
k:ai:=[]
@x:key{k<<x}
?|k|>64{k=kjw_sha256(k)}
~|k|<64{k<<0}
inner:ai:=[]
outer:ai:=[]
@i:0..63{
inner<<kjw_xor(k[i],54)
outer<<kjw_xor(k[i],92)
}
@x:msg{inner<<x}
@x:kjw_sha256(inner){outer<<x}
^kjw_sha256(outer)
}
$kjwthmacsha256(secret:s,msg:s):ai{^kjw_hmac(kjw_bytes(secret),kjw_bytes(msg))}
# base64url (RFC 4648 s5), no padding
kjw_b64tab:s:="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
$kjw_b64e(b:ai):s{
out:=""
i:=0
~i<|b|{
v:=b[i]*65536
?i+1<|b|{v+=b[i+1]*256}
?i+2<|b|{v+=b[i+2]}
out+=kjw_b64tab[v/262144%64]+kjw_b64tab[v/4096%64]
?i+1<|b|{out+=kjw_b64tab[v/64%64]}
?i+2<|b|{out+=kjw_b64tab[v%64]}
i+=3
}
^out
}
$kjw_b64val(c:s):i{
o:=ord(c)
?o>=65&&o<=90{^o-65}
?o>=97&&o<=122{^o-71}
?o>=48&&o<=57{^o+4}
?c=="-"{^62}
?c=="_"{^63}
^-1
}
$kjwtb64urlvalid(s:s):b{
?|s|%4==1{^false}
?|s|>0{@i:0..|s|-1{?kjw_b64val(s[i])<0{^false}}}
^true
}
# strict decode; caller checks kjwtb64urlvalid first
$kjw_b64d(s:s):ai{
out:ai:=[]
i:=0
~i<|s|{
rem:=|s|-i
?rem>=4{
v:=kjw_b64val(s[i])*262144+kjw_b64val(s[i+1])*4096+kjw_b64val(s[i+2])*64+kjw_b64val(s[i+3])
out<<v/65536%256
out<<v/256%256
out<<v%256
i+=4
}:?rem==3{
v:=kjw_b64val(s[i])*262144+kjw_b64val(s[i+1])*4096+kjw_b64val(s[i+2])*64
out<<v/65536%256
out<<v/256%256
i+=3
}:{
v:=kjw_b64val(s[i])*262144+kjw_b64val(s[i+1])*4096
out<<v/65536%256
i+=2
}
}
^out
}
$kjwtb64url(s:s):s{^kjw_b64e(kjw_bytes(s))}
$kjwtb64urldec(s:s):s{
?!kjwtb64urlvalid(s){^""}
^kjw_str(kjw_b64d(s))
}
$kjw_isobj(j:s):b{
t:=tr(j)
?|t|<2{^false}
^t[0]=="{"&&js(t)
}
$kjw_fail(msg:s):Kjwt{^Kjwt{false,"","","kjwt: "+msg}}
$kjw_sign(header:s,payload:s,secret:s):s{
?!kjw_isobj(payload){thr("kjwt: payload must be a JSON object")}
?|secret|==0{thr("kjwt: empty secret")}
input:=kjwtb64url(header)+"."+kjwtb64url(payload)
^input+"."+kjw_b64e(kjw_hmac(kjw_bytes(secret),kjw_bytes(input)))
}
$kjwtsign(payload:s,secret:s):s{
^kjw_sign("{\"alg\":\"HS256\",\"typ\":\"JWT\"}",payload,secret)
}
$kjwtsignkid(payload:s,secret:s,kid:s):s{
^kjw_sign("{\"alg\":\"HS256\",\"typ\":\"JWT\",\"kid\":\""+jesc(kid)+"\"}",payload,secret)
}
# structural split + decode shared by verify/peek.
# Returns Kjwt with ok=false+err, or ok=true and payload/header
# set and err holding the raw signature segment for verify.
$kjw_split(token:s):Kjwt{
parts:=sp(token,".")
?|parts|!=3{^kjw_fail("malformed token (want header.payload.signature)")}
@i:0..2{
?|parts[i]|==0{^kjw_fail("malformed token (empty segment)")}
?!kjwtb64urlvalid(parts[i]){^kjw_fail("malformed token (bad base64url)")}
}
header:=kjw_str(kjw_b64d(parts[0]))
payload:=kjw_str(kjw_b64d(parts[1]))
?!kjw_isobj(header){^kjw_fail("malformed header (not a JSON object)")}
?!kjw_isobj(payload){^kjw_fail("malformed payload (not a JSON object)")}
^Kjwt{true,payload,header,parts[2]}
}
$kjwtpeek(token:s):Kjwt{
r:=kjw_split(token)
?!r.ok{^r}
^Kjwt{true,r.payload,r.header,"kjwt: UNVERIFIED decode - do not trust"}
}
$kjwtverifyl(token:s,secret:s,now:i,leeway:i):Kjwt{
?|secret|==0{^kjw_fail("empty secret")}
?leeway<0{^kjw_fail("negative leeway")}
r:=kjw_split(token)
?!r.ok{^r}
header:=r.header
payload:=r.payload
sigseg:=r.err
# type-aware claim extraction via kjson: the jget() builtin
# returns unquoted text, so a string "exp" would look numeric
hn:=kjparse(header)
pn:=kjparse(payload)
?hn.kind!=5{^kjw_fail("malformed header (not a JSON object)")}
?pn.kind!=5{^kjw_fail("malformed payload (not a JSON object)")}
# alg confusion protection: exactly HS256, checked first
alg:=kjget(hn,"alg")
?alg.kind==-1{^kjw_fail("missing alg (only HS256 accepted)")}
?alg.kind!=3||alg.str!="HS256"{
shown:=alg.str
?alg.kind!=3{shown:=kjstringify(alg)}
^kjw_fail("unsupported alg \""+shown+"\" (only HS256 accepted)")
}
?kjget(hn,"crit").kind!=-1{^kjw_fail("crit header not supported")}
typ:=kjget(hn,"typ")
?typ.kind!=-1&&(typ.kind!=3||lo(typ.str)!="jwt"){
^kjw_fail("unsupported typ (want \"JWT\")")
}
sig:=kjw_b64d(sigseg)
?|sig|!=32{^kjw_fail("bad signature (want 32 bytes, got "+ts(|sig|)+")")}
parts:=sp(token,".")
want:=kjw_hmac(kjw_bytes(secret),kjw_bytes(parts[0]+"."+parts[1]))
# constant-time compare: always scan all 32 bytes
diff:=0
@i:0..31{diff+=kjw_xor(sig[i],want[i])}
?diff!=0{^kjw_fail("bad signature")}
nowf:=tf(now)
leewayf:=tf(leeway)
exp:=kjget(pn,"exp")
?exp.kind!=-1{
?exp.kind!=2{^kjw_fail("exp is not a number")}
?nowf>=exp.num+leewayf{^kjw_fail("token expired")}
}
nbf:=kjget(pn,"nbf")
?nbf.kind!=-1{
?nbf.kind!=2{^kjw_fail("nbf is not a number")}
?nowf+leewayf<nbf.num{^kjw_fail("token not yet valid (nbf)")}
}
iat:=kjget(pn,"iat")
?iat.kind!=-1{
?iat.kind!=2{^kjw_fail("iat is not a number")}
?iat.num>nowf+leewayf{^kjw_fail("iat in future")}
}
^Kjwt{true,payload,header,""}
}
$kjwtverify(token:s,secret:s,now:i):Kjwt{^kjwtverifyl(token,secret,now,0)}

# fresh HS256 secret: 32 OS-CSPRNG bytes as hex (v8.49 csprng
# builtin); throws if the OS secure source is unavailable
# (never falls back to rnd())
$kjwtnewsecret():s{
s:=csprnghex(32)
?|s|!=64{thr("kjwt: CSPRNG unavailable: "+fe())}
^s
}
