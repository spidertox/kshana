# kmqtt.ksh — MQTT 3.1.1 client in pure KSHANA over TCP/TLS
# (v8.64.0).
# Import:  &"stdlib/kmqtt.ksh"      (path relative to your file)
# Transport is the TCP/TLS byte builtins (tcpconnect/tcpsendb/
# tcprecvbt, tlsconnect/tlsconnecti + tlssendb/tlsrecvbt); the
# protocol itself — CONNECT/CONNACK, PUBLISH QoS 0/1 with
# PUBACK, SUBSCRIBE/SUBACK, UNSUBSCRIBE/UNSUBACK, PINGREQ/
# PINGRESP, DISCONNECT, remaining-length varint — is KSHANA.
# Error-as-value throughout: a refused CONNACK/SUBACK comes
# back as KMqtt{ok=false, rc=<code>} and (for SUBACK) the
# session stays usable; a transport failure closes the socket
# (fd=-1) so a desynced stream is never reused. A kmqttnext
# timeout is soft: kind="timeout", session stays usable.
#
# Sessions are values: every operation takes a KMqtt and
# returns the updated KMqtt, so always rebind:
#   c:=kmqttnext(c,5000)
#
# API:
#   kmqttconnect(host,port,timeout_ms,clientid):KMqtt
#       plain TCP (usually 1883), clean session, keepalive 60.
#       timeout_ms <= 0 means 10000, per operation.
#   kmqttconnecttls(host,port,timeout_ms,clientid,verify:b)
#       TLS (usually 8883); verify=false is the explicit
#       insecure opt-out (self-signed dev brokers).
#   kmqttconnectauth(host,port,timeout_ms,clientid,user,pass,
#       keepalive):KMqtt   username/password CONNECT
#   kmqttconnecttlsauth(host,port,timeout_ms,clientid,user,
#       pass,keepalive,verify:b):KMqtt
#   kmqttpublish(c,topic,payload):KMqtt          QoS 0
#   kmqttpublishb(c,topic,bytes:ai):KMqtt        QoS 0 binary
#   kmqttpublishqos(c,topic,payload,qos,retain:b):KMqtt
#       QoS 1 waits for the matching PUBACK; an incoming
#       PUBLISH interleaved before the PUBACK is queued for
#       kmqttnext (and PUBACKed if QoS 1).
#   kmqttpublishqosb(c,topic,bytes:ai,qos,retain:b):KMqtt
#   kmqttsubscribe(c,filter,qos):KMqtt  c.granted[0], c.rc;
#       rc=128 means the broker refused the subscription
#   kmqttunsubscribe(c,filter):KMqtt
#   kmqttnext(c,timeout_ms):KMqtt  next incoming PUBLISH:
#       c.topic, c.payload text view, c.bytes exact payload
#       (NUL-safe), c.qos, c.retain, c.dup; QoS 1 messages
#       are PUBACKed automatically. timeout_ms <= 0 uses the
#       session timeout; on timeout ok=false kind="timeout"
#       and the session stays usable.
#   kmqttping(c):KMqtt      PINGREQ, waits for PINGRESP
#   kmqttdisconnect(c):KMqtt  DISCONNECT + close (best effort)
#   kmqttbuildconnect(clientid,user,pass,keepalive,clean:b):ai
#   kmqttbuildpublish(topic,payload:ai,qos,retain:b,pid):ai
#       pure packet builders ([] on invalid input)
#   kmqttparse(bytes:ai):KMqtt  pure: parse one packet;
#       c.used = bytes consumed, kind="incomplete" if short,
#       kind="malformed" on a bad packet
#
# KMqtt{ok,err,fd,tls,host,timeout,buf,packetid,topic,payload,
# bytes,qos,retain,dup,rc,kind,used,granted,...}: topic/
# payload/bytes/qos/retain/dup describe the last PUBLISH,
# rc the last CONNACK/SUBACK code, granted the SUBACK codes.
# Limits: QoS 2 is not supported (publish/subscribe reject it,
# an incoming QoS 2 PUBLISH closes the session), no last-will,
# no MQTT 5, packet cap 16 MB, TCP connect uses the OS
# timeout (no caller connect timeout). Keepalive is sent in
# CONNECT but PINGREQ is the caller's job (kmqttping) — there
# is no background thread.
%KMqtt{ok:b,err:s,fd:i,tls:b,host:s,timeout:i,buf:ai,packetid:i,topic:s,payload:s,bytes:ai,qos:i,retain:b,dup:b,rc:i,kind:s,used:i,granted:ai,pendtopics:as,pendbytes:aai,pendqos:ai,pendretain:ai}

$km_new():KMqtt{^KMqtt{true,"",-1,false,"",10000,[],0,"","",[],0,false,false,0,"",0,[],[],[],[],[]}}
$km_fail(c:KMqtt,msg:s):KMqtt{c.ok:=false;c.err:=msg;^c}
$km_bytes(s:s):ai{
out:ai:=[]
i:=0
~i<|s|{out<<ord(s,i);i+=1}
^out
}
$km_text(bytes:ai):s{
out:=""
@b:bytes{?b>0&&b<256{out+=chr(b)}}
^out
}
# ---- pure packet codec ----
$km_rl(n:i):ai{
# Remaining-length varint (1-4 bytes).
out:ai:=[]
~true{
d:=n%128
n:=n/128
?n>0{d+=128}
out<<d
?n==0{^out}
}
^out
}
$km_str(s:s):ai{
out:ai:=[|s|/256,|s|%256]
@b:km_bytes(s){out<<b}
^out
}
$km_packet(header:i,body:ai):ai{
out:ai:=[header]
@b:km_rl(|body|){out<<b}
@b:body{out<<b}
^out
}
$km_topic_ok(topic:s,filter:b):b{
?|topic|==0|||topic|>65535{^false}
j:=0
~j<|topic|{?ord(topic,j)==0{^false};j+=1}
?!filter{^!has(topic,"+")&&!has(topic,"#")}
# Filter: '#' only as the whole final level, '+' whole level.
levels:=sp(topic,"/")
i:=0
~i<|levels|{
lv:=levels[i]
?has(lv,"#")&&!(lv=="#"&&i==|levels|-1){^false}
?has(lv,"+")&&lv!="+"{^false}
i+=1
}
^true
}
$kmqttbuildconnect(clientid:s,user:s,pass:s,keepalive:i,clean:b):ai{
?|clientid|>65535|||user|>65535|||pass|>65535{^[]}
?keepalive<0||keepalive>65535{^[]}
?|clientid|==0&&!clean{^[]}
?|user|==0&&|pass|>0{^[]}
flags:=0
?|user|>0{flags+=128}
?|pass|>0{flags+=64}
?clean{flags+=2}
body:ai:=[]
@b:km_str("MQTT"){body<<b}
body<<4
body<<flags
body<<keepalive/256
body<<keepalive%256
@b:km_str(clientid){body<<b}
?|user|>0{@b:km_str(user){body<<b}}
?|pass|>0{@b:km_str(pass){body<<b}}
^km_packet(16,body)
}
$kmqttbuildpublish(topic:s,payload:ai,qos:i,retain:b,pid:i):ai{
?!km_topic_ok(topic,false){^[]}
?qos<0||qos>1{^[]}
?qos>0&&(pid<1||pid>65535){^[]}
@b:payload{?b<0||b>255{^[]}}
header:=48+qos*2
?retain{header+=1}
body:ai:=[]
@b:km_str(topic){body<<b}
?qos>0{body<<pid/256;body<<pid%256}
@b:payload{body<<b}
^km_packet(header,body)
}
$km_incomplete():KMqtt{
c:=km_new()
c.ok:=false;c.err:="incomplete";c.kind:="incomplete"
^c
}
$km_malformed(msg:s):KMqtt{
c:=km_new()
c.ok:=false;c.err:=msg;c.kind:="malformed"
^c
}
$kmqttparse(bytes:ai):KMqtt{
?|bytes|<2{^km_incomplete()}
b0:=bytes[0]
typ:=b0/16
flags:=b0%16
# Remaining-length varint, at most 4 bytes.
rl:=0
mult:=1
pos:=1
~true{
?pos>=|bytes|{^km_incomplete()}
?pos>4{^km_malformed("MQTT remaining length over 4 bytes")}
d:=bytes[pos]
pos+=1
rl+=(d%128)*mult
mult*=128
?d<128{break}
}
?rl>16777216{^km_malformed("MQTT packet over 16 MB cap")}
?pos+rl>|bytes|{^km_incomplete()}
c:=km_new()
c.used:=pos+rl
end:=pos+rl
?typ==3{
c.kind:="publish"
c.dup:=flags>=8
c.qos:=(flags%8)/2
c.retain:=flags%2==1
?c.qos==3{^km_malformed("MQTT publish with reserved QoS 3")}
?pos+2>end{^km_malformed("MQTT publish missing topic length")}
tlen:=bytes[pos]*256+bytes[pos+1]
pos+=2
?pos+tlen>end{^km_malformed("MQTT publish topic overruns packet")}
tb:ai:=[]
i:=0
~i<tlen{tb<<bytes[pos+i];i+=1}
c.topic:=km_text(tb)
?!km_topic_ok(c.topic,false){
^km_malformed("MQTT publish with invalid topic")
}
pos+=tlen
?c.qos>0{
?pos+2>end{^km_malformed("MQTT publish missing packet id")}
c.packetid:=bytes[pos]*256+bytes[pos+1]
?c.packetid==0{^km_malformed("MQTT publish packet id 0")}
pos+=2
}
payload:ai:=[]
~pos<end{payload<<bytes[pos];pos+=1}
c.bytes:=payload
c.payload:=km_text(payload)
^c
}
?flags!=0{
^km_malformed("MQTT packet type "+ts(typ)+" with reserved flags")
}
?typ==2{
?rl!=2{^km_malformed("MQTT connack length is not 2")}
c.kind:="connack"
c.rc:=bytes[pos+1]
?c.rc>5{^km_malformed("MQTT connack return code over 5")}
c.ok:=c.rc==0
^c
}
?typ==4||typ==11{
?rl!=2{^km_malformed("MQTT ack length is not 2")}
?typ==4{c.kind:="puback"}:{c.kind:="unsuback"}
c.packetid:=bytes[pos]*256+bytes[pos+1]
^c
}
?typ==9{
?rl<3{^km_malformed("MQTT suback too short")}
c.kind:="suback"
c.packetid:=bytes[pos]*256+bytes[pos+1]
g:ai:=[]
i:=pos+2
~i<end{g<<bytes[i];i+=1}
c.granted:=g
c.rc:=g[0]
^c
}
?typ==13{
?rl!=0{^km_malformed("MQTT pingresp with a body")}
c.kind:="pingresp"
^c
}
^km_malformed("unsupported MQTT packet type "+ts(typ))
}
# ---- transport ----
$km_close(c:KMqtt):KMqtt{
?c.fd>=0{?c.tls{tlsclose(c.fd)}:{tcpclose(c.fd)}}
c.fd:=-1
^c
}
$km_dead(c:KMqtt,msg:s):KMqtt{
# Transport failure: close so a desynced stream is not reused.
c=km_close(c)
^km_fail(c,msg)
}
$km_send(c:KMqtt,bytes:ai):KMqtt{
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
^km_dead(c,"send failed: "+e)
}
i:=j
}
c.ok:=true;c.err:=""
^c
}
$km_timeout(c:KMqtt,soft:b,msg:s):KMqtt{
?soft{
c.ok:=false;c.err:=msg;c.kind:="timeout"
^c
}
^km_dead(c,msg)
}
$km_fill(c:KMqtt,deadline:f,soft:b):KMqtt{
left:=ti((deadline-clock())*1000.0)
?left<=0{^km_timeout(c,soft,"timeout waiting for MQTT response")}
chunk:ai:=[]
?c.tls{chunk:=tlsrecvbt(c.fd,8192,left)}:{chunk:=tcprecvbt(c.fd,8192,left)}
?|chunk|==0{
e:=""
?c.tls{e:=tlserr()}:{e:=tcperr()}
?e=="timeout"{
^km_timeout(c,soft,"timeout waiting for MQTT response")
}
^km_dead(c,"connection closed by broker")
}
@b:chunk{c.buf<<b}
c.kind:=""
^c
}
$km_read(c:KMqtt,deadline:f,soft:b):KMqtt{
# One packet into c.kind/topic/payload/bytes/qos/rc/granted.
~true{
r:=kmqttparse(c.buf)
?r.kind=="incomplete"{
c=km_fill(c,deadline,soft)
?c.fd<0||c.kind=="timeout"{^c}
}:?r.kind=="malformed"{
^km_dead(c,r.err)
}:{
rest:ai:=[]
i:=r.used
~i<|c.buf|{rest<<c.buf[i];i+=1}
c.buf:=rest
c.kind:=r.kind;c.topic:=r.topic;c.payload:=r.payload
c.bytes:=r.bytes;c.qos:=r.qos;c.retain:=r.retain
c.dup:=r.dup;c.rc:=r.rc;c.granted:=r.granted
c.packetid:=r.packetid;c.used:=r.used
c.ok:=true;c.err:=""
^c
}
}
^c
}
$km_next_pid(c:KMqtt):KMqtt{
c.packetid+=1
?c.packetid>65535{c.packetid:=1}
^c
}
$km_stash(c:KMqtt):KMqtt{
# Queue an incoming PUBLISH read while waiting for an ack;
# QoS 1 is PUBACKed now so the broker does not redeliver.
c.pendtopics<<c.topic
c.pendbytes<<c.bytes
c.pendqos<<c.qos
r:=0
?c.retain{r:=1}
c.pendretain<<r
?c.qos==1{
^km_send(c,km_packet(64,[c.packetid/256,c.packetid%256]))
}
?c.qos==2{^km_dead(c,"incoming QoS 2 publish not supported")}
^c
}
$km_wait(c:KMqtt,want:s,pid:i):KMqtt{
deadline:=clock()+tf(c.timeout)/1000.0
~true{
c=km_read(c,deadline,false)
?c.fd<0{^c}
?c.kind==want&&(pid==0||c.packetid==pid){
^c
}:?c.kind=="publish"{
c=km_stash(c)
?c.fd<0{^c}
}:?c.kind=="pingresp"{
c.kind:="pingresp"
}:{
^km_dead(c,"unexpected MQTT packet "+c.kind+" waiting for "+want)
}
}
^c
}
# ---- connect ----
$km_connack_err(rc:i):s{
?rc==1{^"connection refused: unacceptable protocol version"}
?rc==2{^"connection refused: identifier rejected"}
?rc==3{^"connection refused: server unavailable"}
?rc==4{^"connection refused: bad user name or password"}
?rc==5{^"connection refused: not authorized"}
^"connection refused: code "+ts(rc)
}
$km_open(host:s,port:i,timeout_ms:i,mode:s,clientid:s,user:s,pass:s,keepalive:i):KMqtt{
c:=km_new()
c.host:=host;c.timeout:=timeout_ms
?c.timeout<=0{c.timeout:=10000}
?|host|==0||has(host," "){^km_fail(c,"invalid host")}
?port<1||port>65535{^km_fail(c,"invalid port")}
pkt:=kmqttbuildconnect(clientid,user,pass,keepalive,true)
?|pkt|==0{^km_fail(c,"invalid connect options")}
?mode=="tls"||mode=="tls-i"{
?mode=="tls"{c.fd:=tlsconnect(host,port)}:{c.fd:=tlsconnecti(host,port)}
?c.fd<0{^km_fail(c,"TLS connect failed: "+tlserr())}
c.tls:=true
}:{
c.fd:=tcpconnect(host,port)
?c.fd<0{^km_fail(c,"connect failed: "+tcperr())}
}
c=km_send(c,pkt)
?c.fd<0{^c}
deadline:=clock()+tf(c.timeout)/1000.0
c=km_read(c,deadline,false)
?c.fd<0{^c}
?c.kind!="connack"{
^km_dead(c,"expected MQTT connack, got "+c.kind)
}
?c.rc!=0{
rc:=c.rc
c=km_close(c)
c.rc:=rc
^km_fail(c,km_connack_err(rc))
}
c.ok:=true;c.err:=""
^c
}
$kmqttconnect(host:s,port:i,timeout_ms:i,clientid:s):KMqtt{
^km_open(host,port,timeout_ms,"plain",clientid,"","",60)
}
$kmqttconnecttls(host:s,port:i,timeout_ms:i,clientid:s,verify:b):KMqtt{
?verify{^km_open(host,port,timeout_ms,"tls",clientid,"","",60)}
^km_open(host,port,timeout_ms,"tls-i",clientid,"","",60)
}
$kmqttconnectauth(host:s,port:i,timeout_ms:i,clientid:s,user:s,pass:s,keepalive:i):KMqtt{
^km_open(host,port,timeout_ms,"plain",clientid,user,pass,keepalive)
}
$kmqttconnecttlsauth(host:s,port:i,timeout_ms:i,clientid:s,user:s,pass:s,keepalive:i,verify:b):KMqtt{
?verify{^km_open(host,port,timeout_ms,"tls",clientid,user,pass,keepalive)}
^km_open(host,port,timeout_ms,"tls-i",clientid,user,pass,keepalive)
}
# ---- publish / subscribe ----
$kmqttpublishqosb(c:KMqtt,topic:s,payload:ai,qos:i,retain:b):KMqtt{
?c.fd<0{^km_fail(c,"not connected")}
?!km_topic_ok(topic,false){^km_fail(c,"invalid publish topic")}
?qos<0||qos>1{^km_fail(c,"QoS 2 not supported (use 0 or 1)")}
pid:=0
?qos>0{c=km_next_pid(c);pid:=c.packetid}
pkt:=kmqttbuildpublish(topic,payload,qos,retain,pid)
?|pkt|==0{^km_fail(c,"invalid publish (topic, QoS or payload bytes)")}
c=km_send(c,pkt)
?c.fd<0{^c}
c.topic:=topic;c.bytes:=payload;c.payload:=km_text(payload)
c.qos:=qos;c.retain:=retain;c.packetid:=pid
?qos==1{
saved_topic:=c.topic
c=km_wait(c,"puback",pid)
?c.fd<0{^c}
c.topic:=saved_topic
}
c.ok:=true;c.err:=""
^c
}
$kmqttpublishqos(c:KMqtt,topic:s,payload:s,qos:i,retain:b):KMqtt{
^kmqttpublishqosb(c,topic,km_bytes(payload),qos,retain)
}
$kmqttpublish(c:KMqtt,topic:s,payload:s):KMqtt{
^kmqttpublishqos(c,topic,payload,0,false)
}
$kmqttpublishb(c:KMqtt,topic:s,payload:ai):KMqtt{
^kmqttpublishqosb(c,topic,payload,0,false)
}
$kmqttsubscribe(c:KMqtt,filter:s,qos:i):KMqtt{
?c.fd<0{^km_fail(c,"not connected")}
?!km_topic_ok(filter,true){^km_fail(c,"invalid topic filter")}
?qos<0||qos>1{^km_fail(c,"QoS 2 not supported (use 0 or 1)")}
c=km_next_pid(c)
pid:=c.packetid
body:ai:=[pid/256,pid%256]
@b:km_str(filter){body<<b}
body<<qos
c=km_send(c,km_packet(130,body))
?c.fd<0{^c}
c=km_wait(c,"suback",pid)
?c.fd<0{^c}
c.topic:=filter
?c.rc==128{
^km_fail(c,"subscription refused by broker")
}
c.ok:=true;c.err:=""
^c
}
$kmqttunsubscribe(c:KMqtt,filter:s):KMqtt{
?c.fd<0{^km_fail(c,"not connected")}
?!km_topic_ok(filter,true){^km_fail(c,"invalid topic filter")}
c=km_next_pid(c)
pid:=c.packetid
body:ai:=[pid/256,pid%256]
@b:km_str(filter){body<<b}
c=km_send(c,km_packet(162,body))
?c.fd<0{^c}
c=km_wait(c,"unsuback",pid)
?c.fd<0{^c}
c.topic:=filter
c.ok:=true;c.err:=""
^c
}
$kmqttnext(c:KMqtt,timeout_ms:i):KMqtt{
?c.fd<0{^km_fail(c,"not connected")}
?|c.pendtopics|>0{
c.topic:=c.pendtopics[0]
c.bytes:=c.pendbytes[0]
c.payload:=km_text(c.bytes)
c.qos:=c.pendqos[0]
c.retain:=c.pendretain[0]==1
c.dup:=false
topics:as:=[]
payloads:aai:=[]
qoss:ai:=[]
retains:ai:=[]
i:=1
~i<|c.pendtopics|{
topics<<c.pendtopics[i]
payloads<<c.pendbytes[i]
qoss<<c.pendqos[i]
retains<<c.pendretain[i]
i+=1
}
c.pendtopics:=topics;c.pendbytes:=payloads
c.pendqos:=qoss;c.pendretain:=retains
c.kind:="publish";c.ok:=true;c.err:=""
^c
}
ms:=timeout_ms
?ms<=0{ms:=c.timeout}
deadline:=clock()+tf(ms)/1000.0
~true{
c=km_read(c,deadline,true)
?c.fd<0||c.kind=="timeout"{^c}
?c.kind=="publish"{
?c.qos==2{^km_dead(c,"incoming QoS 2 publish not supported")}
?c.qos==1{
topic:=c.topic;payload:=c.payload;bytes:=c.bytes
qos:=c.qos;retain:=c.retain;dup:=c.dup
c=km_send(c,km_packet(64,[c.packetid/256,c.packetid%256]))
?c.fd<0{^c}
c.topic:=topic;c.payload:=payload;c.bytes:=bytes
c.qos:=qos;c.retain:=retain;c.dup:=dup
}
c.kind:="publish";c.ok:=true;c.err:=""
^c
}
?c.kind!="pingresp"{
^km_dead(c,"unexpected MQTT packet "+c.kind)
}
# PINGRESP: keep waiting until the deadline.
}
^c
}
$kmqttping(c:KMqtt):KMqtt{
?c.fd<0{^km_fail(c,"not connected")}
c=km_send(c,[192,0])
?c.fd<0{^c}
^km_wait(c,"pingresp",0)
}
$kmqttdisconnect(c:KMqtt):KMqtt{
?c.fd>=0{
c2:=km_send(c,[224,0])
?c2.fd>=0{c:=c2}
}
c=km_close(c)
c.ok:=true;c.err:=""
^c
}
