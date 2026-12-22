# v8.64: kmqtt packet codec + kredis redirect parse (offline).
&"stdlib/kmqtt.ksh"
&"stdlib/kredis.ksh"
!|kmqttbuildconnect("cid","u","p",60,true)|
p:=kmqttparse([51,9,0,3,97,47,98,0,7,104,105])
!p.kind,p.topic,p.payload,p.qos,p.retain,p.packetid,p.used
p=kmqttparse([144,3,0,9,128])
!p.kind,p.rc
r:=kredisredirectparse("ASK 12 node2:7002")
!r.kind,r.reply,r.num
v:="v8.64.0"
!v,|v|
