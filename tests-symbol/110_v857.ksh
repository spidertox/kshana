# v8.57: UDP builtins + kdns wire codec forms (offline parse).
&"stdlib/kdns.ksh"
pkt:ai:=[18,52,129,128,0,1,0,1,0,0,0,0,7,101,120,97,109,112,108,101,3,99,111,109,0,0,28,0,1,192,12,0,28,0,1,0,0,0,60,0,16,32,1,13,184,0,0,0,0,0,0,0,0,0,0,0,1]
r:=kdparse(pkt)
!r.ok,r.first(),r.answers[0].ttl
!kdtype("MX"),kdtypename(5),kdparse([0]).err
v:="v8.57.0"
!v,|v|
