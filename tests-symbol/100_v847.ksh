# v8.47: kotp HOTP/TOTP (pure KSHANA stdlib).
# Full oracle coverage (RFC 4226/6238, hashlib/hmac, both
# compilers) is in run_v847_tests.py; offline canonical slice.
&"../stdlib/kotp.ksh"
sec:="GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
!kotphotp(sec,0),kotphotp(sec,1),kotphotp(sec,9)
!kotptotpx(sec,59,30,8,"SHA1")
!kotptotp(sec,1767225600),kotpverify(sec,kotptotp(sec,1767225600),1767225600)
!kotpverify(sec,"000000",1767225600)
!kotpsha1hex("abc")==sha1("abc"),kotpb32valid(sec),kotpb32valid("ABC")
!kotpurl("KSHANA","krishna",sec,6,30,"SHA1")
