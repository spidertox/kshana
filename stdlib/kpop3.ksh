# kpop3.ksh — POP3 client in pure KSHANA over TCP/TLS (v8.61.0).
# Import:  &"stdlib/kpop3.ksh"        (path relative to your file)
# Transport is the TCP builtins (tcpconnect/tcpsend/tcprecvt) plus
# TLS (tlsconnect/tlsconnecti for implicit TLS, tlsstart/tlsstarti
# for the STLS STARTTLS upgrade); the protocol itself — +OK/-ERR
# status lines, multiline dot-unstuffing, CAPA capability
# discovery, APOP digest — is KSHANA. Error-as-value throughout:
# failures come back as KPop{ok=false, err="...", status="-ERR"}.
#
# Sessions are values: every operation takes a KPop and returns
# the updated KPop, so always rebind:  c:=kpopstat(c)
#
# API:
#   kpopconnect(host,port,timeout_ms):KPop
#       plain TCP + greeting (APOP timestamp captured if the
#       greeting carries one) + CAPA discovery (a -ERR CAPA is
#       tolerated: caps stays empty). timeout_ms <= 0 means
#       10000, per command.
#   kpopconnecttls(host,port,timeout_ms,verify:b):KPop
#       implicit TLS (usually port 995); verify=false is the
#       explicit insecure opt-out (self-signed dev servers).
#   kpopstarttls(c,verify:b):KPop
#       STLS upgrade (usually port 110): requires the server to
#       advertise STLS in CAPA, discards pre-TLS capabilities
#       and re-runs CAPA inside TLS, per RFC 2595.
#   kpopcapa(c):KPop           refresh c.caps
#   kpopuser(c,user) / kpoppass(c,pass):KPop
#   kpoplogin(c,user,pass):KPop   USER + PASS (use TLS)
#   kpopapop(c,user,pass):KPop    APOP: md5(timestamp+pass),
#       needs the greeting timestamp; password never sent.
#   kpopstat(c):KPop           c.count / c.bytes
#   kpoplist(c):KPop           all messages in c.msgs (num/size)
#   kpoplistn(c,n):KPop        one message in c.msgs
#   kpopuidl(c) / kpopuidln(c,n):KPop   unique ids in c.msgs
#   kpopretr(c,n):KPop         whole message in c.msgs[0]
#       (raw = dot-unstuffed text, headers/body split)
#   kpoptop(c,n,lines):KPop    headers + first lines, same shape
#   kpopdele(c,n) / kpopnoop(c) / kpoprset(c):KPop
#   kpopquit(c):KPop           QUIT + close (best effort; DELE
#       marks are committed by QUIT)
#   kpopdisconnect(c):KPop     close without QUIT (DELE marks
#       are rolled back by the server)
#   c.hascap("STLS"):b         capability advertised?
#   kpopts(greeting:s):s       pure APOP timestamp extractor
#   kpopapopdigest(ts,pass):s  pure APOP digest (md5 builtin)
#   kpopdotunstuff(text:s):s   pure multiline dot-unstuffing
#   kpopheader(headers,name):s header value lookup (unfolded)
#
# KPop{ok,err,status,reply,fd,tls,host,timeout,buf,caps,
# greeting,apop,count,bytes,msgs,lines}: status/reply describe
# the last status line, lines holds the last multiline payload.
# Limits: no AUTH (SASL) extension, no PIPELINING, message cap
# 10 MB, multiline cap 100000 lines, TCP connect uses the OS
# timeout (no caller connect timeout).
%KPopMsg{num:i,size:i,uidl:s,headers:s,body:s,raw:s}
%KPop{ok:b,err:s,status:s,reply:s,fd:i,tls:b,host:s,timeout:i,buf:s,caps:as,greeting:s,apop:s,count:i,bytes:i,msgs:aKPopMsg,lines:as,scratch:s}

$kpop_fail(c:KPop,msg:s):KPop{c.ok:=false;c.err:=msg;^c}
$KPop.hascap(name:s):b{
@e:self.caps{?e==up(name){^true}}
^false
}
# ---- pure helpers ----
$kpop_find(s:s,sub:s):i{
?|sub|==0{^0}
@i:0..|s|-|sub|{?s[i:i+|sub|]==sub{^i}}
^-1
}
$kpop_hdr_ok(s:s):b{
@i:0..|s|-1{?ord(s,i)==10||ord(s,i)==13{^false}}
^true
}
$kpopts(greeting:s):s{
# APOP timestamp: the <...> token in the greeting, brackets kept.
a:=kpop_find(greeting,"<")
?|greeting|==0||a<0{^""}
b:=kpop_find(greeting[a:|greeting|],">")
?b<0{^""}
^greeting[a:a+b+1]
}
$kpopapopdigest(ts:s,pass:s):s{^md5(ts+pass)}
$kpopdotunstuff(text:s):s{
# Multiline payload as received (CRLF or LF lines, "." line
# terminator already removed): a leading ".." loses one dot.
norm:=rep(rep(text,"\r\n","\n"),"\r","\n")
out:=""
first:=true
@ln:sp(norm,"\n"){
?!first{out+="\n"}
first:=false
?|ln|>=2&&ln[0:2]==".."{ln:=ln[1:|ln|]}
out+=ln
}
^out
}
$kpop_lower(s:s):s{
out:=""
@i:0..|s|-1{
o:=ord(s,i)
?o>=65&&o<=90{out+=chr(o+32)}:{out+=s[i]}
}
^out
}
$kpopheader(headers:s,name:s):s{
want:=kpop_lower(name)+":"
norm:=rep(rep(headers,"\r\n","\n"),"\r","\n")
cur:=""
found:=""
@ln:sp(norm,"\n"){
?|ln|>0&&(ln[0]==" "||ln[0]=="\t"){
?|cur|>0{cur+=" "+ln[1:|ln|]}
}:{
?kpop_find(kpop_lower(cur),want)==0{found:=cur}
cur:=ln
}
}
?kpop_find(kpop_lower(cur),want)==0{found:=cur}
?|found|==0{^""}
v:=found[|want|:|found|]
~|v|>0&&v[0]==" "{v:=v[1:|v|]}
^v
}
$kpop_nums(s:s):ai{
# All unsigned integers in s, in order.
out:ai:=[]
i:=0
~i<|s|{
?dig(s[i]){
j:=i
~j<|s|&&dig(s[j]){j+=1}
out<<ti(s[i:j])
i:=j
}:{i+=1}
}
^out
}
# ---- transport ----
$kpop_send(c:KPop,data:s):KPop{
?c.fd<0{^kpop_fail(c,"not connected")}
n:=0
?c.tls{n:=tlssend(c.fd,data)}:{n:=tcpsend(c.fd,data)}
?n<|data|{
e:=""
?c.tls{e:=tlserr()}:{e:=tcperr()}
^kpop_fail(c,"send failed: "+e)
}
^c
}
$kpop_fill(c:KPop,deadline:f):KPop{
left:=ti((deadline-clock())*1000.0)
?left<=0{^kpop_fail(c,"timeout waiting for POP3 response")}
chunk:=""
?c.tls{chunk:=tlsrecvt(c.fd,8192,left)}:{chunk:=tcprecvt(c.fd,8192,left)}
?|chunk|==0{
e:=""
?c.tls{e:=tlserr()}:{e:=tcperr()}
?e=="timeout"{^kpop_fail(c,"timeout waiting for POP3 response")}
^kpop_fail(c,"connection closed by server")
}
c.buf+=chunk
c.ok:=true;c.err:=""
^c
}
$kpop_line(c:KPop,deadline:f):KPop{
# One CRLF/LF-terminated line into c.scratch (no ending).
~true{
at:=kpop_find(c.buf,"\n")
?at>=0{
ln:=c.buf[0:at]
c.buf:=c.buf[at+1:|c.buf|]
?|ln|>0&&ln[|ln|-1]=="\r"{ln:=ln[0:|ln|-1]}
c.scratch:=ln;c.ok:=true;c.err:=""
^c
}
?|c.buf|>1048576{^kpop_fail(c,"response line too long")}
c=kpop_fill(c,deadline)
?!c.ok{^c}
}
^c
}
$kpop_status(c:KPop,deadline:f):KPop{
# One +OK/-ERR status line into c.status/c.reply.
c=kpop_line(c,deadline)
?!c.ok{^c}
ln:=c.scratch
u:=up(ln)
?kpop_find(u,"+OK")==0{
c.status:="+OK"
c.reply:=tr(ln[3:|ln|])
c.ok:=true;c.err:=""
^c
}
?kpop_find(u,"-ERR")==0{
c.status:="-ERR"
c.reply:=tr(ln[4:|ln|])
^kpop_fail(c,"server error: "+c.reply)
}
^kpop_fail(c,"malformed POP3 response: "+ln)
}
$kpop_multi(c:KPop,deadline:f):KPop{
# Multiline payload after a +OK: lines until a lone ".",
# dot-unstuffed, into c.lines.
c.lines:=[]
total:=0
~true{
c=kpop_line(c,deadline)
?!c.ok{^c}
ln:=c.scratch
?ln=="."{c.ok:=true;c.err:="";^c}
?|ln|>=2&&ln[0:2]==".."{ln:=ln[1:|ln|]}
c.lines<<ln
total+=|ln|+2
?total>10485760{^kpop_fail(c,"message over 10 MB cap")}
?|c.lines|>100000{^kpop_fail(c,"too many multiline lines")}
}
^c
}
$kpop_cmd(c:KPop,command:s,multi:b):KPop{
?!c.ok{^c}
c.lines:=[]
c.status:=""
c.reply:=""
c=kpop_send(c,command+"\r\n")
?!c.ok{^c}
deadline:=clock()+tf(c.timeout)/1000.0
c=kpop_status(c,deadline)
?!c.ok{
# Verb only in the error: PASS/APOP carry secrets.
?c.status=="-ERR"{c.err:=sp(command," ")[0]+" rejected: "+c.reply}
^c
}
?multi{c=kpop_multi(c,deadline)}
^c
}
$kpop_simple(c:KPop,command:s):KPop{^kpop_cmd(c,command,false)}
$kpopcapa(c:KPop):KPop{
?!c.ok{^c}
c=kpop_cmd(c,"CAPA",true)
?!c.ok{^c}
c.caps:=[]
@ln:c.lines{
parts:=sp(tr(ln)," ")
?|parts|>0&&|parts[0]|>0{c.caps<<up(parts[0])}
}
^c
}
$kpop_open(host:s,port:i,timeout_ms:i,mode:s):KPop{
c:KPop:=KPop{false,"","","",-1,false,host,timeout_ms,"",[],"","",0,0,[],[],""}
?c.timeout<=0{c.timeout:=10000}
?|host|==0||has(host," ")||!kpop_hdr_ok(host){^kpop_fail(c,"invalid host")}
?port<1||port>65535{^kpop_fail(c,"invalid port")}
?mode=="tls"||mode=="tls-i"{
?mode=="tls"{c.fd:=tlsconnect(host,port)}:{c.fd:=tlsconnecti(host,port)}
?c.fd<0{^kpop_fail(c,"TLS connect failed: "+tlserr())}
c.tls:=true
}:{
c.fd:=tcpconnect(host,port)
?c.fd<0{^kpop_fail(c,"connect failed: "+tcperr())}
}
c.ok:=true
deadline:=clock()+tf(c.timeout)/1000.0
c=kpop_status(c,deadline)
?c.ok{
c.greeting:=c.reply
c.apop:=kpopts(c.reply)
}
?!c.ok{
?c.tls{tlsclose(c.fd)}:{tcpclose(c.fd)}
c.fd:=-1
^c
}
# CAPA is optional (RFC 2449): a -ERR leaves caps empty.
c2:=kpopcapa(c)
?c2.ok{c=c2}:{c.ok:=true;c.err:="";c.caps:=[]}
^c
}
$kpopconnect(host:s,port:i,timeout_ms:i):KPop{
^kpop_open(host,port,timeout_ms,"plain")
}
$kpopconnecttls(host:s,port:i,timeout_ms:i,verify:b):KPop{
?verify{^kpop_open(host,port,timeout_ms,"tls")}
^kpop_open(host,port,timeout_ms,"tls-i")
}
$kpopstarttls(c:KPop,verify:b):KPop{
?!c.ok{^c}
?c.tls{^kpop_fail(c,"already TLS")}
?!c.hascap("STLS"){^kpop_fail(c,"server does not advertise STLS")}
c=kpop_simple(c,"STLS")
?!c.ok{^c}
?|c.buf|>0{
tcpclose(c.fd);c.fd:=-1
^kpop_fail(c,"unexpected plaintext after STLS +OK")
}
h:=-1
?verify{h:=tlsstart(c.fd,c.host)}:{h:=tlsstarti(c.fd,c.host)}
?h<0{c.fd:=-1;^kpop_fail(c,"STLS handshake failed: "+tlserr())}
c.fd:=h
c.tls:=true
c.caps:=[]
c2:=kpopcapa(c)
?c2.ok{^c2}
c.ok:=true;c.err:=""
^c
}
$kpopuser(c:KPop,user:s):KPop{
?!c.ok{^c}
?|user|==0||!kpop_hdr_ok(user){^kpop_fail(c,"invalid user")}
^kpop_simple(c,"USER "+user)
}
$kpoppass(c:KPop,pass:s):KPop{
?!c.ok{^c}
?!kpop_hdr_ok(pass){^kpop_fail(c,"invalid password")}
^kpop_simple(c,"PASS "+pass)
}
$kpoplogin(c:KPop,user:s,pass:s):KPop{
c=kpopuser(c,user)
?!c.ok{^c}
^kpoppass(c,pass)
}
$kpopapop(c:KPop,user:s,pass:s):KPop{
?!c.ok{^c}
?|user|==0||!kpop_hdr_ok(user)||!kpop_hdr_ok(pass){
^kpop_fail(c,"invalid credentials")
}
?|c.apop|==0{^kpop_fail(c,"server greeting has no APOP timestamp")}
^kpop_simple(c,"APOP "+user+" "+kpopapopdigest(c.apop,pass))
}
$kpopstat(c:KPop):KPop{
?!c.ok{^c}
c=kpop_simple(c,"STAT")
?!c.ok{^c}
nums:=kpop_nums(c.reply)
?|nums|<2{^kpop_fail(c,"malformed STAT reply: "+c.reply)}
c.count:=nums[0]
c.bytes:=nums[1]
^c
}
$kpop_scan(c:KPop,uidl:b):KPop{
# LIST/UIDL multiline lines -> c.msgs (num + size or uidl).
c.msgs:=[]
@ln:c.lines{
parts:=sp(tr(ln)," ")
?|parts|>=2&&dig(parts[0][0]){
?uidl{
c.msgs<<KPopMsg{ti(parts[0]),0,parts[1],"","",""}
}:{
c.msgs<<KPopMsg{ti(parts[0]),ti(parts[1]),"","","",""}
}
}
}
^c
}
$kpoplist(c:KPop):KPop{
?!c.ok{^c}
c=kpop_cmd(c,"LIST",true)
?!c.ok{^c}
^kpop_scan(c,false)
}
$kpopuidl(c:KPop):KPop{
?!c.ok{^c}
c=kpop_cmd(c,"UIDL",true)
?!c.ok{^c}
^kpop_scan(c,true)
}
$kpoplistn(c:KPop,n:i):KPop{
?!c.ok{^c}
?n<1{^kpop_fail(c,"invalid message number")}
c=kpop_simple(c,"LIST "+ts(n))
?!c.ok{^c}
nums:=kpop_nums(c.reply)
?|nums|<2{^kpop_fail(c,"malformed LIST reply: "+c.reply)}
c.msgs:=[KPopMsg{nums[0],nums[1],"","","",""}]
^c
}
$kpopuidln(c:KPop,n:i):KPop{
?!c.ok{^c}
?n<1{^kpop_fail(c,"invalid message number")}
c=kpop_simple(c,"UIDL "+ts(n))
?!c.ok{^c}
parts:=sp(tr(c.reply)," ")
?|parts|<2{^kpop_fail(c,"malformed UIDL reply: "+c.reply)}
c.msgs:=[KPopMsg{ti(parts[0]),0,parts[1],"","",""}]
^c
}
$kpop_fetch(c:KPop,command:s,n:i):KPop{
?!c.ok{^c}
?n<1{^kpop_fail(c,"invalid message number")}
c=kpop_cmd(c,command,true)
?!c.ok{^c}
raw:=jn(c.lines,"\r\n")
?|c.lines|>0{raw+="\r\n"}
# Split headers/body on the first blank line.
headers:=raw
body:=""
at:=kpop_find(raw,"\r\n\r\n")
?at>=0{
headers:=raw[0:at+2]
body:=raw[at+4:|raw|]
}
size:=|raw|
nums:=kpop_nums(c.reply)
?|nums|>0{size:=nums[0]}
c.msgs:=[KPopMsg{n,size,"",headers,body,raw}]
^c
}
$kpopretr(c:KPop,n:i):KPop{^kpop_fetch(c,"RETR "+ts(n),n)}
$kpoptop(c:KPop,n:i,lines:i):KPop{
?!c.ok{^c}
?lines<0{^kpop_fail(c,"invalid line count")}
^kpop_fetch(c,"TOP "+ts(n)+" "+ts(lines),n)
}
$kpopdele(c:KPop,n:i):KPop{
?!c.ok{^c}
?n<1{^kpop_fail(c,"invalid message number")}
^kpop_simple(c,"DELE "+ts(n))
}
$kpopnoop(c:KPop):KPop{
?!c.ok{^c}
^kpop_simple(c,"NOOP")
}
$kpoprset(c:KPop):KPop{
?!c.ok{^c}
^kpop_simple(c,"RSET")
}
$kpopdisconnect(c:KPop):KPop{
?c.fd>=0{?c.tls{tlsclose(c.fd)}:{tcpclose(c.fd)}}
c.fd:=-1
^c
}
$kpopquit(c:KPop):KPop{
?c.fd>=0&&c.ok{
c2:=kpop_simple(c,"QUIT")
?c2.ok{c=c2}
}
^kpopdisconnect(c)
}
