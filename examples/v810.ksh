# v810.ksh — v8.10 demo: kenv .env config in pure KSHANA.
&"../stdlib/kenv.ksh"
m:=keparse("HOST=localhost\nPORT=8080\nDEBUG=true\n")
!"host:",keget(m,"HOST","?"),"port:",keint(m,"PORT",0),"debug:",kebool(m,"DEBUG",false)
