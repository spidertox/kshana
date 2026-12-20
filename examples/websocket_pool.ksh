# websocket_pool.ksh — thread-pool websocket echo (stdlib/kws.ksh, v7.5).
# Run: kshana run examples/websocket_pool.ksh -- 9001 4
#      kshana run examples/websocket_pool.ksh -- 0 3 4 (ephemeral,
#      3 connections, 4 workers; handler sleeps 200ms per message so
#      concurrent clients overlap instead of queueing serially)
&"../stdlib/kws.ksh"
%Echo{tag:s}
$Echo.onmsg(msg:s):s{slp(200);^"echo: "+msg}
a:=args()
port:=9001
?|a|>=1{port:=ti(a[0])}
maxconn:=-1
?|a|>=2{maxconn:=ti(a[1])}
workers:=4
?|a|>=3{workers:=ti(a[2])}
srv:=tcplisten(port)
?srv<0{err("listen fail: "+tcperr());^^1}
!"listening "+ts(tcpport(srv))
out("")
!"handled "+ts(kwservepoolfd(srv,maxconn,workers,Echo{"e"}))
