# kws.ksh — WebSocket (RFC 6455) server + client, ws + wss (v7.6.0).
# Import:  &"stdlib/kws.ksh"          (path relative to your file)
# Frames are byte arrays (ai 0-255) end to end via tcpsendb/tcprecvb
# (plain) or tlssendb/tlsrecvb (TLS), so NUL bytes in headers/
# payloads survive. Handler payloads are strings: text messages are
# exact; binary messages with NUL bytes truncate at the first NUL in
# the handler (frame layer stays exact — use kwparse/kwframe directly
# for binary protocols).
#
#   %%KWHandler{onmsg(msg:s):s}   return reply text, "" = no reply
#   kwserve(port,maxconn,h):i     sequential ws server, maxconn<0 forever
#   kwservefd(srv,maxconn,h):i    on a bound tcplisten handle
#   kwservetls(port,cert,key,maxconn,h):i   wss server (PEM cert/key)
#   kwservetlsfd(srv,maxconn,h):i wss on a bound tlslisten handle
#   kwserveconn(cli,h):i          one ws connection (handshake+loop)
#   kwservetlsconn(cli,h):i       one wss connection (tlsaccept handle)
#                                 both return messages handled,
#                                 -1 = bad handshake. Ping -> pong,
#                                 close echo, fragments reassembled.
#   kwservepool(port,maxconn,workers,h):i   thread-pool ws server
#   kwservepoolfd(srv,maxconn,workers,h):i  pool on tcplisten handle
#   kwservetlspool(port,cert,key,maxconn,workers,h):i  wss pool
#   kwservetlspoolfd(srv,maxconn,workers,h):i          wss pool (fd)
#                                 workers 1..64 pull connections from
#                                 a bounded channel queue; maxconn
#                                 counts CONNECTIONS (<0 = forever).
#                                 Handler runs concurrently: handler
#                                 state must be thread-safe (lnew/lock).
#                                 One pool per process (handler/queue
#                                 are module globals).
#   kwconnect(host,port,path):i   ws client handshake (verifies accept
#                                 key), fd or -1 + tcperr()
#   kwconnects(host,port,path):i  wss client, CA+hostname verify
#   kwconnectsi(host,port,path):i wss client WITHOUT cert verify
#                                 (explicit insecure, self-signed dev)
#   kwcsend(fd,msg):i             masked text frame (ws client)
#   kwcsends(fd,msg):i            masked text frame (wss client)
#   kwcrecv(fd):s                 next payload (ws), "" on close
#   kwcrecvs(fd):s                next payload (wss), "" on close
#                                 client leftover bytes live in a
#                                 thread-local slot: one client
#                                 connection per thread.
#   kwaccept(key):s               Sec-WebSocket-Accept value
#   kwframe(op,payload:ai):ai     server frame bytes (unmasked)
#   kwframem(op,payload:ai,mask:ai):ai  masked frame (mask = 4 bytes)
#   kwparse(raw:ai,requiremask:b):ai
#       -> [status, fin, op, payloadlen, consumed] then payload bytes
#          status 1=ok 0=need-more -1=protocol-error; payload starts
#          at index 5. op: 0 cont 1 text 2 binary 8 close 9 ping
#          10 pong. Validates RSV=0, control frames fin+<=125,
#          minimal length encoding, mask presence when required,
#          payload <= kw_maxmsg (default 1 MiB).
#   kw_protocols:as               server: allowed subprotocols
#                                 (first client-offered match wins)
#   kw_deflate:b                  server: accept permessage-deflate
#                                 (RFC 7692, no-context-takeover)
#   kw_negproto():s               negotiated subprotocol (this conn)
#   kw_negdeflate():b             deflate negotiated (this conn)
#   kwconnectp(host,port,path,protocols,deflate):i
#                                 ws client offering subprotocols
#                                 (comma list) + deflate; wss forms
#                                 kwconnectsp / kwconnectspi
# Limits: inflated permessage-deflate messages are capped at
# kw_maxmsg too (v8.50: a 1 MiB compressed frame could otherwise
# inflate to the 256 MiB zinf cap and reach the handler; server
# closes 1009, client recv returns ""). permessage-deflate
# needs libz at runtime (zdef/zinf);
# without it negotiation still succeeds but frames go uncompressed
# only when the peer also sends plain — a compressed peer frame
# then fails the connection. Text payloads not UTF-8 validated.

%%KWHandler{onmsg(msg:s):s}

kw_maxmsg:i:=1048576
kw_protocols:as:=[]
kw_deflate:b:=false
kw_queue:i:=-1
kw_handlers:aKWHandler:=[]

$kwbytes(s:s):ai{
out:ai:=[]
?|s|>0{@i:0..|s|-1{out<<ord(s,i)}}
^out
}
$kwstr(b:ai):s{
out:=""
@x:b{?x==0{^out}out+=chr(x)}
^out
}
# base64 of raw bytes (digest bytes may contain NUL: no b64e)
$kwb64(b:ai):s{
tab:="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
out:=""
i:=0
~i<|b|{
v:=b[i]*65536
?i+1<|b|{v+=b[i+1]*256}
?i+2<|b|{v+=b[i+2]}
out+=tab[v/262144%64]+tab[v/4096%64]
?i+1<|b|{out+=tab[v/64%64]}:{out+="="}
?i+2<|b|{out+=tab[v%64]}:{out+="="}
i+=3
}
^out
}
$kwhexval(c:s):i{
?dig(c){^ti(c)}
?c>="a"&&c<="f"{^ord(c)-87}
?c>="A"&&c<="F"{^ord(c)-55}
^-1
}
$kwaccept(key:s):s{
h:=sha1(tr(key)+"258EAFA5-E914-47DA-95CA-C5AB0DC85B11")
digest:ai:=[]
i:=0
~i<40{digest<<kwhexval(h[i])*16+kwhexval(h[i+1]);i+=2}
^kwb64(digest)
}
# header value (case-insensitive name) from an HTTP head, "" absent
$kwheader(head:s,name:s):s{
@line:sp(head,"\r\n"){
colon:=0
~colon<|line|&&line[colon]!=":"{colon+=1}
?colon<|line|&&lo(tr(line[:colon]))==lo(name){^tr(line[colon+1:])}
}
^""
}
# negotiated state lives in thread-local slots (pool-safe)
$kw_negproto():s{^tlsget("kwproto")}
$kw_negdeflate():b{^tlsget("kwdefl")=="1"}
$kw_pickproto(offered:s):s{
*kw_protocols
@o:sp(offered,","){
name:=tr(o)
?name!=""&&idx(kw_protocols,name)>=0{^name}
}
^""
}
# handshake response for a request head, "" if not a valid upgrade.
# Negotiates subprotocol (kw_protocols) + permessage-deflate
# (kw_deflate) and records both in thread-local slots.
$kwhandshake(head:s):s{
*kw_deflate
key:=kwheader(head,"sec-websocket-key")
?key==""{^""}
?!has(lo(kwheader(head,"upgrade")),"websocket"){^""}
?kwheader(head,"sec-websocket-version")!="13"{^""}
proto:=kw_pickproto(kwheader(head,"sec-websocket-protocol"))
defl:=kw_deflate&&has(lo(kwheader(head,"sec-websocket-extensions")),"permessage-deflate")
tlsset("kwproto",proto)
?defl{tlsset("kwdefl","1")}:{tlsset("kwdefl","0")}
resp:="HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: "+kwaccept(key)+"\r\n"
?proto!=""{resp+="Sec-WebSocket-Protocol: "+proto+"\r\n"}
?defl{resp+="Sec-WebSocket-Extensions: permessage-deflate; server_no_context_takeover; client_no_context_takeover\r\n"}
^resp+"\r\n"
}
# RFC 7692: compressed payload = raw DEFLATE minus 00 00 FF FF tail
$kw_deflate_msg(b:ai):ai{
c:=zdefl(b,true)
?|c|<=4{^[]}
^c[:|c|-4]
}
$kw_inflate_msg(b:ai):ai{
full:ai:=[]
@x:b{full<<x}
full<<0;full<<0;full<<255;full<<255
^zinfl(full,true)
}
$kwframe(op:i,payload:ai):ai{^kwframemask(op,payload,[],false)}
$kwframem(op:i,payload:ai,mask:ai):ai{^kwframemask(op,payload,mask,false)}
$kwframex(op:i,payload:ai,rsv1:b):ai{^kwframemask(op,payload,[],rsv1)}
$kwframemx(op:i,payload:ai,mask:ai,rsv1:b):ai{^kwframemask(op,payload,mask,rsv1)}
$kwframemask(op:i,payload:ai,mask:ai,rsv1:b):ai{
out:ai:=[]
b0:=128+op%16
?rsv1{b0+=64}
out<<b0
masked:=0
?|mask|==4{masked:=128}
n:=|payload|
?n<126{out<<masked+n}
:?n<65536{out<<masked+126;out<<n/256;out<<n%256}
:{
out<<masked+127
div:=72057594037927936
@k:0..7{out<<(n/div)%256;div/=256}
}
?masked==128{
@k:0..3{out<<mask[k]%256}
# xor without bitwise ops: per-byte via table-free arithmetic
?n>0{@i:0..n-1{out<<kwxor(payload[i]%256,mask[i%4]%256)}}
}:{
@x:payload{out<<x%256}
}
^out
}
$kwxor(a:i,b:i):i{
r:=0
bit:=1
@k:0..7{
?((a/bit)%2)!=((b/bit)%2){r+=bit}
bit*=2
}
^r
}
# kwparsex -> [status, fin, op, payloadlen, consumed, rsv1, payload...]
# rsv1=1 only accepted when allowdeflate (permessage-deflate on).
$kwparse(raw:ai,requiremask:b):ai{
p:=kwparsex(raw,requiremask,false)
?p[0]!=1{^[p[0],p[1],p[2],p[3],p[4]]}
out:ai:=[p[0],p[1],p[2],p[3],p[4]]
@x:p[6:]{out<<x}
^out
}
$kwparsex(raw:ai,requiremask:b,allowdeflate:b):ai{
*kw_maxmsg
bad:ai:=[-1,0,0,0,0,0]
more:ai:=[0,0,0,0,0,0]
?|raw|<2{^more}
b0:=raw[0]
b1:=raw[1]
fin:=0
?b0>=128{fin:=1}
rsv:=(b0/16)%8
op:=b0%16
rsv1:=0
?rsv==4&&allowdeflate{rsv1:=1}
?rsv!=0&&rsv1==0{^bad}
?rsv1==1&&op>=8{^bad}
?!(op==0||op==1||op==2||op==8||op==9||op==10){^bad}
masked:=b1>=128
?requiremask&&!masked{^bad}
plen:=b1%128
pos:=2
?plen==126{
?|raw|<4{^more}
plen:=raw[2]*256+raw[3]
?plen<126{^bad}
pos:=4
}:?plen==127{
?|raw|<10{^more}
?raw[2]>=128{^bad}
plen:=0
@k:2..9{plen:=plen*256+raw[k]}
?plen<65536{^bad}
pos:=10
}
?op>=8&&(fin==0||plen>125){^bad}
?plen>kw_maxmsg{^bad}
mask:ai:=[0,0,0,0]
?masked{
?|raw|<pos+4{^more}
@k:0..3{mask[k]:=raw[pos+k]}
pos+=4
}
?|raw|<pos+plen{^more}
out:ai:=[1,fin,op,plen,pos+plen,rsv1]
?plen>0{@i:0..plen-1{
v:=raw[pos+i]
?masked{v:=kwxor(v,mask[i%4])}
out<<v
}}
^out
}
# --- transport (plain TCP vs TLS) -----------------------------------
$kwtsend(cli:i,tls:b,b:ai):i{?tls{^tlssendb(cli,b)}^tcpsendb(cli,b)}
$kwtsends(cli:i,tls:b,s:s):i{?tls{^tlssend(cli,s)}^tcpsend(cli,s)}
$kwtrecv(cli:i,tls:b,max:i):ai{?tls{^tlsrecvb(cli,max)}^tcprecvb(cli,max)}
$kwtclose(cli:i,tls:b):b{?tls{^tlsclose(cli)}^tcpclose(cli)}
# leftover bytes after a handshake head, hex-encoded in a thread-local
# slot (pool workers / client threads never share a rest buffer)
$kwrestset(key:s,b:ai){
tab:="0123456789abcdef"
h:=""
@x:b{h+=tab[(x%256)/16]+tab[x%16]}
tlsset(key,h)
}
$kwrestget(key:s):ai{
h:=tlsget(key)
out:ai:=[]
i:=0
~i+1<|h|{out<<kwhexval(h[i])*16+kwhexval(h[i+1]);i+=2}
^out
}
# read until \r\n\r\n (byte-exact); rest bytes -> "kwheadrest" slot
$kwreadhead(cli:i,tls:b):s{
raw:ai:=[]
kwrestset("kwheadrest",[])
~true{
i:=0
found:=-1
~i+3<|raw|{
?raw[i]==13&&raw[i+1]==10&&raw[i+2]==13&&raw[i+3]==10{found:=i;!!}
i+=1
}
?found>=0{
kwrestset("kwheadrest",raw[found+4:])
^kwstr(raw[0:found])
}
?|raw|>65536{^""}
chunk:=kwtrecv(cli,tls,8192)
?|chunk|==0{^""}
@x:chunk{raw<<x}
}
^""
}
$kwserveconn2(cli:i,tls:b,h:KWHandler):i{
head:=kwreadhead(cli,tls)
resp:=kwhandshake(head)
?resp==""{
kwtsends(cli,tls,"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
kwtclose(cli,tls)
^-1
}
kwtsends(cli,tls,resp)
defl:=kw_negdeflate()
raw:ai:=kwrestget("kwheadrest")
handled:=0
frag:ai:=[]
fragop:=0
fragdefl:=false
~true{
p:=kwparsex(raw,true,defl)
?p[0]==0{
chunk:=kwtrecv(cli,tls,8192)
?|chunk|==0{!!}
@x:chunk{raw<<x}
~~
}
?p[0]<0{
kwtsend(cli,tls,kwframe(8,[3,234]))
!!}
raw:=raw[p[4]:]
fin:=p[1]
op:=p[2]
payload:=p[6:]
?=op{
9{kwtsend(cli,tls,kwframe(10,payload))}
10{handled+=0}
8{
kwtsend(cli,tls,kwframe(8,payload))
!!}
:{
?op!=0{
?fragop!=0{kwtsend(cli,tls,kwframe(8,[3,234]));!!}
frag:=payload
fragop:=op
fragdefl:=p[5]==1
}:{
?fragop==0{kwtsend(cli,tls,kwframe(8,[3,234]));!!}
@x:payload{frag<<x}
?|frag|>kw_maxmsg{kwtsend(cli,tls,kwframe(8,[3,241]));!!}
}
?fin==1{
msg:=frag
?fragdefl{
msg:=kw_inflate_msg(frag)
?|msg|==0&&|frag|>0{kwtsend(cli,tls,kwframe(8,[3,234]));!!}
?|msg|>kw_maxmsg{kwtsend(cli,tls,kwframe(8,[3,241]));!!}
}
reply:=h.onmsg(kwstr(msg))
handled+=1
frag:ai:=[]
fragop:=0
fragdefl:=false
?reply!=""{
rb:=kwbytes(reply)
sent:=false
?defl{
cb:=kw_deflate_msg(rb)
?|cb|>0{kwtsend(cli,tls,kwframex(1,cb,true));sent:=true}
}
?!sent{kwtsend(cli,tls,kwframe(1,rb))}
}
}
}
}
}
kwtclose(cli,tls)
^handled
}
$kwserveconn(cli:i,h:KWHandler):i{^kwserveconn2(cli,false,h)}
$kwservetlsconn(cli:i,h:KWHandler):i{^kwserveconn2(cli,true,h)}
$kwservefd2(srv:i,tls:b,maxconn:i,h:KWHandler):i{
served:=0
~maxconn<0||served<maxconn{
cli:=-1
?tls{cli:=tlsaccept(srv)}:{cli:=tcpaccept(srv)}
?cli<0{!!}
kwserveconn2(cli,tls,h)
served+=1
}
kwtclose(srv,tls)
^served
}
$kwservefd(srv:i,maxconn:i,h:KWHandler):i{^kwservefd2(srv,false,maxconn,h)}
$kwserve(port:i,maxconn:i,h:KWHandler):i{
srv:=tcplisten(port)
?srv<0{^-1}
^kwservefd(srv,maxconn,h)
}
$kwservetlsfd(srv:i,maxconn:i,h:KWHandler):i{^kwservefd2(srv,true,maxconn,h)}
$kwservetls(port:i,cert:s,key:s,maxconn:i,h:KWHandler):i{
srv:=tlslisten(port,cert,key)
?srv<0{^-1}
^kwservetlsfd(srv,maxconn,h)
}
# --- thread pool (v7.5) ---------------------------------------------
# Workers pull encoded connections (cli*2 + tls?1:0) from kw_queue;
# -1 = stop. Handler is kw_handlers[0] (one pool per process).
$kwworker(id:i):i{
*kw_queue,kw_handlers
handled:=0
~true{
v:=chrecv(kw_queue)
?v<0{!!}
handled+=kwserveconn2(v/2,v%2==1,kw_handlers[0])
}
^handled
}
$kwpoolrun(srv:i,tls:b,maxconn:i,workers:i,h:KWHandler):i{
*kw_queue,kw_handlers
?workers<1{workers:=1}
?workers>64{workers:=64}
kw_handlers:=[]
kw_handlers<<h
kw_queue:=chnew(workers*4)
handles:ai:=[]
@w:0..workers-1{handles<<spn(kwworker,w)}
accepted:=0
~maxconn<0||accepted<maxconn{
cli:=-1
?tls{cli:=tlsaccept(srv)}:{cli:=tcpaccept(srv)}
?cli<0{!!}
enc:=cli*2
?tls{enc+=1}
chsend(kw_queue,enc)
accepted+=1
}
@w:0..workers-1{chsend(kw_queue,-1)}
handled:=0
@hd:handles{handled+=join(hd)}
chclose(kw_queue)
kw_queue:=-1
kwtclose(srv,tls)
^handled
}
$kwservepoolfd(srv:i,maxconn:i,workers:i,h:KWHandler):i{^kwpoolrun(srv,false,maxconn,workers,h)}
$kwservepool(port:i,maxconn:i,workers:i,h:KWHandler):i{
srv:=tcplisten(port)
?srv<0{^-1}
^kwservepoolfd(srv,maxconn,workers,h)
}
$kwservetlspoolfd(srv:i,maxconn:i,workers:i,h:KWHandler):i{^kwpoolrun(srv,true,maxconn,workers,h)}
$kwservetlspool(port:i,cert:s,key:s,maxconn:i,workers:i,h:KWHandler):i{
srv:=tlslisten(port,cert,key)
?srv<0{^-1}
^kwservetlspoolfd(srv,maxconn,workers,h)
}
# --- client ---------------------------------------------------------
$kwconnect2(host:s,port:i,path:s,tls:b,verify:b,protocols:s,deflate:b):i{
fd:=-1
?tls{
?verify{fd:=tlsconnect(host,port)}:{fd:=tlsconnecti(host,port)}
}:{fd:=tcpconnect(host,port)}
?fd<0{^-1}
key:=b64e(uuid())
req:="GET "+path+" HTTP/1.1\r\nHost: "+host+":"+ts(port)+"\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: "+key+"\r\nSec-WebSocket-Version: 13\r\n"
?protocols!=""{req+="Sec-WebSocket-Protocol: "+protocols+"\r\n"}
?deflate{req+="Sec-WebSocket-Extensions: permessage-deflate; client_no_context_takeover\r\n"}
req+="\r\n"
kwtsends(fd,tls,req)
head:=kwreadhead(fd,tls)
?head==""||!has(head,"101")||kwheader(head,"sec-websocket-accept")!=kwaccept(key){
kwtclose(fd,tls)
^-1
}
selproto:=kwheader(head,"sec-websocket-protocol")
?selproto!=""{
offered:=false
@o:sp(protocols,","){?tr(o)==selproto{offered:=true}}
?!offered{kwtclose(fd,tls);^-1}
}
seldefl:=deflate&&has(lo(kwheader(head,"sec-websocket-extensions")),"permessage-deflate")
tlsset("kwproto",selproto)
?seldefl{tlsset("kwdefl","1")}:{tlsset("kwdefl","0")}
kwrestset("kwcrest",kwrestget("kwheadrest"))
^fd
}
$kwconnect(host:s,port:i,path:s):i{^kwconnect2(host,port,path,false,true,"",false)}
$kwconnects(host:s,port:i,path:s):i{^kwconnect2(host,port,path,true,true,"",false)}
$kwconnectsi(host:s,port:i,path:s):i{^kwconnect2(host,port,path,true,false,"",false)}
$kwconnectp(host:s,port:i,path:s,protocols:s,deflate:b):i{^kwconnect2(host,port,path,false,true,protocols,deflate)}
$kwconnectsp(host:s,port:i,path:s,protocols:s,deflate:b):i{^kwconnect2(host,port,path,true,true,protocols,deflate)}
$kwconnectspi(host:s,port:i,path:s,protocols:s,deflate:b):i{^kwconnect2(host,port,path,true,false,protocols,deflate)}
$kwcsend2(fd:i,tls:b,msg:s):i{
seed(now()*1000000+pid())
mask:ai:=[rndi(0,255),rndi(0,255),rndi(0,255),rndi(0,255)]
?kw_negdeflate(){
cb:=kw_deflate_msg(kwbytes(msg))
?|cb|>0{^kwtsend(fd,tls,kwframemx(1,cb,mask,true))}
}
^kwtsend(fd,tls,kwframem(1,kwbytes(msg),mask))
}
$kwcsend(fd:i,msg:s):i{^kwcsend2(fd,false,msg)}
$kwcsends(fd:i,msg:s):i{^kwcsend2(fd,true,msg)}
$kwcrecv2(fd:i,tls:b):s{
*kw_maxmsg
raw:ai:=kwrestget("kwcrest")
frag:ai:=[]
fragdefl:=false
~true{
p:=kwparsex(raw,false,kw_negdeflate())
?p[0]==0{
chunk:=kwtrecv(fd,tls,8192)
?|chunk|==0{kwrestset("kwcrest",raw);^""}
@x:chunk{raw<<x}
~~
}
?p[0]<0{kwrestset("kwcrest",[]);^""}
raw:=raw[p[4]:]
?=p[2]{
9{
seed(now()*1000000+pid())
kwtsend(fd,tls,kwframem(10,p[6:],[rndi(0,255),rndi(0,255),rndi(0,255),rndi(0,255)]))
}
8{kwrestset("kwcrest",raw);^""}
:{
?p[2]!=0{fragdefl:=p[5]==1}
@x:p[6:]{frag<<x}
?|frag|>kw_maxmsg{kwrestset("kwcrest",[]);^""}
?p[1]==1{
kwrestset("kwcrest",raw)
?fragdefl{
msg:=kw_inflate_msg(frag)
?|msg|>kw_maxmsg{^""}
^kwstr(msg)
}
^kwstr(frag)
}
}
}
}
^""
}
$kwcrecv(fd:i):s{^kwcrecv2(fd,false)}
$kwcrecvs(fd:i):s{^kwcrecv2(fd,true)}
