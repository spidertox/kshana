# websocket_echo.ksh — RFC 6455 echo server (stdlib/kws.ksh, v7.4.0).
# Run: kshana run examples/websocket_echo.ksh -- 9001
#      kshana run examples/websocket_echo.ksh -- 0 1  (ephemeral, 1 conn)
# Browser: new WebSocket("ws://localhost:9001") -> send("namaste")
&"../stdlib/kws.ksh"
%Echo{tag:s}
$Echo.onmsg(msg:s):s{^"echo: "+msg}
a:=args()
port:=9001
?|a|>=1{port:=ti(a[0])}
maxconn:=-1
?|a|>=2{maxconn:=ti(a[1])}
srv:=tcplisten(port)
?srv<0{err("listen fail: "+tcperr());^^1}
!"listening "+ts(tcpport(srv))
out("")
!"served "+ts(kwservefd(srv,maxconn,Echo{"e"}))
