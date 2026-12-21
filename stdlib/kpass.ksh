# kpass.ksh — password hashing in pure KSHANA (v8.48.0).
# Import:  &"stdlib/kpass.ksh"        (path relative to your file)
#
# PBKDF2-HMAC-SHA256 (RFC 8018 s5.2) over byte arrays,
# reusing kjwt.ksh's byte-array SHA-256/HMAC machinery
# (imported below). Strings cannot carry the raw bytes
# involved (HMAC pads and intermediate U values routinely
# contain 0x00 and KSHANA strings truncate at NUL), which is
# why the sha256() builtin cannot do this.
#
# Speed: PBKDF2 needs thousands of HMACs, and kjwt's
# per-bit arithmetic XOR is too slow for a meaningful work
# factor, so the iteration loop here uses two standard
# optimizations on top of kjwt's constants/primitives:
#   - HMAC midstates: the ipad/opad blocks are compressed
#     once per password; each iteration is then 2 SHA-256
#     compressions instead of 4.
#   - a 64K byte-XOR table built at import (~11 ms; AND is
#     derived as (a+b-xor)/2), replacing 32-step bit loops.
# U1 of each block still goes through kjwt's generic
# kjw_hmac; the test suite checks the fast path byte-for-
# byte against hashlib.pbkdf2_hmac and published vectors.
# Even so, pure-KSHANA SHA-256 is far slower than native
# code: calibrate the iteration count to the device with
# kpassmeasure/kpasscalibrate instead of copying a native
# number. OWASP's current PBKDF2-HMAC-SHA256 guidance is
# 600,000 iterations (kpassowaspiters()); at pure-KSHANA
# speed that is minutes, not milliseconds, so a calibrated
# count that takes ~250-500 ms here is a much smaller work
# factor than the same wall time buys natively. For
# high-value password storage prefer a native argon2id /
# bcrypt / PBKDF2 from the platform when one is available;
# kpass is the correct, portable, dependency-free option
# inside KSHANA, with the work factor stated honestly.
#
# Encoded format (PHC-style, this module's exact grammar):
#   $pbkdf2-sha256$i=<iters>$<salt-b64>$<hash-b64>
# <iters> is decimal, no sign, no leading zeros, 1..5000000
# (the cap is a denial-of-service guard: verify() reads the
# count from the stored string, so a crafted record must not
# be able to demand unbounded work). <salt-b64>/<hash-b64>
# are standard-alphabet base64 (A-Za-z0-9+/) with NO padding,
# canonical (re-encoding the decoded bytes must reproduce
# the segment exactly). Salt is 8..64 bytes, hash 16..64
# bytes (32 by default). Anything else is malformed.
#
# API:
#   kpasshash(password,salt,iters):s
#     salt is a byte array (ai 0-255), 16+ bytes recommended.
#     Use kpassnewsalt() (csprng builtin, v8.49) for a fresh
#     16-byte salt, or kpasshashnew(password,iters) to hash
#     with a fresh salt in one call; rnd() is NOT suitable.
#     Encode/decode salt bytes for transport with
#     kpassb64enc/kpassb64dec.
#   kpasshashx(password,salt,iters,dklen):s   dklen 16..64
#   kpassderive(password,salt,iters,dklen):ai raw PBKDF2
#     primitive (salt 1..64 bytes, dklen 1..64; the record
#     functions above enforce salt >= 8, dklen >= 16)
#   kpassverify(password,encoded):b
#     constant-time hash comparison (full scan, no early
#     exit; only length/parse checks branch early and those
#     are not secret). Never throws: any malformed record,
#     empty password or wrong password is simply false.
#   kpassparse(encoded):Kpass{ok,iters,salt,hash,err}
#     error-as-value inspection of a stored record.
#   kpassneedsrehash(encoded,miniters):b
#     true when the record is malformed, uses fewer than
#     miniters iterations, or a non-default hash length —
#     i.e. replace it at next successful login (or force a
#     reset when malformed, since verify() will fail).
#   kpasscalibrate(sampleiters,elapsedms,targetms):i
#     pure helper: caller times a sample derivation, this
#     extrapolates the count for the target wall time,
#     clamped to 1..5000000.
#   kpassmeasure(targetms):i
#     convenience wrapper timing itself with clock() on a
#     dummy password/salt (adaptive sample, ~100 ms), with
#     a floor of 1000 iterations so a very slow device does
#     not silently get a trivial work factor; the result
#     may therefore exceed targetms on slow hardware. Use
#     kpasscalibrate for exact caller-controlled timing.
#   kpassb64enc(bytes):s / kpassb64dec(s):ai (throws on
#     invalid) / kpassb64valid(s):b
#   kpassowaspiters():i  600000 (see speed note above)
#   kpassmaxiters():i    5000000 (DoS cap, enforced in
#     hash, derive and parse/verify alike)
# Generation with an empty/overlong (>1024 bytes) password,
# bad salt, bad iters or bad dklen is a programmer error
# and throws "kpass: ...". Passwords are hashed as their
# UTF-8 bytes; a password containing NUL cannot be
# expressed as a KSHANA string. Rate limiting, lockout and
# breach-password screening are the caller's job.
&"kjwt.ksh"
%Kpass{ok:b,iters:i,salt:ai,hash:ai,err:s}
kp_b64tab:s:="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
kp_xtab:ai:=[]
# ---- byte-XOR table (built at import, ~11 ms) ----
@a:0..255{
@b:0..255{
out:=0
p:=1
x:=a;y:=b
@k:0..7{
?x%2!=y%2{out+=p}
x/=2;y/=2;p*=2
}
kp_xtab<<out
}
}
$kp_xor(a:i,b:i):i{
^kp_xtab[(a%256)*256+(b%256)]+kp_xtab[((a/256)%256)*256+((b/256)%256)]*256+kp_xtab[((a/65536)%256)*256+((b/65536)%256)]*65536+kp_xtab[(a/16777216)*256+(b/16777216)]*16777216
}
# a+b = xor + 2*and, so AND comes free once XOR is known
$kp_and(a:i,b:i):i{^(a+b-kp_xor(a,b))/2}
# ---- SHA-256 compression over one 64-byte block ----
# Same round function as kjw_sha256, factored out so HMAC
# midstates can be reused across PBKDF2 iterations.
$kp_compress(h:ai,blk:ai):ai{
w:ai:=[]
@i:0..15{w<<blk[4*i]*16777216+blk[4*i+1]*65536+blk[4*i+2]*256+blk[4*i+3]}
@i:16..63{
x:=w[i-15]
y:=w[i-2]
s0:=kp_xor(kp_xor(kjw_rotr(x,7),kjw_rotr(x,18)),x/8)
s1:=kp_xor(kp_xor(kjw_rotr(y,17),kjw_rotr(y,19)),y/1024)
w<<(w[i-16]+s0+w[i-7]+s1)%4294967296
}
a:=h[0];b:=h[1];c:=h[2];d:=h[3];e:=h[4];f:=h[5];g:=h[6];hh:=h[7]
@i:0..63{
bs1:=kp_xor(kp_xor(kjw_rotr(e,6),kjw_rotr(e,11)),kjw_rotr(e,25))
ch:=kp_xor(kp_and(e,f),kp_and(4294967295-e,g))
t1:=(hh+bs1+ch+kjw_k[i]+w[i])%4294967296
bs0:=kp_xor(kp_xor(kjw_rotr(a,2),kjw_rotr(a,13)),kjw_rotr(a,22))
maj:=kp_xor(kp_xor(kp_and(a,b),kp_and(a,c)),kp_and(b,c))
t2:=(bs0+maj)%4294967296
hh:=g;g:=f;f:=e;e:=(d+t1)%4294967296;d:=c;c:=b;b:=a;a:=(t1+t2)%4294967296
}
out:ai:=[]
out<<(h[0]+a)%4294967296;out<<(h[1]+b)%4294967296
out<<(h[2]+c)%4294967296;out<<(h[3]+d)%4294967296
out<<(h[4]+e)%4294967296;out<<(h[5]+f)%4294967296
out<<(h[6]+g)%4294967296;out<<(h[7]+hh)%4294967296
^out
}
$kp_iv():ai{^[1779033703,3144134277,1013904242,2773480762,1359893119,2600822924,528734635,1541459225]}
# HMAC key schedule exactly as kjw_hmac: hash long keys,
# zero-pad to the 64-byte block, XOR with ipad/opad.
$kp_pads(key:ai):aai{
k:ai:=[]
@x:key{k<<x}
?|k|>64{k:=kjw_sha256(k)}
~|k|<64{k<<0}
inner:ai:=[]
outer:ai:=[]
@i:0..63{
inner<<kp_xor(k[i],54)
outer<<kp_xor(k[i],92)
}
^[inner,outer]
}
# One PBKDF2 iteration after U1: HMAC over a 32-byte U.
# Inner/outer messages are 64 (pad block, already folded
# into the midstate) + 32 bytes, so the final block is
# U || 0x80 || 0*23 || bitlen 768 as 64-bit big-endian.
$kp_iter(ih:ai,oh:ai,u:ai):ai{
blk:ai:=[]
@x:u{blk<<x}
blk<<128
@i:0..22{blk<<0}
@i:0..5{blk<<0}
blk<<3
blk<<0
h:=kp_compress(ih,blk)
blk2:ai:=[]
@i:0..7{
blk2<<h[i]/16777216%256
blk2<<h[i]/65536%256
blk2<<h[i]/256%256
blk2<<h[i]%256
}
blk2<<128
@i:0..22{blk2<<0}
@i:0..5{blk2<<0}
blk2<<3
blk2<<0
h2:=kp_compress(oh,blk2)
out:ai:=[]
@i:0..7{
out<<h2[i]/16777216%256
out<<h2[i]/65536%256
out<<h2[i]/256%256
out<<h2[i]%256
}
^out
}
$kp_check(password:s,salt:ai,iters:i,dklen:i){
?|password|==0{thr("kpass: empty password")}
?|password|>1024{thr("kpass: password too long (max 1024 bytes)")}
?|salt|<1|| |salt|>64{thr("kpass: salt must be 1..64 bytes")}
@x:salt{?x<0||x>255{thr("kpass: salt bytes must be 0..255")}}
?iters<1||iters>5000000{thr("kpass: iters must be 1..5000000")}
?dklen<1||dklen>64{thr("kpass: dklen must be 1..64")}
}
$kpassderive(password:s,salt:ai,iters:i,dklen:i):ai{
kp_check(password,salt,iters,dklen)
pw:=kjw_bytes(password)
pads:=kp_pads(pw)
ih:=kp_compress(kp_iv(),pads[0])
oh:=kp_compress(kp_iv(),pads[1])
out:ai:=[]
block:=1
~|out|<dklen{
msg:ai:=[]
@x:salt{msg<<x}
msg<<block/16777216%256
msg<<block/65536%256
msg<<block/256%256
msg<<block%256
u:=kjw_hmac(pw,msg)
t:ai:=[]
@x:u{t<<x}
@i:2..iters{
u:=kp_iter(ih,oh,u)
@j:0..31{t[j]:=kp_xor(t[j],u[j])}
}
@x:t{?|out|<dklen{out<<x}}
block+=1
}
^out
}
# ---- base64 (standard alphabet, no padding, strict) ----
$kpassb64enc(b:ai):s{
out:=""
i:=0
~i<|b|{
v:=b[i]*65536
?i+1<|b|{v+=b[i+1]*256}
?i+2<|b|{v+=b[i+2]}
out+=kp_b64tab[v/262144%64]+kp_b64tab[v/4096%64]
?i+1<|b|{out+=kp_b64tab[v/64%64]}
?i+2<|b|{out+=kp_b64tab[v%64]}
i+=3
}
^out
}
$kp_b64val(c:s):i{
o:=ord(c)
?o>=65&&o<=90{^o-65}
?o>=97&&o<=122{^o-71}
?o>=48&&o<=57{^o+4}
?c=="+"{^62}
?c=="/"{^63}
^-1
}
$kpassb64valid(s:s):b{
?|s|==0|| |s|%4==1{^false}
@i:0..|s|-1{?kp_b64val(s[i])<0{^false}}
# canonical: unused trailing bits must be zero, which
# re-encoding the decoded bytes checks exactly
^kpassb64enc(kp_b64d(s))==s
}
$kp_b64d(s:s):ai{
out:ai:=[]
i:=0
~i<|s|{
rem:=|s|-i
?rem>=4{
v:=kp_b64val(s[i])*262144+kp_b64val(s[i+1])*4096+kp_b64val(s[i+2])*64+kp_b64val(s[i+3])
out<<v/65536%256
out<<v/256%256
out<<v%256
i+=4
}:?rem==3{
v:=kp_b64val(s[i])*262144+kp_b64val(s[i+1])*4096+kp_b64val(s[i+2])*64
out<<v/65536%256
out<<v/256%256
i+=3
}:{
v:=kp_b64val(s[i])*262144+kp_b64val(s[i+1])*4096
out<<v/65536%256
i+=2
}
}
^out
}
$kpassb64dec(s:s):ai{
?!kpassb64valid(s){thr("kpass: invalid base64")}
^kp_b64d(s)
}
# ---- encoded record ----
$kpasshashx(password:s,salt:ai,iters:i,dklen:i):s{
# record policy is stricter than the raw derive primitive:
# stored records need a real salt and a full-size hash
?|salt|<8{thr("kpass: salt must be 8..64 bytes (16+ recommended, from a CSPRNG)")}
?dklen<16{thr("kpass: dklen must be 16..64")}
dk:=kpassderive(password,salt,iters,dklen)
^"$pbkdf2-sha256$i="+ts(iters)+"$"+kpassb64enc(salt)+"$"+kpassb64enc(dk)
}
$kpasshash(password:s,salt:ai,iters:i):s{^kpasshashx(password,salt,iters,32)}
# fresh 16-byte salt from the OS CSPRNG (v8.49 csprng builtin);
# throws if the OS secure source is unavailable (never falls
# back to rnd())
$kpassnewsalt():ai{
s:=csprng(16)
?|s|!=16{thr("kpass: CSPRNG unavailable: "+fe())}
^s
}
$kpasshashnew(password:s,iters:i):s{^kpasshash(password,kpassnewsalt(),iters)}
$kp_fail(msg:s):Kpass{^Kpass{false,0,[],[],"kpass: "+msg}}
$kpassparse(encoded:s):Kpass{
parts:=sp(encoded,"$")
# "$pbkdf2-sha256$i=N$salt$hash" splits to 5 parts, first ""
?|parts|!=5||parts[0]!=""{^kp_fail("malformed record (want $pbkdf2-sha256$i=<iters>$<salt-b64>$<hash-b64>)")}
?parts[1]!="pbkdf2-sha256"{^kp_fail("unsupported algorithm \""+parts[1]+"\" (only pbkdf2-sha256)")}
?|parts[2]|<3||parts[2][0]!="i"||parts[2][1]!="="{^kp_fail("malformed iteration count")}
digits:=""
@i:2..|parts[2]|-1{digits+=parts[2][i]}
?|digits|>1&&digits[0]=="0"{^kp_fail("malformed iteration count (leading zero)")}
iters:=0
@i:0..|digits|-1{
o:=ord(digits,i)
?o<48||o>57{^kp_fail("malformed iteration count")}
iters:=iters*10+(o-48)
?iters>5000000{^kp_fail("iteration count over cap 5000000 (DoS guard)")}
}
?iters<1{^kp_fail("malformed iteration count")}
?!kpassb64valid(parts[3]){^kp_fail("malformed salt base64")}
?!kpassb64valid(parts[4]){^kp_fail("malformed hash base64")}
salt:=kp_b64d(parts[3])
hash:=kp_b64d(parts[4])
?|salt|<8|| |salt|>64{^kp_fail("salt must be 8..64 bytes")}
?|hash|<16|| |hash|>64{^kp_fail("hash must be 16..64 bytes")}
^Kpass{true,iters,salt,hash,""}
}
$kpassverify(password:s,encoded:s):b{
?|password|==0|| |password|>1024{^false}
r:=kpassparse(encoded)
?!r.ok{^false}
dk:=kpassderive(password,r.salt,r.iters,|r.hash|)
# constant-time compare: always scan the whole hash
diff:=0
@i:0..|r.hash|-1{diff+=kp_xor(dk[i],r.hash[i])}
^diff==0
}
$kpassneedsrehash(encoded:s,miniters:i):b{
r:=kpassparse(encoded)
?!r.ok{^true}
^r.iters<miniters|| |r.hash|!=32
}
# ---- calibration ----
$kpasscalibrate(sampleiters:i,elapsedms:f,targetms:f):i{
?sampleiters<1{thr("kpass: sampleiters must be >= 1")}
?elapsedms<=0.0||targetms<=0.0{thr("kpass: elapsedms/targetms must be > 0")}
n:=ti(tf(sampleiters)*targetms/elapsedms)
?n<1{n:=1}
?n>5000000{n:=5000000}
^n
}
$kpassmeasure(targetms:i):i{
?targetms<1{thr("kpass: targetms must be >= 1")}
salt:ai:=[0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15]
sample:=10
elapsed:=0.0
~elapsed<100.0&&sample<=6400{
t0:=clock()
kpassderive("kpass-calibration",salt,sample,32)
elapsed:=(clock()-t0)*1000.0
?elapsed<100.0{sample*=4}
}
n:=kpasscalibrate(sample,elapsed,tf(targetms))
?n<1000{n:=1000}
^n
}
$kpassowaspiters():i{^600000}
$kpassmaxiters():i{^5000000}
