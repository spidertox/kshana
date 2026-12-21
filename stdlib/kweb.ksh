# kweb.ksh - HTTP router framework on the socket server (v7.3.0).
# Import:  &"stdlib/kweb.ksh"          (path relative to your file)
# Handlers are structs implementing KHandler (no lambdas in KSHANA,
# interfaces are the callback mechanism). Middleware: KBefore runs
# before routing's handler - return "" to continue, or a full HTTP
# response (krresp/krtext/...) to short-circuit. KAfter sees and may
# replace the response. Registration order = execution order.
#
#   %%KHandler{handle(req:ms):s}     return a full response string
#   %%KBefore{before(req:ms):s}      "" = continue
#   %%KAfter{wrap(req:ms,resp:s):s} return (possibly new) response
#
#   krget(pattern,handler) krpost(...) krroute(method,pattern,handler)
#   kruse(mw:KBefore)      kruseafter(mw:KAfter)
#   krserve(port,maxreq):i blocking server; maxreq<0 = forever;
#                          returns served count, -1 if listen failed
#   krservetls(port,cert,key,maxreq):i   same over TLS (libssl dlopen)
#   krservetlsfd(srv,maxreq):i           TLS on a bound tlslisten handle
#   krservepool(port,maxconn,workers):i  thread-pool server (v7.3):
#                          workers (1..64) pull connections from a
#                          bounded channel queue; maxconn counts
#                          CONNECTIONS accepted (<0 = forever), each
#                          connection keep-alive up to 100 requests.
#                          krservepoolfd(srv,...) / krservetlspool /
#                          krservetlspoolfd variants. Handlers and
#                          middleware run concurrently: registration
#                          must finish before serving, and handler
#                          state must be thread-safe (lnew/lock).
# Chunked transfer (v7.3): request bodies with
# Transfer-Encoding: chunked are decoded (extensions + trailers
# accepted, kr_maxbody cap -> 413, bad chunk -> 400, chunked +
# Content-Length together -> 400 smuggling guard). Expect:
# 100-continue is answered before the body is read.
# krchunked(code,ctype,body) builds a chunked-encoded response.
# Keep-alive: HTTP/1.1 default on (Connection: close to opt out),
# HTTP/1.0 default off (Connection: keep-alive to opt in); max 100
# requests/connection, pipelined bytes carry over. kr_maxbody caps
# Content-Length (default 1 MiB, 413 beyond; bad length -> 400).
#   krhandle(method,path,query,headers:ms,body):s
#                          pure dispatch (unit-testable, no socket)
# Patterns: "/users/:id/posts/:pid" captures into req["id"] etc;
# trailing "/*" captures the rest into req["*"]. Method "*" = any.
# req map: method, path, query, body, pattern, header:<lower-name>,
# q:<query-param> (URL-decoded), plus path params by name.
# Responses: krresp(code,ctype,body) krtext(body) krhtml(body)
#            krjson(body) krnotfound() krredirect(url)
# Streaming (v7.9): %%KChunkSource{next():s} - return chunks, "" = end.
#   krstream(code,ctype,src) / krssestream(src) (text/event-stream;
#   format events with krsse(data)). The server pulls chunks and
#   sends chunked frames as they arrive; a client disconnect stops
#   the pull. NOTE: method self is a copy, so chunk-source state
#   must live in an array/map field (shared) or a global, not a
#   plain int field. KAfter middleware is skipped for stream/binary
#   responses (it cannot wrap a body that does not exist yet).
# Binary (v7.9): krbytesresp(code,ctype,bytes:ai) - NUL-safe body
#   sent via tcpsendb/tlssendb. Request bodies stay text.
# Read timeout (v7.9): kr_readtimeout (ms, 0 = off, default off)
#   bounds every socket read (headers/body) via tcprecvt/tlsrecvt;
#   a slowloris client is dropped when it fires. Set it before
#   serving: kr_readtimeout:=5000 (top-level assignment).
# Limits: text request bodies (no NUL), header block <= 64 KiB,
# no HTTP/2.

%%KHandler{handle(req:ms):s}
%%KBefore{before(req:ms):s}
%%KAfter{wrap(req:ms,resp:s):s}
%%KChunkSource{next():s}
%KrDoneSource{dummy:i}
$KrDoneSource.next():s{^""}

kr_methods:as:=[]
kr_patterns:as:=[]
kr_handlers:aKHandler:=[]
kr_befores:aKBefore:=[]
kr_afters:aKAfter:=[]
kr_queue:i:=-1
kr_maxbody:i:=1048576
kr_readtimeout:i:=0
# stream/binary response registries: handler returns a marker
# response carrying X-Kshana-Stream/-Bytes: <id>; the server
# resolves and clears the entry when sending. Lock-guarded so
# pool workers can register concurrently.
kr_stream_src:aKChunkSource:=[]
kr_bytes_body:aai:=[]
kr_reg_lock:i:=lnew()

$krroute(method:s,pattern:s,h:KHandler):i{
*kr_methods
*kr_patterns
*kr_handlers
kr_methods<<up(method)
kr_patterns<<pattern
kr_handlers<<h
^|kr_methods|-1
}
$krget(pattern:s,h:KHandler):i{^krroute("GET",pattern,h)}
$krpost(pattern:s,h:KHandler):i{^krroute("POST",pattern,h)}
$kruse(mw:KBefore):i{
*kr_befores
kr_befores<<mw
^|kr_befores|-1
}
$kruseafter(mw:KAfter):i{
*kr_afters
kr_afters<<mw
^|kr_afters|-1
}
$krreset():v{
*kr_methods
*kr_patterns
*kr_handlers
*kr_befores
*kr_afters
kr_methods:as:=[]
kr_patterns:as:=[]
kr_handlers:aKHandler:=[]
kr_befores:aKBefore:=[]
kr_afters:aKAfter:=[]
kr_stream_src:aKChunkSource:=[]
kr_bytes_body:aai:=[]
tlsset("kr_conn","close")
kr_maxbody:i:=1048576
}
$krconn():s{
c:=tlsget("kr_conn")
?c==""{^"close"}
^c
}
$krstatus(code:i):s{
?=code{
200{^"OK"}
201{^"Created"}
204{^"No Content"}
301{^"Moved Permanently"}
302{^"Found"}
400{^"Bad Request"}
401{^"Unauthorized"}
403{^"Forbidden"}
404{^"Not Found"}
405{^"Method Not Allowed"}
500{^"Internal Server Error"}
:{^"Status"}
}
}
$krcleanhdr(v:s):s{^rep(rep(v,"\r",""),"\n","")}
$krresp(code:i,ctype:s,body:s):s{
^"HTTP/1.1 "+ts(code)+" "+krstatus(code)+"\r\nContent-Type: "+krcleanhdr(ctype)+"\r\nContent-Length: "+ts(|body|)+"\r\nConnection: "+krconn()+"\r\n\r\n"+body
}
$krtext(body:s):s{^krresp(200,"text/plain; charset=utf-8",body)}
$krhtml(body:s):s{^krresp(200,"text/html; charset=utf-8",body)}
$krjson(body:s):s{^krresp(200,"application/json",body)}
$krnotfound():s{^krresp(404,"text/plain; charset=utf-8","404 not found")}
$krredirect(url:s):s{
^"HTTP/1.1 302 Found\r\nLocation: "+krcleanhdr(url)+"\r\nContent-Length: 0\r\nConnection: "+krconn()+"\r\n\r\n"
}
$krchunked(code:i,ctype:s,body:s):s{
out:="HTTP/1.1 "+ts(code)+" "+krstatus(code)+"\r\nContent-Type: "+krcleanhdr(ctype)+"\r\nTransfer-Encoding: chunked\r\nConnection: "+krconn()+"\r\n\r\n"
i:=0
~i<|body|{
n:=|body|-i
?n>8192{n:=8192}
out+=krhexnum(n)+"\r\n"+body[i:i+n]+"\r\n"
i+=n
}
out+="0\r\n\r\n"
^out
}
$krstream(code:i,ctype:s,src:KChunkSource):s{
*kr_stream_src
*kr_reg_lock
lock(kr_reg_lock)
kr_stream_src<<src
id:=|kr_stream_src|-1
unlock(kr_reg_lock)
^"HTTP/1.1 "+ts(code)+" "+krstatus(code)+"\r\nContent-Type: "+krcleanhdr(ctype)+"\r\nTransfer-Encoding: chunked\r\nConnection: "+krconn()+"\r\nX-Kshana-Stream: "+ts(id)+"\r\n\r\n"
}
$krssestream(src:KChunkSource):s{^krstream(200,"text/event-stream",src)}
# one SSE event: multi-line data becomes multiple data: lines
$krsse(data:s):s{
out:=""
@line:sp(data,"\n"){out+="data: "+line+"\n"}
^out+"\n"
}
$krbytesresp(code:i,ctype:s,bytes:ai):s{
*kr_bytes_body
*kr_reg_lock
lock(kr_reg_lock)
kr_bytes_body<<bytes
id:=|kr_bytes_body|-1
unlock(kr_reg_lock)
^"HTTP/1.1 "+ts(code)+" "+krstatus(code)+"\r\nContent-Type: "+krcleanhdr(ctype)+"\r\nContent-Length: "+ts(|bytes|)+"\r\nConnection: "+krconn()+"\r\nX-Kshana-Bytes: "+ts(id)+"\r\n\r\n"
}
$krhexnum(n:i):s{
? n==0{^"0"}
digits:="0123456789abcdef"
out:=""
~n>0{out=digits[n%16]+out;n:=n/16}
^out
}
$krurldec(s:s):s{
out:=""
i:=0
~i<|s|{
?s[i]=="+"{
out+=" "
i+=1
}:?s[i]=="%"&&i+2<|s|{
v:=0
ok:=true
@k:1..2{
c:=s[i+k]
?dig(c){v:=v*16+ti(c)}
:?c>="a"&&c<="f"{v:=v*16+ord(c)-87}
:?c>="A"&&c<="F"{v:=v*16+ord(c)-55}
:{ok:=false}
}
?ok{out+=uchr(v);i+=3}:{out+=s[i];i+=1}
}:{
out+=s[i]
i+=1
}
}
^out
}
$krquery(qs:s):ms{
out:ms:={}
?|qs|==0{^out}
@pair:sp(qs,"&"){
eq:=0
~eq<|pair|&&pair[eq]!="="{eq+=1}
?eq<|pair|{
out[krurldec(pair[:eq])]:=krurldec(pair[eq+1:])
}:{
out[krurldec(pair)]:=""
}
}
^out
}
# match pattern against path; returns params map, or {"_nomatch":"1"}
$krmatch(pattern:s,path:s):ms{
params:ms:={}
pp:=sp(pattern,"/")
xp:=sp(path,"/")
wild:=|pp|>0&&pp[|pp|-1]=="*"
?wild{
?|xp|<|pp|-1{params["_nomatch"]:="1";^params}
}:?|pp|!=|xp|{
params["_nomatch"]:="1"
^params
}
@i:0..|pp|-1{
seg:=pp[i]
?seg=="*"{
params["*"]:=jn(xp[i:],"/")
^params
}
?pre(seg,":"){
params[seg[1:]]:=krurldec(xp[i])
}:?seg!=xp[i]{
params["_nomatch"]:="1"
^params
}
}
^params
}
$krhandle(method:s,path:s,query:s,headers:ms,body:s):s{
req:ms:={}
req["method"]:=up(method)
req["path"]:=path
req["query"]:=query
req["body"]:=body
@k:headers{req["header:"+lo(k)]:=headers[k]}
qp:=krquery(query)
@k:qp{req["q:"+k]:=qp[k]}
resp:=""
@mw:kr_befores{
resp:=mw.before(req)
?resp!=""{!!}
}
?resp==""{
found:=false
pathonly:=false
@i:0..|kr_methods|-1{
params:=krmatch(kr_patterns[i],path)
?!mhas(params,"_nomatch"){
?kr_methods[i]==up(method)||kr_methods[i]=="*"{
@k:params{req[k]:=params[k]}
req["pattern"]:=kr_patterns[i]
??{
resp:=kr_handlers[i].handle(req)
}:{
resp:=krresp(500,"text/plain; charset=utf-8","500 "+ex())
}
found:=true
!!
}:{
pathonly:=true
}
}
}
?!found{
?pathonly{
resp:=krresp(405,"text/plain; charset=utf-8","405 method not allowed")
}:{
resp:=krnotfound()
}
}
}
?!has(resp,"X-Kshana-Stream:")&&!has(resp,"X-Kshana-Bytes:"){
@aw:kr_afters{resp:=aw.wrap(req,resp)}
}
^resp
}
# decode a chunked body from raw; returns [status, body, rest] where
# status = "ok" | "more" (need more bytes) | "bad" | "big" (>maxbody)
$krhexval(s:s):i{
v:=0
?|s|==0{^-1}
@i:0..|s|-1{
c:=s[i]
?dig(c){v:=v*16+ti(c)}
:?c>="a"&&c<="f"{v:=v*16+ord(c)-87}
:?c>="A"&&c<="F"{v:=v*16+ord(c)-55}
:{^-1}
?v>16777216{^-1}
}
^v
}
$krdechunk(raw:s,maxbody:i):as{
body:=""
pos:=0
~true{
eol:=pos
~eol+1<|raw|&&raw[eol:eol+2]!="\r\n"{eol+=1}
?eol+1>=|raw|{^["more","",""]}
sizeline:=raw[pos:eol]
semi:=0
~semi<|sizeline|&&sizeline[semi]!=";"{semi+=1}
size:=krhexval(tr(sizeline[:semi]))
?size<0{^["bad","",""]}
pos:=eol+2
?size==0{
# trailers until empty line
~true{
?pos+1<|raw|&&raw[pos:pos+2]=="\r\n"{^["ok",body,raw[pos+2:]]}
teol:=pos
~teol+1<|raw|&&raw[teol:teol+2]!="\r\n"{teol+=1}
?teol+1>=|raw|{^["more","",""]}
pos:=teol+2
}
}
?|body|+size>maxbody{^["big","",""]}
?pos+size+2>|raw|{^["more","",""]}
?raw[pos+size:pos+size+2]!="\r\n"{^["bad","",""]}
body+=raw[pos:pos+size]
pos:=pos+size+2
}
^["bad","",""]
}
# --- socket server (plain + TLS, keep-alive, pool) ------------------
$krrecv(cli:i,tls:b):s{
*kr_readtimeout
?kr_readtimeout>0{
?tls{^tlsrecvt(cli,8192,kr_readtimeout)}
^tcprecvt(cli,8192,kr_readtimeout)
}
?tls{^tlsrecv(cli,8192)}
^tcprecv(cli,8192)
}
$krsend(cli:i,tls:b,data:s):i{?tls{^tlssend(cli,data)}^tcpsend(cli,data)}
$krsendb(cli:i,tls:b,bytes:ai):i{?tls{^tlssendb(cli,bytes)}^tcpsendb(cli,bytes)}
# resolve a marker response (stream/binary) or send plain resp.
# Marker header line is stripped before sending; registry entry
# is cleared after use. Returns bytes/chunks sent count-ish (>=0).
$krsendresp(cli:i,tls:b,resp:s):i{
*kr_stream_src
*kr_bytes_body
*kr_reg_lock
sid:=krmarker(resp,"X-Kshana-Stream:")
bid:=krmarker(resp,"X-Kshana-Bytes:")
?sid<0&&bid<0{^krsend(cli,tls,resp)}
head:=krstripmarker(resp)
sent:=krsend(cli,tls,head)
?sent<0{^sent}
?sid>=0{
src:=kr_stream_src[sid]
~true{
chunk:=""
??{chunk:=src.next()}:{chunk:=""}
?|chunk|==0{!!}
frame:=krhexnum(|chunk|)+"\r\n"+chunk+"\r\n"
?krsend(cli,tls,frame)<0{!!}
sent+=|frame|
}
krsend(cli,tls,"0\r\n\r\n")
lock(kr_reg_lock)
kr_stream_src[sid]:=KrDoneSource{0}
unlock(kr_reg_lock)
^sent
}
bytes:=kr_bytes_body[bid]
lock(kr_reg_lock)
empty:ai:=[]
kr_bytes_body[bid]:=empty
unlock(kr_reg_lock)
r:=krsendb(cli,tls,bytes)
^r
}
# marker id from response head, -1 when absent
$krmarker(resp:s,name:s):i{
i:=0
~i+|name|<=|resp|{
?resp[i:i+|name|]==name{
j:=i+|name|
~j<|resp|&&resp[j]==" "{j+=1}
v:=0
seen:=false
~j<|resp|&&dig(resp[j]){v:=v*10+ti(resp[j]);j+=1;seen:=true}
?seen{^v}
^-1
}
i+=1
}
^-1
}
$krstripmarker(resp:s):s{
out:=""
@line:sp(resp,"\r\n"){
?|line|>0&&!pre(line,"X-Kshana-Stream:")&&!pre(line,"X-Kshana-Bytes:"){
?|out|>0{out+="\r\n"}
out+=line
}
}
^out+"\r\n\r\n"
}
$krcloseconn(cli:i,tls:b):b{?tls{^tlsclose(cli)}^tcpclose(cli)}
# serve requests on one connection; returns requests served.
# budget<0 = unlimited (still capped at 100/connection).
$krserveconn(cli:i,tls:b,budget:i):i{
*kr_maxbody
served:=0
raw:=""
~budget<0||served<budget{
?!has(raw,"\r\n\r\n"){
~!has(raw,"\r\n\r\n")&&|raw|<65536{
chunk:=krrecv(cli,tls)
?|chunk|==0{!!}
raw+=chunk
}
}
?!has(raw,"\r\n\r\n"){!!}
headend:=0
~headend+3<|raw|&&raw[headend:headend+4]!="\r\n\r\n"{headend+=1}
head:=raw[:headend]
rest:=raw[headend+4:]
headers:ms:={}
dupcl:=false
lines:=sp(head,"\r\n")
method:=""
target:=""
version:="HTTP/1.1"
?|lines|>0{
first:=sp(lines[0]," ")
?|first|>=2{method:=first[0];target:=first[1]}
?|first|>=3{version:=first[2]}
@li:1..|lines|-1{
colon:=0
~colon<|lines[li]|&&lines[li][colon]!=":"{colon+=1}
?colon<|lines[li]|{
hname:=lo(tr(lines[li][:colon]))
?hname=="content-length"&&mhas(headers,hname)&&headers[hname]!=tr(lines[li][colon+1:]){dupcl:=true}
headers[hname]:=tr(lines[li][colon+1:])
}
}
}
conn:=lo(mget(headers,"connection",""))
keep:=version!="HTTP/1.0"
?has(conn,"close"){keep:=false}
?has(conn,"keep-alive"){keep:=true}
?served>=99{keep:=false}
?budget>=0&&served+1>=budget{keep:=false}
?keep{tlsset("kr_conn","keep-alive")}:{tlsset("kr_conn","close")}
?method==""||target==""{
krsend(cli,tls,krresp(400,"text/plain; charset=utf-8","400 bad request"))
served+=1
!!
}
?dupcl{
tlsset("kr_conn","close")
krsend(cli,tls,krresp(400,"text/plain; charset=utf-8","400 duplicate content-length"))
served+=1
!!
}
clenraw:=mget(headers,"content-length","0")
clen:=ti(clenraw)
chunked:=has(lo(mget(headers,"transfer-encoding","")),"chunked")
?chunked&&mhas(headers,"content-length"){
tlsset("kr_conn","close")
krsend(cli,tls,krresp(400,"text/plain; charset=utf-8","400 chunked with content-length"))
served+=1
!!
}
?has(lo(mget(headers,"expect","")),"100-continue"){
krsend(cli,tls,"HTTP/1.1 100 Continue\r\n\r\n")
}
body:=""
?!chunked{
?clen<0||(|clenraw|>0&&!dig(clenraw[0])&&clenraw[0]!="-"){
tlsset("kr_conn","close")
krsend(cli,tls,krresp(400,"text/plain; charset=utf-8","400 bad content-length"))
served+=1
!!
}
?clen>kr_maxbody{
tlsset("kr_conn","close")
krsend(cli,tls,krresp(413,"text/plain; charset=utf-8","413 body too large"))
served+=1
!!
}
body:=rest
~|body|<clen{
chunk2:=krrecv(cli,tls)
?|chunk2|==0{!!}
body+=chunk2
}
?|body|<clen{!!}
raw:=body[clen:]
body:=body[:clen]
}:{
craw:=rest
cres:as:=["more","",""]
~cres[0]=="more"{
cres:=krdechunk(craw,kr_maxbody)
?cres[0]=="more"{
?|craw|>kr_maxbody+65536{cres:=["big","",""];!!}
chunk3:=krrecv(cli,tls)
?|chunk3|==0{cres:=["eof","",""];!!}
craw+=chunk3
}
}
?cres[0]=="eof"{!!}
?cres[0]=="bad"{
tlsset("kr_conn","close")
krsend(cli,tls,krresp(400,"text/plain; charset=utf-8","400 bad chunked body"))
served+=1
!!
}
?cres[0]=="big"{
tlsset("kr_conn","close")
krsend(cli,tls,krresp(413,"text/plain; charset=utf-8","413 body too large"))
served+=1
!!
}
body:=cres[1]
raw:=cres[2]
}
path:=target
query:=""
qm:=0
~qm<|target|&&target[qm]!="?"{qm+=1}
?qm<|target|{path:=target[:qm];query:=target[qm+1:]}
resp:=krhandle(method,path,query,headers,body)
krsendresp(cli,tls,resp)
served+=1
?!keep{!!}
}
tlsset("kr_conn","close")
krcloseconn(cli,tls)
^served
}
$krserve(port:i,maxreq:i):i{
srv:=tcplisten(port)
?srv<0{^-1}
^krservefd(srv,maxreq)
}
# serve on an already-bound listener (lets callers print tcpport first)
$krservefd(srv:i,maxreq:i):i{
served:=0
~maxreq<0||served<maxreq{
cli:=tcpaccept(srv)
?cli<0{!!}
budget:=-1
?maxreq>=0{budget:=maxreq-served}
served+=krserveconn(cli,false,budget)
}
tcpclose(srv)
^served
}
$krservetls(port:i,cert:s,key:s,maxreq:i):i{
srv:=tlslisten(port,cert,key)
?srv<0{^-1}
^krservetlsfd(srv,maxreq)
}
$krservetlsfd(srv:i,maxreq:i):i{
served:=0
~maxreq<0||served<maxreq{
cli:=tlsaccept(srv)
?cli<0{!!}
budget:=-1
?maxreq>=0{budget:=maxreq-served}
served+=krserveconn(cli,true,budget)
}
tlsclose(srv)
^served
}

# --- thread pool (v7.3) ---------------------------------------------
# Workers pull encoded connections (cli*2 + tls?1:0) from kr_queue;
# -1 = stop. Each worker serves its connection keep-alive (<=100).
$krworker(id:i):i{
*kr_queue
served:=0
~true{
v:=chrecv(kr_queue)
?v<0{!!}
served+=krserveconn(v/2,v%2==1,-1)
}
^served
}
$krpoolrun(srv:i,tls:b,maxconn:i,workers:i):i{
*kr_queue
?workers<1{workers:=1}
?workers>64{workers:=64}
kr_queue:=chnew(workers*4)
handles:ai:=[]
@w:0..workers-1{handles<<spn(krworker,w)}
accepted:=0
~maxconn<0||accepted<maxconn{
cli:=-1
?tls{cli:=tlsaccept(srv)}:{cli:=tcpaccept(srv)}
?cli<0{!!}
enc:=cli*2
?tls{enc+=1}
chsend(kr_queue,enc)
accepted+=1
}
@w:0..workers-1{chsend(kr_queue,-1)}
served:=0
@h:handles{served+=join(h)}
chclose(kr_queue)
kr_queue:=-1
?tls{tlsclose(srv)}:{tcpclose(srv)}
^served
}
$krservepool(port:i,maxconn:i,workers:i):i{
srv:=tcplisten(port)
?srv<0{^-1}
^krservepoolfd(srv,maxconn,workers)
}
$krservepoolfd(srv:i,maxconn:i,workers:i):i{^krpoolrun(srv,false,maxconn,workers)}
$krservetlspool(port:i,cert:s,key:s,maxconn:i,workers:i):i{
srv:=tlslisten(port,cert,key)
?srv<0{^-1}
^krservetlspoolfd(srv,maxconn,workers)
}
$krservetlspoolfd(srv:i,maxconn:i,workers:i):i{^krpoolrun(srv,true,maxconn,workers)}
