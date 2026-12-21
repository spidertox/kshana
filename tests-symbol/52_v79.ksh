# v7.9: tcprecvt timeout, kweb streaming/binary helpers (pure parts)
&"../stdlib/kweb.ksh"
!krsse("a\nb")=="data: a\ndata: b\n\n"
%Events{n:ai}
$Events.next():s{self.n[0]+=1;?self.n[0]>2{^""}^krsse("tick "+ts(self.n[0]))}
%StreamH{d:i}
$StreamH.handle(req:ms):s{^krssestream(Events{[0]})}
krget("/events",StreamH{0})
resp:=krhandle("GET","/events","",{},"")
!has(resp,"Transfer-Encoding: chunked"),has(resp,"X-Kshana-Stream:")
!krmarker(resp,"X-Kshana-Stream:")>=0
!has(krstripmarker(resp),"X-Kshana-Stream:")
srv:=tcplisten(0)
port:=tcpport(srv)
$serve(x:i):i{c:=tcpaccept(srv);slp(250);tcpsend(c,"late");tcpclose(c);^1}
h:=spn(serve,0)
cli:=tcpconnect("127.0.0.1",port)
r:=tcprecvt(cli,8192,80)
!r=="",tcperr()
!tcprecvt(cli,8192,2000)
tcpclose(cli)
!join(h)
