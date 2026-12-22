# v857.ksh — v8.57 demo: UDP builtins + pure-KSHANA DNS client.
# stdlib/kdns.ksh builds/parses DNS wire format in KSHANA itself
# (A/AAAA/CNAME/MX/TXT, name-compression pointers, error-as-value)
# over the new UDP builtins. This demo is offline: it parses a
# canned response packet. Live use:
#   r:=kdresolve("1.1.1.1","example.com",kdtype("A"))
#   !r.ok,r.first()
&"stdlib/kdns.ksh"
# canned response: id 4660, example.com A 93.184.216.34 + MX 10 mail
pkt:ai:=[18,52,129,128,0,1,0,2,0,0,0,0,7,101,120,97,109,112,108,101,3,99,111,109,0,0,1,0,1,192,12,0,1,0,1,0,0,1,44,0,4,93,184,216,34,192,12,0,15,0,1,0,0,1,44,0,9,0,10,4,109,97,105,108,192,12]
r:=kdparse(pkt)
!"dns:",r.ok,r.answers[0].value,r.answers[1].value,r.answers[1].pref
!kdtype("AAAA"),kdtypename(16),|kdbuild(1,"example.com",1)|
!"bad packet:",kdparse([1,2,3]).err
