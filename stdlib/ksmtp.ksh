# ksmtp.ksh — SMTP client in pure KSHANA over TCP/TLS (v8.59.0).
# Import:  &"stdlib/ksmtp.ksh"        (path relative to your file)
# Transport is the TCP builtins (tcpconnect/tcpsend/tcprecvt) plus
# TLS (tlsconnect/tlsconnecti for implicit TLS, tlsstart/tlsstarti
# for the STARTTLS upgrade); the protocol itself — multiline reply
# parsing, EHLO extension discovery, AUTH LOGIN/PLAIN, dot-stuffing
# — is KSHANA. Error-as-value throughout: failures come back as
# KSmtp{ok=false, err="...", code=<smtp code or 0>}, never thrown.
#
# Sessions are values: every operation takes a KSmtp and returns
# the updated KSmtp, so always rebind:  c:=ksmmail(c,"a@b.c")
#
# API:
#   ksmconnect(host,port,helo,timeout_ms):KSmtp
#       plain TCP + greeting + EHLO (HELO fallback on 5xx).
#       timeout_ms <= 0 means 10000, per reply.
#   ksmconnecttls(host,port,helo,timeout_ms,verify:b):KSmtp
#       implicit TLS (usually port 465); verify=false is the
#       explicit insecure opt-out (self-signed dev servers).
#   ksmstarttls(c,verify:b):KSmtp
#       STARTTLS upgrade (usually port 587): requires the server
#       to advertise STARTTLS, discards pre-TLS extensions and
#       re-runs EHLO inside TLS, per RFC 3207.
#   ksmauthplain(c,user,pass):KSmtp / ksmauthlogin(c,user,pass)
#       AUTH PLAIN (initial response) / AUTH LOGIN challenge flow.
#       Credentials are base64, not encryption: use TLS.
#   ksmmail(c,from):KSmtp      MAIL FROM (from "" = <> bounce)
#   ksmrcpt(c,to):KSmtp        RCPT TO (250/251 ok; call per rcpt)
#   ksmdata(c,msg):KSmtp       DATA + dot-stuffed msg + terminator
#   ksmnoop(c) / ksmrset(c):KSmtp
#   ksmquit(c):KSmtp           QUIT + close (best effort)
#   ksmclose(c):KSmtp          close without QUIT
#   c.hasext("STARTTLS"):b     EHLO extension advertised?
#   c.hasauth("PLAIN"):b       AUTH mechanism advertised?
#   ksmsend(host,port,helo,from,rcpts:as,msg,timeout_ms):KSmtp
#       one-shot plain send; c.accepted / c.rejected list the
#       per-recipient outcome, ok=false if none accepted.
#   ksmsend2(host,port,helo,from,rcpts,msg,timeout_ms,mode,user,pass)
#       mode: "plain" | "starttls" | "starttls-i" | "tls" | "tls-i"
#       ("-i" = insecure cert opt-out). user "" skips AUTH; else
#       PLAIN is preferred, LOGIN when only LOGIN is advertised.
#   ksmmsg(from,to,subject,body):s
#       build a minimal RFC 5322 message (From/To/Subject + body);
#       "" if any header value carries CR/LF (injection guard).
#   ksmparse(text:s):KSmtpReply   pure multiline reply parser
#   ksmdotstuff(msg:s):s          pure CRLF-normalize + dot-stuff
#   ksmb64(s:s):s                 pure base64 with padding
#   ksmaddr_ok(a:s):b             envelope address sanity check
#
# KSmtp{ok,err,code,reply,fd,tls,host,helo,timeout,buf,exts,auths,
# greeting,accepted,rejected}: code/reply describe the last server
# reply, exts/auths come from EHLO, greeting is the 220 text.
# Limits: no PIPELINING/CHUNKING/BINARYMIME, no AUTH CRAM-MD5/
# XOAUTH2, message cap 10 MB, reply cap 64 KB / 100 lines, TCP
# connect uses the OS timeout (no caller connect timeout).
%KSmtpReply{code:i,lines:as,text:s}
%KSmtp{ok:b,err:s,code:i,reply:s,fd:i,tls:b,host:s,helo:s,timeout:i,buf:s,exts:as,auths:as,greeting:s,accepted:as,rejected:as,lines:as}

$ksm_fail(c:KSmtp,msg:s):KSmtp{c.ok:=false;c.err:=msg;^c}
$ksm_ok(c:KSmtp,r:KSmtpReply):KSmtp{
c.ok:=true;c.err:="";c.code:=r.code;c.reply:=r.text;^c
}
$KSmtp.hasext(name:s):b{
@e:self.exts{?e==up(name){^true}}
^false
}
$KSmtp.hasauth(mech:s):b{
@e:self.auths{?e==up(mech){^true}}
^false
}
# ---- pure helpers ----
$ksm_bytes(s:s):ai{
out:ai:=[]
@i:0..|s|-1{out<<ord(s,i)}
^out
}
$ksm_b64(b:ai):s{
tab:="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
out:=""
i:=0
~i<|b|{
v:=b[i]*65536
?i+1<|b|{v+=b[i+1]*256}
?i+2<|b|{v+=b[i+2]}
out+=tab[v/262144%64]+tab[v/4096%64]
?i+1<|b|{out+=tab[v/64%64]}:{out+="="}
?i+2<|b|{out+=tab[v%64]}:{out+="="}
i+=3
}
^out
}
$ksmb64(s:s):s{^ksm_b64(ksm_bytes(s))}
$ksm_find(s:s,sub:s):i{
?|sub|==0{^0}
@i:0..|s|-|sub|{?s[i:i+|sub|]==sub{^i}}
^-1
}
$ksmaddr_ok(a:s):b{
?|a|==0{^true}
?|a|>254{^false}
at:=-1
@i:0..|a|-1{
ch:=a[i]
?ord(a,i)<=32||ord(a,i)==127||ch=="<"||ch==">"||ch=="\""||ch=="\\"||ch=="("||ch==")"||ch==","||ch==";"||ch==":"{^false}
?ch=="@"{?at>=0{^false};at:=i}
}
?at<=0||at>=|a|-1{^false}
^a[0]!="."&&a[|a|-1]!="."
}
$ksm_hdr_ok(s:s):b{
@i:0..|s|-1{?ord(s,i)==10||ord(s,i)==13{^false}}
^true
}
$ksmmsg(from:s,to:s,subject:s,body:s):s{
?!ksm_hdr_ok(from)||!ksm_hdr_ok(to)||!ksm_hdr_ok(subject){^""}
out:="From: "+from+"\r\nTo: "+to+"\r\nSubject: "+subject+"\r\n"
out+="MIME-Version: 1.0\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n"
^out+body
}
$ksmdotstuff(msg:s):s{
# Normalize every line ending to CRLF, stuff a leading dot on any
# line that starts with one, and end with exactly one CRLF. The
# terminating "." line itself is added by ksmdata.
norm:=rep(rep(msg,"\r\n","\n"),"\r","\n")
lines:=sp(norm,"\n")
?|lines|>0&&lines[|lines|-1]==""{lines:=lines[0:|lines|-1]}
out:=""
@ln:lines{
?|ln|>0&&ln[0]=="."{out+="."}
out+=ln+"\r\n"
}
^out
}
$ksmparse(text:s):KSmtpReply{
# Parse one (possibly multiline) reply: "250-..." continuation
# lines, final "250 ..." or bare "250". code 0 = malformed.
lines:as:=[]
norm:=rep(text,"\r\n","\n")
code:=0
@raw:sp(norm,"\n"){
?|raw|==0{~~}
?|raw|<3||!dig(raw[0])||!dig(raw[1])||!dig(raw[2]){^KSmtpReply{0,[],text}}
n:=ti(raw[0:3])
?code==0{code:=n}:?n!=code{^KSmtpReply{0,[],text}}
?|raw|==3{lines<<""}:?raw[3]=="-"||raw[3]==" "{lines<<raw[4:|raw|]}:{^KSmtpReply{0,[],text}}
}
?|lines|==0{^KSmtpReply{0,[],text}}
^KSmtpReply{code,lines,lines[|lines|-1]}
}
# ---- transport ----
$ksm_send(c:KSmtp,data:s):KSmtp{
?c.fd<0{^ksm_fail(c,"not connected")}
n:=0
?c.tls{n:=tlssend(c.fd,data)}:{n:=tcpsend(c.fd,data)}
?n<|data|{
e:=""
?c.tls{e:=tlserr()}:{e:=tcperr()}
^ksm_fail(c,"send failed: "+e)
}
^c
}
$ksm_line(c:KSmtp,deadline:f):KSmtp{
# Pull one CRLF/LF-terminated line into c.reply (raw, no ending);
# c.code=-1 marks transport failure, err says why.
~true{
at:=ksm_find(c.buf,"\n")
?at>=0{
ln:=c.buf[0:at]
c.buf:=c.buf[at+1:|c.buf|]
?|ln|>0&&ln[|ln|-1]=="\r"{ln:=ln[0:|ln|-1]}
c.reply:=ln;c.code:=0;c.ok:=true;c.err:=""
^c
}
?|c.buf|>8192{c.code:=-1;^ksm_fail(c,"reply line too long")}
left:=ti((deadline-clock())*1000.0)
?left<=0{c.code:=-1;^ksm_fail(c,"timeout waiting for SMTP reply")}
chunk:=""
?c.tls{chunk:=tlsrecvt(c.fd,4096,left)}:{chunk:=tcprecvt(c.fd,4096,left)}
?|chunk|==0{
e:=""
?c.tls{e:=tlserr()}:{e:=tcperr()}
c.code:=-1
?e=="timeout"{^ksm_fail(c,"timeout waiting for SMTP reply")}
^ksm_fail(c,"connection closed by server")
}
c.buf+=chunk
}
^c
}
$ksm_reply(c:KSmtp):KSmtp{
# Read a full (possibly multiline) reply into c.code/c.reply and
# stash the parsed lines in c.lines (EHLO extension discovery).
deadline:=clock()+tf(c.timeout)/1000.0
raw:=""
count:=0
~true{
c=ksm_line(c,deadline)
?c.code<0{^c}
ln:=c.reply
count+=1
?count>100{^ksm_fail(c,"reply has too many lines")}
?|raw|>65536{^ksm_fail(c,"reply too large")}
?|raw|>0{raw+="\n"}
raw+=ln
?|ln|>=3&&dig(ln[0])&&dig(ln[1])&&dig(ln[2]){
?|ln|==3||ln[3]==" "{!!}
?ln[3]!="-"{^ksm_fail(c,"malformed SMTP reply: "+ln)}
}:{^ksm_fail(c,"malformed SMTP reply: "+ln)}
}
r:=ksmparse(raw)
?r.code==0{^ksm_fail(c,"malformed SMTP reply: "+raw)}
c=ksm_ok(c,r)
c.lines:=r.lines
^c
}
$ksm_cmd(c:KSmtp,line:s):KSmtp{
c=ksm_send(c,line+"\r\n")
?!c.ok{^c}
^ksm_reply(c)
}
$ksm_expect(c:KSmtp,want:i,what:s):KSmtp{
?!c.ok{^c}
?c.code!=want{^ksm_fail(c,what+" rejected: "+ts(c.code)+" "+c.reply)}
^c
}
$ksm_ehlo(c:KSmtp):KSmtp{
c=ksm_cmd(c,"EHLO "+c.helo)
?!c.ok{^c}
?c.code>=500&&c.code<600{
# Old server: HELO, no extensions.
c.exts:=[]
c.auths:=[]
c=ksm_cmd(c,"HELO "+c.helo)
^ksm_expect(c,250,"HELO")
}
c=ksm_expect(c,250,"EHLO")
?!c.ok{^c}
extlines:=c.lines
c.exts:=[]
c.auths:=[]
@i:1..|extlines|-1{
parts:=sp(up(extlines[i])," ")
?|parts|>0&&|parts[0]|>0{
c.exts<<parts[0]
?parts[0]=="AUTH"{
@j:1..|parts|-1{?|parts[j]|>0{c.auths<<parts[j]}}
}
}
}
^c
}
$ksm_open(host:s,port:i,helo:s,timeout_ms:i,mode:s):KSmtp{
c:KSmtp:=KSmtp{false,"",0,"",-1,false,host,helo,timeout_ms,"",[],[],"",[],[],[]}
?c.timeout<=0{c.timeout:=10000}
?|host|==0||has(host," ")||!ksm_hdr_ok(host){^ksm_fail(c,"invalid host")}
?port<1||port>65535{^ksm_fail(c,"invalid port")}
?!ksm_hdr_ok(helo)|||helo|==0||has(helo," "){^ksm_fail(c,"invalid helo name")}
?mode=="tls"||mode=="tls-i"{
?mode=="tls"{c.fd:=tlsconnect(host,port)}:{c.fd:=tlsconnecti(host,port)}
?c.fd<0{^ksm_fail(c,"TLS connect failed: "+tlserr())}
c.tls:=true
}:{
c.fd:=tcpconnect(host,port)
?c.fd<0{^ksm_fail(c,"connect failed: "+tcperr())}
}
c.ok:=true
c=ksm_reply(c)
?c.ok&&c.code!=220{c=ksm_fail(c,"bad greeting: "+ts(c.code)+" "+c.reply)}
?!c.ok{
?c.tls{tlsclose(c.fd)}:{tcpclose(c.fd)}
c.fd:=-1
^c
}
c.greeting:=c.reply
^ksm_ehlo(c)
}
$ksmconnect(host:s,port:i,helo:s,timeout_ms:i):KSmtp{
^ksm_open(host,port,helo,timeout_ms,"plain")
}
$ksmconnecttls(host:s,port:i,helo:s,timeout_ms:i,verify:b):KSmtp{
?verify{^ksm_open(host,port,helo,timeout_ms,"tls")}
^ksm_open(host,port,helo,timeout_ms,"tls-i")
}
$ksmstarttls(c:KSmtp,verify:b):KSmtp{
?!c.ok{^c}
?c.tls{^ksm_fail(c,"already TLS")}
?!c.hasext("STARTTLS"){^ksm_fail(c,"server does not advertise STARTTLS")}
c=ksm_cmd(c,"STARTTLS")
c=ksm_expect(c,220,"STARTTLS")
?!c.ok{^c}
?|c.buf|>0{
# Plaintext pipelined past the 220: RFC 3207 says discard prior
# state; buffered plaintext here is a protocol violation.
tcpclose(c.fd);c.fd:=-1
^ksm_fail(c,"unexpected plaintext after STARTTLS 220")
}
h:=-1
?verify{h:=tlsstart(c.fd,c.host)}:{h:=tlsstarti(c.fd,c.host)}
?h<0{c.fd:=-1;^ksm_fail(c,"STARTTLS handshake failed: "+tlserr())}
c.fd:=h
c.tls:=true
c.exts:=[]
c.auths:=[]
^ksm_ehlo(c)
}
$ksmauthplain(c:KSmtp,user:s,pass:s):KSmtp{
?!c.ok{^c}
cred:ai:=[0]
@b:ksm_bytes(user){cred<<b}
cred<<0
@b:ksm_bytes(pass){cred<<b}
c=ksm_cmd(c,"AUTH PLAIN "+ksm_b64(cred))
?c.ok&&c.code==334{c=ksm_cmd(c,ksm_b64(cred))}
^ksm_expect(c,235,"AUTH PLAIN")
}
$ksmauthlogin(c:KSmtp,user:s,pass:s):KSmtp{
?!c.ok{^c}
c=ksm_cmd(c,"AUTH LOGIN")
c=ksm_expect(c,334,"AUTH LOGIN")
?!c.ok{^c}
c=ksm_cmd(c,ksmb64(user))
c=ksm_expect(c,334,"AUTH LOGIN user")
?!c.ok{^c}
c=ksm_cmd(c,ksmb64(pass))
^ksm_expect(c,235,"AUTH LOGIN pass")
}
$ksmmail(c:KSmtp,from:s):KSmtp{
?!c.ok{^c}
?!ksmaddr_ok(from){^ksm_fail(c,"invalid from address")}
c=ksm_cmd(c,"MAIL FROM:<"+from+">")
^ksm_expect(c,250,"MAIL FROM")
}
$ksmrcpt(c:KSmtp,to:s):KSmtp{
?!c.ok{^c}
?!ksmaddr_ok(to)|||to|==0{^ksm_fail(c,"invalid recipient address")}
c=ksm_cmd(c,"RCPT TO:<"+to+">")
?c.ok&&(c.code==250||c.code==251){c.ok:=true;c.err:="";^c}
?c.ok{^ksm_fail(c,"RCPT TO rejected: "+ts(c.code)+" "+c.reply)}
^c
}
$ksmdata(c:KSmtp,msg:s):KSmtp{
?!c.ok{^c}
?|msg|>10485760{^ksm_fail(c,"message over 10 MB cap")}
c=ksm_cmd(c,"DATA")
c=ksm_expect(c,354,"DATA")
?!c.ok{^c}
c=ksm_send(c,ksmdotstuff(msg)+".\r\n")
?!c.ok{^c}
c=ksm_reply(c)
^ksm_expect(c,250,"message body")
}
$ksmnoop(c:KSmtp):KSmtp{
?!c.ok{^c}
c=ksm_cmd(c,"NOOP")
^ksm_expect(c,250,"NOOP")
}
$ksmrset(c:KSmtp):KSmtp{
?!c.ok{^c}
c=ksm_cmd(c,"RSET")
^ksm_expect(c,250,"RSET")
}
$ksmclose(c:KSmtp):KSmtp{
?c.fd>=0{?c.tls{tlsclose(c.fd)}:{tcpclose(c.fd)}}
c.fd:=-1
^c
}
$ksmquit(c:KSmtp):KSmtp{
?c.fd>=0&&c.ok{
c2:=ksm_cmd(c,"QUIT")
?c2.ok{c=c2}
}
^ksmclose(c)
}
$ksmsend2(host:s,port:i,helo:s,from:s,rcpts:as,msg:s,timeout_ms:i,mode:s,user:s,pass:s):KSmtp{
c:KSmtp:=KSmtp{false,"",0,"",-1,false,host,helo,timeout_ms,"",[],[],"",[],[],[]}
?mode=="plain"{c=ksmconnect(host,port,helo,timeout_ms)}
:?mode=="starttls"||mode=="starttls-i"{
c=ksmconnect(host,port,helo,timeout_ms)
?c.ok{c=ksmstarttls(c,mode=="starttls")}
}
:?mode=="tls"||mode=="tls-i"{c=ksmconnecttls(host,port,helo,timeout_ms,mode=="tls")}
:{^ksm_fail(c,"unknown mode: "+mode)}
?!c.ok{^ksmclose(c)}
?|user|>0{
?c.hasauth("PLAIN")||!c.hasauth("LOGIN"){c=ksmauthplain(c,user,pass)}:{c=ksmauthlogin(c,user,pass)}
?!c.ok{^ksmclose(c)}
}
c=ksmmail(c,from)
?!c.ok{^ksmclose(c)}
@to:rcpts{
c2:=ksmrcpt(c,to)
?c2.ok{c=c2;c.accepted<<to}:{c.rejected<<to;c.code:=c2.code;c.reply:=c2.reply}
}
?|c.accepted|==0{
c=ksm_fail(c,"no recipient accepted")
^ksmclose(c)
}
c=ksmdata(c,msg)
?!c.ok{^ksmclose(c)}
sent_code:=c.code
sent_reply:=c.reply
c=ksmquit(c)
c.code:=sent_code
c.reply:=sent_reply
^c
}
$ksmsend(host:s,port:i,helo:s,from:s,rcpts:as,msg:s,timeout_ms:i):KSmtp{
^ksmsend2(host,port,helo,from,rcpts,msg,timeout_ms,"plain","","")
}
