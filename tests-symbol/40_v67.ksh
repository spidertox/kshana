# v6.7: generics, UTF-8 codepoints, futures, TCP sockets (local)
$id<T>(x:T):T{^x}
$first<T>(a:aT):T{^a[0]}
$pair<T,U>(a:T,b:U):s{^ts(a)+":"+ts(b)}
!id(42),id("नमस्ते"),id(1.5),id(true)
xs:ai:=[10,20,30]
!first(xs),first(["a","b"]),pair(7,"x"),pair("y",9)
s:="नमस्ते दुनिया"
!ulen(s),|s|,uat(s,0),uat(s,-1),ucode(s,0),ucode(s,99),uslice(s,0,6),uslice(s,7,99),uvalid(s),uchr(2309),uchr(-1)==""
!ulen(""),uat("",0)=="",uvalid("abc"),ulen("a😀b"),uat("a😀b",1)
$work(n:i):i{slp(40);^n*n}
f:=fut(work,7)
!futdone(f),awaitt(f,0),await(f)
g:=fut(work,8)
!awaitt(g,2000),futdone(g)
fs:aui:=[fut(work,3),fut(work,4)]
!futall(fs)
rs:aui:=[fut(work,5),fut(work,6)]
!futrace(rs)==25||futrace(rs)==36
srv:=tcplisten(0)
port:=tcpport(srv)
!srv>=0,port>0,tcperr()==""
$serve(fd:i):i{c:=tcpacceptt(fd,5000);req:=tcprecv(c,4096);tcpsend(c,"HTTP/1.1 200 OK\r\nContent-Length: 5\r\nConnection: close\r\n\r\nhello");tcpclose(c);^|req|}
sf:=fut(serve,srv)
cli:=tcpconnect("127.0.0.1",port)
!cli>=0,tcpsend(cli,"GET / HTTP/1.1\r\nHost: x\r\n\r\n")>0
!tcprecv(cli,4096)
tcpclose(cli)
!await(sf)>0,tcpclose(srv),tcpconnect("127.0.0.1",port)<0,tcperr()!=""
