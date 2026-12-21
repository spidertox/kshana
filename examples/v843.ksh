# v843.ksh — v8.43 demo: HTTP/2 server (h2c prior-knowledge) on the
# kweb router. WSS already shipped in v7.5/v7.6 (kwconnects /
# kwservetls + permessage-deflate), so v8.43 adds the missing
# server half of HTTP/2 (client builtins came in v8.42).
# Run:  kshana run examples/v843.ksh -- 8080
# Try:  curl --http2-prior-knowledge http://127.0.0.1:8080/echo?x=hi
#       curl --http2-prior-knowledge -X POST --data hello \
#            http://127.0.0.1:8080/echo
# Args: [port] [maxconn] [pool-workers]   (defaults 8080, -1, 0)
&"../stdlib/kweb.ksh"
%Echo{tag:s}
$Echo.handle(req:ms):s{
^krtext("h2 "+req["method"]+" "+req["path"]+" id="+mget(req,"id","-")+" q="+mget(req,"q:x","-")+" hdr="+mget(req,"header:x-custom","-")+" body="+req["body"])
}
%Big{tag:s}
$Big.handle(req:ms):s{^krtext(rpt("x",200000))}
%Status{tag:s}
$Status.handle(req:ms):s{^krresp(201,"application/json","{\"ok\":true}")}
%Len{tag:s}
$Len.handle(req:ms):s{^krtext("len="+ts(|req["body"]|))}
krget("/echo",Echo{"e"})
krpost("/echo",Echo{"e"})
krget("/users/:id",Echo{"e"})
krget("/big",Big{"b"})
krpost("/status",Status{"s"})
krpost("/len",Len{"l"})
mb:=env("KSHANA_H2_MAXBODY")
?mb!=""{kr_maxbody:=ti(mb)}
a:=args()
?|a|==0{
!"usage: kshana run examples/v843.ksh -- <port> [maxconn] [pool]"
!"then: curl --http2-prior-knowledge http://127.0.0.1:<port>/echo?x=hi"
^^0
}
port:=ti(a[0])
maxconn:=-1
?|a|>=2{maxconn:=ti(a[1])}
pool:=0
?|a|>=3{pool:=ti(a[2])}
srv:=tcplisten(port)
?srv<0{err("listen fail: "+tcperr());^^1}
!"listening "+ts(tcpport(srv))
out("")
?pool>0{
!"served "+ts(krserveh2poolfd(srv,maxconn,pool))
}:{
!"served "+ts(krserveh2fd(srv,maxconn))
}
