# v8.58: EDNS0 OPT build/parse + tcprecvbt forms (offline).
&"stdlib/kdns.ksh"
!|kdbuild(1,"example.com",1)|,|kdbuild2(1,"example.com",1,1232)|,kdbuild2(1,"example.com",1,100)[33],kdbuild2(1,"example.com",1,99999)[33]
pkt:ai:=[0,1,129,128,0,1,0,1,0,0,0,1,1,97,0,0,1,0,1,192,12,0,1,0,1,0,0,0,60,0,4,1,2,3,4,0,0,41,4,208,0,0,128,0,0,0]
r:=kdparse(pkt)
!r.ok,r.first(),r.edns_size,r.additional[0].value,r.via_tcp
v:="v8.58.0"
!v,|v|
