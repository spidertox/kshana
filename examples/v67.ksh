# KSHANA v6.7 demo: TCP sockets, futures (ui), UTF-8 codepoints, generics
# Run: kshana run examples/v67.ksh
$id<T>(x:T):T{^x}
$first<T>(a:aT):T{^a[0]}
!id(42),id("नमस्ते"),first([10,20,30]),first(["a","b"])
s:="नमस्ते दुनिया"
!ulen(s),|s|,uat(s,0),ucode(s,0),uslice(s,0,6),uvalid(s),uchr(2309)
$work(n:i):i{slp(30);^n*n}
f:=fut(work,7)
!awaitt(f,1000)
fs:aui:=[fut(work,3),fut(work,4),fut(work,5)]
!futall(fs)
srv:=tcplisten(0)
port:=tcpport(srv)
$serve(fd:i):i{c:=tcpaccept(fd);req:=tcprecv(c,4096);tcpsend(c,"HTTP/1.1 200 OK\r\nContent-Length: 5\r\nConnection: close\r\n\r\nhello");tcpclose(c);^|req|}
sf:=fut(serve,srv)
cli:=tcpconnect("127.0.0.1",port)
tcpsend(cli,"GET / HTTP/1.1\r\nHost: localhost\r\n\r\n")
!tcprecv(cli,4096)
tcpclose(cli)
!await(sf)>0,tcpclose(srv)
