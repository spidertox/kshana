# kotp.ksh — HOTP/TOTP one-time passwords in pure KSHANA (v8.47.0).
# Import:  &"stdlib/kotp.ksh"        (path relative to your file)
#
# RFC 4226 HOTP + RFC 6238 TOTP with SHA-1, SHA-256 and
# SHA-512, base32 secrets (RFC 4648, the authenticator-app
# format), otpauth:// provisioning URLs, and windowed
# verification. Everything is pure KSHANA over byte arrays
# (ai 0-255): SHA-256+HMAC byte machinery is reused from
# kjwt.ksh (imported below), SHA-1 and SHA-512 are
# implemented here. SHA-512 words are hi/lo pairs of 32-bit
# halves because KSHANA ints are signed 64-bit and the
# algorithm needs unsigned 64-bit wrap arithmetic.
# Strings cannot carry the raw bytes involved (HMAC pads,
# digests and decoded secrets routinely contain 0x00 and
# KSHANA strings truncate at NUL), which is why the sha1()/
# sha256() builtins cannot do this and secrets travel as
# base32 text outside, byte arrays inside.
#
# API (secret is base32 text, case-insensitive, spaces and
# hyphens ignored, padding optional; algo is "SHA1",
# "SHA256" or "SHA512", "-" tolerated; digits is 6 or 8):
#   kotphotp(secret,counter):s        SHA1, 6 digits
#   kotphotpx(secret,counter,digits,algo):s
#   kotptotp(secret,now):s            SHA1, 6 digits, 30s
#   kotptotpx(secret,now,period,digits,algo):s
#   kotpverify(secret,code,now):b     SHA1/6/30, window 1
#   kotpverifyx(secret,code,now,period,digits,algo,window):b
#   kotpmatchtotp(secret,code,now,period,digits,algo,window):i
#     matched time step, or -1. Store it and reject reuse:
#     replay protection is the caller's job (RFC 6238 s5.2).
#   kotpmatchhotp(secret,code,counter,digits,algo,window):i
#     matched counter >= counter within window look-ahead,
#     or -1 (resync: store matched+1 as the next counter).
#   kotpurl(issuer,account,secret,digits,period,algo):s
#     otpauth://totp/... provisioning URL (QR-code payload)
#   kotpurlhotp(issuer,account,secret,counter,digits,algo):s
#   kotpb32dec(s):ai / kotpb32enc(bytes):s / kotpb32valid(s):b
#   kotpnewsecret():s   fresh 20-byte secret, base32 (v8.49)
#   kotpnewsecretx(n):s fresh n-byte secret (16..64), base32
#   kotpsha1hex(s):s / kotpsha512hex(s):s  pure-KSHANA digests
# The caller supplies `now` (epoch seconds) so verification
# is deterministic and testable; pass now() at the call site.
# Generation with a bad secret/algo/digits/period/counter is
# a programmer error and throws "kotp: ...". Verification
# never throws: any bad input is simply false / -1, and the
# code comparison scans the whole window without early exit.
# `window` is steps accepted on each side of now (0..10);
# 1 is the usual clock-skew allowance. Secrets should be at
# least 16 random bytes (128 bits, RFC 4226 s4): generate one
# with kotpnewsecret() (csprng builtin, v8.49) or encode
# caller bytes with kotpb32enc. Pure-KSHANA SHA-512 is the
# slowest path
# (hi/lo pairs); SHA1/SHA256 are fine for login-time checks.
&"kjwt.ksh"
&"kurl.ksh"
ko_b32tab:s:="ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"
ko_k512hi:ai:=[1116352408,1899447441,3049323471,3921009573,961987163,1508970993,2453635748,2870763221,3624381080,310598401,607225278,1426881987,1925078388,2162078206,2614888103,3248222580,3835390401,4022224774,264347078,604807628,770255983,1249150122,1555081692,1996064986,2554220882,2821834349,2952996808,3210313671,3336571891,3584528711,113926993,338241895,666307205,773529912,1294757372,1396182291,1695183700,1986661051,2177026350,2456956037,2730485921,2820302411,3259730800,3345764771,3516065817,3600352804,4094571909,275423344,430227734,506948616,659060556,883997877,958139571,1322822218,1537002063,1747873779,1955562222,2024104815,2227730452,2361852424,2428436474,2756734187,3204031479,3329325298,3391569614,3515267271,3940187606,4118630271,116418474,174292421,289380356,460393269,685471733,852142971,1017036298,1126000580,1288033470,1501505948,1607167915,1816402316]
ko_k512lo:ai:=[3609767458,602891725,3964484399,2173295548,4081628472,3053834265,2937671579,3664609560,2734883394,1164996542,1323610764,3590304994,4068182383,991336113,633803317,3479774868,2666613458,944711139,2341262773,2007800933,1495990901,1856431235,3175218132,2198950837,3999719339,766784016,2566594879,3203337956,1034457026,2466948901,3758326383,168717936,1188179964,1546045734,1522805485,2643833823,2343527390,1014477480,1206759142,344077627,1290863460,3158454273,3505952657,106217008,3606008344,1432725776,1467031594,851169720,3100823752,1363258195,3750685593,3785050280,3318307427,3812723403,2003034995,3602036899,1575990012,1125592928,2716904306,442776044,593698344,3733110249,2999351573,3815920427,3928383900,566280711,3454069534,4000239992,1914138554,2731055270,3203993006,320620315,587496836,1086792851,365543100,2618297676,3409855158,4234509866,987167468,1246189591]
# ---- base32 (RFC 4648) over byte arrays ----
$ko_b32val(c:s):i{
o:=ord(up(c))
?o>=65&&o<=90{^o-65}
?o>=50&&o<=55{^o-24}
^-1
}
# normalized secret text, or "" when invalid
$ko_b32norm(s:s):s{
out:=""
?|s|>0{
@i:0..|s|-1{
c:=s[i]
?c!=" "&&c!="-"&&c!="="{
?ko_b32val(c)<0{^""}
out+=up(c)
}
}
}
# "=" may only trail: anything after the first pad is invalid
seenpad:=false
?|s|>0{
@i:0..|s|-1{
?s[i]=="="{seenpad:=true}:?seenpad&&s[i]!=" "&&s[i]!="-"{^""}
}
}
r:=|out|%8
?r==1||r==3||r==6{^""}
^out
}
$kotpb32valid(s:s):b{^|ko_b32norm(s)|>0}
$kotpb32dec(s:s):ai{
n:=ko_b32norm(s)
?|n|==0{thr("kotp: invalid base32 secret")}
out:ai:=[]
acc:=0
bits:=0
@i:0..|n|-1{
acc=acc*32+ko_b32val(n[i])
bits+=5
?bits>=8{
bits-=8
out<<(acc/kjw_pow2[bits])%256
acc=acc%kjw_pow2[bits]
}
}
^out
}
$kotpb32enc(b:ai):s{
out:=""
acc:=0
bits:=0
@x:b{
?x<0||x>255{thr("kotp: byte out of range in kotpb32enc")}
acc=acc*256+x
bits+=8
~bits>=5{
bits-=5
out+=ko_b32tab[(acc/kjw_pow2[bits])%32]
}
acc=acc%kjw_pow2[bits]
}
?bits>0{out+=ko_b32tab[(acc*kjw_pow2[5-bits])%32]}
~|out|%8!=0{out+="="}
^out
}
# ---- SHA-1 over a byte array -> 20 digest bytes ----
$ko_rotl(x:i,n:i):i{^(x*kjw_pow2[n])%4294967296+x/kjw_pow2[32-n]}
$ko_sha1(msg:ai):ai{
h:ai:=[1732584193,4023233417,2562383102,271733878,3285377520]
m:ai:=[]
@x:msg{m<<x}
bitlen:=|msg|*8
m<<128
~(|m|%64)!=56{m<<0}
@i:0..3{m<<0}
m<<bitlen/16777216%256
m<<bitlen/65536%256
m<<bitlen/256%256
m<<bitlen%256
blk:=0
~blk<|m|{
w:ai:=[]
@i:0..15{w<<m[blk+4*i]*16777216+m[blk+4*i+1]*65536+m[blk+4*i+2]*256+m[blk+4*i+3]}
@i:16..79{
w<<ko_rotl(kjw_xor(kjw_xor(w[i-3],w[i-8]),kjw_xor(w[i-14],w[i-16])),1)
}
a:=h[0];b:=h[1];c:=h[2];d:=h[3];e:=h[4]
@i:0..79{
f:=0
k:=0
?i<20{
f:=kjw_xor(kjw_and(b,c),kjw_and(4294967295-b,d))
k:=1518500249
}:?i<40{
f:=kjw_xor(kjw_xor(b,c),d)
k:=1859775393
}:?i<60{
f:=kjw_xor(kjw_xor(kjw_and(b,c),kjw_and(b,d)),kjw_and(c,d))
k:=2400959708
}:{
f:=kjw_xor(kjw_xor(b,c),d)
k:=3395469782
}
t:=(ko_rotl(a,5)+f+e+k+w[i])%4294967296
e:=d;d:=c;c:=ko_rotl(b,30);b:=a;a:=t
}
h[0]:=(h[0]+a)%4294967296;h[1]:=(h[1]+b)%4294967296
h[2]:=(h[2]+c)%4294967296;h[3]:=(h[3]+d)%4294967296
h[4]:=(h[4]+e)%4294967296
blk+=64
}
out:ai:=[]
@i:0..4{
out<<h[i]/16777216%256
out<<h[i]/65536%256
out<<h[i]/256%256
out<<h[i]%256
}
^out
}
# ---- SHA-512 over a byte array -> 64 digest bytes ----
# 64-bit words as hi/lo 32-bit pairs (see header note)
$ko_rhi(hi:i,lo:i,n:i):i{
?n<32{^hi/kjw_pow2[n]+(lo%kjw_pow2[n])*kjw_pow2[32-n]}
?n==32{^lo}
m:=n-32
^lo/kjw_pow2[m]+(hi%kjw_pow2[m])*kjw_pow2[32-m]
}
$ko_rlo(hi:i,lo:i,n:i):i{
?n<32{^lo/kjw_pow2[n]+(hi%kjw_pow2[n])*kjw_pow2[32-n]}
?n==32{^hi}
m:=n-32
^hi/kjw_pow2[m]+(lo%kjw_pow2[m])*kjw_pow2[32-m]
}
$ko_shrhi(hi:i,n:i):i{^hi/kjw_pow2[n]}
$ko_shrlo(hi:i,lo:i,n:i):i{^lo/kjw_pow2[n]+(hi%kjw_pow2[n])*kjw_pow2[32-n]}
# sum of 64-bit words given as parallel hi/lo arrays
$ko_sumlo(los:ai):i{
s:=0
@x:los{s+=x}
^s%4294967296
}
$ko_sumhi(his:ai,los:ai):i{
s:=0
@x:his{s+=x}
t:=0
@x:los{t+=x}
^(s+t/4294967296)%4294967296
}
$ko_sha512(msg:ai):ai{
hhi:ai:=[1779033703,3144134277,1013904242,2773480762,1359893119,2600822924,528734635,1541459225]
hlo:ai:=[4089235720,2227873595,4271175723,1595750129,2917565137,725511199,4215389547,327033209]
m:ai:=[]
@x:msg{m<<x}
bitlen:=|msg|*8
m<<128
~(|m|%128)!=112{m<<0}
@i:0..11{m<<0}
m<<bitlen/16777216%256
m<<bitlen/65536%256
m<<bitlen/256%256
m<<bitlen%256
blk:=0
~blk<|m|{
whi:ai:=[]
wlo:ai:=[]
@i:0..15{
whi<<m[blk+8*i]*16777216+m[blk+8*i+1]*65536+m[blk+8*i+2]*256+m[blk+8*i+3]
wlo<<m[blk+8*i+4]*16777216+m[blk+8*i+5]*65536+m[blk+8*i+6]*256+m[blk+8*i+7]
}
@i:16..79{
xhi:=whi[i-15];xlo:=wlo[i-15]
yhi:=whi[i-2];ylo:=wlo[i-2]
s0hi:=kjw_xor(kjw_xor(ko_rhi(xhi,xlo,1),ko_rhi(xhi,xlo,8)),ko_shrhi(xhi,7))
s0lo:=kjw_xor(kjw_xor(ko_rlo(xhi,xlo,1),ko_rlo(xhi,xlo,8)),ko_shrlo(xhi,xlo,7))
s1hi:=kjw_xor(kjw_xor(ko_rhi(yhi,ylo,19),ko_rhi(yhi,ylo,61)),ko_shrhi(yhi,6))
s1lo:=kjw_xor(kjw_xor(ko_rlo(yhi,ylo,19),ko_rlo(yhi,ylo,61)),ko_shrlo(yhi,ylo,6))
his:ai:=[whi[i-16],s0hi,whi[i-7],s1hi]
los:ai:=[wlo[i-16],s0lo,wlo[i-7],s1lo]
whi<<ko_sumhi(his,los)
wlo<<ko_sumlo(los)
}
ahi:=hhi[0];alo:=hlo[0];bhi:=hhi[1];blo:=hlo[1]
chi:=hhi[2];clo:=hlo[2];dhi:=hhi[3];dlo:=hlo[3]
ehi:=hhi[4];elo:=hlo[4];fhi:=hhi[5];flo:=hlo[5]
ghi:=hhi[6];glo:=hlo[6];hhi2:=hhi[7];hlo2:=hlo[7]
@i:0..79{
bs1hi:=kjw_xor(kjw_xor(ko_rhi(ehi,elo,14),ko_rhi(ehi,elo,18)),ko_rhi(ehi,elo,41))
bs1lo:=kjw_xor(kjw_xor(ko_rlo(ehi,elo,14),ko_rlo(ehi,elo,18)),ko_rlo(ehi,elo,41))
chhi:=kjw_xor(kjw_and(ehi,fhi),kjw_and(4294967295-ehi,ghi))
chlo:=kjw_xor(kjw_and(elo,flo),kjw_and(4294967295-elo,glo))
t1his:ai:=[hhi2,bs1hi,chhi,ko_k512hi[i],whi[i]]
t1los:ai:=[hlo2,bs1lo,chlo,ko_k512lo[i],wlo[i]]
t1hi:=ko_sumhi(t1his,t1los)
t1lo:=ko_sumlo(t1los)
bs0hi:=kjw_xor(kjw_xor(ko_rhi(ahi,alo,28),ko_rhi(ahi,alo,34)),ko_rhi(ahi,alo,39))
bs0lo:=kjw_xor(kjw_xor(ko_rlo(ahi,alo,28),ko_rlo(ahi,alo,34)),ko_rlo(ahi,alo,39))
majhi:=kjw_xor(kjw_xor(kjw_and(ahi,bhi),kjw_and(ahi,chi)),kjw_and(bhi,chi))
majlo:=kjw_xor(kjw_xor(kjw_and(alo,blo),kjw_and(alo,clo)),kjw_and(blo,clo))
t2his:ai:=[bs0hi,majhi]
t2los:ai:=[bs0lo,majlo]
t2hi:=ko_sumhi(t2his,t2los)
t2lo:=ko_sumlo(t2los)
hhi2:=ghi;hlo2:=glo;ghi:=fhi;glo:=flo;fhi:=ehi;flo:=elo
ehis:ai:=[dhi,t1hi]
elos:ai:=[dlo,t1lo]
ehi:=ko_sumhi(ehis,elos);elo:=ko_sumlo(elos)
dhi:=chi;dlo:=clo;chi:=bhi;clo:=blo;bhi:=ahi;blo:=alo
ahis:ai:=[t1hi,t2hi]
alos:ai:=[t1lo,t2lo]
ahi:=ko_sumhi(ahis,alos);alo:=ko_sumlo(alos)
}
vhi:ai:=[ahi,bhi,chi,dhi,ehi,fhi,ghi,hhi2]
vlo:ai:=[alo,blo,clo,dlo,elo,flo,glo,hlo2]
@i:0..7{
his:ai:=[hhi[i],vhi[i]]
los:ai:=[hlo[i],vlo[i]]
hhi[i]:=ko_sumhi(his,los)
hlo[i]:=ko_sumlo(los)
}
blk+=128
}
out:ai:=[]
@i:0..7{
out<<hhi[i]/16777216%256
out<<hhi[i]/65536%256
out<<hhi[i]/256%256
out<<hhi[i]%256
out<<hlo[i]/16777216%256
out<<hlo[i]/65536%256
out<<hlo[i]/256%256
out<<hlo[i]%256
}
^out
}
$ko_hex(d:ai):s{
tab:="0123456789abcdef"
out:=""
@x:d{out+=tab[x/16]+tab[x%16]}
^out
}
$kotpsha1hex(s:s):s{^ko_hex(ko_sha1(kjw_bytes(s)))}
$kotpsha512hex(s:s):s{^ko_hex(ko_sha512(kjw_bytes(s)))}
# ---- HMAC (RFC 2104) dispatch ----
# canonical algo name, or "" when unsupported
$ko_algo(algo:s):s{
a:=rep(up(algo),"-","")
?a=="SHA1"||a=="SHA256"||a=="SHA512"{^a}
^""
}
$ko_hash(algo:s,msg:ai):ai{
?algo=="SHA1"{^ko_sha1(msg)}
?algo=="SHA512"{^ko_sha512(msg)}
^kjw_sha256(msg)
}
$ko_hmac(algo:s,key:ai,msg:ai):ai{
bs:=64
?algo=="SHA512"{bs:=128}
k:ai:=[]
@x:key{k<<x}
?|k|>bs{k=ko_hash(algo,k)}
~|k|<bs{k<<0}
inner:ai:=[]
outer:ai:=[]
@i:0..bs-1{
inner<<kjw_xor(k[i],54)
outer<<kjw_xor(k[i],92)
}
@x:msg{inner<<x}
@x:ko_hash(algo,inner){outer<<x}
^ko_hash(algo,outer)
}
# ---- HOTP / TOTP core ----
$ko_check(digits:i,algo:s):s{
?digits!=6&&digits!=8{thr("kotp: digits must be 6 or 8")}
a:=ko_algo(algo)
?|a|==0{thr("kotp: unsupported algo \""+algo+"\" (want SHA1, SHA256 or SHA512)")}
^a
}
$ko_code(key:ai,counter:i,digits:i,algo:s):s{
msg:ai:=[0,0,0,0,0,0,0,0]
c:=counter
i:=7
~i>=0{
msg[i]:=c%256
c=c/256
i-=1
}
d:=ko_hmac(algo,key,msg)
o:=d[|d|-1]%16
v:=(d[o]%128)*16777216+d[o+1]*65536+d[o+2]*256+d[o+3]
mod:=1000000
?digits==8{mod:=100000000}
^padl(ts(v%mod),digits,"0")
}
$kotphotpx(secret:s,counter:i,digits:i,algo:s):s{
a:=ko_check(digits,algo)
?counter<0{thr("kotp: counter must be >= 0")}
^ko_code(kotpb32dec(secret),counter,digits,a)
}
$kotphotp(secret:s,counter:i):s{^kotphotpx(secret,counter,6,"SHA1")}
$kotptotpx(secret:s,now:i,period:i,digits:i,algo:s):s{
?period<=0{thr("kotp: period must be > 0")}
?now<0{thr("kotp: now must be >= 0")}
^kotphotpx(secret,now/period,digits,algo)
}
$kotptotp(secret:s,now:i):s{^kotptotpx(secret,now,30,6,"SHA1")}
# user-typed code -> canonical digits, or "" when malformed
$ko_normcode(code:s,digits:i):s{
out:=""
?|code|>0{
@i:0..|code|-1{
c:=code[i]
?c!=" "&&c!="-"{
?!dig(c){^""}
out+=c
}
}
}
?|out|!=digits{^""}
^out
}
# full-scan compare; both are `digits` long by construction
$ko_cteq(a:s,b:s):b{
diff:=0
@i:0..|a|-1{diff+=kjw_xor(ord(a,i),ord(b,i))}
^diff==0
}
$ko_match(key:ai,code:s,lo:i,hi:i,digits:i,algo:s):i{
found:=-1
c:=lo
~c<=hi{
?ko_cteq(ko_code(key,c,digits,algo),code){found:=c}
c+=1
}
^found
}
$kotpmatchtotp(secret:s,code:s,now:i,period:i,digits:i,algo:s,window:i):i{
?period<=0||now<0||window<0||window>10{^-1}
?digits!=6&&digits!=8{^-1}
a:=ko_algo(algo)
?|a|==0||!kotpb32valid(secret){^-1}
nc:=ko_normcode(code,digits)
?|nc|==0{^-1}
step:=now/period
lo:=step-window
?lo<0{lo:=0}
^ko_match(kotpb32dec(secret),nc,lo,step+window,digits,a)
}
$kotpverifyx(secret:s,code:s,now:i,period:i,digits:i,algo:s,window:i):b{
^kotpmatchtotp(secret,code,now,period,digits,algo,window)>=0
}
$kotpverify(secret:s,code:s,now:i):b{
^kotpverifyx(secret,code,now,30,6,"SHA1",1)
}
$kotpmatchhotp(secret:s,code:s,counter:i,digits:i,algo:s,window:i):i{
?counter<0||window<0||window>10{^-1}
?digits!=6&&digits!=8{^-1}
a:=ko_algo(algo)
?|a|==0||!kotpb32valid(secret){^-1}
nc:=ko_normcode(code,digits)
?|nc|==0{^-1}
^ko_match(kotpb32dec(secret),nc,counter,counter+window,digits,a)
}
# ---- otpauth:// provisioning URLs ----
$ko_url(kind:s,issuer:s,account:s,secret:s,digits:i,algo:s,extra:s):s{
a:=ko_check(digits,algo)
?|account|==0{thr("kotp: account must not be empty")}
# canonical secret: decode + re-encode, padding stripped
sec:=rep(kotpb32enc(kotpb32dec(secret)),"=","")
label:=kuenc(account)
?|issuer|>0{label=kuenc(issuer)+":"+label}
u:="otpauth://"+kind+"/"+label+"?secret="+sec
?|issuer|>0{u+="&issuer="+kuenc(issuer)}
u+="&algorithm="+a+"&digits="+ts(digits)+extra
^u
}
$kotpurl(issuer:s,account:s,secret:s,digits:i,period:i,algo:s):s{
?period<=0{thr("kotp: period must be > 0")}
^ko_url("totp",issuer,account,secret,digits,algo,"&period="+ts(period))
}
$kotpurlhotp(issuer:s,account:s,secret:s,counter:i,digits:i,algo:s):s{
?counter<0{thr("kotp: counter must be >= 0")}
^ko_url("hotp",issuer,account,secret,digits,algo,"&counter="+ts(counter))
}

# fresh secret from the OS CSPRNG (v8.49 csprng builtin);
# throws if the OS secure source is unavailable (never falls
# back to rnd()). 20 bytes = 160 bits, the common authenticator
# secret size; kotpnewsecretx allows 16..64 bytes.
$kotpnewsecretx(n:i):s{
?n<16||n>64{thr("kotp: secret size must be 16..64 bytes")}
b:=csprng(n)
?|b|!=n{thr("kotp: CSPRNG unavailable: "+fe())}
^kotpb32enc(b)
}
$kotpnewsecret():s{^kotpnewsecretx(20)}
