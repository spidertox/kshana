# kdns.ksh — DNS client in pure KSHANA over UDP+TCP (v8.58.0).
# Import:  &"stdlib/kdns.ksh"         (path relative to your file)
# Transport is the v8.57 UDP builtins plus TCP (tcpconnect/tcpsendb/
# tcprecvbt) for truncated answers; the wire codec (query build,
# response parse, name compression, EDNS0 OPT) is
# KSHANA itself. Error-as-value throughout: failures come back as
# KDnsResult{ok=false, err="..."}, never as a thrown error.
#
# API:
#   kdquery(server,port,name,qtype,timeout_ms,tries):KDnsResult
#       one question, RD set, EDNS0 advertised at 1232 bytes and TCP
#       fallback on a TC (truncated) answer; timeout_ms is per
#       attempt (<=0 = 2000), tries is total attempts (>=1). Packets
#       with a mismatched ID are ignored while the attempt deadline
#       lasts. A FORMERR answer to the EDNS0 query retries once
#       without EDNS0 (old servers). rcode != 0 (NXDOMAIN etc.) is
#       ok=false with the records still parsed.
#   kdquery2(server,port,name,qtype,timeout_ms,tries,edns_size,
#            tcp_fallback:b):KDnsResult
#       full control: edns_size 0 = no OPT record, otherwise clamped
#       to 512..4096; tcp_fallback=false surfaces TC as-is.
#   kdquerytcp(server,port,name,qtype,timeout_ms):KDnsResult
#       straight over TCP (2-byte length prefix, RFC 1035 4.2.2);
#       the read side honours timeout_ms, connect uses the OS
#       timeout. r.via_tcp tells which transport answered.
#   kdresolve(server,name,qtype):KDnsResult
#       kdquery(server,53,name,qtype,2000,2)
#   kdbuild(id,name,qtype):ai / kdbuild2(id,name,qtype,edns_size):ai
#       query packet bytes; [] if the name is invalid
#   kdparse(bytes:ai):KDnsResult
#       parse a response packet (pure, offline-testable)
#   kdtype(name:s):i     "A"->1 "AAAA"->28 "CNAME"->5 "MX"->15
#                        "TXT"->16 "NS"->2 "PTR"->12 "SOA"->6, else -1
#   kdtypename(t:i):s    inverse; unknown -> "TYPE<n>"
#   r.values():as        answer values in order
#   r.first():s          first answer value, "" if none
#
# KDnsRec{name,rtype,ttl,value,pref}: value is dotted IPv4 (A),
# RFC 5952 IPv6 (AAAA), a domain name (CNAME/NS/PTR), the exchange
# name with pref set (MX, pref=-1 otherwise), concatenated character
# strings (TXT), or lowercase hex of the raw rdata (any other type).
# Names escape "." and "\" as "\." / "\\" and non-printable bytes as
# "\DDD". Compression pointers must point backwards (strictly
# decreasing offsets, max 16 jumps) — pointer loops are an error.
#
# EDNS0: OPT pseudo-record in additional; r.edns_size is the
# server's advertised UDP size (0 = none), extended rcode bits from
# the OPT TTL fold into r.rcode, DO bit is reported in the OPT
# record value. Limits: no DNSSEC validation, no EDNS options
# (no ECS/cookies), one question per query, TCP connect has no
# caller timeout (OS default).
%KDnsRec{name:s,rtype:i,ttl:i,value:s,pref:i}
%KDnsResult{ok:b,err:s,id:i,rcode:i,tc:b,answers:aKDnsRec,authority:aKDnsRec,additional:aKDnsRec,via_tcp:b,edns_size:i}

$kdtype(name:s):i{
n:=up(name)
?n=="A"{^1}
?n=="NS"{^2}
?n=="CNAME"{^5}
?n=="SOA"{^6}
?n=="PTR"{^12}
?n=="MX"{^15}
?n=="TXT"{^16}
?n=="AAAA"{^28}
?n=="SRV"{^33}
^-1
}
$kdtypename(t:i):s{
?t==1{^"A"}
?t==2{^"NS"}
?t==5{^"CNAME"}
?t==6{^"SOA"}
?t==12{^"PTR"}
?t==15{^"MX"}
?t==16{^"TXT"}
?t==28{^"AAAA"}
?t==33{^"SRV"}
^"TYPE"+ts(t)
}
$kd_err(msg:s):KDnsResult{^KDnsResult{false,msg,0,0,false,[],[],[],false,0}}
$KDnsResult.values():as{
out:as:=[]
@r:self.answers{out<<r.value}
^out
}
$KDnsResult.first():s{
?|self.answers|>0{^self.answers[0].value}
^""
}
# ---- name validation / encoding ----
$kd_label_ok(lab:s):b{
?|lab|<1|||lab|>63{^false}
@i:0..|lab|-1{
c:=lab[i]
?!alp(c)&&!dig(c)&&c!="-"&&c!="_"{^false}
}
^true
}
$kd_name_bytes(name:s):ai{
# label-encoded name, [] if invalid; "." is the root
out:ai:=[]
?name=="."{out<<0;^out}
n:=name
?|n|>0&&n[|n|-1]=="."{n:=n[0:|n|-1]}
?|n|<1|||n|>253{^[]}
parts:=sp(n,".")
@lab:parts{
?!kd_label_ok(lab){^[]}
out<<|lab|
@i:0..|lab|-1{out<<ord(lab,i)}
}
out<<0
^out
}
$kd_edns_clamp(n:i):i{
?n<=0{^0}
?n<512{^512}
?n>4096{^4096}
^n
}
$kdbuild2(id:i,name:s,qtype:i,edns_size:i):ai{
nb:=kd_name_bytes(name)
?|nb|==0{^[]}
?qtype<1||qtype>65535{^[]}
id:=((id%65536)+65536)%65536
es:=kd_edns_clamp(edns_size)
ar:=0
?es>0{ar:=1}
out:ai:=[id/256,id%256,1,0,0,1,0,0,0,0,0,ar]
@b:nb{out<<b}
out<<qtype/256;out<<qtype%256;out<<0;out<<1
?es>0{
# OPT pseudo-RR: root name, type 41, class = UDP size, TTL 0
# (extended-rcode/version/flags all zero, DO=0), rdlen 0
out<<0;out<<0;out<<41;out<<es/256;out<<es%256
out<<0;out<<0;out<<0;out<<0;out<<0;out<<0
}
^out
}
$kdbuild(id:i,name:s,qtype:i):ai{^kdbuild2(id,name,qtype,0)}
# ---- parsing ----
$kd_u16(b:ai,off:i):i{^b[off]*256+b[off+1]}
$kd_esc_byte(v:i):s{
?v==46{^"\\."}
?v==92{^"\\\\"}
?v>=33&&v<=126{^chr(v)}
d:=ts(v)
~|d|<3{d:="0"+d}
^"\\"+d
}
# Returns [name, next_offset_as_string]; name "" + next "-1" on error.
# (A literal root name also reads as "", with a valid next offset.)
$kd_name(b:ai,off:i):as{
out:=""
pos:=off
next:=-1
jumps:=0
limit:=|b|
~true{
?pos<0||pos>=|b|{^["","-1"]}
lablen:=b[pos]
?lablen==0{
?next<0{next:=pos+1}
^ [out,ts(next)]
}
?lablen>=192{
?pos+1>=|b|{^["","-1"]}
target:=(lablen-192)*256+b[pos+1]
# compression must point backwards: kills loops by construction
?target>=pos||target>=limit{^["","-1"]}
?next<0{next:=pos+2}
jumps+=1
?jumps>16{^["","-1"]}
limit:=pos
pos:=target
}:?lablen>63{
^["","-1"]
}:{
?pos+1+lablen>|b|{^["","-1"]}
?|out|>0{out+="."}
@k:0..lablen-1{out+=kd_esc_byte(b[pos+1+k])}
?|out|>255{^["","-1"]}
pos+=1+lablen
}
}
^["","-1"]
}
$kd_hex(b:ai,off:i,n:i):s{
digits:="0123456789abcdef"
out:=""
@k:0..n-1{
v:=b[off+k]
out+=digits[v/16]+digits[v%16]
}
^out
}
$kd_ipv6(b:ai,off:i):s{
g:ai:=[]
@k:0..7{g<<kd_u16(b,off+2*k)}
# longest run of >=2 zero groups (first wins on ties)
best:=-1;bestlen:=0;cur:=-1;curlen:=0
@k:0..7{
?g[k]==0{
?cur<0{cur:=k;curlen:=1}:{curlen+=1}
?curlen>bestlen{best:=cur;bestlen:=curlen}
}:{cur:=-1;curlen:=0}
}
?bestlen<2{best:=-1}
digits:="0123456789abcdef"
out:=""
k:=0
~k<8{
?k==best{
out+="::"
k+=bestlen
}:{
?|out|>0&&out[|out|-1]!=":"{out+=":"}
v:=g[k]
? v==0{out+="0"}:{
h:=""
~v>0{h:=digits[v%16]+h;v/=16}
out+=h
}
k+=1
}
}
?out==""{out:="::"}
^out
}
$kd_txt(b:ai,off:i,n:i):s{
out:=""
pos:=off
end:=off+n
~pos<end{
lablen:=b[pos]
?pos+1+lablen>end{^""}
@k:0..lablen-1{?b[pos+1+k]==32{out+=" "}:{out+=kd_esc_byte(b[pos+1+k])}}
pos+=1+lablen
}
^out
}
# Parse one RR section; returns records, sets kd_perr on failure.
kd_perr:s:=""
kd_ppos:i:=0
$kd_section(b:ai,count:i):aKDnsRec{
*kd_perr,kd_ppos
recs:aKDnsRec:=[]
@c:0..count-1{
nm:=kd_name(b,kd_ppos)
?nm[1]=="-1"{kd_perr:="bad record name";^recs}
kd_ppos:=ti(nm[1])
?kd_ppos+10>|b|{kd_perr:="truncated record header";^recs}
rtype:=kd_u16(b,kd_ppos)
rclass:=kd_u16(b,kd_ppos+2)
ttl:=kd_u16(b,kd_ppos+4)*65536+kd_u16(b,kd_ppos+6)
rdlen:=kd_u16(b,kd_ppos+8)
rdata:=kd_ppos+10
?rdata+rdlen>|b|{kd_perr:="truncated rdata";^recs}
value:=""
pref:=-1
?rtype==1&&rdlen==4{
value:=ts(b[rdata])+"."+ts(b[rdata+1])+"."+ts(b[rdata+2])+"."+ts(b[rdata+3])
}:?rtype==28&&rdlen==16{
value:=kd_ipv6(b,rdata)
}:?rtype==5||rtype==2||rtype==12{
tgt:=kd_name(b,rdata)
?tgt[1]=="-1"||ti(tgt[1])>rdata+rdlen{kd_perr:="bad name in rdata";^recs}
value:=tgt[0]
}:?rtype==15{
?rdlen<3{kd_perr:="short MX rdata";^recs}
pref:=kd_u16(b,rdata)
tgt:=kd_name(b,rdata+2)
?tgt[1]=="-1"||ti(tgt[1])>rdata+rdlen{kd_perr:="bad MX exchange";^recs}
value:=tgt[0]
}:?rtype==16{
value:=kd_txt(b,rdata,rdlen)
}:?rtype==41{
# OPT: class = server UDP size, TTL = ext-rcode|version|flags
pref:=rclass
value:="edns udp="+ts(rclass)+" version="+ts((ttl/65536)%256)+" do="+ts((ttl/32768)%2)
}:{
value:=kd_hex(b,rdata,rdlen)
}
recs<<KDnsRec{nm[0],rtype,ttl,value,pref}
kd_ppos:=rdata+rdlen
}
^recs
}
$kdparse(b:ai):KDnsResult{
?|b|<12{^kd_err("short packet ("+ts(|b|)+" bytes)")}
@x:b{?x<0||x>255{^kd_err("byte out of range")}}
id:=kd_u16(b,0)
flags:=kd_u16(b,2)
?flags/32768==0{^kd_err("not a response (QR=0)")}
rcode:=flags%16
tc:=(flags/512)%2==1
qd:=kd_u16(b,4);an:=kd_u16(b,6);ns:=kd_u16(b,8);ar:=kd_u16(b,10)
pos:=12
@q:0..qd-1{
nm:=kd_name(b,pos)
?nm[1]=="-1"{^kd_err("bad question name")}
pos:=ti(nm[1])+4
?pos>|b|{^kd_err("truncated question")}
}
*kd_perr,kd_ppos
kd_perr:=""
kd_ppos:=pos
answers:=kd_section(b,an)
?kd_perr!=""{^kd_err(kd_perr)}
authority:=kd_section(b,ns)
?kd_perr!=""{^kd_err(kd_perr)}
additional:=kd_section(b,ar)
?kd_perr!=""{^kd_err(kd_perr)}
edns_size:=0
@rec:additional{
?rec.rtype==41{
edns_size:=rec.pref
rcode+=(rec.ttl/16777216)*16
}
}
?rcode!=0{
rname:="rcode "+ts(rcode)
?rcode==1{rname+=" (FORMERR)"}
?rcode==2{rname+=" (SERVFAIL)"}
?rcode==3{rname+=" (NXDOMAIN)"}
?rcode==4{rname+=" (NOTIMP)"}
?rcode==5{rname+=" (REFUSED)"}
^KDnsResult{false,rname,id,rcode,tc,answers,authority,additional,false,edns_size}
}
^KDnsResult{true,"",id,rcode,tc,answers,authority,additional,false,edns_size}
}
# ---- query over UDP, TCP fallback on truncation ----
$kd_new_id():i{
r:=csprng(2)
?|r|==2{^r[0]*256+r[1]}
^rndi(0,65535)
}
# Read exactly n bytes before the deadline; [] + kd_tcp_err on failure.
kd_tcp_err:s:=""
$kd_tcp_readn(fd:i,n:i,deadline:f):ai{
*kd_tcp_err
out:ai:=[]
~|out|<n{
remain:=ti((deadline-clock())*1000.0)
?remain<=0{kd_tcp_err:="timeout";^[]}
chunk:=tcprecvbt(fd,n-|out|,remain)
?|chunk|==0{
kd_tcp_err:=tcperr()
?kd_tcp_err==""{kd_tcp_err:="closed"}
^[]
}
@b:chunk{out<<b}
}
^out
}
$kd_tcp_exchange(server:s,port:i,pkt:ai,id:i,timeout_ms:i):KDnsResult{
fd:=tcpconnect(server,port)
?fd<0{^kd_err("tcp connect: "+tcperr())}
framed:ai:=[|pkt|/256,|pkt|%256]
@b:pkt{framed<<b}
sent:=tcpsendb(fd,framed)
?sent<|framed|{
e:=tcperr()
tcpclose(fd)
^kd_err("tcp send: "+e)
}
deadline:=clock()+tf(timeout_ms)/1000.0
hdr:=kd_tcp_readn(fd,2,deadline)
?|hdr|<2{
e:=kd_tcp_err
tcpclose(fd)
^kd_err("tcp read: "+e)
}
mlen:=hdr[0]*256+hdr[1]
?mlen<12{
tcpclose(fd)
^kd_err("tcp read: short message ("+ts(mlen)+" bytes)")
}
body:=kd_tcp_readn(fd,mlen,deadline)
tcpclose(fd)
?|body|<mlen{^kd_err("tcp read: "+kd_tcp_err)}
?kd_u16(body,0)!=id{^kd_err("tcp read: mismatched id")}
r:=kdparse(body)
r.via_tcp:=true
^r
}
$kdquerytcp(server:s,port:i,name:s,qtype:i,timeout_ms:i):KDnsResult{
?timeout_ms<=0{timeout_ms:=2000}
id:=kd_new_id()
pkt:=kdbuild2(id,name,qtype,1232)
?|pkt|==0{^kd_err("invalid query name or qtype")}
^kd_tcp_exchange(server,port,pkt,id,timeout_ms)
}
$kdquery2(server:s,port:i,name:s,qtype:i,timeout_ms:i,tries:i,edns_size:i,tcp_fallback:b):KDnsResult{
?timeout_ms<=0{timeout_ms:=2000}
?tries<1{tries:=1}
id:=kd_new_id()
pkt:=kdbuild2(id,name,qtype,edns_size)
?|pkt|==0{^kd_err("invalid query name or qtype")}
last:="no answer"
@attempt:0..tries-1{
fd:=udpconnect(server,port)
?fd<0{
last:="connect: "+udperr()
}:{
sent:=udpsendb(fd,pkt)
?sent<0{
last:="send: "+udperr()
}:{
deadline:=clock()+tf(timeout_ms)/1000.0
~true{
remain:=ti((deadline-clock())*1000.0)
?remain<=0{last:="timeout";!!}
resp:=udprecvb(fd,65536,remain)
?|resp|==0{
last:=udperr()
?last==""{last:="empty datagram"}
!!
}
?|resp|<2||kd_u16(resp,0)==id{
r:=kdparse(resp)
udpclose(fd)
?r.rcode==1&&kd_edns_clamp(edns_size)>0{
# FORMERR: old server rejected EDNS0, retry once without it
# (brief pause first: avoids hammering a server that just refused)
slp(50)
^kdquery2(server,port,name,qtype,timeout_ms,tries,0,tcp_fallback)
}
?r.tc&&tcp_fallback{
tr:=kd_tcp_exchange(server,port,pkt,id,timeout_ms)
?tr.ok||tr.rcode!=0{^tr}
^kd_err("truncated over UDP, "+tr.err)
}
^r
}
}
}
udpclose(fd)
}
}
^kd_err(last+" (after "+ts(tries)+" attempt(s))")
}
$kdquery(server:s,port:i,name:s,qtype:i,timeout_ms:i,tries:i):KDnsResult{
^kdquery2(server,port,name,qtype,timeout_ms,tries,1232,true)
}
$kdresolve(server:s,name:s,qtype:i):KDnsResult{
^kdquery(server,53,name,qtype,2000,2)
}
