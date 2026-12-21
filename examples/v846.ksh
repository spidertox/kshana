# v846.ksh — v8.46 demo: kjwt JWT HS256 in pure KSHANA.
# Deterministic: the caller supplies `now` (epoch seconds), so
# this prints the same on every run. In real code pass now()
# and a long random secret from env(), never a hardcoded one.
&"../stdlib/kjwt.ksh"
secret:="demo-secret-change-me"
now:=1767225600
tok:=kjwtsign("{\"sub\":\"krishna\",\"role\":\"admin\",\"iat\":1767225600,\"exp\":1767229200}",secret)
!"token:",tok
r:=kjwtverify(tok,secret,now)
!"verify ok:",r.ok,r.payload
!"tampered:",kjwtverify(tok,"wrong-secret",now).ok,kjwtverify(tok,"wrong-secret",now).err
!"expired:",kjwtverify(tok,secret,now+7200).ok,kjwtverify(tok,secret,now+7200).err
!"peek (unverified):",kjwtpeek(tok).payload
!"sha256 pure == builtin:",kjwtsha256hex("abc")==sha256("abc")
