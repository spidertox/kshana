# v8.46: kjwt JWT HS256 sign/verify (pure KSHANA stdlib).
# Full oracle coverage (hashlib/hmac, both compilers) is in
# run_v846_tests.py; this is the offline canonical slice.
&"../stdlib/kjwt.ksh"
!kjwtsha256hex("abc")==sha256("abc"),kjwtsha256hex("")
tok:=kjwtsign("{\"sub\":\"1234567890\",\"name\":\"John Doe\",\"iat\":1516239022}","your-256-bit-secret")
!tok
!kjwtverify(tok,"your-256-bit-secret",1516239022).ok
!kjwtverify(tok,"wrong",1516239022).err
t2:=kjwtsign("{\"sub\":\"u1\",\"exp\":1767229200}","s3cr3t")
!t2
!kjwtverify(t2,"s3cr3t",1767225600).ok,kjwtverify(t2,"s3cr3t",1767229200).err
!kjwtverify("eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.eyJzdWIiOiJ1MSJ9.","s3cr3t",1767225600).err
!kjwtpeek(t2).payload,kjwtb64url("hello?"),kjwtb64urlvalid("aGVsbG8=")
