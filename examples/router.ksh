# v7.1 HTTP router framework demo (stdlib/kweb.ksh).
# Run: kshana run examples/router.ksh -- 8080
#      kshana run examples/router.ksh -- 0 3   (ephemeral, 3 requests)
# Fir: curl localhost:8080/  curl localhost:8080/users/42
#      curl -X POST -d hello localhost:8080/echo
&"../stdlib/kweb.ksh"
%Home{tag:s}
$Home.handle(req:ms):s{^krhtml("<h1>Namaste from KSHANA router</h1>")}
%User{tag:s}
$User.handle(req:ms):s{^krjson("{\"id\":\""+req["id"]+"\"}")}
%Echo{tag:s}
$Echo.handle(req:ms):s{^krtext("echo: "+req["body"])}
%Auth{tag:s}
$Auth.before(req:ms):s{
?req["path"]=="/admin"&&mget(req,"header:x-key","")!="secret"{
^krresp(401,"text/plain; charset=utf-8","401 unauthorized")
}
^""
}
krget("/",Home{"h"})
krget("/users/:id",User{"u"})
krpost("/echo",Echo{"e"})
krget("/admin",Home{"a"})
kruse(Auth{"a"})
a:=args()
port:=8080
?|a|>=1{port:=ti(a[0])}
maxreq:=-1
?|a|>=2{maxreq:=ti(a[1])}
srv:=tcplisten(port)
?srv<0{err("listen fail: "+tcperr());^^1}
!"listening "+ts(tcpport(srv))
out("")
!"served "+ts(krservefd(srv,maxreq))
