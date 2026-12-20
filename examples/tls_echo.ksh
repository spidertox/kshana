# TLS echo server+client (v6.8, dlopen libssl -- OpenSSL runtime chahiye).
# Cert banao: openssl req -x509 -newkey rsa:2048 -keyout key.pem -out cert.pem -days 1 -nodes -subj "/CN=localhost"
# Run: kshana run examples/tls_echo.ksh -- cert.pem key.pem
a:=args()
cert:="cert.pem";key:="key.pem"
?|a|>=2{cert:=a[0];key:=a[1]}
srv:=tlslisten(0,cert,key)
?srv<0{!"tlslisten failed:",tlserr();^^1}
port:=tlsport(srv)
$serve(h:i):i{c:=tlsacceptt(h,5000);req:=tlsrecv(c,4096);tlssend(c,"echo:"+req);tlsclose(c);^|req|}
sf:=fut(serve,srv)
cli:=tlsconnecti("127.0.0.1",port)  # self-signed cert: explicit insecure (v7 verify-by-default)
?cli<0{!"tlsconnecti failed:",tlserr();^^1}
tlssend(cli,"namaste TLS")
!tlsrecv(cli,4096)
tlsclose(cli)
!await(sf)>0,tlsclose(srv)
