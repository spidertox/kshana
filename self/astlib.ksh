# KSHANA self-hosting Stage 2: statement parser in KSHANA.
# Node-pool AST: parallel arrays, first-child/next-sibling links.
# Requires lexlib.ksh imported before this file.
nk:as:=[]
nv:as:=[]
naux:as:=[]
naux2:as:=[]
nl:ai:=[]
nc:ai:=[]
nkid:ai:=[]
nnext:ai:=[]
nlast:ai:=[]
nkidcount:ai:=[]
kcnode:i:=-1
kck:i:=0
kcchild:i:=-1
ptoks:aTok:=[]
ppos:i:=0
pfailed:b:=false
perrmsg:s:=""
perrline:i:=0
perrcol:i:=0
perrmsgs:as:=[]
perrlines:ai:=[]
perrcols:ai:=[]
pdepth:i:=0
$mk(kind:s,val:s,aux:s,aux2:s,line:i,col:i):i{
*nk,nv,naux,naux2,nl,nc,nkid,nnext,nlast,nkidcount
nk<<kind;nv<<val;naux<<aux;naux2<<aux2;nl<<line;nc<<col;nkid<<-1;nnext<<-1;nlast<<-1;nkidcount<<0
^|nk|-1
}
$addkid(p:i,c:i){
*nkid,nnext,nlast,nkidcount
?c<0{^}
nkidcount[p]+=1
nnext[c]:=-1
?nkid[p]==-1{nkid[p]:=c;nlast[p]:=c;^}
nnext[nlast[p]]:=c
nlast[p]:=c
}
$nkids(p:i):i{^nkidcount[p]}
# kidat with a sequential-access cache: loops over children in order
# (array literals, top-level statements) stay O(n) instead of O(n^2).
$kidat(p:i,ix:i):i{
*kcnode,kck,kcchild
c:=nkid[p];k:=0
?kcnode==p&&kck<=ix&&kcchild!=-1{c:=kcchild;k:=kck}
~c!=-1{
?k==ix{kcnode:=p;kck:=k;kcchild:=c;^c}
k+=1;c:=nnext[c]
}
^-1
}
$pcur():Tok{^ptoks[min(ppos,|ptoks|-1)]}
$ppeek(ahead:i):Tok{^ptoks[min(ppos+ahead,|ptoks|-1)]}
$pkind():s{^pcur().kind}
$padv():Tok{*ppos;t:=pcur();?ppos<|ptoks|-1{ppos+=1};^t}
$perr(msg:s,t:Tok){
*pfailed,perrmsg,perrline,perrcol,perrmsgs,perrlines,perrcols
?!pfailed{perrmsg:=msg;perrline:=t.line;perrcol:=t.col}
dup:=false
@k:0..|perrmsgs|-1{?perrlines[k]==t.line&&perrcols[k]==t.col&&perrmsgs[k]==msg{dup:=true}}
?!dup&&|perrmsgs|<20{perrmsgs<<msg;perrlines<<t.line;perrcols<<t.col}
pfailed:=true
}
# v8.2 parse recovery: after a statement error, sync to the next
# statement boundary (NEWLINE/; at brace depth 0, or a closing
# brace left for the enclosing block) and keep parsing so one
# pass reports every bad statement (cap 20 in perr).
$psync(errline:i){
depth:=0
~pkind()!="EOF"{
k:=pkind()
?depth==0&&pcur().line>errline{^}
?depth==0&&(k=="NEWLINE"||k==";"||k=="DEDENT"){padv();^}
?depth==0&&k=="}"{^}
?k=="{"{depth+=1}
?k=="}"{depth-=1}
padv()
}
}
$parsestmtok(top:b):i{
*pfailed,pdepth,perrmsgs,perrlines,perrcols
startpos:=ppos
startdepth:=pdepth
errbefore:=|perrmsgs|
node:=parsestmt(top)
?pfailed{
# one error per statement: drop cascades from the same statement
?|perrmsgs|>errbefore+1{
perrmsgs:=perrmsgs[:errbefore+1]
perrlines:=perrlines[:errbefore+1]
perrcols:=perrcols[:errbefore+1]
}
pfailed:=false
pdepth:=startdepth
?ppos==startpos{padv()}
errline:=perrline
?|perrlines|>errbefore{errline:=perrlines[errbefore]}
psync(errline)
^-1
}
^node
}
$pdescribe(t:Tok):s{
?t.kind=="EOF"{^"file ka ant (end of file)"}
?t.kind=="NEWLINE"{^"nayi line"}
?t.kind=="INDENT"{^"indent"}
?t.kind=="DEDENT"{^"dedent"}
^"'"+t.val+"'"
}
$pexpect(kind:s,what:s):Tok{
?pkind()!=kind{
w:=what;?w==""{w:="'"+kind+"'"}
perr(w+" expected tha, lekin "+pdescribe(pcur())+" mila",pcur())
^Tok{kind,"",pcur().line,pcur().col}
}
^padv()
}
$pmatch(kind:s):b{?pkind()==kind{padv();^true}^false}
$pskipnl(){~(pkind()=="NEWLINE")||(pkind()==";"){padv()}}
$pendstmt(){
?(pkind()=="NEWLINE")||(pkind()==";"){padv();^}
?(pkind()!="EOF")&&(pkind()!="DEDENT")&&(pkind()!="}"){
perr("statement ke baad nayi line expected thi, lekin "+pdescribe(pcur())+" mila",pcur())}
}
$istypename(w:s):b{
?w==""{^false}
c:=ord(w,0)
?has(" int float string bool void i f s b v ai af as ab "," "+w+" "){^true}
?(c>=65)&&(c<=90){^true}
?((c==97)||(c==109)||(c==110)||(c==114)||(c==117))&&(|w|>=2){
rest:=w[1:]
?has(" i f s b "," "+rest+" "){^true}
?(ord(rest,0)>=65)&&(ord(rest,0)<=90){^true}
?(|rest|>=2)&&has(" a m n r u "," "+rest[0]+" "){^istypename(rest)}
}
^false
}
$normtype(w:s):s{
?w=="i"{^"int"}?w=="f"{^"float"}?w=="s"{^"string"}?w=="b"{^"bool"}?w=="v"{^"void"}
^w
}
$parsetype(what:s):s{
t:=pexpect("NAME",what)
ann:=normtype(t.val)
okv:=has(" int float string bool void ai af as ab "," "+ann+" ")||istypename(t.val)
?!okv{perr("unknown type '"+t.val+"'; i/f/s/b/ai/aai/mi/mai ya StructName use karo",t)}
?pkind()=="<"{
# Generic struct type: Box<T> / Box<i> / aBox<s> (v6.8)
padv();inners:as:=[parsetype(what)]
~pmatch(","){inners<<parsetype(what)}
pexpect(">","generic type ke baad '>'")
ann:=ann+"<"+jn(inners,",")+">"
}
^ann
}
$parsetps():as{
# cur is '<': generic type parameters, single Capital letters
padv();tps:as:=[]
~true{
tp:=pexpect("NAME","generic type parameter (T, U, ...)")
?(|tp.val|!=1)||(ord(tp.val,0)<65)||(ord(tp.val,0)>90){perr("generic type parameter ek Capital letter hona chahiye (T, U, ...)",tp)}
?idx(tps,tp.val)>=0{perr("generic type parameter '"+tp.val+"' do baar hai",tp)}
tps<<tp.val
?!pmatch(","){!!}
}
pexpect(">","generic type parameters ke baad '>'")
^tps
}
$penter():b{
*pdepth
pdepth+=1
?pdepth>1000{perr("nesting bahut gehri hai (limit 1000)",pcur());^false}
^true
}
$parseblock():i{
*pdepth
?!penter(){pdepth-=1;^mk("Block","","","",1,1)}
r:=parseblockinner()
pdepth-=1
^r
}
$parseblockinner():i{
t:=pcur()
?pkind()=="{"{
padv();b:=mk("Block","","","",t.line,t.col);pskipnl()
~(pkind()!="}")&&(pkind()!="EOF"){addkid(b,parsestmtok(false));pskipnl()}
pexpect("}","block ke ant mein '}'")
?nkids(b)==0&&|perrmsgs|==0{perr("block khaali hai",pcur())}
^b
}
?pkind()=="NEWLINE"{
padv();pexpect("INDENT","block ke liye indent (4 spaces)")
b:=mk("Block","","","",t.line,t.col);pskipnl()
~(pkind()!="DEDENT")&&(pkind()!="EOF"){addkid(b,parsestmtok(false));pskipnl()}
pexpect("DEDENT","")
?nkids(b)==0&&|perrmsgs|==0{perr("block khaali hai",pcur())}
^b
}
b:=mk("Block","","","",t.line,t.col);addkid(b,parsestmt(false));^b
}
$parseassign():i{
nt:=pexpect("NAME","")
ann:=""
?pmatch(":"){
ann:=parsetype("type ka naam (i/f/s/b ya StructName)")
?ann=="void"{perr("variable ka type void nahi ho sakta",nt)}
}
op:=pcur()
?!has(" = += -= *= /= %= "," "+op.kind+" "){perr("assignment mein '=' expected tha",op)}
padv()
?(ann!="")&&(op.kind!="="){perr("type annotation sirf pehle assignment '=' ke saath hoti hai",op)}
v:=parseexpr();pendstmt()
n:=mk("Assign",nt.val,op.kind,ann,nt.line,nt.col);addkid(n,v);^n
}
$parsefunc():i{
tok:=pexpect("KAAM","")
name:=pexpect("NAME","kaam ke baad function ka naam")
fname:=name.val
# $id<T> generic fn, $Point.pick<T> generic method, $Box<T>.get():T /
# $Box<T>.pick<U> generic-struct method (v6.8); encoded in the name
?pkind()=="<"{
tps:=parsetps()
fname:=name.val+"<"+jn(tps,",")+">"
}
params:ai:=[]
?(pkind()==".")&&(ppeek(1).kind=="NAME"){
padv();mn:=padv()
params<<mk("Param","self",name.val,"",mn.line,mn.col)
fname:=fname+"."+mn.val
?pkind()=="<"{
mtps:=parsetps()
fname:=fname+"<"+jn(mtps,",")+">"
}
}
pexpect("(","function naam ke baad '('")
?pkind()!=")"{
~true{
p:=pexpect("NAME","parameter ka naam");ann:=""
?pmatch(":"){ann:=parsetype("parameter type");?ann=="void"{perr("parameter ka type void nahi ho sakta",p)}}
params<<mk("Param",p.val,ann,"",p.line,p.col)
?!pmatch(","){!!}
}
}
pexpect(")","parameters ke baad ')'")
rann:=""
?(pkind()=="->")||(pkind()=="ARROW"){padv();rann:=parsetype("return type")}
?(rann=="")&&(pkind()==":")&&(ppeek(1).kind=="NAME")&&istypename(ppeek(1).val)&&((ppeek(2).kind=="{")||(ppeek(2).kind=="<")){
padv();rann:=parsetype("return type")}
?pkind()!="{"{pexpect(":","$/kaam definition ke baad '{' ya ':'")}
body:=parseblock()
n:=mk("FuncDef",fname,rann,ts(|params|),tok.line,tok.col)
@pp:params{addkid(n,pp)}
c:=nkid[body];~c!=-1{nx:=nnext[c];nnext[c]:=-1;addkid(n,c);c:=nx}
^n
}
$parsestruct():i{
# %Name{field:type,+Embedded} / %Name:Iface{...} / %%Name{m(args):ret}
tok:=pexpect("%","")
isiface:=pmatch("%")
nt:=pexpect("NAME","% ke baad StructName (Capital se shuru)")
?(|nt.val|==0)||(ord(nt.val,0)<65)||(ord(nt.val,0)>90){perr("struct ka naam Capital letter se shuru hona chahiye",nt)}
snamev:=nt.val
?isiface{snamev:="%"+nt.val}
?!isiface&&pkind()=="<"{
# Generic struct (v6.8): %Box<T>{v:T}
tps:=parsetps()
snamev:=nt.val+"<"+jn(tps,",")+">"
}
?!isiface&&pkind()==":"{
padv()
impl:=pexpect("NAME","implements ke baad InterfaceName").val
~pmatch(","){impl+=","+pexpect("NAME","implements ke baad InterfaceName").val}
snamev:=snamev+":"+impl
}
pexpect("{","struct naam ke baad '{field:type,...}'")
n:=mk("StructDef",snamev,"","",tok.line,tok.col)
~pkind()!="}"{
?pkind()=="+"{
padv()
emb:=pexpect("NAME","+ ke baad embedded StructName")
?(|emb.val|==0)||(ord(emb.val,0)<65)||(ord(emb.val,0)>90){perr("+ ke baad embedded struct/interface ka Capital naam chahiye",emb)}
et:=""
?!isiface{et:=emb.val}
addkid(n,mk("FieldDef","+"+emb.val,et,"",emb.line,emb.col))
}:?isiface{
f:=pexpect("NAME","interface method ka naam")
pexpect("(","interface method ke baad '(args)'")
pts:as:=[]
?pkind()!=")"{
~true{
?(pkind()=="NAME")&&(ppeek(1).kind==":"){padv();padv()}
pts<<parsetype("parameter type")
?!pmatch(","){!!}
}
}
pexpect(")","interface method args ke baad ')'")
retv:="void"
?(pkind()==":")&&(ppeek(1).kind=="NAME")&&istypename(ppeek(1).val){
padv();retv:=parsetype("return type")
}
addkid(n,mk("FieldDef",f.val,jn(pts,",")+">"+retv,"",f.line,f.col))
}:{
f:=pexpect("NAME","field ka naam")
pexpect(":","field naam ke baad ':type'")
addkid(n,mk("FieldDef",f.val,parsetype("field type"),"",f.line,f.col))
}
?!pmatch(","){!!}
}
pexpect("}","struct definition ke ant mein '}'")
?nkids(n)==0{perr("struct mein kam se kam ek field chahiye",tok)}
pskipnl()
^n
}
$parsepattern():i{
t:=pcur()
?t.kind=="-"{
padv();num:=pexpect("NUMBER","match pattern literal")
ty:="int";?has(num.val,".")||has(num.val,"e")||has(num.val,"E"){ty:="float"}
^mk("Literal","-"+num.val,ty,"",t.line,t.col)
}
?t.kind=="NUMBER"{
padv();ty:="int";?has(t.val,".")||has(t.val,"e")||has(t.val,"E"){ty:="float"}
^mk("Literal",t.val,ty,"",t.line,t.col)
}
?t.kind=="STRING"{padv();^mk("Literal",t.val,"string","",t.line,t.col)}
?(t.kind=="SACH")||(t.kind=="JHOOTH"){
padv();v:="false";?t.kind=="SACH"{v:="true"}
^mk("Literal",v,"bool","",t.line,t.col)
}
perr("match pattern sirf literal hota hai (number/string/true/false)",t)
^mk("Literal","0","int","",t.line,t.col)
}
$parsematch():i{
tok:=pexpect("MATCH","")
subj:=parseexpr()
pexpect("{","match subject ke baad '{'")
n:=mk("Match","","","",tok.line,tok.col);addkid(n,subj)
pskipnl();ncases:=0
~(pkind()!="}")&&(pkind()!="EOF")&&!pfailed{
?pkind()==":"{
padv();c:=mk("Case","","default","",tok.line,tok.col)
addkid(c,parseblock());addkid(n,c);ncases+=1
}:{
c:=mk("Case","","","",pcur().line,pcur().col)
addkid(c,parsepattern())
~pmatch(","){addkid(c,parsepattern())}
addkid(c,parseblock());addkid(n,c);ncases+=1
}
pskipnl()
}
pexpect("}","match ke ant mein '}'")
?ncases==0{perr("match khaali hai",tok)}
^n
}
$parseif():i{
tok:=pexpect("AGAR","")
cond:=parseexpr()
?pkind()!="{"{pexpect(":","?/agar condition ke baad '{' ya ':'")}
thenb:=parseblock()
n:=mk("If","","","",tok.line,tok.col);addkid(n,cond);addkid(n,thenb)
save:=ppos;pskipnl()
?pkind()==":"{
padv()
?pkind()=="AGAR"{
eb:=mk("Block","","","",tok.line,tok.col);addkid(eb,parseif());addkid(n,eb)
}:?pkind()=="{"{addkid(n,parseblock())}:{
eb:=mk("Block","","","",tok.line,tok.col);addkid(eb,parsestmt(false));addkid(n,eb)}
}:?pkind()=="WARNA"{
padv()
?pkind()=="AGAR"{
eb:=mk("Block","","","",tok.line,tok.col);addkid(eb,parseif());addkid(n,eb)
}:{
?pkind()!="{"{pexpect(":","warna ke baad ':'")}
addkid(n,parseblock())}
}:{
*ppos;ppos:=save
}
^n
}
$parsefor():i{
tok:=pexpect("DOHRAO","")
var:=pexpect("NAME","@/dohrao ke baad variable ka naam")
?(pkind()=="IN")||(pkind()==":"){padv()}:{perr("@ variable ke baad ':' (canonical @i:1..10) ya 'in' expected tha",pcur())}
start:=parseadd()
?pkind()!=".."{
?pkind()!="{"{perr("@ range mein '..' (1..10) ya for-each mein array/string ke baad '{' expected tha",pcur())}
n:=mk("ForEach",var.val,"","",tok.line,tok.col);addkid(n,start);addkid(n,parseblock());^n
}
pexpect("..","range mein '..' (jaise 1..10)")
end:=parseadd();step:=-1
?pmatch("KADAM"){step:=parseexpr()}:?pkind()==";"{
save:=ppos;sf:=pfailed;padv()
cand:=parseadd()
?!pfailed&&(pkind()=="{"){step:=cand}:{
*ppos,pfailed;ppos:=save;pfailed:=sf}
}
?pkind()!="{"{pexpect(":","dohrao range ke baad '{' ya ':'")}
sf2:="";?step!=-1{sf2:="1"}
n:=mk("ForRange",var.val,"",sf2,tok.line,tok.col)
addkid(n,start);addkid(n,end);?step!=-1{addkid(n,step)}
addkid(n,parseblock());^n
}
$parsestmt(top:b):i{
tok:=pcur()
?tok.kind=="%"{
?!top{perr("struct definition sirf file ke top level par hoti hai",tok)}
^parsestruct()
}
?tok.kind=="IMPORT"{
?!top{perr("import sirf file ke top level par hota hai",tok)}
padv();pt:=pexpect("STRING","import ke baad \"path.ksh\"");pendstmt()
^mk("Import",pt.val,"","",tok.line,tok.col)
}
?tok.kind=="*"{
?top{perr("*global declaration sirf function ke andar hoti hai",tok)}
padv();n:=mk("GlobalDecl","","","",tok.line,tok.col)
t:=pexpect("NAME","* ke baad global ka naam");addkid(n,mk("Name",t.val,"","",t.line,t.col))
~pmatch(","){t:=pexpect("NAME","* ke baad global ka naam");addkid(n,mk("Name",t.val,"","",t.line,t.col))}
pendstmt();^n
}
?tok.kind=="MATCH"{^parsematch()}
?tok.kind=="TRY"{
padv()
?pkind()!="{"{pexpect("{","?? (try) ke baad '{'")}
n:=mk("Try","","","",tok.line,tok.col)
addkid(n,parseblock())
save:=ppos;pskipnl()
?pkind()==":"{padv();addkid(n,parseblock())}:{*ppos;ppos:=save}
^n
}
?tok.kind=="KAAM"{
?!top{perr("kaam (function) sirf file ke top level par ban sakta hai",tok)}
^parsefunc()
}
?tok.kind=="AGAR"{^parseif()}
?tok.kind=="JABTAK"{
padv();cond:=parseexpr()
?pkind()!="{"{pexpect(":","jabtak condition ke baad '{' ya ':'")}
n:=mk("While","","","",tok.line,tok.col);addkid(n,cond);addkid(n,parseblock());^n
}
?tok.kind=="DOHRAO"{^parsefor()}
?(tok.kind=="!")||(tok.kind=="BOLO"){
padv();n:=mk("Print","","","",tok.line,tok.col)
?!has(" NEWLINE EOF DEDENT ; } "," "+pkind()+" "){
addkid(n,parseexpr())
~pmatch(","){addkid(n,parseexpr())}
}
pendstmt();^n
}
?(tok.kind=="ARROW")||(tok.kind=="->")||(tok.kind=="WAPAS"){
padv();n:=mk("Return","","","",tok.line,tok.col)
?!has(" NEWLINE EOF DEDENT ; } "," "+pkind()+" "){addkid(n,parseexpr())}
pendstmt();^n
}
?tok.kind=="EXIT"{
padv();n:=mk("Exit","","","",tok.line,tok.col)
?!has(" NEWLINE EOF DEDENT ; } "," "+pkind()+" "){addkid(n,parseexpr())}
pendstmt();^n
}
?tok.kind=="ROKO"{padv();pendstmt();^mk("Break","","","",tok.line,tok.col)}
?tok.kind=="JAARI"{padv();pendstmt();^mk("Continue","","","",tok.line,tok.col)}
?(tok.kind=="NAME")&&has(" ++ -- "," "+ppeek(1).kind+" "){
padv();op:=padv().kind;pendstmt()
ao:="+=";?op=="--"{ao:="-="}
n:=mk("Assign",tok.val,ao,"",tok.line,tok.col)
addkid(n,mk("Literal","1","int","",tok.line,tok.col));^n
}
?(tok.kind=="NAME")&&(ppeek(1).kind=="<<"){
padv();padv();v:=parseexpr();pendstmt()
n:=mk("PushStmt","","","",tok.line,tok.col)
addkid(n,mk("Name",tok.val,"","",tok.line,tok.col));addkid(n,v);^n
}
?(tok.kind=="NAME")&&has(" . [ "," "+ppeek(1).kind+" "){
save:=ppos;sf:=pfailed
target:=mk("Name",tok.val,"","",tok.line,tok.col);padv()
okv:=true
~okv{
?(pkind()==".")&&(ppeek(1).kind=="NAME"){
padv();f:=padv()
fnode:=mk("Field",f.val,"","",f.line,f.col);addkid(fnode,target);target:=fnode
}:?pkind()=="["{
br:=padv();ix:=parseexpr()
?pfailed||(pkind()!="]"){okv:=false}:{
padv();inode:=mk("Index","","","",br.line,br.col);addkid(inode,target);addkid(inode,ix);target:=inode
}
}:{!!}
}
?okv&&(pkind()=="<<"){
padv();v:=parseexpr();pendstmt()
n:=mk("PushStmt","","","",tok.line,tok.col)
addkid(n,target);addkid(n,v);^n
}
?okv&&has(" = += -= *= /= %= ++ -- "," "+pkind()+" "){
op:=padv().kind
?has(" ++ -- "," "+op+" "){
v:=mk("Literal","1","int","",tok.line,tok.col)
ao:="+=";?op=="--"{ao:="-="};op:=ao
}:{v:=parseexpr()}
pendstmt()
?nk[target]=="Field"{
n:=mk("FieldAssign","",op,"",tok.line,tok.col);addkid(n,target);addkid(n,v);^n
}
n:=mk("IndexAssign","",op,"",tok.line,tok.col)
cb:=kidat(target,0);ci:=kidat(target,1);nnext[cb]:=-1;nnext[ci]:=-1
addkid(n,cb);addkid(n,ci);addkid(n,v);^n
}
*ppos,pfailed;ppos:=save;pfailed:=sf
}
?tok.kind=="NAME"{
nxt:=ppeek(1)
?has(" = += -= *= /= %= "," "+nxt.kind+" ")||((nxt.kind==":")&&(ppeek(2).kind=="NAME")&&istypename(ppeek(2).val)){
^parseassign()
}
}
e:=parseexpr();pendstmt()
n:=mk("ExprStmt","","","",tok.line,tok.col);addkid(n,e);^n
}
$parseexpr():i{
*pdepth
?!penter(){pdepth-=1;^mk("Literal","0","int","",pcur().line,pcur().col)}
r:=parseor()
pdepth-=1
^r
}
$binlevel(sub:s,ops:as,vals:as):i{
^0
}
$parseor():i{
l:=parseand()
chain:=0
~pkind()=="YA"{chain+=1;?chain>1000{perr("nesting bahut gehri hai (limit 1000)",pcur());^l};op:=padv();r:=parseand();n:=mk("BinOp","||","","",op.line,op.col);addkid(n,l);addkid(n,r);l:=n}
^l
}
$parseand():i{
l:=parseeq()
chain:=0
~pkind()=="AUR"{chain+=1;?chain>1000{perr("nesting bahut gehri hai (limit 1000)",pcur());^l};op:=padv();r:=parseeq();n:=mk("BinOp","&&","","",op.line,op.col);addkid(n,l);addkid(n,r);l:=n}
^l
}
$parseeq():i{
l:=parsecmp()
chain:=0
~(pkind()=="==")||(pkind()=="!="){chain+=1;?chain>1000{perr("nesting bahut gehri hai (limit 1000)",pcur());^l};op:=padv();r:=parsecmp();n:=mk("BinOp",op.kind,"","",op.line,op.col);addkid(n,l);addkid(n,r);l:=n}
^l
}
$parsecmp():i{
l:=parseadd()
chain:=0
~has(" < <= > >= "," "+pkind()+" "){chain+=1;?chain>1000{perr("nesting bahut gehri hai (limit 1000)",pcur());^l};op:=padv();r:=parseadd();n:=mk("BinOp",op.kind,"","",op.line,op.col);addkid(n,l);addkid(n,r);l:=n}
^l
}
$parseadd():i{
l:=parsemul()
chain:=0
~(pkind()=="+")||(pkind()=="-"){chain+=1;?chain>1000{perr("nesting bahut gehri hai (limit 1000)",pcur());^l};op:=padv();r:=parsemul();n:=mk("BinOp",op.kind,"","",op.line,op.col);addkid(n,l);addkid(n,r);l:=n}
^l
}
$parsemul():i{
l:=parseunary()
chain:=0
~has(" * / % "," "+pkind()+" "){chain+=1;?chain>1000{perr("nesting bahut gehri hai (limit 1000)",pcur());^l};op:=padv();r:=parseunary();n:=mk("BinOp",op.kind,"","",op.line,op.col);addkid(n,l);addkid(n,r);l:=n}
^l
}
$parseunary():i{
t:=pcur()
?(t.kind=="-")||(t.kind=="NAHI")||(t.kind=="!"){
padv();op:="!";?t.kind=="-"{op:="-"}
*pdepth
?!penter(){pdepth-=1;^mk("Literal","0","int","",t.line,t.col)}
inner:=parseunary()
pdepth-=1
n:=mk("UnaryOp",op,"","",t.line,t.col);addkid(n,inner);^n
}
^parsepower()
}
$parsepower():i{
l:=parseatom()
?pkind()=="**"{
op:=padv();r:=parseunary()
n:=mk("BinOp","**","","",op.line,op.col);addkid(n,l);addkid(n,r);^n
}
^l
}
$parseargs(close:s,parent:i,what:s){
?pkind()!=close{
addkid(parent,parseexpr())
~pmatch(","){?pkind()==close{!!};addkid(parent,parseexpr())}
}
pexpect(close,what)
}
$postfix(e:i):i{
chain:=0
~true{
chain+=1;?chain>1000{perr("nesting bahut gehri hai (limit 1000)",pcur());^e}
?(pkind()==".")&&(ppeek(1).kind=="NAME"){
padv();f:=padv()
?pkind()=="("{
padv()
cnode:=mk("Call","."+f.val,"","",f.line,f.col);addkid(cnode,e)
parseargs(")",cnode,"method arguments ke baad ')'");e:=cnode
}:{
fnode:=mk("Field",f.val,"","",f.line,f.col);addkid(fnode,e);e:=fnode
}
~~
}
?pkind()!="["{^e}
br:=padv();loix:=-1;hiix:=-1;isslice:=false
?pkind()!=":"{loix:=parseexpr()}
?pmatch(":"){isslice:=true;?pkind()!="]"{hiix:=parseexpr()}}
pexpect("]","index ke baad ']'")
?isslice{
lf:="0";hf:="0";?loix!=-1{lf:="1"};?hiix!=-1{hf:="1"}
n:=mk("Slice","",lf+" "+hf,"",br.line,br.col);addkid(n,e)
?loix!=-1{addkid(n,loix)};?hiix!=-1{addkid(n,hiix)};e:=n
}:{
n:=mk("Index","","","",br.line,br.col);addkid(n,e);addkid(n,loix);e:=n
}
}
^e
}
$parseatom():i{
t:=pcur()
?t.kind=="NUMBER"{
padv();ty:="int";?has(t.val,".")||has(t.val,"e")||has(t.val,"E"){ty:="float"}
^postfix(mk("Literal",t.val,ty,"",t.line,t.col))
}
?t.kind=="STRING"{padv();^postfix(mk("Literal",t.val,"string","",t.line,t.col))}
?(t.kind=="SACH")||(t.kind=="JHOOTH"){
padv();v:="false";?t.kind=="SACH"{v:="true"}
^postfix(mk("Literal",v,"bool","",t.line,t.col))
}
?t.kind=="("{padv();e:=parseexpr();pexpect(")","')'");^postfix(e)}
?t.kind=="["{
padv();n:=mk("ArrayLit","","","",t.line,t.col);parseargs("]",n,"array literal ke baad ']'");^postfix(n)
}
?t.kind=="|"{
padv();e:=parseexpr();pexpect("|","length ke ant mein '|' (|a|)")
n:=mk("Length","","","",t.line,t.col);addkid(n,e);^postfix(n)
}
?t.kind=="{"{
padv();n:=mk("MapLit","","","",t.line,t.col)
?pkind()!="}"{
~true{
addkid(n,parseexpr())
pexpect(":","map literal mein \"key\": value")
addkid(n,parseexpr())
?!pmatch(","){!!}
?pkind()=="}"{!!}
}
}
pexpect("}","map literal ke baad '}'");^postfix(n)
}
?t.kind=="NAME"{
padv()
?(|t.val|>0)&&(ord(t.val,0)>=65)&&(ord(t.val,0)<=90)&&(pkind()=="{"){
padv();n:=mk("StructLit",t.val,"","",t.line,t.col);parseargs("}",n,"struct construction ke baad '}'");^postfix(n)
}
?pmatch("("){
n:=mk("Call",t.val,"","",t.line,t.col);parseargs(")",n,"arguments ke baad ')'");^postfix(n)
}
^postfix(mk("Name",t.val,"","",t.line,t.col))
}
perr("expression expected tha, lekin "+pdescribe(t)+" mila",t)
padv()
^mk("Literal","0","int","",t.line,t.col)
}
$parseprog(src:s):i{
*nk,nv,naux,naux2,nl,nc,nkid,nnext,nlast,nkidcount,kcnode,kcchild
nk:=[];nv:=[];naux:=[];naux2:=[];nl:=[];nc:=[];nkid:=[];nnext:=[];nlast:=[];nkidcount:=[];kcnode:=-1;kcchild:=-1
^parseprogkeep(src)
}
$parseprogkeep(src:s):i{
*ptoks,ppos,pfailed,perrmsg,perrline,perrcol,lexquiet,pdepth,perrmsgs,perrlines,perrcols
pfailed:=false;perrmsg:="";perrline:=0;perrcol:=0;pdepth:=0
perrmsgs:=[];perrlines:=[];perrcols:=[]
lexquiet:=true
ptoks:=lexall(src)
?failed{
pfailed:=true;perrmsg:=failmsg;perrline:=failline;perrcol:=failcol
?perrmsg==""{perrmsg:="lex error"}
^mk("Program","","","",1,1)
}
ppos:=0
root:=mk("Program","","","",1,1)
pskipnl()
~(pkind()!="EOF"){addkid(root,parsestmtok(true));pskipnl()}
?|perrmsgs|>0{pfailed:=true}
^root
}
$dumpast(n:i):s{
r:="("+nk[n]
?nk[n]=="Literal"{
?naux[n]=="string"{r+=" "+esc(nv[n])}:{r+=" "+nv[n]}
}:?nv[n]!=""{r+=" "+nv[n]}
?(naux[n]!="")||(nk[n]=="FieldDef"){r+=" :"+naux[n]}
?naux2[n]!=""{r+=" #"+naux2[n]}
c:=nkid[n]
~c!=-1{r+=" "+dumpast(c);c:=nnext[c]}
^r+")"
}
