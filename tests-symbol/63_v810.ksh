# v8.10: pure-KSHANA .env parsing kenv
&"../stdlib/kenv.ksh"
m:=keparse("HOST=localhost\nPORT=8080 # inline\nexport DEBUG=yes\nSQ='x y'\n")
!keget(m,"HOST","?"),keint(m,"PORT",0),kebool(m,"DEBUG",false),keget(m,"SQ","?")
!keget(m,"MISSING","def"),kerequire(m,["HOST","NOPE"])
