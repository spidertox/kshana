# KSHANA v6.7 web server: asal TCP socket par HTTP/1.1 jawab.
# Run: kshana run examples/webserver.ksh -- 8080
#      kshana run examples/webserver.ksh -- 0 1   (ephemeral port, 1 request)
# Fir browser/curl: http://127.0.0.1:8080/  ya  /namaste
a:=args()
port:=8080
?|a|>=1{port:=ti(a[0])}
maxreq:=-1
?|a|>=2{maxreq:=ti(a[1])}
srv:=tcplisten(port)
?srv<0{err("listen fail: "+tcperr());^^1}
!"listening "+ts(tcpport(srv))
out("")
served:=0
~maxreq<0||served<maxreq{
cli:=tcpaccept(srv)
?cli<0{err("accept fail: "+tcperr());!!}
req:=tcprecv(cli,8192)
path:="/"
parts:=sp(req," ")
?|parts|>=2{path:=parts[1]}
body:="<h1>Namaste from KSHANA</h1><p>path: "+path+"</p>"
?path=="/namaste"{body:="<h1>नमस्ते दुनिया</h1><p>KSHANA v6.7 socket server</p>"}
resp:="HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: "+ts(|body|)+"\r\nConnection: close\r\n\r\n"+body
tcpsend(cli,resp)
tcpclose(cli)
served+=1
}
tcpclose(srv)
!"served "+ts(served)
