# kredis.ksh — Redis client in pure KSHANA over TCP/TLS (v8.64.0).
# Import:  &"stdlib/kredis.ksh"      (path relative to your file)
# Transport is the TCP/TLS byte builtins (tcpconnect/tcpsendb/
# tcprecvbt, tlsconnect/tlsconnecti + tlssendb/tlsrecvbt); the
# protocol itself — RESP2 encoding and reply parsing (simple
# strings, errors, integers, bulk strings, arrays, plus the
# RESP3 null/bool/double/map/set/push shapes flattened into
# items) — is KSHANA. Error-as-value throughout: a server error
# reply comes back as KRedis{ok=false, err="WRONGTYPE ...",
# kind="error"} and the session stays usable; a transport
# failure closes the socket (fd=-1) so a desynced stream is
# never reused.
#
# Sessions are values: every operation takes a KRedis and
# returns the updated KRedis, so always rebind:
#   c:=kredisget(c,"key")
#
# API:
#   kredisconnect(host,port,timeout_ms):KRedis
#       plain TCP (Redis sends no greeting; PING/AUTH next).
#       timeout_ms <= 0 means 10000, per command.
#   kredisconnecttls(host,port,timeout_ms,verify:b):KRedis
#       TLS (usually port 6380); verify=false is the explicit
#       insecure opt-out (self-signed dev servers).
#   kredisauth(c,pass) / kredisauthuser(c,user,pass):KRedis
#   kredisping(c) / kredispingmsg(c,msg):KRedis  c.reply
#   kredisset(c,key,val) / kredissetex(c,key,secs,val)
#   kredissetb(c,key,bytes:ai)     binary-safe value
#   kredisget(c,key):KRedis        c.reply text view, c.bytes
#       exact payload (NUL-safe), c.isnull for a missing key
#   kredisdel(c,key) / kredisexists(c,key):KRedis  c.num
#   kredisexpire(c,key,secs) / kredisttl(c,key):KRedis  c.num
#   kredisincr(c,key) / kredisincrby(c,key,delta):KRedis
#   kredishset(c,key,field,val) / kredishsetm(c,key,pairs:as)
#   kredishget(c,key,field) / kredishgetall(c,key):KRedis
#       HGETALL pairs flattened in c.items [f1,v1,f2,v2,...]
#   kredislpush(c,key,val) / kredisrpush(c,key,val):KRedis
#   kredislrange(c,key,start,stop):KRedis  c.items
#   kredisllen(c,key):KRedis       c.num
#   kredisselect(c,db):KRedis
#   krediscmd(c,args:as):KRedis    generic command escape hatch
#   kredispipeline(c,cmds:aas):KRedis
#       sends every command, then reads every reply; c.items
#       holds one summary per reply (bulk/simple text, integer
#       as decimal, array items comma-joined, error text).
#       Any error reply makes ok=false (first error in c.err)
#       but all replies are still drained.
#   kredispublish(c,channel,msg):KRedis  c.num = receivers
#   kredispublishb(c,channel,bytes:ai):KRedis
#   kredissubscribe(c,channels:as):KRedis
#   kredispsubscribe(c,patterns:as):KRedis
#       reads the per-channel confirmations; c.subs = live
#       subscription count. While subscribed, PING and the
#       (p)subscribe family are the usable commands (Redis
#       rule); publish from a second session.
#   kredisunsubscribe(c,channels:as):KRedis  [] = all
#   kredispunsubscribe(c,patterns:as):KRedis [] = all
#   kredisnext(c,timeout_ms):KRedis  next pub/sub message:
#       c.kind="message"/"pmessage", c.items =
#       [message,channel,payload] or
#       [pmessage,pattern,channel,payload], c.reply = payload
#       text view, c.bytes = exact payload. On timeout
#       ok=false kind="timeout" and the session stays usable.
#       Messages that arrive while another command waits are
#       queued and returned by kredisnext first.
#   kredisconnectcluster(host,port,timeout_ms):KRedis
#   kredisconnectclustertls(host,port,timeout_ms,verify:b)
#       cluster mode: a MOVED/ASK error reply is retried
#       exactly once against the named node (ASK sends
#       ASKING first and keeps the original session; MOVED
#       adopts the new node as the session, subscriptions
#       reset). Enable cluster BEFORE kredisauth so the
#       retry can re-authenticate — the credentials are then
#       held in the session value (c.authuser/c.authpass) and
#       never printed in errors. Only enable this for a
#       cluster you trust: the client follows the server's
#       redirect host. Pipelines and (p)subscribe are not
#       redirect-retried.
#   krediscluster(c,on:b):KRedis  toggle cluster mode on a
#       live session (turning it off forgets credentials)
#   kredisredirectparse(err:s):KRedis  pure: MOVED/ASK error
#       text -> kind="moved"/"ask", reply=host, num=port
#   kredisquit(c):KRedis           QUIT + close (best effort)
#   kredisdisconnect(c):KRedis     close without QUIT
#   kredisencode(args:as):ai       pure RESP command encoding
#   kredisparse(bytes:ai):KRedis   pure: parse one reply;
#       c.used = bytes consumed, kind="incomplete" if short
#
# KRedis{ok,err,fd,tls,host,timeout,buf,reply,num,items,bytes,
# isnull,kind,used,subs,cluster,...}: reply/num/items/bytes/
# isnull/kind describe the last reply (bytes = exact payload
# of the last bulk element, so pub/sub payloads are NUL-safe).
# Limits: bulk cap 10 MB, array cap 1000000 elements, header
# line cap 64 KB, cluster redirect retried once (no slot-map
# cache, no replica reads), TCP connect uses the OS timeout
# (no caller connect timeout).
%KRedis{ok:b,err:s,fd:i,tls:b,host:s,timeout:i,buf:ai,reply:s,num:i,items:as,bytes:ai,isnull:b,kind:s,used:i,subs:i,cluster:b,authuser:s,authpass:s,pend:aas,pendbytes:aai,tlsverify:b}

$kr_new():KRedis{^KRedis{true,"",-1,false,"",10000,[],"",0,[],[],false,"",0,0,false,"","",[],[],true}}
$kr_fail(c:KRedis,msg:s):KRedis{c.ok:=false;c.err:=msg;^c}
$kr_bytes(s:s):ai{
out:ai:=[]
i:=0
~i<|s|{out<<ord(s,i);i+=1}
^out
}
$kr_text(bytes:ai):s{
out:=""
@b:bytes{?b>0&&b<256{out+=chr(b)}}
^out
}
$kr_isint(s:s):b{
?|s|==0{^false}
i:=0
?s[0]=="-"{i:=1;?|s|==1{^false}}
~i<|s|{?!dig(s[i]){^false};i+=1}
^true
}
# ---- pure RESP codec ----
$kredisencodeb(parts:aai):ai{
out:ai:=[]
out<<42
@b:kr_bytes(ts(|parts|)){out<<b}
out<<13;out<<10
@part:parts{
out<<36
@b:kr_bytes(ts(|part|)){out<<b}
out<<13;out<<10
@b:part{v:=b%256;?v<0{v+=256};out<<v}
out<<13;out<<10
}
^out
}
$kredisencode(args:as):ai{
parts:aai:=[]
@a:args{parts<<kr_bytes(a)}
^kredisencodeb(parts)
}
$kr_incomplete():KRedis{
c:=kr_new()
c.ok:=false;c.err:="incomplete";c.kind:="incomplete"
^c
}
$kr_malformed(msg:s):KRedis{
c:=kr_new()
c.ok:=false;c.err:=msg;c.kind:="malformed"
^c
}
$kr_line(buf:ai,pos:i):KRedis{
# Header line after the type byte: reply=text, used=next pos.
c:=kr_new()
i:=pos
~i+1<|buf|{
?buf[i]==13&&buf[i+1]==10{
line:ai:=[]
j:=pos
~j<i{line<<buf[j];j+=1}
c.reply:=kr_text(line)
c.used:=i+2
^c
}
?i-pos>65536{^kr_malformed("RESP header line too long")}
i+=1
}
^kr_incomplete()
}
$kr_parse_at(buf:ai,pos:i):KRedis{
?pos>=|buf|{^kr_incomplete()}
typ:=buf[pos]
# RESP3 null: "_\r\n"
?typ==95{
ln:=kr_line(buf,pos+1)
?ln.kind=="incomplete"||ln.kind=="malformed"{^ln}
?|ln.reply|>0{^kr_malformed("malformed RESP null")}
ln.isnull:=true;ln.kind:="null";ln.reply:=""
^ln
}
?typ==43||typ==45||typ==58||typ==44||typ==35{
ln:=kr_line(buf,pos+1)
?ln.kind=="incomplete"||ln.kind=="malformed"{^ln}
?typ==43{ln.kind:="simple";^ln}
?typ==45{ln.kind:="error";ln.ok:=false;ln.err:=ln.reply;^ln}
?typ==44{ln.kind:="double";^ln}
?typ==35{
?ln.reply=="t"{ln.kind:="bool";ln.num:=1;ln.reply:="true";^ln}
?ln.reply=="f"{ln.kind:="bool";ln.num:=0;ln.reply:="false";^ln}
^kr_malformed("malformed RESP bool: "+ln.reply)
}
?!kr_isint(ln.reply){^kr_malformed("malformed RESP integer: "+ln.reply)}
ln.kind:="int";ln.num:=ti(ln.reply)
^ln
}
?typ==36{
ln:=kr_line(buf,pos+1)
?ln.kind=="incomplete"||ln.kind=="malformed"{^ln}
?!kr_isint(ln.reply){^kr_malformed("malformed RESP bulk length: "+ln.reply)}
n:=ti(ln.reply)
?n==-1{ln.kind:="bulk";ln.isnull:=true;ln.reply:="";^ln}
?n<0{^kr_malformed("malformed RESP bulk length: "+ln.reply)}
?n>10485760{^kr_malformed("RESP bulk over 10 MB cap")}
?ln.used+n+2>|buf|{^kr_incomplete()}
?buf[ln.used+n]!=13||buf[ln.used+n+1]!=10{
^kr_malformed("RESP bulk missing CRLF")
}
bytes:ai:=[]
i:=0
~i<n{bytes<<buf[ln.used+i];i+=1}
ln.kind:="bulk";ln.bytes:=bytes;ln.reply:=kr_text(bytes)
ln.used:=ln.used+n+2
^ln
}
?typ==42||typ==37||typ==126||typ==62{
ln:=kr_line(buf,pos+1)
?ln.kind=="incomplete"||ln.kind=="malformed"{^ln}
?!kr_isint(ln.reply){^kr_malformed("malformed RESP array length: "+ln.reply)}
n:=ti(ln.reply)
?n==-1{ln.kind:="array";ln.isnull:=true;ln.reply:="";^ln}
?n<0{^kr_malformed("malformed RESP array length: "+ln.reply)}
?typ==37{n:=n*2}
?n>1000000{^kr_malformed("RESP array over element cap")}
ln.kind:="array"
?typ==37{ln.kind:="map"}
?typ==126{ln.kind:="set"}
?typ==62{ln.kind:="push"}
ln.reply:=""
ln.items:=[]
cur:=ln.used
k:=0
~k<n{
sub:=kr_parse_at(buf,cur)
?sub.kind=="incomplete"||sub.kind=="malformed"{^sub}
?sub.kind=="array"||sub.kind=="map"||sub.kind=="set"||sub.kind=="push"{
@it:sub.items{ln.items<<it}
}:{ln.items<<sub.reply}
ln.bytes:=sub.bytes
cur:=sub.used
k+=1
}
ln.used:=cur
^ln
}
^kr_malformed("unknown RESP type byte "+ts(typ))
}
$kredisparse(bytes:ai):KRedis{^kr_parse_at(bytes,0)}
# ---- transport ----
$kr_close(c:KRedis):KRedis{
?c.fd>=0{?c.tls{tlsclose(c.fd)}:{tcpclose(c.fd)}}
c.fd:=-1
^c
}
$kr_dead(c:KRedis,msg:s):KRedis{
# Transport failure: close so a desynced stream is not reused.
c=kr_close(c)
^kr_fail(c,msg)
}
$kr_send(c:KRedis,bytes:ai):KRedis{
i:=0
~i<|bytes|{
chunk:ai:=[]
j:=i
~j<|bytes|&&j<i+8192{chunk<<bytes[j];j+=1}
n:=0
?c.tls{n:=tlssendb(c.fd,chunk)}:{n:=tcpsendb(c.fd,chunk)}
?n<|chunk|{
e:=""
?c.tls{e:=tlserr()}:{e:=tcperr()}
^kr_dead(c,"send failed: "+e)
}
i:=j
}
c.ok:=true;c.err:=""
^c
}
$kr_fill2(c:KRedis,deadline:f,soft:b):KRedis{
left:=ti((deadline-clock())*1000.0)
?left<=0{
?soft{c.ok:=false;c.err:="timeout waiting for Redis message";c.kind:="timeout";^c}
^kr_dead(c,"timeout waiting for Redis response")
}
chunk:ai:=[]
?c.tls{chunk:=tlsrecvbt(c.fd,8192,left)}:{chunk:=tcprecvbt(c.fd,8192,left)}
?|chunk|==0{
e:=""
?c.tls{e:=tlserr()}:{e:=tcperr()}
?e=="timeout"{
?soft{c.ok:=false;c.err:="timeout waiting for Redis message";c.kind:="timeout";^c}
^kr_dead(c,"timeout waiting for Redis response")
}
^kr_dead(c,"connection closed by server")
}
@b:chunk{c.buf<<b}
c.kind:=""
^c
}
$kr_fill(c:KRedis,deadline:f):KRedis{^kr_fill2(c,deadline,false)}
$kr_read2(c:KRedis,deadline:f,soft:b):KRedis{
# One reply into c.reply/num/items/bytes/isnull/kind.
~true{
r:=kr_parse_at(c.buf,0)
?r.kind=="incomplete"{
c=kr_fill2(c,deadline,soft)
?c.fd<0||c.kind=="timeout"{^c}
}:?r.kind=="malformed"{
^kr_dead(c,r.err)
}:{
rest:ai:=[]
i:=r.used
~i<|c.buf|{rest<<c.buf[i];i+=1}
c.buf:=rest
c.reply:=r.reply;c.num:=r.num;c.items:=r.items
c.bytes:=r.bytes;c.isnull:=r.isnull;c.kind:=r.kind
c.used:=r.used
?r.kind=="error"{c.ok:=false;c.err:=r.err}:{c.ok:=true;c.err:=""}
^c
}
}
^c
}
$kr_read(c:KRedis,deadline:f):KRedis{^kr_read2(c,deadline,false)}
$kr_is_msg(c:KRedis):b{
?(c.kind=="array"||c.kind=="push")&&|c.items|>0{
^c.items[0]=="message"||c.items[0]=="pmessage"
}
^false
}
$kr_read_cmd(c:KRedis,deadline:f):KRedis{
# Command reply; pub/sub messages arriving meanwhile queue.
~true{
c=kr_read(c,deadline)
?c.fd<0{^c}
?kr_is_msg(c){
c.pend<<c.items
c.pendbytes<<c.bytes
}:{^c}
}
^c
}
$kredisredirectparse(err:s):KRedis{
c:=kr_new()
c.ok:=false;c.kind:="none";c.err:="not a cluster redirect"
parts:=sp(err," ")
?|parts|<3{^c}
?parts[0]!="MOVED"&&parts[0]!="ASK"{^c}
?!kr_isint(parts[1]){^c}
hp:=parts[2]
ci:=-1
i:=0
~i<|hp|{?hp[i]==":"{ci:=i};i+=1}
?ci<=0||ci>=|hp|-1{^c}
port_s:=hp[ci+1:|hp|]
?!kr_isint(port_s){^c}
port:=ti(port_s)
?port<1||port>65535{^c}
c.ok:=true;c.err:=""
?parts[0]=="MOVED"{c.kind:="moved"}:{c.kind:="ask"}
c.reply:=hp[0:ci]
c.num:=port
^c
}
$kr_redirect_retry(c:KRedis,bytes:ai,r:KRedis):KRedis{
# One retry against the redirect target. MOVED adopts the
# new node; ASK keeps the original session.
mode:="plain"
?c.tls&&c.tlsverify{mode:="tls"}
?c.tls&&!c.tlsverify{mode:="tls-i"}
t:=kr_open(r.reply,r.num,c.timeout,mode)
?t.fd<0{
^kr_fail(c,"cluster redirect to "+r.reply+":"+ts(r.num)+" failed: "+t.err)
}
?|c.authpass|>0{
?|c.authuser|>0{t=krediscmd(t,["AUTH",c.authuser,c.authpass])}:{t=krediscmd(t,["AUTH",c.authpass])}
?!t.ok{
t=kr_close(t)
^kr_fail(c,"cluster redirect auth failed")
}
}
?r.kind=="ask"{
t=krediscmd(t,["ASKING"])
?!t.ok{
t=kr_close(t)
^kr_fail(c,"cluster redirect ASKING failed")
}
}
t=kr_cmd_bytes(t,bytes)
?r.kind=="moved"{
c=kr_close(c)
t.cluster:=true
t.authuser:=c.authuser
t.authpass:=c.authpass
t.pend:=c.pend
t.pendbytes:=c.pendbytes
t.subs:=0
^t
}
# ASK: copy the reply back, keep the original session.
c.reply:=t.reply;c.num:=t.num;c.items:=t.items
c.bytes:=t.bytes;c.isnull:=t.isnull;c.kind:=t.kind
c.used:=t.used;c.ok:=t.ok;c.err:=t.err
?t.fd<0{c.kind:="error"}
t=kr_close(t)
^c
}
$kr_cmd_bytes(c:KRedis,bytes:ai):KRedis{
?c.fd<0{^kr_fail(c,"not connected")}
c=kr_send(c,bytes)
?c.fd<0{^c}
deadline:=clock()+tf(c.timeout)/1000.0
c=kr_read_cmd(c,deadline)
?c.fd<0||c.ok||!c.cluster{^c}
?c.kind!="error"{^c}
r:=kredisredirectparse(c.err)
?!r.ok{^c}
^kr_redirect_retry(c,bytes,r)
}
$krediscmd(c:KRedis,args:as):KRedis{
?|args|==0{^kr_fail(c,"empty command")}
^kr_cmd_bytes(c,kredisencode(args))
}
# ---- connect ----
$kr_open(host:s,port:i,timeout_ms:i,mode:s):KRedis{
c:=kr_new()
c.host:=host;c.timeout:=timeout_ms
?c.timeout<=0{c.timeout:=10000}
?|host|==0||has(host," "){^kr_fail(c,"invalid host")}
?port<1||port>65535{^kr_fail(c,"invalid port")}
c.tlsverify:=mode=="tls"
?mode=="tls"||mode=="tls-i"{
?mode=="tls"{c.fd:=tlsconnect(host,port)}:{c.fd:=tlsconnecti(host,port)}
?c.fd<0{^kr_fail(c,"TLS connect failed: "+tlserr())}
c.tls:=true
}:{
c.fd:=tcpconnect(host,port)
?c.fd<0{^kr_fail(c,"connect failed: "+tcperr())}
}
c.ok:=true;c.err:=""
^c
}
$kredisconnect(host:s,port:i,timeout_ms:i):KRedis{
^kr_open(host,port,timeout_ms,"plain")
}
$kredisconnecttls(host:s,port:i,timeout_ms:i,verify:b):KRedis{
?verify{^kr_open(host,port,timeout_ms,"tls")}
^kr_open(host,port,timeout_ms,"tls-i")
}
$kredisconnectcluster(host:s,port:i,timeout_ms:i):KRedis{
c:=kr_open(host,port,timeout_ms,"plain")
c.cluster:=true
^c
}
$kredisconnectclustertls(host:s,port:i,timeout_ms:i,verify:b):KRedis{
c:=kredisconnecttls(host,port,timeout_ms,verify)
c.cluster:=true
^c
}
$krediscluster(c:KRedis,on:b):KRedis{
c.cluster:=on
?!on{c.authuser:="";c.authpass:=""}
^c
}
# ---- commands ----
$kredisauth(c:KRedis,pass:s):KRedis{
?c.cluster{c.authuser:="";c.authpass:=pass}
c=krediscmd(c,["AUTH",pass])
?!c.ok{c.authpass:=""}
^c
}
$kredisauthuser(c:KRedis,user:s,pass:s):KRedis{
?c.cluster{c.authuser:=user;c.authpass:=pass}
c=krediscmd(c,["AUTH",user,pass])
?!c.ok{c.authpass:=""}
^c
}
$kredisping(c:KRedis):KRedis{^krediscmd(c,["PING"])}
$kredispingmsg(c:KRedis,msg:s):KRedis{^krediscmd(c,["PING",msg])}
$kredisset(c:KRedis,key:s,val:s):KRedis{
^krediscmd(c,["SET",key,val])
}
$kredissetex(c:KRedis,key:s,secs:i,val:s):KRedis{
?secs<=0{^kr_fail(c,"invalid expiry")}
^krediscmd(c,["SET",key,val,"EX",ts(secs)])
}
$kredissetb(c:KRedis,key:s,bytes:ai):KRedis{
@b:bytes{?b<0||b>255{^kr_fail(c,"byte out of range 0..255")}}
^krediscmd_bytes(c,[kr_bytes("SET"),kr_bytes(key),bytes])
}
$krediscmd_bytes(c:KRedis,parts:aai):KRedis{
?|parts|==0{^kr_fail(c,"empty command")}
^kr_cmd_bytes(c,kredisencodeb(parts))
}
$kredisget(c:KRedis,key:s):KRedis{^krediscmd(c,["GET",key])}
$kredisdel(c:KRedis,key:s):KRedis{^krediscmd(c,["DEL",key])}
$kredisexists(c:KRedis,key:s):KRedis{^krediscmd(c,["EXISTS",key])}
$kredisexpire(c:KRedis,key:s,secs:i):KRedis{
^krediscmd(c,["EXPIRE",key,ts(secs)])
}
$kredisttl(c:KRedis,key:s):KRedis{^krediscmd(c,["TTL",key])}
$kredisincr(c:KRedis,key:s):KRedis{^krediscmd(c,["INCR",key])}
$kredisincrby(c:KRedis,key:s,delta:i):KRedis{
^krediscmd(c,["INCRBY",key,ts(delta)])
}
$kredishset(c:KRedis,key:s,field:s,val:s):KRedis{
^krediscmd(c,["HSET",key,field,val])
}
$kredishsetm(c:KRedis,key:s,pairs:as):KRedis{
?|pairs|==0|||pairs|%2==1{^kr_fail(c,"HSET pairs must be field/value")}
args:as:=["HSET",key]
@p:pairs{args<<p}
^krediscmd(c,args)
}
$kredishget(c:KRedis,key:s,field:s):KRedis{
^krediscmd(c,["HGET",key,field])
}
$kredishgetall(c:KRedis,key:s):KRedis{
^krediscmd(c,["HGETALL",key])
}
$kredislpush(c:KRedis,key:s,val:s):KRedis{
^krediscmd(c,["LPUSH",key,val])
}
$kredisrpush(c:KRedis,key:s,val:s):KRedis{
^krediscmd(c,["RPUSH",key,val])
}
$kredislrange(c:KRedis,key:s,start:i,stop:i):KRedis{
^krediscmd(c,["LRANGE",key,ts(start),ts(stop)])
}
$kredisllen(c:KRedis,key:s):KRedis{^krediscmd(c,["LLEN",key])}
$kredisselect(c:KRedis,db:i):KRedis{
?db<0{^kr_fail(c,"invalid db index")}
^krediscmd(c,["SELECT",ts(db)])
}
$kredispipeline(c:KRedis,cmds:aas):KRedis{
?c.fd<0{^kr_fail(c,"not connected")}
?|cmds|==0{^kr_fail(c,"empty pipeline")}
@cmd:cmds{?|cmd|==0{^kr_fail(c,"empty command in pipeline")}}
bytes:ai:=[]
@cmd:cmds{@b:kredisencode(cmd){bytes<<b}}
c=kr_send(c,bytes)
?c.fd<0{^c}
deadline:=clock()+tf(c.timeout)/1000.0
summaries:as:=[]
first_err:=""
k:=0
~k<|cmds|{
c=kr_read(c,deadline)
?c.fd<0{^c}
?c.kind=="error"{
summaries<<c.err
?first_err==""{first_err:=c.err}
}:?c.kind=="array"||c.kind=="map"||c.kind=="set"{
summaries<<jn(c.items,",")
}:?c.isnull{
summaries<<""
}:{
summaries<<c.reply
}
k+=1
}
c.items:=summaries
?first_err!=""{c.ok:=false;c.err:=first_err}:{c.ok:=true;c.err:=""}
^c
}
$kredispublish(c:KRedis,channel:s,msg:s):KRedis{
^krediscmd(c,["PUBLISH",channel,msg])
}
$kredispublishb(c:KRedis,channel:s,bytes:ai):KRedis{
@b:bytes{?b<0||b>255{^kr_fail(c,"byte out of range 0..255")}}
^krediscmd_bytes(c,[kr_bytes("PUBLISH"),kr_bytes(channel),bytes])
}
$kr_subscribe(c:KRedis,verb:s,channels:as,all:b):KRedis{
# verb SUBSCRIBE/PSUBSCRIBE/UNSUBSCRIBE/PUNSUBSCRIBE.
?c.fd<0{^kr_fail(c,"not connected")}
?|channels|==0&&!all{^kr_fail(c,"no channels given")}
@ch:channels{?|ch|==0{^kr_fail(c,"empty channel name")}}
args:as:=[verb]
@ch:channels{args<<ch}
c=kr_send(c,kredisencode(args))
?c.fd<0{^c}
want:=lo(verb)
expect:=|channels|
?expect==0{expect:=c.subs;?expect<1{expect:=1}}
deadline:=clock()+tf(c.timeout)/1000.0
got:=0
~got<expect{
c=kr_read(c,deadline)
?c.fd<0{^c}
?kr_is_msg(c){
c.pend<<c.items
c.pendbytes<<c.bytes
}:?(c.kind=="array"||c.kind=="push")&&|c.items|>=3&&c.items[0]==want{
c.subs:=ti(c.items[2])
got+=1
}:?c.kind=="error"{
^c
}:{
^kr_dead(c,"unexpected reply during "+verb)
}
}
c.ok:=true;c.err:=""
^c
}
$kredissubscribe(c:KRedis,channels:as):KRedis{
^kr_subscribe(c,"SUBSCRIBE",channels,false)
}
$kredispsubscribe(c:KRedis,patterns:as):KRedis{
^kr_subscribe(c,"PSUBSCRIBE",patterns,false)
}
$kredisunsubscribe(c:KRedis,channels:as):KRedis{
^kr_subscribe(c,"UNSUBSCRIBE",channels,true)
}
$kredispunsubscribe(c:KRedis,patterns:as):KRedis{
^kr_subscribe(c,"PUNSUBSCRIBE",patterns,true)
}
$kredisnext(c:KRedis,timeout_ms:i):KRedis{
?c.fd<0{^kr_fail(c,"not connected")}
?|c.pend|>0{
c.items:=c.pend[0]
c.bytes:=c.pendbytes[0]
rest:aas:=[]
restb:aai:=[]
i:=1
~i<|c.pend|{rest<<c.pend[i];restb<<c.pendbytes[i];i+=1}
c.pend:=rest;c.pendbytes:=restb
c.kind:=c.items[0]
c.reply:=c.items[|c.items|-1]
c.ok:=true;c.err:=""
^c
}
ms:=timeout_ms
?ms<=0{ms:=c.timeout}
deadline:=clock()+tf(ms)/1000.0
~true{
c=kr_read2(c,deadline,true)
?c.fd<0||c.kind=="timeout"{^c}
?kr_is_msg(c){
c.kind:=c.items[0]
c.reply:=c.items[|c.items|-1]
c.ok:=true;c.err:=""
^c
}
?c.kind=="error"{^c}
# PONG and confirmations are not messages: keep waiting.
}
^c
}
$kredisdisconnect(c:KRedis):KRedis{^kr_close(c)}
$kredisquit(c:KRedis):KRedis{
?c.fd>=0{
c2:=krediscmd(c,["QUIT"])
?c2.fd>=0{c=c2}
}
^kr_close(c)
}
