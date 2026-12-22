# v8.64 demo: kmqtt MQTT client + kredis pub/sub and cluster
# redirects. stdlib/kmqtt.ksh speaks MQTT 3.1.1 in pure KSHANA
# over the TCP/TLS byte builtins (CONNECT, PUBLISH QoS 0/1,
# SUBSCRIBE, PINGREQ, DISCONNECT); kredis gains SUBSCRIBE/
# PSUBSCRIBE + kredisnext and one-retry MOVED/ASK handling in
# cluster mode. This demo is offline: it builds/parses packets
# and a redirect. Live use:
#   c:=kmqttconnecttls("broker.example.com",8883,10000,"cid",true)
#   c=kmqttsubscribe(c,"sensors/#",1)
#   c=kmqttnext(c,5000)
#   !c.topic,c.payload
#   r:=kredisconnectcluster("127.0.0.1",7000,10000)
#   r=kredisauth(r,"secret")
#   r=kredisget(r,"key")   # MOVED/ASK retried once
&"stdlib/kmqtt.ksh"
&"stdlib/kredis.ksh"
!"connect bytes:",|kmqttbuildconnect("cid","","",60,true)|
p:=kmqttparse(kmqttbuildpublish("sensors/temp",[50,49],1,false,7))
!"publish:",p.kind,p.topic,p.payload,p.qos,p.packetid
r:=kredisredirectparse("MOVED 3999 127.0.0.1:7001")
!"redirect:",r.kind,r.reply,r.num
!"mqtt invalid topic:",|kmqttbuildpublish("a/#",[1],0,false,0)|
