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
# Read timeout (v7.9, default since v8.52): kr_readtimeout (ms,
#   default 30000, 0 = off) bounds every socket read
#   (headers/body) via tcprecvt/tlsrecvt; a slowloris client is
#   dropped when it fires. It is a per-read bound, not a total
#   request deadline. Tune before serving: kr_readtimeout:=5000.
# Limits: text request bodies (no NUL), header block <= 64 KiB,
#   <= 100 headers (431 beyond). Request line must be exactly
#   "METHOD /path HTTP/1.0|1.1" (absolute-form rejected);
#   header names are tokens, no obs-fold / space-before-colon /
#   control bytes in values; Content-Length is digits only;
#   Transfer-Encoding must be exactly "chunked" (anything else,
#   incl. duplicates, -> 400); chunked+CL -> 400. These strict
#   rules (v8.52) close request-smuggling ambiguities.
#   X-HTTP-Method-Override is NOT honored (method is the wire
#   method); read the header yourself only if you mean it.
# Static files: krstaticpath(root,path) -> safe filesystem path
#   or "" (decoded, dot-segments resolved, symlink containment
#   via apth); krstaticfile(root,path) -> text response/404.
# HTTP/2 server (h2c prior-knowledge) is at the end of this file:
# krserveh2 / krserveh2pool on the same router (v8.43); HTTPS
# HTTP/2 via ALPN is krservetlsh2 / krservetlsh2pool (v8.44):
# one TLS port, h2 clients get HTTP/2, http/1.1 (or no-ALPN)
# clients get the HTTP/1.1 router on the same handlers.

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
kr_readtimeout:i:=30000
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
kr_readtimeout:i:=30000
}
$krconn():s{
c:=tlsget("kr_conn")
?c==""{^"close"}
^c
}
# negotiated ALPN of the current connection: "h2" (krservetlsh2),
# "h2c" (cleartext krserveh2), "http/1.1", or "" (plain/no ALPN)
$kralpn():s{^tlsget("kr_alpn")}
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
$krcleanhdr(v:s):s{
out:=""
@i:0..|v|-1{?ord(v,i)>=32&&ord(v,i)!=127{out+=v[i]}}
^out
}
# header-name / method token charset (RFC 9110 tchar)
$krtoken(v:s):b{
?|v|==0{^false}
@i:0..|v|-1{
c:=v[i]
?!aln(c)&&!has("!#$%&'*+-.^_`|~",c){^false}
}
^true
}
$krhdrvalok(v:s):b{
@i:0..|v|-1{
o:=ord(v,i)
?(o<32&&o!=9)||o==127{^false}
}
^true
}
$krresp(code:i,ctype:s,body:s):s{
^"HTTP/1.1 "+ts(code)+" "+krstatus(code)+"\r\nContent-Type: "+krcleanhdr(ctype)+"\r\nContent-Length: "+ts(|body|)+"\r\nConnection: "+krconn()+"\r\n\r\n"+body
}
$krtext(body:s):s{^krresp(200,"text/plain; charset=utf-8",body)}
$krhtml(body:s):s{^krresp(200,"text/html; charset=utf-8",body)}
$krjson(body:s):s{^krresp(200,"application/json",body)}
$krnotfound():s{^krresp(404,"text/plain; charset=utf-8","404 not found")}
$krredirect(url:s):s{
^"HTTP/1.1 302 Found\r\nLocation: "+rep(krcleanhdr(url)," ","%20")+"\r\nContent-Length: 0\r\nConnection: "+krconn()+"\r\n\r\n"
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
@line:sp(data,"\n"){out+="data: "+rep(line,"\r","")+"\n"}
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
# safe static-file path: root + decoded request path, contained.
# Returns "" for traversal/absolute/backslash/NUL-ish/escaping
# symlink. Dot segments resolve lexically, then apth containment
# catches symlink escapes for existing files.
$krstaticpath(root:s,path:s):s{
?has(path,"\\"){^""}
dec:=krurldec(path)
?has(dec,"\\"){^""}
segs:as:=[]
@seg:sp(dec,"/"){
?seg==""||seg=="."{~~}
?seg==".."{
?|segs|==0{^""}
pop(segs)
~~
}
segs<<seg
}
?|segs|==0{^""}
target:=root+"/"+jn(segs,"/")
?fx(target){
realroot:=apth(root)
a:=apth(target)
?a!=realroot&&!pre(a,realroot+"/"){^""}
}
^target
}
$krstaticfile(root:s,path:s):s{
target:=krstaticpath(root,path)
?target==""||!fx(target)||isd(target){^krnotfound()}
ctype:="text/plain; charset=utf-8"
e:=lo(ext(target))
?e=="html"{ctype="text/html; charset=utf-8"}
?e=="css"{ctype="text/css; charset=utf-8"}
?e=="js"{ctype="text/javascript; charset=utf-8"}
?e=="json"{ctype="application/json"}
?e=="svg"{ctype="image/svg+xml"}
?e=="md"{ctype="text/markdown; charset=utf-8"}
^krresp(200,ctype,fr(target))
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
# trailers until empty line; each must be a valid header line
ntrail:=0
~true{
?pos+1<|raw|&&raw[pos:pos+2]=="\r\n"{^["ok",body,raw[pos+2:]]}
teol:=pos
~teol+1<|raw|&&raw[teol:teol+2]!="\r\n"{teol+=1}
?teol+1>=|raw|{^["more","",""]}
tline:=raw[pos:teol]
ntrail+=1
?ntrail>100{^["bad","",""]}
tcolon:=0
~tcolon<|tline|&&tline[tcolon]!=":"{tcolon+=1}
?(tcolon>=|tline|)||!krtoken(tline[:tcolon])||!krhdrvalok(tline[tcolon+1:]){^["bad","",""]}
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
?tls{tlsset("kr_alpn",tlsalpn(cli))}:{tlsset("kr_alpn","")}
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
?!has(raw,"\r\n\r\n"){
?|raw|>=65536{
tlsset("kr_conn","close")
krsend(cli,tls,krresp(431,"text/plain; charset=utf-8","431 headers too large"))
served+=1
}
!!}
headend:=0
~headend+3<|raw|&&raw[headend:headend+4]!="\r\n\r\n"{headend+=1}
head:=raw[:headend]
rest:=raw[headend+4:]
headers:ms:={}
dupcl:=false
dupte:=false
badhdr:=false
lines:=sp(head,"\r\n")
method:=""
target:=""
version:="HTTP/1.1"
?|lines|>0{
first:=sp(lines[0]," ")
?|first|!=3{badhdr=true}
?|first|>=2{method:=first[0];target:=first[1]}
?|first|>=3{version:=first[2]}
?!krtoken(method){badhdr=true}
?version!="HTTP/1.0"&&version!="HTTP/1.1"{badhdr=true}
?!pre(target,"/")&&target!="*"{badhdr=true}
?|lines|-1>100{badhdr=true}
@li:1..|lines|-1{
colon:=0
~colon<|lines[li]|&&lines[li][colon]!=":"{colon+=1}
?colon>=|lines[li]|{badhdr=true}
:{
rawname:=lines[li][:colon]
hval:=tr(lines[li][colon+1:])
?!krtoken(rawname)||!krhdrvalok(lines[li][colon+1:]){badhdr=true}
hname:=lo(rawname)
?hname=="content-length"&&mhas(headers,hname)&&headers[hname]!=hval{dupcl:=true}
?hname=="transfer-encoding"&&mhas(headers,hname){dupte:=true}
headers[hname]:=hval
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
?method==""||target==""||badhdr{
tlsset("kr_conn","close")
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
clen:=0
clok:=|clenraw|>0&&|clenraw|<=10
?clok{
@ci:0..|clenraw|-1{
?dig(clenraw[ci]){clen=clen*10+ti(clenraw[ci])}:{clok=false}
}
}
teraw:=lo(mget(headers,"transfer-encoding",""))
chunked:=teraw=="chunked"
?dupte||(teraw!=""&&!chunked){
tlsset("kr_conn","close")
krsend(cli,tls,krresp(400,"text/plain; charset=utf-8","400 unsupported transfer-encoding"))
served+=1
!!
}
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
?!clok{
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

# --- HTTP/2 server, h2c prior-knowledge (v8.43) --------------------
# krserveh2(port,maxconn):i     h2c server on the same router;
#                               maxconn counts CONNECTIONS (<0 =
#                               forever), streams multiplex inside a
#                               connection. krserveh2fd(srv,maxconn)
#                               on a bound tcplisten handle,
#                               krserveh2conn(cli,budget):i one
#                               connection (budget = requests,
#                               <0 = until client GOAWAY/close;
#                               -1 = bad client preface).
# krserveh2pool(port,maxconn,workers):i / krserveh2poolfd(...)
#                               thread-pool variant (one pool per
#                               process; handler state thread-safe).
# Clients: curl --http2-prior-knowledge http://host:port/ ,
# node http2.connect('http://...'), grpc-style h2c. The v8.42
# client builtins use h2c Upgrade / ALPN instead, so h2get does
# NOT talk to this server (use hget for HTTP/1.1 against krserve).
# Implemented: client preface, SETTINGS (+ACK, INITIAL_WINDOW_SIZE
# deltas), HPACK decode (static+dynamic table, Huffman, size
# updates, eviction), HEADERS/CONTINUATION, DATA (padded), trailers,
# PING->ACK, WINDOW_UPDATE both ways (response flow control with
# pending DATA flushed as windows open), RST_STREAM, GOAWAY,
# Expect: 100-continue interim response, header validation
# (uppercase/connection-specific/missing pseudo -> RST_STREAM),
# content-length check, kr_maxbody cap -> 413, router dispatch via
# krhandle (middleware, :params, query, headers map; :authority
# becomes host). Responses: HPACK literal fields (no Huffman, no
# dynamic-table use), DATA chunked at 16384.
# HTTPS (v8.44): krservetlsh2(port,cert,key,maxconn):i binds via
# tlslistenh2 (ALPN: h2 preferred, http/1.1 fallback, no-ALPN =
# HTTP/1.1) and dispatches per connection on tlsalpn(cli):
# "h2" -> the HTTP/2 engine below over TLS, anything else ->
# krserveconn HTTP/1.1. krservetlsh2fd(srv,maxconn) on a bound
# tlslistenh2 handle, krservetlsh2conn(cli,budget) one accepted
# connection, krservetlsh2pool(port,cert,key,maxconn,workers) /
# krservetlsh2poolfd(...) thread-pool variant. maxconn counts
# CONNECTIONS for all tlsh2 entries. krservetls stays HTTP/1.1
# only and kwservetls stays wss (tlslisten has no ALPN, so old
# clients/servers never negotiate a protocol they cannot speak).
# Limits: no server push (ENABLE_PUSH=0), no PRIORITY handling
# (ignored), no h2c Upgrade. Request bodies are text (NUL truncates, same as
# HTTP/1.1); krstream responses are collected until the source
# ends before sending (no infinite SSE over h2); kr_readtimeout
# does not apply (no timed byte-recv builtin). Huffman table
# covers every byte legal in a header field (tab, printable,
# obs-text); a Huffman string containing a control byte is a
# COMPRESSION_ERROR. One h2 pool per process.

%KrH2Dec{ok:b,fields:aas,dynnames:as,dynvals:as,dynsize:i}
%KrH2Str{ok:b,s:s,pos:i}
%KrH2Resp{block:ai,body:ai,status:i}

krh2_queue:i:=-1
krh2_static_names:as:=["",":authority",":method",":method",":path",":path",":scheme",":scheme",":status",":status",":status",":status",":status",":status",":status","accept-charset","accept-encoding","accept-language","accept-ranges","accept","access-control-allow-origin","age","allow","authorization","cache-control","content-disposition","content-encoding","content-language","content-length","content-location","content-range","content-type","cookie","date","etag","expect","expires","from","host","if-match","if-modified-since","if-none-match","if-range","if-unmodified-since","last-modified","link","location","max-forwards","proxy-authorization","proxy-authenticate","range","referer","refresh","retry-after","server","set-cookie","strict-transport-security","transfer-encoding","user-agent","vary","via","www-authenticate"]
krh2_static_vals:as:=["","","GET","POST","/","/index.html","http","https","200","204","206","304","400","404","500","","gzip, deflate","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","",""]
krh2_huff_len:ai:=[0,0,0,0,0,0,0,0,0,24,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,6,10,10,12,13,6,8,11,10,10,8,11,8,6,6,6,5,5,5,6,6,6,6,6,6,6,7,8,15,6,12,10,13,6,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,8,7,8,13,19,13,14,6,15,5,6,5,6,5,6,6,6,5,7,7,6,6,6,5,6,7,6,5,5,6,7,7,7,7,7,15,11,14,13,0,20,22,20,20,22,22,22,23,22,23,23,23,23,23,24,23,24,24,22,23,24,23,23,23,23,21,22,23,22,23,23,24,22,21,20,22,22,23,23,21,23,22,22,24,21,22,23,23,21,21,22,21,23,22,23,23,20,22,22,22,23,22,22,23,26,26,20,19,22,23,22,25,26,26,26,27,27,26,24,25,19,21,26,27,27,26,27,24,21,21,26,26,28,27,27,27,20,24,20,21,22,21,21,23,22,22,25,25,24,24,26,23,26,27,26,26,27,27,27,27,27,28,27,27,27,27,27,26]
krh2_huff_code:ai:=[0,0,0,0,0,0,0,0,0,16777194,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,20,1016,1017,4090,8185,21,248,2042,1018,1019,249,2043,250,22,23,24,0,1,2,25,26,27,28,29,30,31,92,251,32764,32,4091,1020,8186,33,93,94,95,96,97,98,99,100,101,102,103,104,105,106,107,108,109,110,111,112,113,114,252,115,253,8187,524272,8188,16380,34,32765,3,35,4,36,5,37,38,39,6,116,117,40,41,42,7,43,118,44,8,9,45,119,120,121,122,123,32766,2044,16381,8189,0,1048550,4194258,1048551,1048552,4194259,4194260,4194261,8388569,4194262,8388570,8388571,8388572,8388573,8388574,16777195,8388575,16777196,16777197,4194263,8388576,16777198,8388577,8388578,8388579,8388580,2097116,4194264,8388581,4194265,8388582,8388583,16777199,4194266,2097117,1048553,4194267,4194268,8388584,8388585,2097118,8388586,4194269,4194270,16777200,2097119,4194271,8388587,8388588,2097120,2097121,4194272,2097122,8388589,4194273,8388590,8388591,1048554,4194274,4194275,4194276,8388592,4194277,4194278,8388593,67108832,67108833,1048555,524273,4194279,8388594,4194280,33554412,67108834,67108835,67108836,134217694,134217695,67108837,16777201,33554413,524274,2097123,67108838,134217696,134217697,67108839,134217698,16777202,2097124,2097125,67108840,67108841,268435453,134217699,134217700,134217701,1048556,16777203,1048557,2097126,4194281,2097127,2097128,8388595,4194282,4194283,33554414,33554415,16777204,16777205,67108842,8388596,67108843,134217702,67108844,67108845,134217703,134217704,134217705,134217706,134217707,268435454,134217708,134217709,134217710,134217711,134217712,67108846]

$krh2bytes(s:s):ai{
out:ai:=[]
?|s|>0{@i:0..|s|-1{out<<ord(s,i)}}
^out
}
$krh2str(b:ai):s{
out:=""
@x:b{?x==0{^out}out+=chr(x)}
^out
}
$krh2frame(ftype:i,flags:i,sid:i,payload:ai):ai{
n:=|payload|
out:ai:=[n/65536%256,n/256%256,n%256,ftype%256,flags%256,sid/16777216%128,sid/65536%256,sid/256%256,sid%256]
@x:payload{out<<x%256}
^out
}
$krh2u32(v:i):ai{^[v/16777216%256,v/65536%256,v/256%256,v%256]}
$krh2get32(b:ai,pos:i):i{^b[pos]*16777216+b[pos+1]*65536+b[pos+2]*256+b[pos+3]}
# HPACK integer at pos with prefix bits -> [value,newpos], value -1 = error
$krh2int(b:ai,pos:i,prefix:i):ai{
?pos>=|b|{^[-1,pos]}
mask:=1
@k:1..prefix{mask*=2}
mask-=1
v:=b[pos]% (mask+1)
pos+=1
?v<mask{^[v,pos]}
shift:=0
~true{
?(pos>=|b|)||shift>28{^[-1,pos]}
c:=b[pos]
pos+=1
v+=(c%128)*krh2pow2(shift)
shift+=7
?c<128{!!}
}
?v>2147483647{^[-1,pos]}
^[v,pos]
}
$krh2pow2(n:i):i{
r:=1
? n>0{@k:1..n{r*=2}}
^r
}
$krh2encint(out:ai,v:i,prefix:i,high:i):ai{
mask:=krh2pow2(prefix)-1
?v<mask{out<<high+v;^out}
out<<high+mask
v-=mask
~v>=128{
out<<v%128+128
v/=128
}
out<<v
^out
}
$krh2encstr(out:ai,s:s):ai{
out:=krh2encint(out,|s|,7,0)
@i:0..|s|-1{?|s|>0{out<<ord(s,i)}}
^out
}
$krh2encfield(out:ai,name:s,val:s):ai{
out<<0
out:=krh2encstr(out,name)
^krh2encstr(out,val)
}
# Huffman decode -> [status, bytes...], status 1 ok 0 error
$krh2huff(enc:ai):ai{
*krh2_huff_len
*krh2_huff_code
out:ai:=[1]
code:=0
clen:=0
@byte:enc{
bit:=128
~bit>=1{
code:=code*2
?(byte/bit)%2==1{code+=1}
clen+=1
?clen>=5{
found:=-1
@sym:0..255{
?krh2_huff_len[sym]==clen&&krh2_huff_code[sym]==code{found:=sym;!!}
}
?found>=0{
out<<found
code:=0
clen:=0
}
}
?clen>30{^[0]}
bit/=2
}
}
?clen>0{
?clen>=8{^[0]}
?code!=krh2pow2(clen)-1{^[0]}
}
^out
}
$krh2hpstr(b:ai,pos:i):KrH2Str{
?pos>=|b|{^KrH2Str{false,"",pos}}
huff:=b[pos]>=128
r:=krh2int(b,pos,7)
?r[0]<0||r[1]+r[0]>|b|{^KrH2Str{false,"",pos}}
raw:=b[r[1]:r[1]+r[0]]
?huff{
dec:=krh2huff(raw)
?dec[0]!=1{^KrH2Str{false,"",pos}}
^KrH2Str{true,krh2str(dec[1:]),r[1]+r[0]}
}
^KrH2Str{true,krh2str(raw),r[1]+r[0]}
}
$krh2entry(dn:as,dv:as,idx:i):as{
*krh2_static_names
*krh2_static_vals
?idx>=1&&idx<=61{^[krh2_static_names[idx],krh2_static_vals[idx]]}
?idx>=62&&idx<62+|dn|{^[dn[idx-62],dv[idx-62]]}
^[]
}
# HPACK header-block decode; dynamic table in/out as values.
$krh2hpack(block:ai,dn:as,dv:as,dsize:i,dmax:i):KrH2Dec{
fields:aas:=[]
pos:=0
seenfield:=false
listsize:=0
~pos<|block|{
b:=block[pos]
?b>=128{
r:=krh2int(block,pos,7)
?r[0]<=0{^KrH2Dec{false,fields,dn,dv,dsize}}
e:=krh2entry(dn,dv,r[0])
?|e|==0{^KrH2Dec{false,fields,dn,dv,dsize}}
fields<<e
pos:=r[1]
seenfield:=true
}:?b>=64{
r:=krh2int(block,pos,6)
?r[0]<0{^KrH2Dec{false,fields,dn,dv,dsize}}
pos:=r[1]
name:=""
?r[0]>0{
e:=krh2entry(dn,dv,r[0])
?|e|==0{^KrH2Dec{false,fields,dn,dv,dsize}}
name:=e[0]
}:{
sr:=krh2hpstr(block,pos)
?!sr.ok{^KrH2Dec{false,fields,dn,dv,dsize}}
name:=sr.s
pos:=sr.pos
}
vr:=krh2hpstr(block,pos)
?!vr.ok{^KrH2Dec{false,fields,dn,dv,dsize}}
pos:=vr.pos
fields<<[name,vr.s]
seenfield:=true
esize:=32+|name|+|vr.s|
~dsize+esize>dmax&&|dn|>0{
dsize-=32+|dn[|dn|-1]|+|dv[|dv|-1]|
dn:=dn[:|dn|-1]
dv:=dv[:|dv|-1]
}
?dsize+esize<=dmax{
ndn:as:=[name]
ndv:as:=[vr.s]
@x:dn{ndn<<x}
@x:dv{ndv<<x}
dn:=ndn
dv:=ndv
dsize+=esize
}
}:?b>=32{
?seenfield{^KrH2Dec{false,fields,dn,dv,dsize}}
r:=krh2int(block,pos,5)
?r[0]<0||r[0]>dmax{^KrH2Dec{false,fields,dn,dv,dsize}}
pos:=r[1]
~dsize>r[0]&&|dn|>0{
dsize-=32+|dn[|dn|-1]|+|dv[|dv|-1]|
dn:=dn[:|dn|-1]
dv:=dv[:|dv|-1]
}
}:{
r:=krh2int(block,pos,4)
?r[0]<0{^KrH2Dec{false,fields,dn,dv,dsize}}
pos:=r[1]
name:=""
?r[0]>0{
e:=krh2entry(dn,dv,r[0])
?|e|==0{^KrH2Dec{false,fields,dn,dv,dsize}}
name:=e[0]
}:{
sr:=krh2hpstr(block,pos)
?!sr.ok{^KrH2Dec{false,fields,dn,dv,dsize}}
name:=sr.s
pos:=sr.pos
}
vr:=krh2hpstr(block,pos)
?!vr.ok{^KrH2Dec{false,fields,dn,dv,dsize}}
pos:=vr.pos
fields<<[name,vr.s]
seenfield:=true
}
?|fields|>0{
last:=fields[|fields|-1]
listsize+=32+|last[0]|+|last[1]|
?listsize>65536{^KrH2Dec{false,fields,dn,dv,dsize}}
}
}
^KrH2Dec{true,fields,dn,dv,dsize}
}
# build response header block + body bytes from a krhandle response
$krh2resp(resp:s,method:s):KrH2Resp{
*kr_stream_src
*kr_bytes_body
*kr_reg_lock
headend:=-1
i:=0
~i+3<|resp|{
?resp[i:i+4]=="\r\n\r\n"{headend:=i;!!}
i+=1
}
?headend<0{headend:=|resp|}
head:=resp[:headend]
bodystr:=""
?headend+4<=|resp|{bodystr:=resp[headend+4:]}
lines:=sp(head,"\r\n")
status:=200
?|lines|>0{
parts:=sp(lines[0]," ")
?|parts|>=2{status:=ti(parts[1])}
}
body:ai:=[]
sid:=krmarker(resp,"X-Kshana-Stream:")
bid:=krmarker(resp,"X-Kshana-Bytes:")
?sid>=0{
src:=kr_stream_src[sid]
collected:=""
~true{
chunk:=""
??{chunk:=src.next()}:{chunk:=""}
?|chunk|==0{!!}
collected+=chunk
?|collected|>16777216{!!}
}
lock(kr_reg_lock)
kr_stream_src[sid]:=KrDoneSource{0}
unlock(kr_reg_lock)
body:=krh2bytes(collected)
}:?bid>=0{
body:=kr_bytes_body[bid]
lock(kr_reg_lock)
empty:ai:=[]
kr_bytes_body[bid]:=empty
unlock(kr_reg_lock)
}:{
body:=krh2bytes(bodystr)
}
block:ai:=[]
?=status{
200{block:=krh2encint(block,8,7,128)}
204{block:=krh2encint(block,9,7,128)}
206{block:=krh2encint(block,10,7,128)}
304{block:=krh2encint(block,11,7,128)}
400{block:=krh2encint(block,12,7,128)}
404{block:=krh2encint(block,13,7,128)}
500{block:=krh2encint(block,14,7,128)}
:{
block:=krh2encint(block,8,4,0)
block:=krh2encstr(block,ts(status))
}
}
?|lines|>1{
@li:1..|lines|-1{
colon:=0
~colon<|lines[li]|&&lines[li][colon]!=":"{colon+=1}
?colon<|lines[li]|{
hname:=lo(tr(lines[li][:colon]))
hval:=tr(lines[li][colon+1:])
?hname!="connection"&&hname!="content-length"&&hname!="transfer-encoding"&&hname!="x-kshana-stream"&&hname!="x-kshana-bytes"&&hname!=""{
block:=krh2encfield(block,hname,krcleanhdr(hval))
}
}
}
}
clen:=|body|
?status!=204&&status!=304{
block:=krh2encfield(block,"content-length",ts(clen))
}
?method=="HEAD"||status==204||status==304{
body:ai:=[]
}
^KrH2Resp{block,body,status}
}
$krh2find(sids:ai,sid:i):i{
@i:0..|sids|-1{?|sids|>0&&sids[i]==sid{^i}}
^-1
}
$krh2dropai(a:ai,i:i):ai{^a[:i]+a[i+1:]}
$krh2dropas(a:as,i:i):as{^a[:i]+a[i+1:]}
$krh2dropams(a:ams,i:i):ams{^a[:i]+a[i+1:]}
$krh2dropaai(a:aai,i:i):aai{^a[:i]+a[i+1:]}
$krh2alldig(s:s):b{
?|s|==0{^false}
@i:0..|s|-1{?!dig(s[i]){^false}}
^true
}
$krh2recvb(cli:i,tls:b):ai{?tls{^tlsrecvb(cli,8192)}^tcprecvb(cli,8192)}
$krh2sendb(cli:i,tls:b,bytes:ai):i{?tls{^tlssendb(cli,bytes)}^tcpsendb(cli,bytes)}
$krh2conn(cli:i,budget:i,tls:b):i{
*kr_maxbody
?tls{tlsset("kr_alpn","h2")}:{tlsset("kr_alpn","h2c")}
preface:=krh2bytes("PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n")
buf:ai:=[]
~|buf|<24{
chunk:=krh2recvb(cli,tls)
?|chunk|==0{krcloseconn(cli,tls);^-1}
@x:chunk{buf<<x}
}
@i:0..23{
?buf[i]!=preface[i]{krcloseconn(cli,tls);^-1}
}
buf:=buf[24:]
settings:ai:=[0,2,0,0,0,0,0,3,0,0,0,100,0,4,0,16,0,0,0,5,0,0,64,0,0,6,0,1,0,0]
krh2sendb(cli,tls,krh2frame(4,0,0,settings))
krh2sendb(cli,tls,krh2frame(8,0,0,krh2u32(983041)))
cwin:=65535
initwin:=65535
dn:as:=[]
dv:as:=[]
dsize:=0
sids:ai:=[]
smethod:as:=[]
spath:as:=[]
squery:as:=[]
sheaders:ams:=[]
sbody:as:=[]
sbodylen:ai:=[]
sclen:ai:=[]
sstate:ai:=[]
swin:ai:=[]
sresp:aai:=[]
sresppos:ai:=[]
lastsid:=0
served:=0
connerr:=0
clientgoaway:=false
firstframe:=true
hb:ai:=[]
hbsid:=0
hbend:=false
hbactive:=false
done:=false
~!done{
# flush pending response DATA as flow-control windows allow
si:=|sids|-1
~si>=0{
?sstate[si]==1{
~sresppos[si]<|sresp[si]|&&cwin>0&&swin[si]>0{
n:=|sresp[si]|-sresppos[si]
?n>16384{n:=16384}
?n>cwin{n:=cwin}
?n>swin[si]{n:=swin[si]}
flags:=0
?sresppos[si]+n>=|sresp[si]|{flags:=1}
krh2sendb(cli,tls,krh2frame(0,flags,sids[si],sresp[si][sresppos[si]:sresppos[si]+n]))
sresppos[si]+=n
cwin-=n
swin[si]-=n
}
?sresppos[si]>=|sresp[si]|{
sids:=krh2dropai(sids,si)
smethod:=krh2dropas(smethod,si)
spath:=krh2dropas(spath,si)
squery:=krh2dropas(squery,si)
sheaders:=krh2dropams(sheaders,si)
sbody:=krh2dropas(sbody,si)
sbodylen:=krh2dropai(sbodylen,si)
sclen:=krh2dropai(sclen,si)
sstate:=krh2dropai(sstate,si)
swin:=krh2dropai(swin,si)
sresp:=krh2dropaai(sresp,si)
sresppos:=krh2dropai(sresppos,si)
}
}
si-=1
}
pending:=false
@k:0..|sids|-1{?|sids|>0&&sstate[k]==1{pending:=true}}
?connerr>0{
krh2sendb(cli,tls,krh2frame(7,0,0,krh2u32(lastsid)+krh2u32(connerr)))
done:=true
~~
}
?((budget>=0&&served>=budget)||clientgoaway)&&!pending{
krh2sendb(cli,tls,krh2frame(7,0,0,krh2u32(lastsid)+krh2u32(0)))
done:=true
~~
}
# read one frame
~|buf|<9{
chunk2:=krh2recvb(cli,tls)
?|chunk2|==0{done:=true;!!}
@x:chunk2{buf<<x}
}
?done{~~}
flen:=buf[0]*65536+buf[1]*256+buf[2]
ftype:=buf[3]
fflags:=buf[4]
fsid:=buf[5]%128*16777216+buf[6]*65536+buf[7]*256+buf[8]
?flen>16384{
connerr:=6
~~
}
~|buf|<9+flen{
chunk3:=krh2recvb(cli,tls)
?|chunk3|==0{done:=true;!!}
@x:chunk3{buf<<x}
}
?done{~~}
payload:=buf[9:9+flen]
buf:=buf[9+flen:]
?firstframe&&ftype!=4{connerr:=1}
firstframe:=false
?hbactive&&ftype!=9{connerr:=1}
hbready:=false
?=ftype{
4{
?fsid!=0{connerr:=1}
?(fflags%2)==1{
?flen!=0{connerr:=6}
}:{
?flen%6!=0{connerr:=6}
p:=0
~p+6<=flen{
id:=payload[p]*256+payload[p+1]
val:=krh2get32(payload,p+2)
?id==4{
?val>2147483647{connerr:=3}
delta:=val-initwin
initwin:=val
@k:0..|sids|-1{?|sids|>0{swin[k]+=delta}}
}
?id==5&&(val<16384||val>16777215){connerr:=1}
p+=6
}
krh2sendb(cli,tls,krh2frame(4,1,0,[]))
}
}
6{
?fsid!=0{connerr:=1}
?flen!=8{connerr:=6}
?(fflags%2)==0&&flen==8{
krh2sendb(cli,tls,krh2frame(6,1,0,payload))
}
}
8{
?flen!=4{connerr:=6}
:{
inc:=krh2get32(payload,0)%2147483648
?inc==0{
?fsid==0{connerr:=1}:{
krh2sendb(cli,tls,krh2frame(3,0,fsid,krh2u32(1)))
}
}:?fsid==0{
cwin+=inc
?cwin>2147483647{connerr:=3}
}:{
idx:=krh2find(sids,fsid)
?idx>=0{
swin[idx]+=inc
?swin[idx]>2147483647{
krh2sendb(cli,tls,krh2frame(3,0,fsid,krh2u32(3)))
}
}
}
}
}
7{clientgoaway:=true}
3{
?flen!=4{connerr:=6}
idx:=krh2find(sids,fsid)
?idx>=0{
sids:=krh2dropai(sids,idx)
smethod:=krh2dropas(smethod,idx)
spath:=krh2dropas(spath,idx)
squery:=krh2dropas(squery,idx)
sheaders:=krh2dropams(sheaders,idx)
sbody:=krh2dropas(sbody,idx)
sbodylen:=krh2dropai(sbodylen,idx)
sclen:=krh2dropai(sclen,idx)
sstate:=krh2dropai(sstate,idx)
swin:=krh2dropai(swin,idx)
sresp:=krh2dropaai(sresp,idx)
sresppos:=krh2dropai(sresppos,idx)
}
}
5{connerr:=1}
1{
?fsid%2==0||fsid==0{connerr:=1}
off:=0
padlen:=0
?(fflags/8)%2==1{
?flen<1{connerr:=1}:{
padlen:=payload[0]
off:=1
}
}
?(fflags/32)%2==1{off+=5}
?off+padlen>flen{connerr:=1}
?connerr==0{
hb:=payload[off:flen-padlen]
hbsid:=fsid
hbend:=(fflags%2)==1
hbactive:=(fflags/4)%2==0
hbready:=!hbactive
}
}
9{
?!hbactive||fsid!=hbsid{connerr:=1}:{
@x:payload{hb<<x}
?|hb|>65536{connerr:=1}
?(fflags/4)%2==1{
hbactive:=false
hbready:=true
}
}
}
0{
idx:=krh2find(sids,fsid)
?idx<0{
?fsid<=lastsid{
krh2sendb(cli,tls,krh2frame(3,0,fsid,krh2u32(5)))
}:{
connerr:=1
}
}:?sstate[idx]==0{
off:=0
padlen:=0
?(fflags/8)%2==1{
?flen<1{connerr:=1}:{
padlen:=payload[0]
off:=1
}
}
?off+padlen>flen{connerr:=1}
?connerr==0{
data:=payload[off:flen-padlen]
?|data|>0{
krh2sendb(cli,tls,krh2frame(8,0,0,krh2u32(|data|)))
krh2sendb(cli,tls,krh2frame(8,0,fsid,krh2u32(|data|)))
}
sbodylen[idx]+=|data|
sbody[idx]+=krh2str(data)
?sbodylen[idx]>kr_maxbody{
tlsset("kr_conn","close")
r413:=krh2resp(krresp(413,"text/plain; charset=utf-8","413 body too large"),smethod[idx])
hflags:=4
?|r413.body|==0{hflags:=5}
krh2sendb(cli,tls,krh2frame(1,hflags,fsid,r413.block))
sresp[idx]:=r413.body
sresppos[idx]:=0
sstate[idx]:=1
served+=1
}:?(fflags%2)==1{
?sclen[idx]>=0&&sclen[idx]!=sbodylen[idx]{
krh2sendb(cli,tls,krh2frame(3,0,fsid,krh2u32(1)))
sids:=krh2dropai(sids,idx)
smethod:=krh2dropas(smethod,idx)
spath:=krh2dropas(spath,idx)
squery:=krh2dropas(squery,idx)
sheaders:=krh2dropams(sheaders,idx)
sbody:=krh2dropas(sbody,idx)
sbodylen:=krh2dropai(sbodylen,idx)
sclen:=krh2dropai(sclen,idx)
sstate:=krh2dropai(sstate,idx)
swin:=krh2dropai(swin,idx)
sresp:=krh2dropaai(sresp,idx)
sresppos:=krh2dropai(sresppos,idx)
}:{
tlsset("kr_conn","keep-alive")
resp:=krhandle(smethod[idx],spath[idx],squery[idx],sheaders[idx],sbody[idx])
rr:=krh2resp(resp,smethod[idx])
hflags:=4
?|rr.body|==0{hflags:=5}
krh2sendb(cli,tls,krh2frame(1,hflags,fsid,rr.block))
sresp[idx]:=rr.body
sresppos[idx]:=0
sstate[idx]:=1
served+=1
}
}
}
}
}
:{hbready:=false}
}
?hbready&&connerr==0{
dec:=krh2hpack(hb,dn,dv,dsize,4096)
?!dec.ok{
connerr:=9
}:{
dn:=dec.dynnames
dv:=dec.dynvals
dsize:=dec.dynsize
idx:=krh2find(sids,hbsid)
?idx>=0{
# trailers: must end the stream, then dispatch like DATA END_STREAM
?!hbend||sstate[idx]!=0{
krh2sendb(cli,tls,krh2frame(3,0,hbsid,krh2u32(1)))
sids:=krh2dropai(sids,idx)
smethod:=krh2dropas(smethod,idx)
spath:=krh2dropas(spath,idx)
squery:=krh2dropas(squery,idx)
sheaders:=krh2dropams(sheaders,idx)
sbody:=krh2dropas(sbody,idx)
sbodylen:=krh2dropai(sbodylen,idx)
sclen:=krh2dropai(sclen,idx)
sstate:=krh2dropai(sstate,idx)
swin:=krh2dropai(swin,idx)
sresp:=krh2dropaai(sresp,idx)
sresppos:=krh2dropai(sresppos,idx)
}:{
?sclen[idx]>=0&&sclen[idx]!=sbodylen[idx]{
krh2sendb(cli,tls,krh2frame(3,0,hbsid,krh2u32(1)))
sids:=krh2dropai(sids,idx)
smethod:=krh2dropas(smethod,idx)
spath:=krh2dropas(spath,idx)
sheaders:=krh2dropams(sheaders,idx)
sbody:=krh2dropas(sbody,idx)
sbodylen:=krh2dropai(sbodylen,idx)
sclen:=krh2dropai(sclen,idx)
sstate:=krh2dropai(sstate,idx)
swin:=krh2dropai(swin,idx)
sresp:=krh2dropaai(sresp,idx)
sresppos:=krh2dropai(sresppos,idx)
}:{
tlsset("kr_conn","keep-alive")
resp:=krhandle(smethod[idx],spath[idx],squery[idx],sheaders[idx],sbody[idx])
rr:=krh2resp(resp,smethod[idx])
hflags:=4
?|rr.body|==0{hflags:=5}
krh2sendb(cli,tls,krh2frame(1,hflags,hbsid,rr.block))
sresp[idx]:=rr.body
sresppos[idx]:=0
sstate[idx]:=1
served+=1
}
}
}:?hbsid<=lastsid{
connerr:=1
}:?budget>=0&&served+|sids|>=budget{
lastsid:=hbsid
krh2sendb(cli,tls,krh2frame(3,0,hbsid,krh2u32(7)))
}:{
lastsid:=hbsid
method:=""
target:=""
authority:=""
headers:ms:={}
clen:=-1
bad:=false
@f:dec.fields{
name:=f[0]
fval:=f[1]
?name==":method"{method:=fval}
:?name==":path"{target:=fval}
:?name==":authority"{authority:=fval}
:?name==":scheme"{bad:=bad||false}
:?pre(name,":"){bad:=true}
:{
?lo(name)!=name{bad:=true}
?name=="connection"||name=="keep-alive"||name=="proxy-connection"||name=="upgrade"||name=="transfer-encoding"{bad:=true}
?name=="content-length"{
?!krh2alldig(fval){bad:=true}
:?clen>=0&&clen!=ti(fval){bad:=true}
:{clen:=ti(fval)}
}
?mhas(headers,name){
headers[name]:=headers[name]+", "+fval
}:{
headers[name]:=fval
}
}
}
?method==""||target==""{bad:=true}
?bad{
krh2sendb(cli,tls,krh2frame(3,0,hbsid,krh2u32(1)))
}:{
?authority!=""&&!mhas(headers,"host"){headers["host"]:=authority}
path:=target
query:=""
qm:=0
~qm<|target|&&target[qm]!="?"{qm+=1}
?qm<|target|{path:=target[:qm];query:=target[qm+1:]}
sids<<hbsid
smethod<<method
spath<<path
squery<<query
sheaders<<headers
sbody<<""
sbodylen<<0
sclen<<clen
sstate<<0
swin<<initwin
emptyresp:ai:=[]
sresp<<emptyresp
sresppos<<0
idx:=|sids|-1
?has(lo(mget(headers,"expect","")),"100-continue")&&!hbend{
iblock:ai:=[]
iblock:=krh2encint(iblock,8,4,0)
iblock:=krh2encstr(iblock,"100")
krh2sendb(cli,tls,krh2frame(1,4,hbsid,iblock))
}
?hbend{
?clen>0{
krh2sendb(cli,tls,krh2frame(3,0,hbsid,krh2u32(1)))
sids:=krh2dropai(sids,idx)
smethod:=krh2dropas(smethod,idx)
spath:=krh2dropas(spath,idx)
squery:=krh2dropas(squery,idx)
sheaders:=krh2dropams(sheaders,idx)
sbody:=krh2dropas(sbody,idx)
sbodylen:=krh2dropai(sbodylen,idx)
sclen:=krh2dropai(sclen,idx)
sstate:=krh2dropai(sstate,idx)
swin:=krh2dropai(swin,idx)
sresp:=krh2dropaai(sresp,idx)
sresppos:=krh2dropai(sresppos,idx)
}:{
tlsset("kr_conn","keep-alive")
resp:=krhandle(method,path,query,headers,"")
rr:=krh2resp(resp,method)
hflags:=4
?|rr.body|==0{hflags:=5}
krh2sendb(cli,tls,krh2frame(1,hflags,hbsid,rr.block))
sresp[idx]:=rr.body
sresppos[idx]:=0
sstate[idx]:=1
served+=1
}
}
}
}
}
hb:ai:=[]
}
}
krcloseconn(cli,tls)
^served
}
$krserveh2conn(cli:i,budget:i):i{^krh2conn(cli,budget,false)}
$krservetlsh2conn(cli:i,budget:i):i{
?tlsalpn(cli)=="h2"{^krh2conn(cli,budget,true)}
^krserveconn(cli,true,budget)
}
$krserveh2fd(srv:i,maxconn:i):i{
served:=0
conns:=0
~maxconn<0||conns<maxconn{
cli:=tcpaccept(srv)
?cli<0{!!}
r:=krserveh2conn(cli,-1)
?r>0{served+=r}
conns+=1
}
tcpclose(srv)
^served
}
$krserveh2(port:i,maxconn:i):i{
srv:=tcplisten(port)
?srv<0{^-1}
^krserveh2fd(srv,maxconn)
}
$krservetlsh2fd(srv:i,maxconn:i):i{
served:=0
conns:=0
~maxconn<0||conns<maxconn{
cli:=tlsaccept(srv)
?cli<0{!!}
r:=krservetlsh2conn(cli,-1)
?r>0{served+=r}
conns+=1
}
tlsclose(srv)
^served
}
$krservetlsh2(port:i,cert:s,key:s,maxconn:i):i{
srv:=tlslistenh2(port,cert,key)
?srv<0{^-1}
^krservetlsh2fd(srv,maxconn)
}
# Workers pull encoded connections (cli*2 + tls?1:0) from
# krh2_queue; -1 = stop. TLS connections dispatch on ALPN.
$krh2worker(id:i):i{
*krh2_queue
served:=0
~true{
v:=chrecv(krh2_queue)
?v<0{!!}
r:=0
?v%2==1{r:=krservetlsh2conn(v/2,-1)}:{r:=krserveh2conn(v/2,-1)}
?r>0{served+=r}
}
^served
}
$krh2poolrun(srv:i,tls:b,maxconn:i,workers:i):i{
*krh2_queue
?workers<1{workers:=1}
?workers>64{workers:=64}
krh2_queue:=chnew(workers*4)
handles:ai:=[]
@w:0..workers-1{handles<<spn(krh2worker,w)}
accepted:=0
~maxconn<0||accepted<maxconn{
cli:=-1
?tls{cli:=tlsaccept(srv)}:{cli:=tcpaccept(srv)}
?cli<0{!!}
enc:=cli*2
?tls{enc+=1}
chsend(krh2_queue,enc)
accepted+=1
}
@w:0..workers-1{chsend(krh2_queue,-1)}
served:=0
@h:handles{served+=join(h)}
chclose(krh2_queue)
krh2_queue:=-1
?tls{tlsclose(srv)}:{tcpclose(srv)}
^served
}
$krserveh2poolfd(srv:i,maxconn:i,workers:i):i{^krh2poolrun(srv,false,maxconn,workers)}
$krserveh2pool(port:i,maxconn:i,workers:i):i{
srv:=tcplisten(port)
?srv<0{^-1}
^krserveh2poolfd(srv,maxconn,workers)
}
$krservetlsh2poolfd(srv:i,maxconn:i,workers:i):i{^krh2poolrun(srv,true,maxconn,workers)}
$krservetlsh2pool(port:i,cert:s,key:s,maxconn:i,workers:i):i{
srv:=tlslistenh2(port,cert,key)
?srv<0{^-1}
^krservetlsh2poolfd(srv,maxconn,workers)
}
