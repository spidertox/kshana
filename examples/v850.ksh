# v850.ksh — v8.50 demo: HKDF key derivation (RFC 5869).
# One strong input keying material -> independent subkeys via
# distinct info strings (domain separation). HKDF adds no
# entropy and has no work factor: ikm must already be strong
# (csprng / ECDH shared secret), passwords go through kpass.
&"../stdlib/khkdf.ksh"
# RFC 5869 SHA-256 test case 1, byte-for-byte
ikm:ai:=[]
@i:0..21{ikm<<11}
salt:ai:=[]
@i:0..12{salt<<i}
info:ai:=[]
@i:240..249{info<<i}
okm:=ko_hex(khkdf(ikm,salt,info,42))
!"rfc5869 case1 ok:",okm=="3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865"
# derive separate enc/mac keys from one shared secret
shared:=csprng(32)
enc:=khkdf(shared,salt,kjw_bytes("myapp enc v1"),32)
mac:=khkdf(shared,salt,kjw_bytes("myapp mac v1"),32)
!"derived bytes:",|enc|
!"enc/mac differ:",enc!=mac
!"sha512 hex:",khkdfhex512("keying material","","demo",32)
!"max len sha256/sha512:",khkdfmaxlen("SHA256"),khkdfmaxlen("SHA512")
empty:ai:=[]
??{khkdf(empty,empty,empty,32)}:{!"empty ikm:",ex()}
