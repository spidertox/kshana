# v848.ksh — v8.48 demo: kpass PBKDF2 password hashing.
# Deterministic: fixed salt bytes so this prints the same on
# every run. In real code the salt MUST be 16+ fresh bytes
# from a CSPRNG outside KSHANA (there is no CSPRNG builtin),
# and the iteration count should come from kpassmeasure(250)
# on the target device instead of a copied constant.
&"../stdlib/kpass.ksh"
salt:ai:=[48,49,50,51,52,53,54,55,56,57,97,98,99,100,101,102]
enc:=kpasshash("correct horse battery staple",salt,1000)
!enc
!"verify ok:",kpassverify("correct horse battery staple",enc)
!"wrong password:",kpassverify("Tr0ub4dor&3",enc)
!"needs rehash at 10000:",kpassneedsrehash(enc,10000)
!"calibrate 100 iters/50ms -> 250ms:",kpasscalibrate(100,50.0,250.0)
!"owasp iters (native guidance):",kpassowaspiters()
