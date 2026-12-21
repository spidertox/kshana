# khkdf.ksh — HKDF key derivation in pure KSHANA (v8.50.0).
# Import:  &"stdlib/khkdf.ksh"       (path relative to your file)
#
# HKDF (RFC 5869) extract+expand with HMAC-SHA-256 (default)
# or HMAC-SHA-512, over byte arrays (ai 0-255), reusing the
# kjwt/kotp byte machinery (imported via kotp.ksh: kjwt's
# SHA-256/HMAC, kotp's SHA-512 hi/lo pairs and ko_hmac
# dispatch). Strings cannot carry the raw bytes involved
# (PRK/T blocks routinely contain 0x00 and KSHANA strings
# truncate at NUL), which is why the sha256() builtin cannot
# do this; text convenience wrappers hash the UTF-8 bytes
# of their arguments as-is.
#
#   HKDF-Extract(salt, IKM) = HMAC-Hash(salt, IKM)
#     salt is the HMAC key. An empty salt means HashLen zero
#     bytes, exactly as RFC 5869 s2.2 prescribes for a salt
#     that is not provided.
#   HKDF-Expand(PRK, info, L):
#     T(0) = empty, T(i) = HMAC(PRK, T(i-1) | info | byte(i))
#     OKM = first L bytes of T(1) | T(2) | ... | T(N),
#     N = ceil(L / HashLen), counter is ONE byte so
#     L <= 255*HashLen (8160 for SHA-256, 16320 for SHA-512).
#
# API (algo is "SHA256" or "SHA512", "-" tolerated, case-
# insensitive; SHA1 is deliberately not offered):
#   khkdf(ikm,salt,info,n):ai       SHA-256, byte arrays
#   khkdfx(algo,ikm,salt,info,n):ai either hash
#   khkdf512(ikm,salt,info,n):ai    SHA-512 shorthand
#   khkdfextract(ikm,salt):ai         SHA-256 PRK (32 bytes)
#   khkdfextractx(algo,ikm,salt):ai   PRK (32/64 bytes)
#   khkdfexpand(prk,info,n):ai      SHA-256 expand
#   khkdfexpandx(algo,prk,info,n):ai
#   khkdfstr(ikm,salt,info,n):ai    text in, bytes out
#   khkdfhex(ikm,salt,info,n):s     text in, hex out
#   khkdfhex512(ikm,salt,info,n):s  SHA-512 hex
#   khkdfhashlen(algo):i              32 or 64
#   khkdfmaxlen(algo):i               255*HashLen
#   khkdfvalidalgo(algo):b
# salt and info may be empty (info "" is the RFC default;
# distinct info strings give independent keys from one PRK —
# that domain separation is the point of HKDF, use it).
# ikm must be non-empty: HKDF is not a password hash (no
# work factor — use kpass/PBKDF2 for passwords) and it does
# not add entropy; ikm should already be strong keying
# material (e.g. csprng(32) or an ECDH shared secret).
# Programmer errors throw "khkdf: ...": unknown algo, empty
# ikm, byte outside 0..255, n outside 1..255*HashLen, or a
# PRK shorter than HashLen in expand (RFC 5869 s2.3 requires
# PRK to be at least HashLen; a longer PRK is accepted and
# used as the HMAC key as-is).
# Pure-KSHANA speed: SHA-512 is the slowest path (hi/lo
# pairs); a 32-byte SHA-256 derivation is 2 HMACs, trivial.
&"kotp.ksh"
$kh_algo(algo:s):s{
a:=ko_algo(algo)
?a=="SHA256"||a=="SHA512"{^a}
^""
}
$khkdfvalidalgo(algo:s):b{^|kh_algo(algo)|>0}
$kh_hashlen(a:s):i{
?a=="SHA512"{^64}
^32
}
$khkdfhashlen(algo:s):i{
a:=kh_algo(algo)
?|a|==0{thr("khkdf: unsupported algo \""+algo+"\" (want SHA256 or SHA512)")}
^kh_hashlen(a)
}
$khkdfmaxlen(algo:s):i{^255*khkdfhashlen(algo)}
$kh_checkbytes(b:ai,what:s){
@x:b{
?x<0||x>255{thr("khkdf: byte out of range in "+what)}
}
}
$khkdfextractx(algo:s,ikm:ai,salt:ai):ai{
a:=kh_algo(algo)
?|a|==0{thr("khkdf: unsupported algo \""+algo+"\" (want SHA256 or SHA512)")}
?|ikm|==0{thr("khkdf: ikm must not be empty")}
kh_checkbytes(ikm,"ikm")
kh_checkbytes(salt,"salt")
key:ai:=[]
@x:salt{key<<x}
?|key|==0{
@i:0..kh_hashlen(a)-1{key<<0}
}
^ko_hmac(a,key,ikm)
}
$khkdfextract(ikm:ai,salt:ai):ai{^khkdfextractx("SHA256",ikm,salt)}
$khkdfexpandx(algo:s,prk:ai,info:ai,n:i):ai{
a:=kh_algo(algo)
?|a|==0{thr("khkdf: unsupported algo \""+algo+"\" (want SHA256 or SHA512)")}
hl:=kh_hashlen(a)
?|prk|<hl{thr("khkdf: prk must be at least "+ts(hl)+" bytes")}
?n<1||n>255*hl{thr("khkdf: len must be 1.."+ts(255*hl))}
kh_checkbytes(prk,"prk")
kh_checkbytes(info,"info")
out:ai:=[]
t:ai:=[]
ctr:=1
~|out|<n{
msg:ai:=[]
@x:t{msg<<x}
@x:info{msg<<x}
msg<<ctr
t=ko_hmac(a,prk,msg)
@x:t{
?|out|<n{out<<x}
}
ctr+=1
}
^out
}
$khkdfexpand(prk:ai,info:ai,n:i):ai{^khkdfexpandx("SHA256",prk,info,n)}
$khkdfx(algo:s,ikm:ai,salt:ai,info:ai,n:i):ai{
^khkdfexpandx(algo,khkdfextractx(algo,ikm,salt),info,n)
}
$khkdf(ikm:ai,salt:ai,info:ai,n:i):ai{^khkdfx("SHA256",ikm,salt,info,n)}
$khkdf512(ikm:ai,salt:ai,info:ai,n:i):ai{^khkdfx("SHA512",ikm,salt,info,n)}
$khkdfstr(ikm:s,salt:s,info:s,n:i):ai{
^khkdf(kjw_bytes(ikm),kjw_bytes(salt),kjw_bytes(info),n)
}
$khkdfhex(ikm:s,salt:s,info:s,n:i):s{^ko_hex(khkdfstr(ikm,salt,info,n))}
$khkdfhex512(ikm:s,salt:s,info:s,n:i):s{
^ko_hex(khkdf512(kjw_bytes(ikm),kjw_bytes(salt),kjw_bytes(info),n))
}
