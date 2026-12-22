# v8.63 demo: tlsrecvbt builtin + kredis Redis client.
# tlsrecvbt(handle,max,ms):ai is the raw-byte TLS receive with
# timeout ([] + tlserr()="timeout"), the TLS twin of tcprecvbt;
# kftp data reads use it so an FTPS transfer cannot block until
# EOF. stdlib/kredis.ksh speaks RESP in pure KSHANA over the
# TCP/TLS byte builtins. This demo is offline: it encodes a
# command and parses canned replies. Live use:
#   c:=kredisconnecttls("redis.example.com",6380,10000,true)
#   c=kredisauth(c,"secret")
#   c=kredisset(c,"greeting","namaste")
#   c=kredisget(c,"greeting")
#   !c.ok,c.reply
&"stdlib/kredis.ksh"
!"encoded bytes:",|kredisencode(["SET","greeting","namaste"])|
r:=kredisparse([43,79,75,13,10])
!"simple:",r.kind,r.reply
r=kredisparse([42,50,13,10,36,51,13,10,102,111,111,13,10,58,55,13,10])
!"array:",r.kind,|r.items|,r.items[0],r.items[1]
!"tlsrecvbt invalid:",|tlsrecvbt(-1,16,100)|,tlserr()
