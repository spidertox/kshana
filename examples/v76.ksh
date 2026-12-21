# v76.ksh — v7.6 demo: zlib builtins, websocket subprotocol +
# permessage-deflate negotiation, ORM tab/newline round-trip.
# Run: kshana run examples/v76.ksh
&"../stdlib/kws.ksh"
&"../stdlib/korm.ksh"
%Echo{tag:s}
$Echo.onmsg(msg:s):s{^"echo["+kw_negproto()+"]: "+msg}
# zlib: raw DEFLATE round-trip (dlopen libz, error-as-value)
b:ai:=[]
@i:0..999{b<<65+i%26}
c:=zdef(b)
!"zdef 1000 -> "+ts(|c|)+" bytes, zinf back "+ts(|zinf(c)|)
# websocket server that accepts subprotocols + permessage-deflate
kw_protocols:=["chat","super"]
kw_deflate:=true
srv:=tcplisten(0)
port:=tcpport(srv)
$serve(x:i):i{^kwservefd(srv,1,Echo{"e"})}
h:=spn(serve,0)
fd:=kwconnectp("127.0.0.1",port,"/","super, chat",true)
!"negotiated protocol="+kw_negproto()+" deflate="+ts(kw_negdeflate())
big:=""
@i:0..49{big+="namaste-duniya-"}
kwcsend(fd,big)
r:=kwcrecv(fd)
!"compressed echo ok: "+ts(r=="echo[super]: "+big)
tcpclose(fd)
!"served "+ts(join(h))
# ORM values with tab/newline now round-trip exactly (hex in SQL)
db:=sqlopen(":memory:")
kormtable(db,"notes",["title","body"])
id:=korminsert(db,"notes",{"title":"a\tb","body":"line1\nline2"})
row:=kormfind(db,"notes",id)
!"orm round-trip: "+ts(row["title"]=="a\tb"&&row["body"]=="line1\nline2")
