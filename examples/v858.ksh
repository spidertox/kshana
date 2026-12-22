# v8.58 demo: kdns EDNS0 + TCP fallback on truncation.
# kdquery now advertises EDNS0 (1232 bytes) so big TXT/SPF answers
# fit over UDP, and a TC (truncated) answer retries over TCP with
# the 2-byte length prefix. This demo is offline: it builds an
# EDNS0 query and parses a canned big-TXT-style response with OPT.
# Live use:
#   r:=kdresolve("1.1.1.1","example.com",kdtype("TXT"))
#   !r.ok,r.first(),r.via_tcp,r.edns_size
&"stdlib/kdns.ksh"
q:=kdbuild2(4660,"example.com",kdtype("TXT"),1232)
!"edns query bytes:",|q|,q[11],q[32],q[33]
# canned response: id 4660, TXT "v=spf1 -all", OPT udp=1232
pkt:ai:=[18,52,129,128,0,1,0,1,0,0,0,1,7,101,120,97,109,112,108,101,3,99,111,109,0,0,16,0,1,192,12,0,16,0,1,0,0,1,44,0,12,11,118,61,115,112,102,49,32,45,97,108,108,0,0,41,4,208,0,0,0,0,0,0]
r:=kdparse(pkt)
!"dns:",r.ok,r.first(),"edns",r.edns_size,"tcp",r.via_tcp
!r.additional[0].value
