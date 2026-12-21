# v844.ksh — v8.44 demo: HTTPS HTTP/2 server (TLS ALPN) on the
# kweb router. One TLS port: clients offering ALPN "h2" get
# HTTP/2, clients offering only "http/1.1" (or no ALPN) get the
# HTTP/1.1 router — same handlers either way (krservetlsh2).
# The runtime side is opt-in: tlslistenh2/tlsconnecth2(i) +
# tlsalpn(h); plain tlslisten/tlsconnect stay ALPN-free, so
# krservetls (HTTP/1.1) and kwservetls (wss) never negotiate a
# protocol they cannot speak. Cert verification stays the
# default on the client (tlsconnecth2); tlsconnecth2i is the
# explicit insecure opt-out for self-signed dev servers.
# Run:  openssl req -x509 -newkey rsa:2048 -nodes -days 1 \
#         -keyout key.pem -out cert.pem -subj /CN=localhost
#       kshana run examples/v844.ksh -- 8443 cert.pem key.pem
# Try:  curl -k --http2   https://127.0.0.1:8443/echo?x=hi
#       curl -k --http1.1 https://127.0.0.1:8443/echo?x=hi
# Args: [port] [cert] [key] [maxconn] [pool-workers]
#       (defaults 8443, cert.pem, key.pem, -1, 0; maxconn
#        counts connections, streams multiplex inside h2 ones)
&"../stdlib/kweb.ksh"
%Echo{tag:s}
$Echo.handle(req:ms):s{
^krtext("https "+req["method"]+" "+req["path"]+" alpn="+kralpn()+" id="+mget(req,"id","-")+" q="+mget(req,"q:x","-")+" hdr="+mget(req,"header:x-custom","-")+" body="+req["body"])
}
%Big{tag:s}
$Big.handle(req:ms):s{^krtext(rpt("x",200000))}
%Status{tag:s}
$Status.handle(req:ms):s{^krresp(201,"application/json","{\"ok\":true}")}
krget("/echo",Echo{"e"})
krpost("/echo",Echo{"e"})
krget("/users/:id",Echo{"e"})
krget("/big",Big{"b"})
krpost("/status",Status{"s"})
a:=args()
?|a|==0{
!"usage: kshana run examples/v844.ksh -- <port> <cert.pem> <key.pem> [maxconn] [pool]"
!"then: curl -k --http2 https://127.0.0.1:<port>/echo?x=hi"
^^0
}
port:=ti(a[0])
cert:="cert.pem"
key:="key.pem"
?|a|>=3{cert:=a[1];key:=a[2]}
maxconn:=-1
?|a|>=4{maxconn:=ti(a[3])}
pool:=0
?|a|>=5{pool:=ti(a[4])}
srv:=tlslistenh2(port,cert,key)
?srv<0{err("tls listen fail: "+tlserr());^^1}
!"listening "+ts(tlsport(srv))
out("")
?pool>0{
!"served "+ts(krservetlsh2poolfd(srv,maxconn,pool))
}:{
!"served "+ts(krservetlsh2fd(srv,maxconn))
}
