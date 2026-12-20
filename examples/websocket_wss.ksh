# websocket_wss.ksh — wss (TLS websocket) echo server (v7.5).
# Cert: openssl req -x509 -newkey rsa:2048 -keyout key.pem \
#         -out cert.pem -days 1 -nodes -subj /CN=localhost
# Run: kshana run examples/websocket_wss.ksh -- 9443 cert.pem key.pem
#      kshana run examples/websocket_wss.ksh -- 0 cert.pem key.pem 1
# Browser (accept the self-signed cert first): new WebSocket("wss://localhost:9443")
&"../stdlib/kws.ksh"
%Echo{tag:s}
$Echo.onmsg(msg:s):s{^"echo: "+msg}
a:=args()
port:=9443
?|a|>=1{port:=ti(a[0])}
cert:="cert.pem"
?|a|>=2{cert:=a[1]}
key:="key.pem"
?|a|>=3{key:=a[2]}
maxconn:=-1
?|a|>=4{maxconn:=ti(a[3])}
srv:=tlslisten(port,cert,key)
?srv<0{err("tls listen fail: "+tlserr());^^1}
!"listening "+ts(tlsport(srv))
out("")
!"served "+ts(kwservetlsfd(srv,maxconn,Echo{"e"}))
