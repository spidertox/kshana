# v8.50: pure-KSHANA stdlib khkdf — HKDF (RFC 5869)
# extract+expand, HMAC-SHA-256/SHA-512 over byte arrays,
# reusing kjwt/kotp machinery. Full coverage (RFC vectors,
# Python hmac/hashlib oracle fuzz, L boundaries, throws) is
# in run_v850_tests.py.
&"../stdlib/khkdf.ksh"
ikm:ai:=[]
@i:0..21{ikm<<11}
salt:ai:=[]
@i:0..12{salt<<i}
info:ai:=[]
@i:240..249{info<<i}
!ko_hex(khkdfextract(ikm,salt))
!ko_hex(khkdf(ikm,salt,info,42))
empty:ai:=[]
!ko_hex(khkdf(ikm,empty,empty,42))
!ko_hex(khkdf512(ikm,salt,info,42))
!khkdfhex("keying material","salt","info",32)
!khkdfhex512("keying material","","",64)
!khkdfhashlen("SHA256"),khkdfhashlen("SHA512"),khkdfmaxlen("SHA256"),khkdfmaxlen("SHA512"),khkdfvalidalgo("SHA1")
!khkdfhex("shared","","enc",32)==khkdfhex("shared","","mac",32)
prk:=khkdfextract(ikm,salt)
!khkdfexpand(prk,info,42)==khkdf(ikm,salt,info,42)
??{khkdf(empty,empty,empty,32)}:{!ex()}
??{khkdf(ikm,empty,empty,8161)}:{!ex()}
