# v847.ksh — v8.47 demo: kotp HOTP/TOTP in pure KSHANA.
# Deterministic: the caller supplies `now` (epoch seconds), so
# this prints the same on every run. In real code pass now()
# and a base32 secret stored per user (16+ random bytes from
# a CSPRNG outside KSHANA, encoded with kotpb32enc).
&"../stdlib/kotp.ksh"
secret:="GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
now:=1767225600
code:=kotptotp(secret,now)
!"code:",code
!"verify ok:",kotpverify(secret,code,now)
!"window (prev step):",kotpverify(secret,kotptotp(secret,now-30),now)
!"wrong code:",kotpverify(secret,"000000",now)
!"hotp counter 0/1:",kotphotp(secret,0),kotphotp(secret,1)
!"sha512 8-digit:",kotptotpx(secret,now,30,8,"SHA512")
!kotpurl("KSHANA","krishna",secret,6,30,"SHA1")
