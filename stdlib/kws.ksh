# kws.ksh — WebSocket (RFC 6455) server + client, first version (v7.4.0).
# Import:  &"stdlib/kws.ksh"          (path relative to your file)
# Frames are byte arrays (ai 0-255) end to end via tcpsendb/tcprecvb,
# so NUL bytes in headers/payloads survive. Handler payloads are
# strings: text messages are exact; binary messages with NUL bytes
# truncate at the first NUL in the handler (frame layer stays exact —
# use kwparse/kwframe directly for binary protocols).
#
#   %%KWHandler{onmsg(msg:s):s}   return reply text, "" = no reply
#   kwserve(port,maxconn,h):i     sequential server, maxconn<0 forever
#   kwservefd(srv,maxconn,h):i    on a bound tcplisten handle
#   kwserveconn(cli,h):i          one connection (handshake+loop),
#                                 returns messages handled, -1 = bad
#                                 handshake. Ping -> pong, close echo,
#                                 fragmented messages reassembled.
#   kwconnect(host,port,path):i   client handshake (verifies accept
#                                 key), fd or -1 + tcperr()
#   kwcsend(fd,msg):i             masked text frame (client side)
#   kwcrecv(fd):s                 next text/binary payload, "" close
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
# Limits: no permessage-deflate/extensions, no subprotocol
# negotiation (echoes none), text payloads are not UTF-8 validated,
# server is sequential (one connection at a time; pool = spawn your
# own threads around kwserveconn), plain ws:// only (no wss/TLS yet).

%%KWHandler{onmsg(msg:s):s}

kw_maxmsg:i:=1048576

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
# handshake response for a request head, "" if not a valid upgrade
$kwhandshake(head:s):s{
key:=kwheader(head,"sec-websocket-key")
?key==""{^""}
?!has(lo(kwheader(head,"upgrade")),"websocket"){^""}
?kwheader(head,"sec-websocket-version")!="13"{^""}
^"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: "+kwaccept(key)+"\r\n\r\n"
}
$kwframe(op:i,payload:ai):ai{^kwframemask(op,payload,[])}
$kwframem(op:i,payload:ai,mask:ai):ai{^kwframemask(op,payload,mask)}
$kwframemask(op:i,payload:ai,mask:ai):ai{
out:ai:=[]
out<<128+op%16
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
$kwparse(raw:ai,requiremask:b):ai{
*kw_maxmsg
bad:ai:=[-1,0,0,0,0]
more:ai:=[0,0,0,0,0]
?|raw|<2{^more}
b0:=raw[0]
b1:=raw[1]
fin:=0
?b0>=128{fin:=1}
rsv:=(b0/16)%8
op:=b0%16
?rsv!=0{^bad}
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
out:ai:=[1,fin,op,plen,pos+plen]
?plen>0{@i:0..plen-1{
v:=raw[pos+i]
?masked{v:=kwxor(v,mask[i%4])}
out<<v
}}
^out
}
# read until \r\n\r\n (byte-exact); returns [head-bytes..., ] via
# globals-free trick: caller uses kwreadhead2 which returns as with
# [head, rest-as-string-of-bytes] -- rest bytes >127/NUL would break,
# so rest is returned as ai through kw_head_rest global.
kw_head_rest:ai:=[]
$kwreadhead(cli:i):s{
*kw_head_rest
raw:ai:=[]
kw_head_rest:ai:=[]
~true{
# find \r\n\r\n
i:=0
found:=-1
~i+3<|raw|{
?raw[i]==13&&raw[i+1]==10&&raw[i+2]==13&&raw[i+3]==10{found:=i;!!}
i+=1
}
?found>=0{
kw_head_rest:=raw[found+4:]
^kwstr(raw[0:found])
}
?|raw|>65536{^""}
chunk:=tcprecvb(cli,8192)
?|chunk|==0{^""}
@x:chunk{raw<<x}
}
^""
}
$kwserveconn(cli:i,h:KWHandler):i{
*kw_head_rest
head:=kwreadhead(cli)
resp:=kwhandshake(head)
?resp==""{
tcpsend(cli,"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
tcpclose(cli)
^-1
}
tcpsend(cli,resp)
raw:ai:=kw_head_rest
handled:=0
frag:ai:=[]
fragop:=0
~true{
p:=kwparse(raw,true)
?p[0]==0{
chunk:=tcprecvb(cli,8192)
?|chunk|==0{!!}
@x:chunk{raw<<x}
~~
}
?p[0]<0{
tcpsendb(cli,kwframe(8,[3,234]))
!!}
raw:=raw[p[4]:]
fin:=p[1]
op:=p[2]
payload:=p[5:]
?=op{
9{tcpsendb(cli,kwframe(10,payload))}
10{handled+=0}
8{
tcpsendb(cli,kwframe(8,payload))
!!}
:{
?op!=0{
?fragop!=0{tcpsendb(cli,kwframe(8,[3,234]));!!}
frag:=payload
fragop:=op
}:{
?fragop==0{tcpsendb(cli,kwframe(8,[3,234]));!!}
@x:payload{frag<<x}
?|frag|>kw_maxmsg{tcpsendb(cli,kwframe(8,[3,241]));!!}
}
?fin==1{
reply:=h.onmsg(kwstr(frag))
handled+=1
frag:ai:=[]
fragop:=0
?reply!=""{tcpsendb(cli,kwframe(1,kwbytes(reply)))}
}
}
}
}
tcpclose(cli)
^handled
}
$kwservefd(srv:i,maxconn:i,h:KWHandler):i{
served:=0
~maxconn<0||served<maxconn{
cli:=tcpaccept(srv)
?cli<0{!!}
kwserveconn(cli,h)
served+=1
}
tcpclose(srv)
^served
}
$kwserve(port:i,maxconn:i,h:KWHandler):i{
srv:=tcplisten(port)
?srv<0{^-1}
^kwservefd(srv,maxconn,h)
}
# --- client ---------------------------------------------------------
kw_client_rest:ai:=[]
$kwconnect(host:s,port:i,path:s):i{
*kw_client_rest
fd:=tcpconnect(host,port)
?fd<0{^-1}
key:=b64e(uuid())
req:="GET "+path+" HTTP/1.1\r\nHost: "+host+":"+ts(port)+"\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: "+key+"\r\nSec-WebSocket-Version: 13\r\n\r\n"
tcpsend(fd,req)
head:=kwreadhead(fd)
?head==""||!has(head,"101")||kwheader(head,"sec-websocket-accept")!=kwaccept(key){
tcpclose(fd)
^-1
}
kw_client_rest:=kw_head_rest
^fd
}
$kwcsend(fd:i,msg:s):i{
seed(now()*1000000+pid())
mask:ai:=[rndi(0,255),rndi(0,255),rndi(0,255),rndi(0,255)]
^tcpsendb(fd,kwframem(1,kwbytes(msg),mask))
}
$kwcrecv(fd:i):s{
*kw_client_rest
raw:ai:=kw_client_rest
frag:ai:=[]
~true{
p:=kwparse(raw,false)
?p[0]==0{
chunk:=tcprecvb(fd,8192)
?|chunk|==0{kw_client_rest:=raw;^""}
@x:chunk{raw<<x}
~~
}
?p[0]<0{kw_client_rest:ai:=[];^""}
raw:=raw[p[4]:]
?=p[2]{
9{
seed(now()*1000000+pid())
tcpsendb(fd,kwframem(10,p[5:],[rndi(0,255),rndi(0,255),rndi(0,255),rndi(0,255)]))
}
8{kw_client_rest:=raw;^""}
:{
@x:p[5:]{frag<<x}
?p[1]==1{kw_client_rest:=raw;^kwstr(frag)}
}
}
}
^""
}
