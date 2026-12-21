# v8.48: kpass PBKDF2-HMAC-SHA256 password hashing (pure
# KSHANA stdlib). Full oracle coverage (published vectors,
# hashlib.pbkdf2_hmac, both compilers) is in
# run_v848_tests.py; offline canonical slice.
&"../stdlib/kpass.ksh"
salt:ai:=[48,49,50,51,52,53,54,55,56,57,97,98,99,100,101,102]
enc:=kpasshash("correct horse battery staple",salt,1000)
!enc
!kpassverify("correct horse battery staple",enc),kpassverify("wrong",enc)
!kpassneedsrehash(enc,1000),kpassneedsrehash(enc,10000)
!kpasscalibrate(100,50.0,250.0),kpassb64valid("Zm9v"),kpassb64valid("AB")
!kpassparse(enc).iters,kpassparse("garbage").ok
