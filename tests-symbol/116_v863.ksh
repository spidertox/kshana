# v8.63: kredis RESP codec + tlsrecvbt form (offline).
&"stdlib/kredis.ksh"
!|kredisencode(["PING"])|,|kredisencode(["GET","k"])|
r:=kredisparse([36,53,13,10,104,101,108,108,111,13,10])
!r.kind,r.reply,r.used
r=kredisparse([42,50,13,10,58,49,13,10,36,45,49,13,10])
!r.kind,|r.items|,r.items[0],|r.items[1]|
!|tlsrecvbt(-1,16,100)|,tlserr()
v:="v8.63.0"
!v,|v|
