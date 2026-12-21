# v79.ksh — v7.9 demo: SSE streaming + binary response + read
# timeout (slowloris guard) in the kweb router.
# Run: kshana run examples/v79.ksh
&"../stdlib/kweb.ksh"
%Events{n:ai}
$Events.next():s{self.n[0]+=1;?self.n[0]>3{^""}^krsse("tick "+ts(self.n[0]))}
%StreamH{d:i}
$StreamH.handle(req:ms):s{^krssestream(Events{[0]})}
%BinH{d:i}
$BinH.handle(req:ms):s{^krbytesresp(200,"application/octet-stream",[0,1,2,255])}
krget("/events",StreamH{0})
krget("/bin",BinH{0})
kr_readtimeout:=5000
srv:=tcplisten(0)
port:=tcpport(srv)
$serve(x:i):i{^krservefd(srv,2)}
h:=spn(serve,0)
@path:["/events","/bin"]{
cli:=tcpconnect("127.0.0.1",port)
tcpsend(cli,"GET "+path+" HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n")
out:=""
~true{c:=tcprecv(cli,8192);?|c|==0{!!}out+=c}
tcpclose(cli)
!"===",path
!out
}
!join(h)
