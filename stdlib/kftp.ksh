# kftp.ksh — FTP client in pure KSHANA over TCP/TLS (v8.62.0).
# Import:  &"stdlib/kftp.ksh"        (path relative to your file)
# Transport is the TCP builtins (tcpconnect/tcpsend/tcprecvt,
# tcpsendb/tcprecvbt for binary data) plus TLS (tlsconnect/
# tlsconnecti for implicit FTPS, tlsstart/tlsstarti for the
# explicit AUTH TLS upgrade); the protocol itself — multiline
# reply codes, FEAT discovery, EPSV/PASV parsing, LIST/MLSD
# entry parsing — is KSHANA. Error-as-value throughout:
# failures come back as KFtp{ok=false, err="...", code=530}.
#
# Sessions are values: every operation takes a KFtp and returns
# the updated KFtp, so always rebind:  c:=kftplist(c,"")
#
# API:
#   kftpconnect(host,port,timeout_ms):KFtp
#       plain TCP + greeting + FEAT discovery (a 5xx FEAT is
#       tolerated: feats stays empty). timeout_ms <= 0 means
#       10000, per command (per chunk on data reads).
#   kftpconnecttls(host,port,timeout_ms,verify:b):KFtp
#       implicit FTPS (usually port 990); PBSZ 0 + PROT P are
#       negotiated so the data channel is TLS too, and a server
#       rejecting them fails the connect (no silent clear data).
#       verify=false is the explicit insecure opt-out.
#   kftpauthtls(c,verify:b):KFtp
#       explicit FTPS (usually port 21): requires the server to
#       advertise AUTH TLS in FEAT, upgrades via tlsstart, then
#       PBSZ 0 + PROT P and a fresh FEAT inside TLS.
#   kftpfeat(c):KFtp           refresh c.feats
#   kftpuser(c,user) / kftppass(c,pass):KFtp
#   kftplogin(c,user,pass):KFtp   USER (+ PASS on 331; a direct
#       230 needs no PASS). Anonymous: user "anonymous".
#   kftptypei(c) / kftptypea(c):KFtp   binary / ASCII type
#   kftpcwd(c,path) / kftpcdup(c) / kftppwd(c):KFtp (c.pwd)
#   kftplist(c,path):KFtp      LIST, entries in c.entries
#   kftpmlsd(c,path):KFtp      MLSD (RFC 3659), same shape
#   kftpnlist(c,path):KFtp     NLST names in c.entries/c.lines
#   kftpretr(c,path):KFtp      download: c.bytes:ai is the exact
#       payload; c.data is a text view (NUL bytes cannot live
#       in a KSHANA string, so bytes is authoritative)
#   kftpstor(c,path,data:s) / kftpstorb(c,path,bytes:ai):KFtp
#   kftpdele(c,path) / kftprmd(c,path) / kftpmkd(c,path):KFtp
#   kftpsize(c,path):KFtp      c.size (213 reply)
#   kftpmdtm(c,path):KFtp      c.mtime YYYYMMDDHHMMSS (213)
#   kftpnoop(c):KFtp
#   kftpquit(c):KFtp           QUIT + close (best effort)
#   kftpdisconnect(c):KFtp     close without QUIT
#   c.hasfeat("MLST"):b        feature advertised?
#   kftpparsepasv(reply:s):i   pure: data port from a 227 reply
#   kftpparseepsv(reply:s):i   pure: data port from a 229 reply
#   kftpparselist(line:s):KFtpEntry   pure Unix LIST line
#   kftpparsemlsd(line:s):KFtpEntry   pure MLSD line
#
# KFtp{ok,err,code,reply,fd,tls,tlsverify,host,timeout,buf,
# feats,greeting,lines,entries,data,bytes,size,mtime,pwd}:
# code/reply describe the last control reply, lines holds its
# raw lines. Data connections always go to the control host
# (the PASV-advertised address is ignored: bounce protection),
# EPSV first with PASV fallback. Limits: passive mode only (no
# PORT/EPRT active mode), no REST/APPE, transfer cap 10 MB,
# data reads time out per chunk (tcprecvbt / tlsrecvbt,
# v8.63), TCP connect uses the OS timeout (no caller
# connect timeout).
%KFtpEntry{name:s,size:i,dir:b,mtime:s,raw:s}
%KFtp{ok:b,err:s,code:i,reply:s,fd:i,tls:b,tlsverify:b,host:s,timeout:i,buf:s,feats:as,greeting:s,lines:as,entries:aKFtpEntry,data:s,bytes:ai,size:i,mtime:s,pwd:s,scratch:s,datafd:i,datatls:b}

$kftp_fail(c:KFtp,msg:s):KFtp{c.ok:=false;c.err:=msg;^c}
$KFtp.hasfeat(name:s):b{
want:=up(name)
@e:self.feats{?e==want||kftp_find(e,want+" ")==0{^true}}
^false
}
# ---- pure helpers ----
$kftp_find(s:s,sub:s):i{
?|sub|==0{^0}
@i:0..|s|-|sub|{?s[i:i+|sub|]==sub{^i}}
^-1
}
$kftp_hdr_ok(s:s):b{
@i:0..|s|-1{?ord(s,i)==10||ord(s,i)==13{^false}}
^true
}
$kftp_nums(s:s):ai{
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
$kftp_paren(reply:s):s{
a:=kftp_find(reply,"(")
?|reply|==0||a<0{^""}
b:=kftp_find(reply[a:|reply|],")")
?b<0{^""}
^reply[a+1:a+b]
}
$kftpparsepasv(reply:s):i{
# 227 Entering Passive Mode (h1,h2,h3,h4,p1,p2) -> port.
nums:=kftp_nums(kftp_paren(reply))
?|nums|<6{^-1}
port:=nums[4]*256+nums[5]
?port<1||port>65535{^-1}
^port
}
$kftpparseepsv(reply:s):i{
# 229 Entering Extended Passive Mode (|||port|) -> port.
nums:=kftp_nums(kftp_paren(reply))
?|nums|<1{^-1}
port:=nums[|nums|-1]
?port<1||port>65535{^-1}
^port
}
$kftpparselist(line:s):KFtpEntry{
# Unix: drwxr-xr-x 2 user group 4096 Jan 01 2020 name here
# Windows: 01-01-20  10:00AM <DIR>          name here
e:=KFtpEntry{"",0,false,"",line}
?|line|==0{^e}
?has(line,"<DIR>"){
e.dir:=true
at:=kftp_find(line,"<DIR>")
e.name:=tr(line[at+5:|line|])
e.mtime:=tr(line[0:at])
^e
}
# Scan fields; the name is everything after field 8.
fields:as:=[]
i:=0
~i<|line|&&|fields|<8{
~i<|line|&&line[i]==" "{i+=1}
?i>=|line|{^e}
j:=i
~j<|line|&&line[j]!=" "{j+=1}
fields<<line[i:j]
i:=j
}
?|fields|<8{^e}
~i<|line|&&line[i]==" "{i+=1}
e.name:=line[i:|line|]
e.dir:=fields[0][0]=="d"
e.size:=ti(fields[4])
e.mtime:=fields[5]+" "+fields[6]+" "+fields[7]
^e
}
$kftpparsemlsd(line:s):KFtpEntry{
# type=file;size=123;modify=20200101120000; name here
e:=KFtpEntry{"",0,false,"",line}
sp_at:=kftp_find(line," ")
?sp_at<0{^e}
e.name:=line[sp_at+1:|line|]
@fact:sp(line[0:sp_at],";"){
eq:=kftp_find(fact,"=")
?eq>0{
k:=kftp_lower(fact[0:eq])
v:=fact[eq+1:|fact|]
?k=="type"{e.dir:=v=="dir"||v=="cdir"||v=="pdir"}
?k=="size"{e.size:=ti(v)}
?k=="modify"{e.mtime:=v}
}
}
^e
}
$kftp_lower(s:s):s{
out:=""
@i:0..|s|-1{
o:=ord(s,i)
?o>=65&&o<=90{out+=chr(o+32)}:{out+=s[i]}
}
^out
}
$kftp_text(bytes:ai):s{
out:=""
@b:bytes{?b>0&&b<256{out+=chr(b)}}
^out
}
# ---- transport ----
$kftp_send(c:KFtp,data:s):KFtp{
?c.fd<0{^kftp_fail(c,"not connected")}
n:=0
?c.tls{n:=tlssend(c.fd,data)}:{n:=tcpsend(c.fd,data)}
?n<|data|{
e:=""
?c.tls{e:=tlserr()}:{e:=tcperr()}
^kftp_fail(c,"send failed: "+e)
}
^c
}
$kftp_fill(c:KFtp,deadline:f):KFtp{
left:=ti((deadline-clock())*1000.0)
?left<=0{^kftp_fail(c,"timeout waiting for FTP response")}
chunk:=""
?c.tls{chunk:=tlsrecvt(c.fd,8192,left)}:{chunk:=tcprecvt(c.fd,8192,left)}
?|chunk|==0{
e:=""
?c.tls{e:=tlserr()}:{e:=tcperr()}
?e=="timeout"{^kftp_fail(c,"timeout waiting for FTP response")}
^kftp_fail(c,"connection closed by server")
}
c.buf+=chunk
c.ok:=true;c.err:=""
^c
}
$kftp_line(c:KFtp,deadline:f):KFtp{
# One CRLF/LF-terminated line into c.scratch (no ending).
~true{
at:=kftp_find(c.buf,"\n")
?at>=0{
ln:=c.buf[0:at]
c.buf:=c.buf[at+1:|c.buf|]
?|ln|>0&&ln[|ln|-1]=="\r"{ln:=ln[0:|ln|-1]}
c.scratch:=ln;c.ok:=true;c.err:=""
^c
}
?|c.buf|>1048576{^kftp_fail(c,"response line too long")}
c=kftp_fill(c,deadline)
?!c.ok{^c}
}
^c
}
$kftp_reply(c:KFtp,deadline:f):KFtp{
# One (possibly multiline) reply: c.code/c.reply/c.lines.
# ok = code 1xx/2xx/3xx; 4xx/5xx fail with code+reply.
c=kftp_line(c,deadline)
?!c.ok{^c}
ln:=c.scratch
?|ln|<3||!dig(ln[0])||!dig(ln[1])||!dig(ln[2]){
^kftp_fail(c,"malformed FTP response: "+ln)
}
code:=ti(ln[0:3])
c.lines:=[ln]
?|ln|>3&&ln[3]=="-"{
# Multiline: until "<code> " (or bare "<code>").
done:=false
~!done{
c=kftp_line(c,deadline)
?!c.ok{^c}
ln=c.scratch
c.lines<<ln
?|c.lines|>10000{^kftp_fail(c,"reply has too many lines")}
?|ln|>=3&&ti(ln[0:3])==code&&(|ln|==3||ln[3]==" "){done:=true}
}
}
c.code:=code
?|ln|>4{c.reply:=ln[4:|ln|]}:{c.reply:=""}
?code>=100&&code<400{c.ok:=true;c.err:="";^c}
^kftp_fail(c,"server error "+ts(code)+": "+c.reply)
}
$kftp_cmd(c:KFtp,command:s):KFtp{
?!c.ok{^c}
c.lines:=[]
c.code:=0
c.reply:=""
c=kftp_send(c,command+"\r\n")
?!c.ok{^c}
deadline:=clock()+tf(c.timeout)/1000.0
c=kftp_reply(c,deadline)
?!c.ok&&c.code>=400{
# Verb only in the error: PASS carries a secret.
c.err:=sp(command," ")[0]+" rejected: "+ts(c.code)+" "+c.reply
}
^c
}
$kftpfeat(c:KFtp):KFtp{
?!c.ok{^c}
c=kftp_cmd(c,"FEAT")
?!c.ok{^c}
c.feats:=[]
@ln:c.lines{
# Feature lines are indented by one space (RFC 2389).
?|ln|>1&&ln[0]==" "{
f:=up(tr(ln))
?|f|>0{c.feats<<f}
}
}
^c
}
$kftp_prot(c:KFtp):KFtp{
# PBSZ 0 + PROT P: private (TLS) data channel, RFC 4217.
c=kftp_cmd(c,"PBSZ 0")
?!c.ok{^c}
^kftp_cmd(c,"PROT P")
}
$kftp_open(host:s,port:i,timeout_ms:i,mode:s):KFtp{
c:KFtp:=KFtp{false,"",0,"",-1,false,true,host,timeout_ms,"",[],"",[],[],"",[],0,"","","",-1,false}
?c.timeout<=0{c.timeout:=10000}
?|host|==0||has(host," ")||!kftp_hdr_ok(host){^kftp_fail(c,"invalid host")}
?port<1||port>65535{^kftp_fail(c,"invalid port")}
?mode=="tls"||mode=="tls-i"{
?mode=="tls"{c.fd:=tlsconnect(host,port);c.tlsverify:=true}:{c.fd:=tlsconnecti(host,port);c.tlsverify:=false}
?c.fd<0{^kftp_fail(c,"TLS connect failed: "+tlserr())}
c.tls:=true
}:{
c.fd:=tcpconnect(host,port)
?c.fd<0{^kftp_fail(c,"connect failed: "+tcperr())}
}
c.ok:=true
deadline:=clock()+tf(c.timeout)/1000.0
c=kftp_reply(c,deadline)
?c.ok{c.greeting:=c.reply}
?!c.ok{
?c.tls{tlsclose(c.fd)}:{tcpclose(c.fd)}
c.fd:=-1
^c
}
# FEAT is optional (RFC 2389): a 5xx leaves feats empty.
c2:=kftpfeat(c)
?c2.ok{c=c2}:{c.ok:=true;c.err:="";c.feats:=[]}
?c.tls{
c=kftp_prot(c)
?!c.ok{
tlsclose(c.fd);c.fd:=-1
^c
}
}
^c
}
$kftpconnect(host:s,port:i,timeout_ms:i):KFtp{
^kftp_open(host,port,timeout_ms,"plain")
}
$kftpconnecttls(host:s,port:i,timeout_ms:i,verify:b):KFtp{
?verify{^kftp_open(host,port,timeout_ms,"tls")}
^kftp_open(host,port,timeout_ms,"tls-i")
}
$kftpauthtls(c:KFtp,verify:b):KFtp{
?!c.ok{^c}
?c.tls{^kftp_fail(c,"already TLS")}
?!c.hasfeat("AUTH TLS"){^kftp_fail(c,"server does not advertise AUTH TLS")}
c=kftp_cmd(c,"AUTH TLS")
?!c.ok{^c}
?|c.buf|>0{
tcpclose(c.fd);c.fd:=-1
^kftp_fail(c,"unexpected plaintext after AUTH TLS reply")
}
h:=-1
?verify{h:=tlsstart(c.fd,c.host)}:{h:=tlsstarti(c.fd,c.host)}
?h<0{c.fd:=-1;^kftp_fail(c,"AUTH TLS handshake failed: "+tlserr())}
c.fd:=h
c.tls:=true
c.tlsverify:=verify
c.feats:=[]
c=kftp_prot(c)
?!c.ok{^c}
c2:=kftpfeat(c)
?c2.ok{^c2}
c.ok:=true;c.err:=""
^c
}
$kftpuser(c:KFtp,user:s):KFtp{
?!c.ok{^c}
?|user|==0||!kftp_hdr_ok(user){^kftp_fail(c,"invalid user")}
^kftp_cmd(c,"USER "+user)
}
$kftppass(c:KFtp,pass:s):KFtp{
?!c.ok{^c}
?!kftp_hdr_ok(pass){^kftp_fail(c,"invalid password")}
^kftp_cmd(c,"PASS "+pass)
}
$kftplogin(c:KFtp,user:s,pass:s):KFtp{
c=kftpuser(c,user)
?!c.ok{^c}
?c.code==230{^c}
^kftppass(c,pass)
}
$kftp_path_ok(path:s):b{^kftp_hdr_ok(path)}
$kftp_simple_path(c:KFtp,verb:s,path:s):KFtp{
?!c.ok{^c}
?!kftp_path_ok(path){^kftp_fail(c,"invalid path")}
?|path|==0{^kftp_cmd(c,verb)}
^kftp_cmd(c,verb+" "+path)
}
$kftptypei(c:KFtp):KFtp{?!c.ok{^c}^kftp_cmd(c,"TYPE I")}
$kftptypea(c:KFtp):KFtp{?!c.ok{^c}^kftp_cmd(c,"TYPE A")}
$kftpcwd(c:KFtp,path:s):KFtp{^kftp_simple_path(c,"CWD",path)}
$kftpcdup(c:KFtp):KFtp{?!c.ok{^c}^kftp_cmd(c,"CDUP")}
$kftpdele(c:KFtp,path:s):KFtp{^kftp_simple_path(c,"DELE",path)}
$kftprmd(c:KFtp,path:s):KFtp{^kftp_simple_path(c,"RMD",path)}
$kftpmkd(c:KFtp,path:s):KFtp{^kftp_simple_path(c,"MKD",path)}
$kftpnoop(c:KFtp):KFtp{?!c.ok{^c}^kftp_cmd(c,"NOOP")}
$kftp_quoted(reply:s):s{
# 257 "/path" ... with "" as an escaped quote.
a:=kftp_find(reply,"\"")
?a<0{^""}
out:=""
i:=a+1
~i<|reply|{
?reply[i]=="\""{
?i+1<|reply|&&reply[i+1]=="\""{out+="\"";i+=2}:{^out}
}:{out+=reply[i];i+=1}
}
^out
}
$kftppwd(c:KFtp):KFtp{
?!c.ok{^c}
c=kftp_cmd(c,"PWD")
?!c.ok{^c}
c.pwd:=kftp_quoted(c.reply)
^c
}
$kftpsize(c:KFtp,path:s):KFtp{
c=kftp_simple_path(c,"SIZE",path)
?!c.ok{^c}
nums:=kftp_nums(c.reply)
?|nums|<1{^kftp_fail(c,"malformed SIZE reply: "+c.reply)}
c.size:=nums[0]
^c
}
$kftpmdtm(c:KFtp,path:s):KFtp{
c=kftp_simple_path(c,"MDTM",path)
?!c.ok{^c}
c.mtime:=tr(c.reply)
^c
}
# ---- data channel ----
$kftp_data_connect(c:KFtp,port:i):KFtp{
# Plain TCP first even for FTPS: the TLS handshake on the data
# channel starts after the transfer command's 1xx reply (via
# tlsstart in kftp_transfer), which is how servers expect it;
# a full tlsconnect here would deadlock against a server that
# only accepts the data connection once the command arrives.
c.datatls:=false
c.datafd:=tcpconnect(c.host,port)
?c.datafd<0{^kftp_fail(c,"data connect failed: "+tcperr())}
^c
}
$kftp_data_open(c:KFtp):KFtp{
# EPSV first (works for IPv6 too), PASV fallback.
c.datafd:=-1
?c.hasfeat("EPSV"){
c2:=kftp_cmd(c,"EPSV")
?c2.ok{
port:=kftpparseepsv(c2.reply)
?port>0{^kftp_data_connect(c2,port)}
c=c2
}:{c.ok:=true;c.err:=""}
}
c=kftp_cmd(c,"PASV")
?!c.ok{^c}
port2:=kftpparsepasv(c.reply)
?port2<1{^kftp_fail(c,"malformed PASV reply: "+c.reply)}
^kftp_data_connect(c,port2)
}
$kftp_data_close(c:KFtp):KFtp{
?c.datafd>=0{?c.datatls{tlsclose(c.datafd)}:{tcpclose(c.datafd)}}
c.datatls:=false
c.datafd:=-1
^c
}
$kftp_transfer(c:KFtp,command:s,mode:s,payload:ai):KFtp{
# mode "read": payload ignored, c.bytes/c.data filled.
# mode "write": payload sent, then EOF, then final reply.
c=kftp_data_open(c)
?!c.ok{^c}
c=kftp_send(c,command+"\r\n")
?!c.ok{^kftp_data_close(c)}
deadline:=clock()+tf(c.timeout)/1000.0
c=kftp_reply(c,deadline)
?!c.ok{
verb:=sp(command," ")[0]
c.err:=verb+" rejected: "+ts(c.code)+" "+c.reply
^kftp_data_close(c)
}
?c.code>=200{
# Server finished without a preliminary reply (empty file
# on some servers): still drain/skip the data channel.
?mode=="read"{c.bytes:=[];c.data:=""}
^kftp_data_close(c)
}
?c.tls{
h:=-1
?c.tlsverify{h:=tlsstart(c.datafd,c.host)}:{h:=tlsstarti(c.datafd,c.host)}
?h<0{c.datafd:=-1;^kftp_fail(c,"data TLS handshake failed: "+tlserr())}
c.datafd:=h
c.datatls:=true
}
?mode=="read"{
c.bytes:=[]
eof:=false
~!eof{
chunk:ai:=[]
?c.datatls{chunk:=tlsrecvbt(c.datafd,8192,c.timeout)}:{chunk:=tcprecvbt(c.datafd,8192,c.timeout)}
?|chunk|==0{
?(c.datatls&&tlserr()=="timeout")||(!c.datatls&&tcperr()=="timeout"){
c=kftp_data_close(c)
^kftp_fail(c,"timeout waiting for FTP data")
}
eof:=true
}:{
@b:chunk{c.bytes<<b}
?|c.bytes|>10485760{
c=kftp_data_close(c)
^kftp_fail(c,"transfer over 10 MB cap")
}
}
}
c.data:=kftp_text(c.bytes)
}:{
i:=0
~i<|payload|{
chunk2:ai:=[]
j:=i
~j<|payload|&&j<i+8192{chunk2<<payload[j];j+=1}
n:=0
?c.datatls{n:=tlssendb(c.datafd,chunk2)}:{n:=tcpsendb(c.datafd,chunk2)}
?n<|chunk2|{
e:=""
?c.datatls{e:=tlserr()}:{e:=tcperr()}
c=kftp_data_close(c)
^kftp_fail(c,"data send failed: "+e)
}
i:=j
}
}
c=kftp_data_close(c)
deadline2:=clock()+tf(c.timeout)/1000.0
c=kftp_reply(c,deadline2)
?!c.ok{
verb2:=sp(command," ")[0]
c.err:=verb2+" rejected: "+ts(c.code)+" "+c.reply
}
^c
}
$kftp_entries(c:KFtp,kind:s):KFtp{
norm:=rep(rep(c.data,"\r\n","\n"),"\r","\n")
c.lines:=[]
c.entries:=[]
@ln:sp(norm,"\n"){
?|ln|>0{
c.lines<<ln
?kind=="mlsd"{c.entries<<kftpparsemlsd(ln)}
?kind=="list"{c.entries<<kftpparselist(ln)}
?kind=="nlst"{c.entries<<KFtpEntry{ln,0,false,"",ln}}
}
}
^c
}
$kftplist(c:KFtp,path:s):KFtp{
?!c.ok{^c}
?!kftp_path_ok(path){^kftp_fail(c,"invalid path")}
cmd:="LIST"
?|path|>0{cmd+=" "+path}
c=kftp_transfer(c,cmd,"read",[])
?!c.ok{^c}
^kftp_entries(c,"list")
}
$kftpmlsd(c:KFtp,path:s):KFtp{
?!c.ok{^c}
?!kftp_path_ok(path){^kftp_fail(c,"invalid path")}
cmd:="MLSD"
?|path|>0{cmd+=" "+path}
c=kftp_transfer(c,cmd,"read",[])
?!c.ok{^c}
^kftp_entries(c,"mlsd")
}
$kftpnlist(c:KFtp,path:s):KFtp{
?!c.ok{^c}
?!kftp_path_ok(path){^kftp_fail(c,"invalid path")}
cmd:="NLST"
?|path|>0{cmd+=" "+path}
c=kftp_transfer(c,cmd,"read",[])
?!c.ok{^c}
^kftp_entries(c,"nlst")
}
$kftpretr(c:KFtp,path:s):KFtp{
?!c.ok{^c}
?|path|==0||!kftp_path_ok(path){^kftp_fail(c,"invalid path")}
^kftp_transfer(c,"RETR "+path,"read",[])
}
$kftpstorb(c:KFtp,path:s,bytes:ai):KFtp{
?!c.ok{^c}
?|path|==0||!kftp_path_ok(path){^kftp_fail(c,"invalid path")}
@b:bytes{?b<0||b>255{^kftp_fail(c,"byte out of range 0..255")}}
^kftp_transfer(c,"STOR "+path,"write",bytes)
}
$kftpstor(c:KFtp,path:s,data:s):KFtp{
bytes:ai:=[]
@i:0..|data|-1{bytes<<ord(data,i)}
^kftpstorb(c,path,bytes)
}
$kftpdisconnect(c:KFtp):KFtp{
c=kftp_data_close(c)
?c.fd>=0{?c.tls{tlsclose(c.fd)}:{tcpclose(c.fd)}}
c.fd:=-1
^c
}
$kftpquit(c:KFtp):KFtp{
?c.fd>=0&&c.ok{
c2:=kftp_cmd(c,"QUIT")
?c2.ok{c=c2}
}
^kftpdisconnect(c)
}
