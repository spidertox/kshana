# v7.4: sha1, memcheck, websocket frames (stdlib/kws.ksh)
&"../stdlib/kws.ksh"
!sha1("abc"),sha1("")
!kwaccept("dGhlIHNhbXBsZSBub25jZQ==")
!kwframe(1,kwbytes("Hello"))
m:=kwframem(1,kwbytes("Hello"),[55,250,33,61])
!m
p:=kwparse(m,true)
!p[0],p[1],p[2],p[3],p[4],kwstr(p[5:])
!kwparse([129,5,72],false)[0],kwparse([129,5,72,101,108,108,111],true)[0]
!kwparse([193,0],false)[0],kwparse([137,126,0,126],false)[0]
big:=kwframe(1,kwbytes(rpt("x",300)))
pb:=kwparse(big,false)
!pb[0],pb[3],|big|
!kwframe(9,[]),kwparse(kwframe(9,[]),false)[0]
hs:=kwhandshake("GET /chat HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n")
!has(hs,"101"),has(hs,"s3pPLMBiTxaQ9kYGzzhZRbK+xOo=")
!kwhandshake("GET / HTTP/1.1\r\nHost: x\r\n\r\n")==""
mc:=memcheck()
!has(mc,"debug"),has(mc,"violations"),jnum(mc,"violations")
