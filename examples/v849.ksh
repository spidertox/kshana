# v849.ksh — v8.49 demo: CSPRNG builtin + stdlib secret helpers.
# Prints shapes/verdicts only, never the secrets themselves.
# csprng(n):ai / csprnghex(n):s / csprngb64(n):s draw from the
# OS secure source (getrandom/getentropy//dev/urandom/
# BCryptGenRandom/WASI random_get); failure is []/"" + fe(),
# never a weak rnd() fallback. n must be 1..1048576.
&"../stdlib/kpass.ksh"
&"../stdlib/kotp.ksh"
&"../stdlib/kjwt.ksh"
!"salt bytes:",|kpassnewsalt()|
!"hex secret chars:",|csprnghex(32)|
!"b64 token chars:",|csprngb64(32)|
enc:=kpasshashnew("correct horse battery staple",1000)
!enc
!"verify ok:",kpassverify("correct horse battery staple",enc)
sec:=kotpnewsecret()
!"totp secret chars:",|sec|
!"totp verify:",kotpverify(sec,kotptotp(sec,now()),now())
js:=kjwtnewsecret()
tok:=kjwtsign("{\"sub\":\"demo\"}",js)
!"jwt verify:",kjwtverify(tok,js,now()).ok
!"invalid n:",csprng(0),fe()
