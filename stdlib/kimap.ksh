# kimap.ksh — IMAP client in pure KSHANA over TCP/TLS (v8.60.0).
# Import:  &"stdlib/kimap.ksh"        (path relative to your file)
# Transport is the TCP builtins (tcpconnect/tcpsend/tcprecvt) plus
# TLS (tlsconnect/tlsconnecti for implicit TLS, tlsstart/tlsstarti
# for the STARTTLS upgrade); the protocol itself — tagged command
# responses, untagged data, literal ({n}) parsing, capability
# discovery — is KSHANA. Error-as-value throughout: failures come
# back as KImap{ok=false, err="...", status="NO"/"BAD"/""}.
#
# Sessions are values: every operation takes a KImap and returns
# the updated KImap, so always rebind:  c:=kimselect(c,"INBOX")
#
# API:
#   kimconnect(host,port,timeout_ms):KImap
#       plain TCP + greeting (caps from greeting if advertised,
#       else CAPABILITY is issued). timeout_ms <= 0 means 10000,
#       per command.
#   kimconnecttls(host,port,timeout_ms,verify:b):KImap
#       implicit TLS (usually port 993); verify=false is the
#       explicit insecure opt-out (self-signed dev servers).
#   kimstarttls(c,verify:b):KImap
#       STARTTLS upgrade (usually port 143): requires the server
#       to advertise STARTTLS, discards pre-TLS capabilities and
#       re-runs CAPABILITY inside TLS, per RFC 3501 6.2.1.
#   kimcapability(c):KImap     refresh c.caps
#   kimlogin(c,user,pass):KImap   LOGIN with quoted credentials
#   kimselect(c,mailbox) / kimexamine(c,mailbox):KImap
#       fills exists/recent/uidvalidity/uidnext/unseen/flags/
#       readonly from the untagged + tagged responses.
#   kimsearch(c,criteria) / kimuidsearch(c,criteria):KImap
#       e.g. "UNSEEN", "FROM \"a@b.c\""; results in c.ids.
#   kimfetch(c,seqset,items) / kimuidfetch(c,seqset,items):KImap
#       e.g. kimfetch(c,"1:*","(UID FLAGS BODY[HEADER] BODY[TEXT])")
#       results in c.msgs (seq/uid/flags/headers/body/raw/size);
#       BODY[] / RFC822 fill body with the whole message,
#       BODY[HEADER...] fills headers, BODY[TEXT] fills body.
#   kimstore(c,seqset,mode,flags) / kimuidstore(...)
#       mode "+" adds, "-" removes, "" replaces; flags like
#       "\\Seen \\Flagged" (sent as +FLAGS.SILENT etc.).
#   kimexpunge(c):KImap        expunged sequence numbers in c.ids
#   kimlist(c,reference,pattern):KImap   mailbox names in c.folders
#   kimappend(c,mailbox,flags,msg):KImap APPEND with a literal
#   kimnoop(c) / kimclose(c):KImap
#   kimlogout(c):KImap         LOGOUT + close (best effort)
#   kimdisconnect(c):KImap     close without LOGOUT
#   c.hascap("STARTTLS"):b     capability advertised?
#   kimquote(s:s):s            IMAP quoted-string encoding
#   kimparsecaps(line:s):as    pure "* OK [CAPABILITY ...]" parser
#   kimparsesearch(line:s):ai  pure "* SEARCH 1 2 3" parser
#   kimseq_ok(s:s):b           sequence-set sanity check
#   kimheader(headers,name):s  header value lookup (unfolded)
#
# KImap{ok,err,status,reply,fd,tls,host,timeout,buf,tag,caps,
# greeting,mailbox,readonly,exists,recent,uidvalidity,uidnext,
# unseen,flags,ids,folders,msgs,lines}: status/reply describe the
# last tagged response, lines holds its untagged responses.
# Limits: no IDLE, no AUTHENTICATE (LOGIN only — use TLS), no
# COMPRESS/QRESYNC/CONDSTORE extensions, literal cap 10 MB,
# response cap 10000 untagged lines, TCP connect uses the OS
# timeout (no caller connect timeout).
%KImapMsg{seq:i,uid:i,flags:s,headers:s,body:s,raw:s,size:i}
%KImap{ok:b,err:s,status:s,reply:s,fd:i,tls:b,host:s,timeout:i,buf:s,tag:i,caps:as,greeting:s,mailbox:s,readonly:b,exists:i,recent:i,uidvalidity:i,uidnext:i,unseen:i,flags:s,ids:ai,folders:as,msgs:aKImapMsg,lines:as,lits:as,scratch:s}

$kim_fail(c:KImap,msg:s):KImap{c.ok:=false;c.err:=msg;^c}
$KImap.hascap(name:s):b{
@e:self.caps{?e==up(name){^true}}
^false
}
# ---- pure helpers ----
$kim_find(s:s,sub:s):i{
?|sub|==0{^0}
@i:0..|s|-|sub|{?s[i:i+|sub|]==sub{^i}}
^-1
}
$kim_hdr_ok(s:s):b{
@i:0..|s|-1{?ord(s,i)==10||ord(s,i)==13{^false}}
^true
}
$kimquote(s:s):s{
out:="\""
@i:0..|s|-1{
?ord(s,i)==10||ord(s,i)==13{^""}
?s[i]=="\""||s[i]=="\\"{out+="\\"}
out+=s[i]
}
^out+"\""
}
$kimparsecaps(line:s):as{
caps:as:=[]
u:=up(line)
at:=kim_find(u,"CAPABILITY")
?at<0{^caps}
rest:=line[at+10:|line|]
?|rest|>0&&rest[0]==" "{rest:=rest[1:|rest|]}
end:=kim_find(rest,"]")
?end>=0{rest:=rest[0:end]}
@p:sp(rest," "){?|p|>0{caps<<up(p)}}
^caps
}
$kimparsesearch(line:s):ai{
ids:ai:=[]
u:=up(line)
at:=kim_find(u,"SEARCH")
?at<0{^ids}
@p:sp(line[at+6:|line|]," "){
?|p|>0&&dig(p[0]){ids<<ti(p)}
}
^ids
}
$kimseq_ok(s:s):b{
?|s|==0{^false}
@i:0..|s|-1{
ch:=s[i]
?!dig(ch)&&ch!="*"&&ch!=":"&&ch!=","{^false}
}
^s[0]!=":"&&s[0]!=","&&s[|s|-1]!=":"&&s[|s|-1]!=","
}
$kim_lower(s:s):s{
out:=""
@i:0..|s|-1{
o:=ord(s,i)
?o>=65&&o<=90{out+=chr(o+32)}:{out+=s[i]}
}
^out
}
$kimheader(headers:s,name:s):s{
want:=kim_lower(name)+":"
norm:=rep(rep(headers,"\r\n","\n"),"\r","\n")
cur:=""
found:=""
@ln:sp(norm,"\n"){
?|ln|>0&&(ln[0]==" "||ln[0]=="\t"){
?|cur|>0{cur+=" "+ln[1:|ln|]}
}:{
?kim_find(kim_lower(cur),want)==0{found:=cur}
cur:=ln
}
}
?kim_find(kim_lower(cur),want)==0{found:=cur}
?|found|==0{^""}
v:=found[|want|:|found|]
~|v|>0&&v[0]==" "{v:=v[1:|v|]}
^v
}
$kim_num_after(line:s,key:s):i{
at:=kim_find(up(line),up(key))
?at<0{^-1}
i:=at+|key|
~i<|line|&&!dig(line[i]){i+=1}
?i>=|line|{^-1}
j:=i
~j<|line|&&dig(line[j]){j+=1}
^ti(line[i:j])
}
# ---- transport ----
$kim_send(c:KImap,data:s):KImap{
?c.fd<0{^kim_fail(c,"not connected")}
n:=0
?c.tls{n:=tlssend(c.fd,data)}:{n:=tcpsend(c.fd,data)}
?n<|data|{
e:=""
?c.tls{e:=tlserr()}:{e:=tcperr()}
^kim_fail(c,"send failed: "+e)
}
^c
}
$kim_fill(c:KImap,deadline:f):KImap{
# One recv into c.buf; ok=false + err on timeout/close.
left:=ti((deadline-clock())*1000.0)
?left<=0{^kim_fail(c,"timeout waiting for IMAP response")}
chunk:=""
?c.tls{chunk:=tlsrecvt(c.fd,8192,left)}:{chunk:=tcprecvt(c.fd,8192,left)}
?|chunk|==0{
e:=""
?c.tls{e:=tlserr()}:{e:=tcperr()}
?e=="timeout"{^kim_fail(c,"timeout waiting for IMAP response")}
^kim_fail(c,"connection closed by server")
}
c.buf+=chunk
c.ok:=true;c.err:=""
^c
}
$kim_line(c:KImap,deadline:f):KImap{
# One CRLF/LF-terminated line into c.scratch (no ending).
~true{
at:=kim_find(c.buf,"\n")
?at>=0{
ln:=c.buf[0:at]
c.buf:=c.buf[at+1:|c.buf|]
?|ln|>0&&ln[|ln|-1]=="\r"{ln:=ln[0:|ln|-1]}
c.scratch:=ln;c.ok:=true;c.err:=""
^c
}
?|c.buf|>16384{^kim_fail(c,"response line too long")}
c=kim_fill(c,deadline)
?!c.ok{^c}
}
^c
}
$kim_exact(c:KImap,n:i,deadline:f):KImap{
# Exactly n literal bytes into c.scratch.
~|c.buf|<n{
c=kim_fill(c,deadline)
?!c.ok{^c}
}
c.scratch:=c.buf[0:n]
c.buf:=c.buf[n:|c.buf|]
c.ok:=true;c.err:=""
^c
}
$kim_literal_len(line:s):i{
# Trailing {n} / {n+} at end of line -> n, else -1.
?|line|<3||line[|line|-1]!="}"{^-1}
i:=|line|-2
?line[i]=="+"{i-=1}
j:=i
~j>=0&&dig(line[j]){j-=1}
?j==i||j<0||line[j]!="{"{^-1}
^ti(line[j+1:i+1])
}
$kim_logical(c:KImap,deadline:f):KImap{
# One logical response line into c.scratch: literal contents are
# stashed in c.lits and replaced by a \x01<idx>\x02 placeholder so
# structure parsing never sees message bytes.
c=kim_line(c,deadline)
?!c.ok{^c}
out:=c.scratch
~true{
n:=kim_literal_len(out)
?n<0{!!}
?n>10485760{^kim_fail(c,"literal over 10 MB cap")}
# Strip the {n} marker itself from the logical line.
i:=|out|-2
?out[i]=="+"{i-=1}
~i>=0&&out[i]!="{"{i-=1}
out:=out[0:i]
c=kim_exact(c,n,deadline)
?!c.ok{^c}
c.lits<<c.scratch
out+=chr(1)+ts(|c.lits|-1)+chr(2)
c=kim_line(c,deadline)
?!c.ok{^c}
out+=c.scratch
?|out|>10485760{^kim_fail(c,"response too large")}
}
c.scratch:=out;c.ok:=true;c.err:=""
^c
}
$kim_tag(c:KImap):s{
n:=ts(c.tag)
~|n|<3{n:="0"+n}
^"a"+n
}
$kim_cmd(c:KImap,command:s):KImap{
# Send one tagged command, collect untagged lines into c.lines
# until the matching tagged OK/NO/BAD. Continuations (+) are
# surfaced via status="+" for APPEND; other callers treat as error.
?!c.ok{^c}
c.tag+=1
tag:=kim_tag(c)
c.lines:=[]
c.lits:=[]
c.status:=""
c.reply:=""
c=kim_send(c,tag+" "+command+"\r\n")
?!c.ok{^c}
deadline:=clock()+tf(c.timeout)/1000.0
~true{
c=kim_logical(c,deadline)
?!c.ok{^c}
ln:=c.scratch
?|ln|>=|tag|+1&&ln[0:|tag|]==tag&&ln[|tag|]==" "{
rest:=ln[|tag|+1:|ln|]
sp_at:=kim_find(rest," ")
?sp_at<0{c.status:=up(rest);c.reply:=""}:{
c.status:=up(rest[0:sp_at]);c.reply:=rest[sp_at+1:|rest|]
}
?c.status=="OK"{c.ok:=true;c.err:=""}:{
c=kim_fail(c,command+" rejected: "+c.status+" "+c.reply)
}
^c
}
?|ln|>0&&ln[0]=="+"{
c.status:="+";c.reply:=ln;c.ok:=true;c.err:=""
^c
}
?|ln|>0&&ln[0]=="*"{
c.lines<<ln
?|c.lines|>10000{^kim_fail(c,"too many untagged responses")}
?kim_find(up(ln),"* BYE")==0&&kim_find(up(command),"LOGOUT")<0{
^kim_fail(c,"server said BYE: "+ln)
}
}:{
^kim_fail(c,"malformed IMAP response: "+ln)
}
}
^c
}
$kim_expect_ok(c:KImap):KImap{
?c.ok&&c.status!="OK"{
^kim_fail(c,"unexpected continuation: "+c.reply)
}
^c
}
$kim_simple(c:KImap,command:s):KImap{
c=kim_cmd(c,command)
^kim_expect_ok(c)
}
$kim_apply_caps(c:KImap):KImap{
@ln:c.lines{
caps:=kimparsecaps(ln)
?|caps|>0{c.caps:=caps}
}
^c
}
$kimcapability(c:KImap):KImap{
?!c.ok{^c}
c=kim_simple(c,"CAPABILITY")
?!c.ok{^c}
^kim_apply_caps(c)
}
$kim_open(host:s,port:i,timeout_ms:i,mode:s):KImap{
c:KImap:=KImap{false,"","",  "",-1,false,host,timeout_ms,"",0,[],"",  "",false,0,0,0,0,0,"",[],[],[],[],[],""}
?c.timeout<=0{c.timeout:=10000}
?|host|==0||has(host," ")||!kim_hdr_ok(host){^kim_fail(c,"invalid host")}
?port<1||port>65535{^kim_fail(c,"invalid port")}
?mode=="tls"||mode=="tls-i"{
?mode=="tls"{c.fd:=tlsconnect(host,port)}:{c.fd:=tlsconnecti(host,port)}
?c.fd<0{^kim_fail(c,"TLS connect failed: "+tlserr())}
c.tls:=true
}:{
c.fd:=tcpconnect(host,port)
?c.fd<0{^kim_fail(c,"connect failed: "+tcperr())}
}
c.ok:=true
deadline:=clock()+tf(c.timeout)/1000.0
c.lits:=[]
c=kim_logical(c,deadline)
?c.ok{
ln:=c.scratch
u:=up(ln)
?kim_find(u,"* OK")==0||kim_find(u,"* PREAUTH")==0{
c.greeting:=ln
c.caps:=kimparsecaps(ln)
}:{
c=kim_fail(c,"bad greeting: "+ln)
}
}
?!c.ok{
?c.tls{tlsclose(c.fd)}:{tcpclose(c.fd)}
c.fd:=-1
^c
}
?|c.caps|==0{c=kimcapability(c)}
^c
}
$kimconnect(host:s,port:i,timeout_ms:i):KImap{
^kim_open(host,port,timeout_ms,"plain")
}
$kimconnecttls(host:s,port:i,timeout_ms:i,verify:b):KImap{
?verify{^kim_open(host,port,timeout_ms,"tls")}
^kim_open(host,port,timeout_ms,"tls-i")
}
$kimstarttls(c:KImap,verify:b):KImap{
?!c.ok{^c}
?c.tls{^kim_fail(c,"already TLS")}
?!c.hascap("STARTTLS"){^kim_fail(c,"server does not advertise STARTTLS")}
c=kim_simple(c,"STARTTLS")
?!c.ok{^c}
?|c.buf|>0{
tcpclose(c.fd);c.fd:=-1
^kim_fail(c,"unexpected plaintext after STARTTLS OK")
}
h:=-1
?verify{h:=tlsstart(c.fd,c.host)}:{h:=tlsstarti(c.fd,c.host)}
?h<0{c.fd:=-1;^kim_fail(c,"STARTTLS handshake failed: "+tlserr())}
c.fd:=h
c.tls:=true
c.caps:=[]
^kimcapability(c)
}
$kimlogin(c:KImap,user:s,pass:s):KImap{
?!c.ok{^c}
?|user|==0||!kim_hdr_ok(user)||!kim_hdr_ok(pass){
^kim_fail(c,"invalid credentials")
}
c=kim_simple(c,"LOGIN "+kimquote(user)+" "+kimquote(pass))
?!c.ok{^c}
# LOGIN OK may carry fresh capabilities.
caps:=kimparsecaps(c.reply)
?|caps|>0{c.caps:=caps}
^c
}
$kim_select(c:KImap,mailbox:s,examine:b):KImap{
?!c.ok{^c}
?|mailbox|==0||!kim_hdr_ok(mailbox){^kim_fail(c,"invalid mailbox")}
verb:="SELECT"
?examine{verb:="EXAMINE"}
c.exists:=0;c.recent:=0;c.unseen:=0;c.flags:=""
c=kim_simple(c,verb+" "+kimquote(mailbox))
?!c.ok{^c}
c.mailbox:=mailbox
c.readonly:=examine||has(up(c.reply),"READ-ONLY")
@ln:c.lines{
u:=up(ln)
?has(u," EXISTS"){c.exists:=kim_num_after(ln,"*")}
?has(u," RECENT"){c.recent:=kim_num_after(ln,"*")}
?has(u,"UIDVALIDITY"){c.uidvalidity:=kim_num_after(ln,"UIDVALIDITY")}
?has(u,"UIDNEXT"){c.uidnext:=kim_num_after(ln,"UIDNEXT")}
?has(u,"UNSEEN"){c.unseen:=kim_num_after(ln,"UNSEEN")}
?kim_find(u,"* FLAGS")==0{c.flags:=ln}
}
^c
}
$kimselect(c:KImap,mailbox:s):KImap{^kim_select(c,mailbox,false)}
$kimexamine(c:KImap,mailbox:s):KImap{^kim_select(c,mailbox,true)}
$kim_search(c:KImap,criteria:s,uid:b):KImap{
?!c.ok{^c}
?|criteria|==0||!kim_hdr_ok(criteria){^kim_fail(c,"invalid search criteria")}
verb:="SEARCH"
?uid{verb:="UID SEARCH"}
c=kim_simple(c,verb+" "+criteria)
?!c.ok{^c}
c.ids:=[]
@ln:c.lines{
?kim_find(up(ln),"* SEARCH")==0{c.ids:=kimparsesearch(ln)}
}
^c
}
$kimsearch(c:KImap,criteria:s):KImap{^kim_search(c,criteria,false)}
$kimuidsearch(c:KImap,criteria:s):KImap{^kim_search(c,criteria,true)}
$kim_lit_after(c:KImap,line:s,key:s):s{
# Literal placeholder following key in a logical FETCH line.
at:=kim_find(up(line),up(key))
?at<0{^""}
i:=at+|key|
~i<|line|&&ord(line,i)!=1{i+=1}
?i>=|line|{^""}
j:=i+1
~j<|line|&&dig(line[j]){j+=1}
?j==i+1{^""}
nidx:=ti(line[i+1:j])
?nidx<0||nidx>=|c.lits|{^""}
^c.lits[nidx]
}
$kim_fetch(c:KImap,seqset:s,items:s,uid:b):KImap{
?!c.ok{^c}
?!kimseq_ok(seqset){^kim_fail(c,"invalid sequence set")}
?|items|==0||!kim_hdr_ok(items){^kim_fail(c,"invalid fetch items")}
verb:="FETCH"
?uid{verb:="UID FETCH"}
c=kim_simple(c,verb+" "+seqset+" "+items)
?!c.ok{^c}
c.msgs:=[]
@ln:c.lines{
u:=up(ln)
?has(u," FETCH"){
seq:=kim_num_after(ln,"*")
muid:=kim_num_after(ln,"UID ")
?muid<0{muid:=0}
flags:=""
fat:=kim_find(u,"FLAGS (")
?fat>=0{
fend:=kim_find(ln[fat:|ln|],")")
?fend>=0{flags:=ln[fat+7:fat+fend]}
}
headers:=kim_lit_after(c,ln,"BODY[HEADER")
body:=kim_lit_after(c,ln,"BODY[TEXT]")
whole:=kim_lit_after(c,ln,"BODY[]")
?|whole|==0{whole:=kim_lit_after(c,ln,"RFC822 ")}
?|whole|>0{body:=whole}
size:=kim_num_after(ln,"RFC822.SIZE ")
?size<0{size:=|body|}
c.msgs<<KImapMsg{seq,muid,flags,headers,body,ln,size}
}
}
^c
}
$kimfetch(c:KImap,seqset:s,items:s):KImap{^kim_fetch(c,seqset,items,false)}
$kimuidfetch(c:KImap,seqset:s,items:s):KImap{^kim_fetch(c,seqset,items,true)}
$kim_flags_ok(flags:s):b{
?|flags|==0{^false}
@i:0..|flags|-1{
o:=ord(flags,i)
?!dig(flags[i])&&!(o>=65&&o<=90)&&!(o>=97&&o<=122)&&flags[i]!="\\"&&flags[i]!=" "&&flags[i]!="$"&&flags[i]!="-"&&flags[i]!="@"{^false}
}
^true
}
$kim_store(c:KImap,seqset:s,mode:s,flags:s,uid:b):KImap{
?!c.ok{^c}
?!kimseq_ok(seqset){^kim_fail(c,"invalid sequence set")}
?mode!=""&&mode!="+"&&mode!="-"{^kim_fail(c,"invalid store mode")}
?!kim_flags_ok(flags){^kim_fail(c,"invalid flags")}
verb:="STORE"
?uid{verb:="UID STORE"}
^kim_simple(c,verb+" "+seqset+" "+mode+"FLAGS.SILENT ("+flags+")")
}
$kimstore(c:KImap,seqset:s,mode:s,flags:s):KImap{
^kim_store(c,seqset,mode,flags,false)
}
$kimuidstore(c:KImap,seqset:s,mode:s,flags:s):KImap{
^kim_store(c,seqset,mode,flags,true)
}
$kimexpunge(c:KImap):KImap{
?!c.ok{^c}
c=kim_simple(c,"EXPUNGE")
?!c.ok{^c}
c.ids:=[]
@ln:c.lines{
?has(up(ln)," EXPUNGE"){c.ids<<kim_num_after(ln,"*")}
}
^c
}
$kimlist(c:KImap,reference:s,pattern:s):KImap{
?!c.ok{^c}
?!kim_hdr_ok(reference)||!kim_hdr_ok(pattern){
^kim_fail(c,"invalid list arguments")
}
c=kim_simple(c,"LIST "+kimquote(reference)+" "+kimquote(pattern))
?!c.ok{^c}
c.folders:=[]
@ln:c.lines{
?kim_find(up(ln),"* LIST")==0{
# Mailbox name is the last quoted string (or last atom).
last:=""
i:=0
~i<|ln|{
?ln[i]=="\""{
j:=i+1
name:=""
~j<|ln|&&ln[j]!="\""{
?ln[j]=="\\"&&j+1<|ln|{j+=1}
name+=ln[j];j+=1
}
last:=name;i:=j
}
i+=1
}
?|last|<=1{
# Unquoted mailbox atom after the delimiter token.
parts:=sp(ln," ")
?|parts|>0{last:=parts[|parts|-1]}
}
?|last|>0{c.folders<<last}
}
}
^c
}
$kimappend(c:KImap,mailbox:s,flags:s,msg:s):KImap{
?!c.ok{^c}
?|mailbox|==0||!kim_hdr_ok(mailbox){^kim_fail(c,"invalid mailbox")}
?|msg|>10485760{^kim_fail(c,"message over 10 MB cap")}
cmd:="APPEND "+kimquote(mailbox)
?|flags|>0{
?!kim_flags_ok(flags){^kim_fail(c,"invalid flags")}
cmd+=" ("+flags+")"
}
cmd+=" {"+ts(|msg|)+"}"
c=kim_cmd(c,cmd)
?!c.ok{^c}
?c.status!="+"{^kim_fail(c,"APPEND refused: "+c.status+" "+c.reply)}
# Continuation received: send the literal, then read the tagged
# completion by issuing the read half through a NOOP-shaped wait:
# reuse kim_cmd machinery manually.
c.tag:=c.tag
tag:=kim_tag(c)
c=kim_send(c,msg+"\r\n")
?!c.ok{^c}
deadline:=clock()+tf(c.timeout)/1000.0
~true{
c=kim_logical(c,deadline)
?!c.ok{^c}
ln:=c.scratch
?|ln|>=|tag|+1&&ln[0:|tag|]==tag&&ln[|tag|]==" "{
rest:=ln[|tag|+1:|ln|]
sp_at:=kim_find(rest," ")
?sp_at<0{c.status:=up(rest);c.reply:=""}:{
c.status:=up(rest[0:sp_at]);c.reply:=rest[sp_at+1:|rest|]
}
?c.status=="OK"{c.ok:=true;c.err:="";^c}
^kim_fail(c,"APPEND rejected: "+c.status+" "+c.reply)
}
?|ln|>0&&ln[0]=="*"{c.lines<<ln}:{^kim_fail(c,"malformed IMAP response: "+ln)}
}
^c
}
$kimnoop(c:KImap):KImap{
?!c.ok{^c}
^kim_simple(c,"NOOP")
}
$kimclose(c:KImap):KImap{
?!c.ok{^c}
^kim_simple(c,"CLOSE")
}
$kimdisconnect(c:KImap):KImap{
?c.fd>=0{?c.tls{tlsclose(c.fd)}:{tcpclose(c.fd)}}
c.fd:=-1
^c
}
$kimlogout(c:KImap):KImap{
?c.fd>=0&&c.ok{
c2:=kim_cmd(c,"LOGOUT")
?c2.ok{c=c2}
}
^kimdisconnect(c)
}
