# v7.4.0 demo: sha1, arena debug check, raw byte sockets (kws frames),
# websocket accept key. Run: KSHANA_MEM_DEBUG=1 kshana run examples/v74.ksh
&"../stdlib/kws.ksh"
!sha1("abc")
!kwaccept("dGhlIHNhbXBsZSBub25jZQ==")
m:=memmark()
s:=rpt("x",5000)
!memreset(m)>0
!memcheck()
f:=kwframe(1,kwbytes("namaste"))
p:=kwparse(f,false)
!p[0],p[2],kwstr(p[5:])
