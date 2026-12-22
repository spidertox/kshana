# KSHANA self-hosting Stage 3: semantic analyzer, written in KSHANA.
# Mirrors compiler.py Analyzer: collect -> type inference fixpoint ->
# check -> warnings (W201-W205). Spliced after lexlib.ksh + astlib.ksh
# (node-pool AST: nk/nv/naux/naux2/nl/nc/nkid/nnext, mk/addkid/kidat/nkids).
#
# Interface for codegen/CLI:
#   analyze(root:i):b        true=ok; false par aerrmsg/aerrline/aerrcol/aerrhint
#   typeof(node:i,scope:s):s scope = function naam ya "" (global)
#   vartype(scope:s,name:s):s   "" agar nahi; local pehle, phir global
#   isglobal(scope:s,name:s):b  local hai ya global (C naam ke liye)
#   fnames:as fnode:ai fret:as  functions table (fret = inferred return type)
#   fparamtype(fname:s,idx:i):s
#   gname:as gtype:as           globals table
#   sname:as                    struct names
#   structfieldtype(sname_:s,field:s):s
#   structfields(name:s):as structfieldtypes(name:s):as   (definition order)
#   warncode/warnmsg/warnline/warncol/warnhint             warnings table
#   bname:as bmin:ai bmax:ai    builtins table (sys(1)/pid(0)/cwd(0)/env(1) shamil)
# Constants pi/tau/eu float hain aur shadowable hain (Python jaisa).
# Internal scope convention: fi = function index, fi=-1 matlab main/global.

aerrmsg:s:=""
aerrmsgs:as:=[]
aerrlines:ai:=[]
aerrcols:ai:=[]
aerrhints:as:=[]
a_collecting:b:=false
aerrline:i:=0
aerrcol:i:=0
aerrhint:s:=""
fnames:as:=[]
fnode:ai:=[]
fret:as:=[]
a_fpstart:ai:=[]
a_fpcount:ai:=[]
a_fpname:as:=[]
a_fptype:as:=[]
a_fpann:as:=[]
gname:as:=[]
gtype:as:=[]
sname:as:=[]
iname:as:=[]
a_imstart:ai:=[]
a_imcount:ai:=[]
a_imname:as:=[]
a_imptypes:as:=[]
a_imret:as:=[]
a_inode:ai:=[]
a_embstruct:as:=[]
a_embname:as:=[]
a_implstruct:as:=[]
a_implname:as:=[]
a_ambig:s:=""
a_sfstart:ai:=[]
a_sfcount:ai:=[]
a_sfname:as:=[]
a_sftype:as:=[]
a_sdone:ab:=[]
a_snode:ai:=[]
a_lname:as:=[]
a_ltype:as:=[]
a_lfn:ai:=[]
a_lstart:ai:=[]
a_lbase:ai:=[]
a_ltail:i:=1000000000
a_gdname:as:=[]
a_gdfn:ai:=[]
warncode:as:=[]
warnmsg:as:=[]
warnline:ai:=[]
warncol:ai:=[]
warnhint:as:=[]
a_uname:as:=[]
a_ufn:ai:=[]
a_cname:as:=[]
# v7.2 perf: append-only name tables ke hash index (first-match wins,
# linear scan jaisa hi semantics; size-sync se incremental build)
a_fmap:mi:={}
a_fmapn:i:=0
a_gmap:mi:={}
a_gmapn:i:=0
a_smap:mi:={}
a_smapn:i:=0
a_imap:mi:={}
a_imapn:i:=0
a_bmap:mi:={}
a_bmapn:i:=0
a_usedset:mi:={}
a_usedn:i:=0
a_callset:mi:={}
a_calln:i:=0
a_declmap:mi:={}
a_declbuilt:b:=false
bname:as:=["abs","min","max","sqrt","pow","floor","ceil","sort","rev","sum","pop","sp","jn","rd","rdi","rdf","eof","ti","tf","ts","len","push","fr","fw","fa","fx","fe","up","lo","tr","has","rep","pre","suf","map","flt","red","idx","args","err","ord","chr","alp","dig","aln","spc","sys","pid","cwd","env","js","jget","jnum","jarr","jkeys","jesc","jobj","hget","hpost","hcode","now","today","date","clock","rnd","rndi","seed","rxm","rxf","rxr","sh","shc","ls","mkd","rm","cp","mv","isd","base","dir","ext","sin","cos","tan","asin","acos","atan","atan2","log","log10","exp","sinh","cosh","tanh","hypot","sgn","clamp","padl","padr","rpt","rvs","cap","ttl","cnt","fsz","fmtm","apth","home","tmpd","exe","slp","hgeth","hposth","hhead","sha256","md5","b64e","b64d","hex","unhex","uuid","thr","ex","spn","join","nproc","rln","tty","out","mhas","mdel","mkeys","mget","lnew","lock","unlock","ltry","chnew","chsend","chrecv","chsendt","chrecvt","chclose","ok","bad","trace","rdb","chnews","chsends","chrecvs","chsendts","chrecvts","hush","tcplisten","tcpaccept","tcpacceptt","tcpconnect","tcpsend","tcprecv","tcpclose","tcpport","tcperr","ulen","uat","ucode","uchr","uslice","uvalid","fut","await","awaitt","futdone","futall","futrace","futs","awaits","awaitts","futsall","futsrace","assert","assertm","hreq","tlslisten","tlsaccept","tlsacceptt","tlsconnect","tlsconnectv","tlssend","tlsrecv","tlsclose","tlsport","tlserr","sqlopen","sqlexec","sqlquery","sqlclose","sqlerr","sorted","sortcmp","jparse","jgeth","jfree","tlsconnecti","sqlexecp","sqlqueryp","memmark","memreset","memstat","tlsset","tlsget","sha1","memcheck","tcpsendb","tcprecvb","tlssendb","tlsrecvb","zdef","zinf","zdefl","zinfl","tcprecvt","tlsrecvt","h2get","h2post","h2req","h2ver","h2last","tlslistenh2","tlsconnecth2","tlsconnecth2i","tlsalpn","csprng","csprnghex","csprngb64","udpconnect","udpbind","udpsendb","udpsendto","udprecvb","udpclose","udperr","tcprecvbt","tlsstart","tlsstarti","tlsrecvbt"]
bmin:ai:=[1,2,2,1,2,1,1,1,1,1,1,2,2,0,0,0,0,1,1,1,1,2,1,2,2,1,0,1,1,1,2,3,2,2,2,2,3,2,0,1,1,1,1,1,1,1,1,0,0,1,1,2,2,2,1,1,2,1,2,1,0,0,1,0,0,2,1,2,2,3,1,1,1,1,1,2,2,1,1,1,1,1,1,1,1,1,1,2,1,1,1,1,1,1,2,1,3,3,3,2,1,1,1,2,1,1,1,0,0,0,1,2,3,1,1,1,1,1,1,1,0,1,0,2,1,0,0,0,1,2,2,1,3,0,1,1,1,1,2,1,3,2,1,1,1,0,1,1,2,1,3,2,1,1,1,2,2,2,2,1,1,0,1,2,2,1,3,1,2,1,2,1,1,1,2,1,2,1,1,1,2,4,3,1,2,2,2,2,2,1,1,0,1,2,2,1,0,1,2,1,2,1,2,3,3,0,1,0,2,1,1,0,2,2,2,2,1,1,2,2,3,3,1,2,4,1,0,3,2,2,1,1,1,1,2,1,2,4,3,1,0,3,2,2,3]
bmax:ai:=[1,2,2,1,2,1,1,1,1,1,1,2,2,0,0,0,0,1,1,1,1,2,1,2,2,1,0,1,1,1,2,3,2,2,2,2,3,2,0,1,2,1,1,1,1,1,1,0,0,1,1,2,2,2,2,1,2,1,2,1,0,0,1,0,0,2,1,2,2,3,1,1,1,1,1,2,2,1,1,1,1,1,1,1,1,1,1,2,1,1,1,1,1,1,2,1,3,3,3,2,1,1,1,2,1,1,1,0,0,0,1,2,3,1,1,1,1,1,1,1,0,1,0,2,1,0,0,0,1,2,2,1,3,0,1,1,1,1,2,1,3,2,1,1,1,0,1,1,2,1,3,2,1,1,1,2,2,2,2,1,1,0,1,2,2,1,3,1,2,1,2,1,1,1,2,1,2,1,1,1,2,4,3,1,2,2,2,2,2,1,1,0,1,2,2,1,0,1,2,1,2,1,2,3,3,0,1,0,2,1,1,0,2,2,2,2,1,1,2,2,3,3,1,2,4,1,0,3,2,2,1,1,1,1,2,1,2,4,3,1,0,3,2,2,3]

# ---- chhote helpers -------------------------------------------------------
$a_fail(msg:s,node:i,hint:s){
*aerrmsg,aerrline,aerrcol,aerrhint,aerrmsgs,aerrlines,aerrcols,aerrhints
ln:=0;cl:=0;?node>=0{ln:=nl[node];cl:=nc[node]}
?a_collecting&&|aerrmsgs|>0&&(has(msg," unknown ")||pre(msg,"unknown ")){^}
?a_collecting{
dup:=false
@k:0..|aerrmsgs|-1{?(aerrmsgs[k]==msg)&&(aerrlines[k]==ln)&&(aerrcols[k]==cl){dup:=true}}
?!dup&&|aerrmsgs|<20{aerrmsgs<<msg;aerrlines<<ln;aerrcols<<cl;aerrhints<<hint}
}:?aerrmsg==""{
aerrmsg:=msg;aerrhint:=hint;aerrline:=ln;aerrcol:=cl
}
}
$a_warn(code:s,msg:s,node:i,hint:s){
*warncode,warnmsg,warnline,warncol,warnhint
warncode<<code;warnmsg<<msg;warnhint<<hint
ln:=0;cl:=0;?node>=0{ln:=nl[node];cl:=nc[node]}
warnline<<ln;warncol<<cl
}
$a_isin(x:s,list:s):b{
?x==""{^false}
^has(" "+list+" "," "+x+" ")
}
$a_isconst(x:s):b{^a_isin(x,"pi tau eu")}
$a_bidx(x:s):i{
*a_bmap,a_bmapn
~a_bmapn<|bname|{?!mhas(a_bmap,bname[a_bmapn]){a_bmap[bname[a_bmapn]]:=a_bmapn};a_bmapn+=1}
^mget(a_bmap,x,-1)
}
$a_isbuiltin(x:s):b{^a_bidx(x)>=0}
$a_fnidx(x:s):i{
*a_fmap,a_fmapn
~a_fmapn<|fnames|{?!mhas(a_fmap,fnames[a_fmapn]){a_fmap[fnames[a_fmapn]]:=a_fmapn};a_fmapn+=1}
^mget(a_fmap,x,-1)
}
$a_gidx(x:s):i{
*a_gmap,a_gmapn
~a_gmapn<|gname|{?!mhas(a_gmap,gname[a_gmapn]){a_gmap[gname[a_gmapn]]:=a_gmapn};a_gmapn+=1}
^mget(a_gmap,x,-1)
}
$a_sidx(x:s):i{
*a_smap,a_smapn
~a_smapn<|sname|{?!mhas(a_smap,sname[a_smapn]){a_smap[sname[a_smapn]]:=a_smapn};a_smapn+=1}
^mget(a_smap,x,-1)
}
# locals collect ke time per-function contiguous hain (a_lstart/a_lbase);
# inference mein bane locals a_ltail ke baad append hote hain
$a_lidx(fi:i,x:s):i{
?fi<0{^-1}
k:=a_lstart[fi];lim:=k+a_lbase[fi]
~k<lim{?a_lname[k]==x{^k};k+=1}
k:=a_ltail
~k<|a_lname|{?(a_lfn[k]==fi)&&(a_lname[k]==x){^k};k+=1}
^-1
}
$a_isgdecl(fi:i,x:s):b{
?fi<0{^false}
k:=0;~k<|a_gdname|{?(a_gdfn[k]==fi)&&(a_gdname[k]==x){^true};k+=1}
^false
}
$a_isstruct(t:s):b{^a_sidx(t)>=0}
$a_iidx(x:s):i{
*a_imap,a_imapn
~a_imapn<|iname|{?!mhas(a_imap,iname[a_imapn]){a_imap[iname[a_imapn]]:=a_imapn};a_imapn+=1}
^mget(a_imap,x,-1)
}
$a_isiface(t:s):b{^a_iidx(t)>=0}
$a_validcomp(t:s):b{
?(|t|<2)||has(" a m n r u "," "+t[0]+" ")==false{^false}
rest:=t[1:]
?has(" i f s b "," "+rest+" "){^true}
?(a_isstruct(rest))||(a_isiface(rest)){^true}
^a_validcomp(rest)
}
$a_isarray(t:s):b{^(|t|>=1)&&(t[0]=="a")&&a_validcomp(t)}
$a_ismap(t:s):b{^(|t|>=1)&&has(" m n "," "+t[0]+" ")&&a_validcomp(t)}
$a_isimap(t:s):b{^(|t|>=1)&&(t[0]=="n")&&a_validcomp(t)}
$a_keytype(t:s):s{?a_isimap(t){^"int"}^"string"}
$a_isresult(t:s):b{^(|t|>=1)&&(t[0]=="r")&&a_validcomp(t)}
$a_isfuture(t:s):b{^(t=="ui")||(t=="us")}
$a_iscomp(t:s):b{^(a_isarray(t))||(a_ismap(t))}
$a_elem(t:s):s{
?has(" ai mi ni ri ui "," "+t+" "){^"int"}?has(" af mf nf rf "," "+t+" "){^"float"}
?has(" as ms ns rs us "," "+t+" "){^"string"}?has(" ab mb nb rb "," "+t+" "){^"bool"}
?(a_iscomp(t))||(a_isresult(t))||(a_isfuture(t)){^t[1:]}
^"unknown"
}
$a_embeds_of(name:s):as{
outv:as:=[]
a_emb_walk(name,outv)
^outv
}
$a_emb_walk(name:s,outv:as){
k:=0;~k<|a_embstruct|{
?a_embstruct[k]==name{
e:=a_embname[k]
seen:=false
@x:outv{?x==e{seen:=true}}
?!seen{outv<<e;a_emb_walk(e,outv)}
}
k+=1
}
}
# owner struct naam ya "" ; ambiguity par a_ambig set hota hai
$a_resolve_method(bt:s,mname:s):s{
*a_ambig
a_ambig:=""
?a_fnidx(bt+"."+mname)>=0{^bt}
found:as:=[]
@e:a_embeds_of(bt){
?a_fnidx(e+"."+mname)>=0{
shadow:=false
@o:found{@x:a_embeds_of(o){?x==e{shadow:=true}}}
?!shadow{found<<e}
}
}
?|found|>1{a_ambig:=jn(found," aur ");^""}
?|found|==1{^found[0]}
^""
}
$a_iface_problems(snamev:s,inamev:s):s{
probs:as:=[]
ii:=a_iidx(inamev);?ii<0{^"missing"}
k:=0;~k<a_imcount[ii]{
mn:=a_imname[a_imstart[ii]+k]
pts:=a_imptypes[a_imstart[ii]+k]
retv:=a_imret[a_imstart[ii]+k]
owner:=a_resolve_method(snamev,mn)
?owner==""{
probs<<mn+"("+pts+"):"+retv+" missing"
}:{
fi:=a_fnidx(owner+"."+mn)
got:as:=[]
j:=1;~j<a_fpcount[fi]{got<<a_fptype[a_fpstart[fi]+j];j+=1}
?(jn(got,",")!=pts)||(fret[fi]!=retv){
probs<<mn+"("+jn(got,",")+"):"+fret[fi]+" hai, interface ko "+mn+"("+pts+"):"+retv+" chahiye"
}
}
k+=1
}
^jn(probs,"; ")
}
$a_satisfies(snamev:s,inamev:s):b{
^(a_isstruct(snamev))&&(a_isiface(inamev))&&(a_iface_problems(snamev,inamev)=="")
}
$a_common(a:s,b:s):s{
?a=="unknown"{^b}
?(b=="unknown")||(a==b){^a}
merged:=a_unify(a,b)
?merged!=a{^merged}
?(a_compat_exact(a,b))||(a_compat_exact(b,a)){
?((a=="int")&&(b=="float"))||((a=="float")&&(b=="int")){^"float"}
^a
}
?(a_isstruct(a))&&(a_isstruct(b)){
@e:a_embeds_of(a){?e==b{^b}}
@e:a_embeds_of(b){?e==a{^a}}
@embv:a_embeds_of(a){
@embw:a_embeds_of(b){?embv==embw{^embv}}
}
@inn:iname{?(a_satisfies(a,inn))&&(a_satisfies(b,inn)){^inn}}
}
?(a_isstruct(a))&&(a_isiface(b))&&(a_satisfies(a,b)){^b}
?(a_isstruct(b))&&(a_isiface(a))&&(a_satisfies(b,a)){^a}
?(a_isresult(a))&&(a_isresult(b)){
^a_restype(a_common(a_elem(a),a_elem(b)))
}
?((a_isarray(a))&&(a_isarray(b)))||((a_ismap(a))&&(a_ismap(b))&&(a[0]==b[0])){
inner:=a_common(a_elem(a),a_elem(b))
?inner!="unknown"{
?a_isarray(a){^a_arrtype(inner)}
^a_maptype2(inner,a[0])
}
}
^"unknown"
}
$a_typecode(t:s):s{
?t=="int"{^"i"}?t=="float"{^"f"}?t=="string"{^"s"}?t=="bool"{^"b"}
^t
}
$a_unify(old:s,newt:s):s{
?old=="unknown"{^newt}
?(newt=="unknown")||(old==newt){^old}
?((old=="int")&&(newt=="float"))||((old=="float")&&(newt=="int")){^"float"}
?((old=="ai")&&(newt=="af"))||((old=="af")&&(newt=="ai")){^"af"}
?(|old|>=2)&&(|newt|>=2)&&(old[0]==newt[0])&&has(" a m n r u "," "+old[0]+" "){
merged:=a_unify(a_elem(old),a_elem(newt))
?merged!=a_elem(old){^old[0]+a_typecode(merged)}
}
^old
}
$a_compat(target:s,source:s):b{
?a_compat_exact(target,source){^true}
?(a_isstruct(target))&&(a_isstruct(source)){
@e:a_embeds_of(source){?e==target{^true}}
}
?(a_isiface(target))&&(a_isstruct(source)){^a_satisfies(source,target)}
^false
}
$a_compat_exact(target:s,source:s):b{
?target==source{^true}
?(target=="float")&&(source=="int"){^true}
?(target=="int")&&(source=="bool"){^true}
?(target=="bool")&&(source=="int"){^true}
^false
}
$a_arrtype(elem:s):s{
?has(" int float string bool "," "+elem+" "){^"a"+a_typecode(elem)}
?(a_isstruct(elem))||(a_isiface(elem))||(a_iscomp(elem))||(a_isresult(elem))||(a_isfuture(elem)){^"a"+elem}
^""
}
$a_maptype(val:s):s{^a_maptype2(val,"m")}
$a_maptype2(val:s,prefix:s):s{
?has(" int float string bool "," "+val+" "){^prefix+a_typecode(val)}
?(a_isstruct(val))||(a_isiface(val))||(a_iscomp(val))||(a_isresult(val)){^prefix+val}
^""
}
$a_restype(elem:s):s{
?has(" int float string bool "," "+elem+" "){^"r"+a_typecode(elem)}
?(a_isstruct(elem))||(a_isiface(elem))||(a_iscomp(elem))||(a_isresult(elem)){^"r"+elem}
^""
}
$a_compatvalue(target:s,node:i,fi:i):b{
?(nk[node]=="ArrayLit")&&a_isarray(target){
k:=0;~k<nkids(node){
?a_compatvalue(a_elem(target),kidat(node,k),fi)==false{^false}
k+=1
}
^true
}
?(nk[node]=="MapLit")&&a_ismap(target){
kt:=a_keytype(target)
k:=0;~k<nkids(node){
kkt:=a_typeof(kidat(node,k),fi)
?(kkt!=kt)&&!((kt=="int")&&(kkt=="bool")){^false}
k+=2
}
k:=1;~k<nkids(node){
?a_compatvalue(a_elem(target),kidat(node,k),fi)==false{^false}
k+=2
}
^true
}
?(nk[node]=="Call")&&(nv[node]=="ok")&&a_isresult(target)&&(nkids(node)==1){
^a_compatvalue(a_elem(target),kidat(node,0),fi)
}
?(nk[node]=="Call")&&(nv[node]=="bad")&&a_isresult(target)&&(nkids(node)==1){
^a_typeof(kidat(node,0),fi)=="string"
}
^a_compat(target,a_typeof(node,fi))
}
$a_binop(op:s,lt:s,rt:s):s{
?op=="**"{^"float"}
?a_isin(op,"&& || == != < <= > >="){^"bool"}
?(a_iscomp(lt))||(a_iscomp(rt)){
?(op=="+")&&a_iscomp(lt)&&(|rt|>=1)&&(lt[0]==rt[0]){^a_unify(lt,rt)}
^"unknown"
}
?(a_isresult(lt))||(a_isresult(rt))||(a_isiface(lt))||(a_isiface(rt)){^"unknown"}
?(lt=="string")||(rt=="string"){
?op=="+"{^"string"}
^"unknown"
}
?(lt=="float")||(rt=="float"){^"float"}
?(lt=="unknown")&&(rt=="unknown"){^"unknown"}
^"int"
}
$a_scopefi(scope:s):i{
?scope==""{^-1}
^a_fnidx(scope)
}
# scope mein naam ka type; "" agar kahin nahi (unknown se alag)
$a_scopetype(fi:i,x:s):s{
?fi>=0{
k:=a_lidx(fi,x);?k>=0{^a_ltype[k]}
}
k2:=a_gidx(x);?k2>=0{^gtype[k2]}
^""
}
$a_isparam(fi:i,x:s):b{
?fi<0{^false}
k:=0;~k<a_fpcount[fi]{?a_fpname[a_fpstart[fi]+k]==x{^true};k+=1}
^false
}

# ---- public accessors -----------------------------------------------------
$vartype(scope:s,name:s):s{^a_scopetype(a_scopefi(scope),name)}
$isglobal(scope:s,name:s):b{
fi:=a_scopefi(scope)
?(fi>=0)&&(a_lidx(fi,name)>=0){^false}
^a_gidx(name)>=0
}
$fparamtype(fname:s,ix:i):s{
fi:=a_fnidx(fname)
?fi<0{^""}
?(ix<0)||(ix>=a_fpcount[fi]){^""}
^a_fptype[a_fpstart[fi]+ix]
}
$structfieldtype(sname_:s,field:s):s{
si:=a_sidx(sname_);?si<0{^""}
k:=0;~k<a_sfcount[si]{
?a_sfname[a_sfstart[si]+k]==field{^a_sftype[a_sfstart[si]+k]}
k+=1
}
^""
}
$structfields(name:s):as{
r:as:=[]
si:=a_sidx(name);?si<0{^r}
k:=0;~k<a_sfcount[si]{r<<a_sfname[a_sfstart[si]+k];k+=1}
^r
}
$structfieldtypes(name:s):as{
r:as:=[]
si:=a_sidx(name);?si<0{^r}
k:=0;~k<a_sfcount[si]{r<<a_sftype[a_sfstart[si]+k];k+=1}
^r
}

# ---- did-you-mean (difflib ratio ka LCS approximation, cutoff 0.6) --------
$a_lcs(a:s,b:s):i{
row:ai:=[]
j:=0;~j<=|b|{row<<0;j+=1}
i:=1
~i<=|a|{
prev:=0;j:=1
~j<=|b|{
old:=row[j]
?a[i-1]==b[j-1]{row[j]:=prev+1}:{row[j]:=max(row[j],row[j-1])}
prev:=old;j+=1
}
i+=1
}
^row[|b|]
}
$a_suggest(name:s,cands:as):s{
best:="";bestr:=0.0
@c:cands{
?c!=""{
r:=2.0*tf(a_lcs(name,c))/tf(|name|+|c|)
?(r>=0.7)&&(r>bestr){bestr:=r;best:=c}
}
}
^best
}
$a_didyoumean(name:s,fi:i):s{
cands:as:=[]
?fi>=0{
k:=0;~k<|a_lname|{?a_lfn[k]==fi{cands<<a_lname[k]};k+=1}
}
@g:gname{cands<<g}
@f:fnames{cands<<f}
@b:bname{cands<<b}
^a_suggest(name,cands)
}
$a_hintfor(name:s,fi:i):s{
sug:=a_didyoumean(name,fi)
?sug!=""{^"Did you mean '"+sug+"'?"}
^""
}
$a_aliasfn(name:s):s{
?has(" print println prnt echo log "," "+name+" "){^"Print is !expr, no function needed: !x or !\"a\",x."}
?has(" str string tostring "," "+name+" "){^"Convert to string with ts(x)."}
?has(" int integer parseint "," "+name+" "){^"Convert/parse to int with ti(x) (ti(\"42\")=42)."}
?has(" float double parsefloat "," "+name+" "){^"Convert/parse to float with tf(x)."}
?has(" input readline prompt "," "+name+" "){^"Read stdin with rd() (line), rdi() (int) or rdf() (float)."}
?has(" upper toupper "," "+name+" "){^"Uppercase is up(s); lowercase is lo(s)."}
?has(" lower tolower "," "+name+" "){^"Lowercase is lo(s); uppercase is up(s)."}
?has(" strip trim "," "+name+" "){^"Trim whitespace with tr(s)."}
?has(" split "," "+name+" "){^"Split is sp(s,sep):as."}
?has(" join "," "+name+" "){^"Join is jn(a,sep):s."}
?has(" replace "," "+name+" "){^"Replace is rep(s,old,new)."}
?has(" contains includes "," "+name+" "){^"Contains is has(s,sub); array index is idx(a,v)."}
?has(" startswith "," "+name+" "){^"Starts-with is pre(s,prefix); ends-with is suf(s,suffix)."}
?has(" endswith "," "+name+" "){^"Ends-with is suf(s,suffix); starts-with is pre(s,prefix)."}
?has(" keys "," "+name+" "){^"Map keys are mkeys(m); values via @k:m{!m[k]}."}
?has(" range "," "+name+" "){^"Ranges are loops: @i:1..10{...} (inclusive), not a function."}
?has(" type typeof "," "+name+" "){^"Types are static (i/f/s/b/ai/mi/%Struct); there is no runtime type(). Annotate x:i:=... if needed."}
?has(" exit quit "," "+name+" "){^"Exit the process with ^^code at statement level."}
?has(" throw raise "," "+name+" "){^"Throw with thr(msg); catch with ??{...}:{...} and ex()."}
?has(" list array "," "+name+" "){^"Array literal is [1,2,3] (type ai); empty needs a:ai:=[] ."}
?has(" dict map object "," "+name+" "){^"Map literal is {\"k\":1} (type mi); empty needs m:mi:={} ."}
?has(" open readfile "," "+name+" "){^"Read a file with fr(path):s (fe() gives the error); write with fw(path,s)."}
?has(" writefile "," "+name+" "){^"Write a file with fw(path,s):b; append with fa(path,s)."}
?has(" sleep delay "," "+name+" "){^"Sleep is slp(ms)."}
?has(" random rand "," "+name+" "){^"Random is rnd():f in [0,1) or rndi(lo,hi):i; seed(n) for determinism."}
?has(" filter "," "+name+" "){^"Filter is flt(a,f) with a $function name; map(a,f) and red(a,f,init) also exist."}
?has(" reduce fold "," "+name+" "){^"Fold is red(a,f,init) with a $function name."}
?has(" zip enumerate "," "+name+" "){^"Iterate by index: @i:0..|a|-1{!i,a[i]}."}
?has(" format sprintf "," "+name+" "){^"Format by concatenation: \"x=\"+ts(x); kfmt stdlib has kfmtpad/kfmtnum."}
?has(" len length size count "," "+name+" "){^"Length is |x| (len(x) also works)."}
?has(" append push add "," "+name+" "){^"Push is a<<v as a statement (push(a,v) also works)."}
?has(" charat "," "+name+" "){^"String index is s[i] (byte) or uat(s,i) (codepoint)."}
?has(" substring substr slice "," "+name+" "){^"Slice is s[lo:hi] / a[lo:hi]."}
?has(" indexof find "," "+name+" "){^"Index search is idx(a,v) for arrays, has(s,sub) for strings."}
?has(" get "," "+name+" "){^"Map get with default is mget(m,k,default); m[k] errors R104 if missing."}
^""
}
$a_aliasvar(name:s):s{
?has(" null None nil undefined NaN nan "," "+name+" "){^"There is no null: use a default value (0/\"\"/false), a bool flag, or Result ri/rs with ok(v)/bad(msg)."}
?has(" True TRUE "," "+name+" "){^"Boolean literals are true/false (lowercase)."}
?has(" False FALSE "," "+name+" "){^"Boolean literals are true/false (lowercase)."}
?has(" self this "," "+name+" "){^"self only exists inside a $Type.method(){...} body; elsewhere use the variable name."}
?has(" undefined "," "+name+" "){^"There is no undefined: define it first with name:=value."}
^""
}
$a_methodalias(name:s):s{
?has(" append push add "," "+name+" "){^"Push is a<<v as a statement, not a method."}
?has(" length size count len "," "+name+" "){^"Length is |a|, not a method/field."}
?has(" pop "," "+name+" "){^"Pop is pop(a), a builtin function."}
?has(" sort "," "+name+" "){^"Sort in place with sort(a); sorted(a) returns a copy."}
?has(" reverse "," "+name+" "){^"Reverse with rev(a)."}
?has(" map "," "+name+" "){^"Map is map(a,f) with a $function name, not a method."}
?has(" filter "," "+name+" "){^"Filter is flt(a,f) with a $function name."}
?has(" join "," "+name+" "){^"Join is jn(a,sep)."}
?has(" split "," "+name+" "){^"Split is sp(s,sep)."}
?has(" upper toupper "," "+name+" "){^"Uppercase is up(s)."}
?has(" lower tolower "," "+name+" "){^"Lowercase is lo(s)."}
?has(" trim strip "," "+name+" "){^"Trim is tr(s)."}
?has(" replace "," "+name+" "){^"Replace is rep(s,old,new)."}
?has(" contains includes "," "+name+" "){^"Contains is has(s,sub); array membership is idx(a,v)>=0."}
?has(" startswith "," "+name+" "){^"Starts-with is pre(s,prefix)."}
?has(" endswith "," "+name+" "){^"Ends-with is suf(s,suffix)."}
?has(" keys "," "+name+" "){^"Map keys are mkeys(m)."}
?has(" tostring toString "," "+name+" "){^"Convert with ts(x)."}
?has(" charat "," "+name+" "){^"String index is s[i] or uat(s,i)."}
?has(" slice substring substr "," "+name+" "){^"Slice is s[lo:hi] / a[lo:hi]."}
?has(" indexof "," "+name+" "){^"Index search is idx(a,v)."}
?has(" concat "," "+name+" "){^"Concatenate with a+b (arrays) or s+t (strings)."}
?has(" get "," "+name+" "){^"Map get with default is mget(m,k,default)."}
?has(" clear remove delete "," "+name+" "){^"Delete a map key with mdel(m,k); arrays are rebuilt by slicing a[lo:hi]."}
^""
}
$a_suggest2(name:s,cands:as):s{
sug:=a_suggest(name,cands)
?sug!=""{^sug}
@c:cands{?c!=""&&(pre(name,c)||pre(c,name)){^c}}
^""
}
$a_fnhint(name:s,fi:i):s{
h:=a_aliasfn(name)
?h!=""{^h}
^a_hintfor(name,fi)
}
$a_varhint(name:s,fi:i):s{
h:=a_aliasvar(name)
?h!=""{^h}
^a_hintfor(name,fi)
}
$a_fieldhint(bt:s,fname:s,fnames:as):s{
sug:=a_suggest2(fname,fnames)
head:=""
?sug!=""{head:="Did you mean '"+sug+"'? "}
^head+"Fields of "+bt+": "+jn(fnames,", ")+"."
}
$a_methodsof(bt:s):as{
outv:as:=[]
owners:as:=[bt]
@e:a_embeds_of(bt){owners<<e}
@o:owners{
@f:fnames{
?pre(f,o+"."){
mn2:=f[|o|+1:]
?idx(outv,mn2)<0{outv<<mn2}
}
}
}
^outv
}
$a_methodhint(bt:s,mname:s):s{
methods:=a_methodsof(bt)
?|methods|==0{^bt+" has no methods yet; define $"+bt+"."+mname+"(...){...} first."}
sug:=a_suggest2(mname,methods)
head:=""
?sug!=""{head:="Did you mean '"+sug+"'? "}
^head+"Methods of "+bt+": "+jn(methods,", ")+". Define $"+bt+"."+mname+"(...){...} if it is new."
}
$a_nonstructmethodhint(bt:s,mname:s):s{
h:=a_methodalias(mname)
?h!=""{^h}
^"Methods only exist on %structs; "+bt+" operations are builtins f(x) (length |x|, push a<<v)."
}
$a_nonstructfieldhint(bt:s,fname:s):s{
h:=a_methodalias(fname)
?h!=""{^h}
^"Fields only exist on %structs; length is |x|, index is x[i]."
}

# ---- type_of --------------------------------------------------------------
$a_builttype(node:i,fi:i):s{
name:=nv[node];na:=nkids(node)
at:as:=[]
k:=0;~k<na{at<<a_typeof(kidat(node,k),fi);k+=1}
?name=="abs"{
?(na>=1)&&a_isin(at[0],"int float"){^at[0]}
^"unknown"
}
?a_isin(name,"min max"){
@t:at{?t=="float"{^"float"}}
?na>=1{^"int"}
^"unknown"
}
?a_isin(name,"sqrt pow floor ceil rdf tf jnum clock rnd sin cos tan asin acos atan atan2 log log10 exp sinh cosh tanh hypot"){^"float"}
?a_isin(name,"sort rev push err seed slp thr out lock unlock chsend chclose chsends"){^"void"}
?a_isin(name,"sorted sortcmp"){?na>=1{^at[0]}^"unknown"}
?name=="jparse"{^"int"}
?name=="jgeth"{^"string"}
?name=="jfree"{^"bool"}
?name=="mget"{?(na>=1){^a_elem(at[0])}^"unknown"}
?name=="mkeys"{?(na>=1)&&a_isimap(at[0]){^"ai"}^"as"}
?name=="chrecvt"{^"ai"}
?name=="tcprecvb"{^"ai"}
?name=="tlsrecvb"{^"ai"}
?a_isin(name,"zdef zinf zdefl zinfl csprng udprecvb tcprecvbt tlsrecvbt"){^"ai"}
?name=="chrecvts"{^"as"}
?name=="fut"{^"ui"}
?name=="futs"{^"us"}
?a_isin(name,"awaitts futsall sqlquery sqlqueryp"){^"as"}
?a_isin(name,"awaitt futall"){^"ai"}
?name=="sum"{
?(na>=1)&&(at[0]=="af"){^"float"}
^"int"
}
?name=="pop"{
?na>=1{^a_elem(at[0])}
^"unknown"
}
?a_isin(name,"sp args jarr jkeys ls"){^"as"}
?a_isin(name,"jn rd ts chr fr fe up lo tr rep cwd env jget jesc jobj hget hpost today date rxf rxr sh base dir ext rvs cap ttl apth home tmpd exe hhead sha256 md5 b64e b64d hex unhex uuid ex padl padr rpt hgeth hposth rln rdb chrecvs tcprecv tcprecvt tlsrecvt tcperr uat uchr uslice awaits futsrace hreq tlsrecv tlserr sqlerr memstat tlsget sha1 memcheck h2get h2post h2req h2ver h2last tlsalpn csprnghex csprngb64 udperr"){^"string"}
?a_isin(name,"rdi ti len ord sys pid hcode now rndi shc cnt fsz fmtm sgn join nproc spn lnew chnew chrecv chnews tcplisten tcpaccept tcpacceptt tcpconnect tcpsend tcpsendb tcpport ulen ucode await futrace tlslisten tlsaccept tlsacceptt tlsconnect tlsconnectv tlsconnecti tlslistenh2 tlsconnecth2 tlsconnecth2i tlssend tlssendb tlsport sqlopen memmark memreset udpconnect udpbind udpsendb udpsendto tlsstart tlsstarti"){^"int"}
?a_isin(name,"eof fw fa fx has pre suf alp dig aln spc js rxm mkd rm cp mv isd tty mhas mdel ltry chsendt chsendts hush tcpclose uvalid futdone assert assertm tlsclose sqlexec sqlexecp sqlclose tlsset udpclose"){^"bool"}
?name=="flt"{
?(na>=1)&&(a_isarray(at[0])){^at[0]}
^"unknown"
}
?name=="map"{
?na<1{^"unknown"}
last:=kidat(node,na-1)
?nk[last]!="Name"{^"unknown"}
fi2:=a_fnidx(nv[last]);?fi2<0{^"unknown"}
rt:=a_arrtype(fret[fi2])
?rt!=""{^rt}
^"unknown"
}
?name=="red"{
?na>=2{^at[1]}
^"unknown"
}
?name=="ok"{
?na>=1{
rt:=a_restype(at[0])
?rt!=""{^rt}
}
^"unknown"
}
?name=="bad"{^"unknown"}
?name=="trace"{^"string"}
?name=="idx"{^"int"}
?name=="clamp"{
@t:at{?t=="float"{^"float"}}
^"int"
}
^"unknown"
}
$a_typeof(node:i,fi:i):s{
?node<0{^"unknown"}
kind:=nk[node]
?kind=="Literal"{^naux[node]}
?kind=="Name"{
?fi>=0{
k:=a_lidx(fi,nv[node]);?k>=0{^a_ltype[k]}
}
?(a_isconst(nv[node]))&&(a_gidx(nv[node])<0){^"float"}
t:=a_scopetype(-1,nv[node])
?t!=""{^t}
^"unknown"
}
?kind=="StructLit"{
?a_isstruct(nv[node]){^nv[node]}
^"unknown"
}
?kind=="Field"{
bt:=a_typeof(kidat(node,0),fi)
?a_isresult(bt){
?nv[node]=="ok"{^"bool"}
?nv[node]=="val"{^a_elem(bt)}
?nv[node]=="err"{^"string"}
^"unknown"
}
?a_isstruct(bt){
@e:a_embeds_of(bt){?e==nv[node]{^nv[node]}}
ft:=structfieldtype(bt,nv[node])
?ft!=""{^ft}
}
^"unknown"
}
?kind=="UnaryOp"{
?nv[node]=="!"{^"bool"}
^a_typeof(kidat(node,0),fi)
}
?kind=="BinOp"{
^a_binop(nv[node],a_typeof(kidat(node,0),fi),a_typeof(kidat(node,1),fi))
}
?kind=="Call"{
?a_isbuiltin(nv[node]){^a_builttype(node,fi)}
fi2:=a_fnidx(nv[node])
?fi2<0&&pre(nv[node],".")&&nkids(node)>0{
bt:=a_typeof(kidat(node,0),fi)
mn:=nv[node][1:]
?a_isresult(bt){
elem:=a_elem(bt)
?(mn=="orelse")||(mn=="must"){^elem}
?((mn=="map")||(mn=="then"))&&(nkids(node)==2)&&(nk[kidat(node,1)]=="Name"){
ffi:=a_fnidx(nv[kidat(node,1)])
?ffi<0{^"unknown"}
?mn=="then"{^fret[ffi]}
rt:=a_restype(fret[ffi])
?rt!=""{^rt}
^"unknown"
}
^"unknown"
}
?a_isiface(bt){
ii:=a_iidx(bt)
k:=0;~k<a_imcount[ii]{
?a_imname[a_imstart[ii]+k]==mn{^a_imret[a_imstart[ii]+k]}
k+=1
}
^"unknown"
}
?a_isstruct(bt){
owner:=a_resolve_method(bt,mn)
?owner!=""{fi2:=a_fnidx(owner+"."+mn)}
}
}
?fi2>=0{^fret[fi2]}
^"unknown"
}
?kind=="ArrayLit"{
?nkids(node)==0{^"unknown"}
elem:="unknown"
k:=0;~k<nkids(node){elem:=a_common(elem,a_typeof(kidat(node,k),fi));k+=1}
rt:=a_arrtype(elem)
?rt!=""{^rt}
^"unknown"
}
?kind=="MapLit"{
?nkids(node)==0{^"unknown"}
val:="unknown"
k:=1;~k<nkids(node){val:=a_common(val,a_typeof(kidat(node,k),fi));k+=2}
prefix:="m";?a_isin(a_typeof(kidat(node,0),fi),"int bool"){prefix:="n"}
rt:=a_maptype2(val,prefix)
?rt!=""{^rt}
^"unknown"
}
?kind=="Index"{
bt:=a_typeof(kidat(node,0),fi)
?a_iscomp(bt){^a_elem(bt)}
?bt=="string"{^"string"}
^"unknown"
}
?kind=="Slice"{^a_typeof(kidat(node,0),fi)}
?kind=="Length"{^"int"}
^"unknown"
}
$typeof(node:i,scope:s):s{^a_typeof(node,a_scopefi(scope))}

# ---- collect --------------------------------------------------------------
# scope (fi=-1 global, warna local) mein var banao/update karo (annotation unify)
$a_collect_var(fi:i,name:s,ann:s){
*gname,gtype,a_lname,a_ltype,a_lfn
t:=ann;?t==""{t:="unknown"}
?fi<0{
k:=a_gidx(name)
?k>=0{gtype[k]:=a_unify(gtype[k],t)}:{gname<<name;gtype<<t}
}:{
k:=a_lidx(fi,name)
?k>=0{a_ltype[k]:=a_unify(a_ltype[k],t)}:{a_lname<<name;a_ltype<<t;a_lfn<<fi;a_lbase[fi]+=1}
}
}
$a_setdefault_var(fi:i,name:s,t:s){
*gname,gtype,a_lname,a_ltype,a_lfn
?fi<0{
?a_gidx(name)<0{gname<<name;gtype<<t}
}:{
?a_lidx(fi,name)<0{a_lname<<name;a_ltype<<t;a_lfn<<fi;a_lbase[fi]+=1}
}
}
$a_collect_block(node:i,fi:i){
?node<0{^}
?nk[node]=="Block"{a_collect_stmts(node,0,fi)}:{a_collect_stmt(node,fi)}
}
$a_collect_stmts(parent:i,start:i,fi:i){
c:=nkid[parent];k:=0
~k<start{c:=nnext[c];k+=1}
~c!=-1{nx:=nnext[c];a_collect_stmt(c,fi);c:=nx}
}
$a_collect_stmt(stmt:i,fi:i){
?stmt<0{^}
kind:=nk[stmt]
?kind=="Assign"{
?(a_isgdecl(fi,nv[stmt]))==false{a_collect_var(fi,nv[stmt],naux2[stmt])}
^
}
?kind=="ForRange"{
?(a_isgdecl(fi,nv[stmt]))==false{a_setdefault_var(fi,nv[stmt],"int")}
a_collect_block(kidat(stmt,nkids(stmt)-1),fi);^
}
?kind=="ForEach"{
?(a_isgdecl(fi,nv[stmt]))==false{a_setdefault_var(fi,nv[stmt],"unknown")}
a_collect_block(kidat(stmt,1),fi);^
}
?kind=="If"{
a_collect_block(kidat(stmt,1),fi)
?nkids(stmt)>2{a_collect_block(kidat(stmt,2),fi)}
^
}
?kind=="While"{a_collect_block(kidat(stmt,1),fi);^}
?kind=="Try"{
a_collect_block(kidat(stmt,0),fi)
?nkids(stmt)>1{a_collect_block(kidat(stmt,1),fi)}
^
}
?kind=="Match"{
k:=1;~k<nkids(stmt){
csn:=kidat(stmt,k)
a_collect_block(kidat(csn,nkids(csn)-1),fi)
k+=1
}
^
}
?kind=="Block"{a_collect_stmts(stmt,0,fi);^}
}
$a_find_gdecls(node:i,fi:i){
*a_gdname,a_gdfn
?node<0{^}
kind:=nk[node]
?(kind=="FuncDef")||(kind=="StructDef"){^}
?kind=="GlobalDecl"{
k:=0;~k<nkids(node){
nm:=nv[kidat(node,k)]
?(a_isgdecl(fi,nm))==false{a_gdname<<nm;a_gdfn<<fi}
k+=1
}
^
}
c:=nkid[node];~c!=-1{nx:=nnext[c];a_find_gdecls(c,fi);c:=nx}
}
$a_visit_struct(name:s,stack:as){
si:=a_sidx(name);?si<0{^}
?a_sdone[si]{^}
@s:stack{
?s==name{
msg:="struct cycle hai: "+jn(stack," -> ")+" -> "+name+" (struct)"
a_fail(msg,a_snode_of(si),"")
^
}
}
ns:as:=[]
@s:stack{ns<<s}
ns<<name
k:=0;~k<a_sfcount[si]{
ft:=a_sftype[a_sfstart[si]+k]
?a_isstruct(ft){
a_visit_struct(ft,ns)
?aerrmsg!=""{^}
}
k+=1
}
a_sdone[si]:=true
}
$a_snode_of(si:i):i{
?(si>=0)&&(si<|a_snode|){^a_snode[si]}
^-1
}
# interface methods (embedded interfaces samet) target ii mein jodo
$a_add_iface_methods(inamev:s,ii:i,stack:as){
*a_imname,a_imptypes,a_imret,a_imcount
@s:stack{
?s==inamev{
a_fail("interface cycle hai: "+jn(stack," -> ")+" -> "+inamev+" (struct)",a_inode[ii],"")
^
}
}
src:=a_iidx(inamev)
?src<0{
a_fail("interface '"+inamev+"' define nahi hai (struct)",a_inode[ii],"")
^
}
ns:as:=[]
@s:stack{ns<<s}
ns<<inamev
stmt:=a_inode[src]
i:=0;~i<nkids(stmt){
fdn:=kidat(stmt,i);i+=1
?pre(nv[fdn],"+"){
a_add_iface_methods(nv[fdn][1:],ii,ns)
?aerrmsg!=""{^}
~~
}
sig:=sp(naux[fdn],">")
# duplicate method: same signature ok, alag signature error
dup:=-1
k:=0;~k<a_imcount[ii]{
?a_imname[a_imstart[ii]+k]==nv[fdn]{dup:=k}
k+=1
}
?dup>=0{
?(a_imptypes[a_imstart[ii]+dup]!=sig[0])||(a_imret[a_imstart[ii]+dup]!=sig[1]){
a_fail("interface '"+iname[ii]+"' mein method '"+nv[fdn]+"' ke do alag signature hain (struct)",a_inode[ii],"")
^
}
~~
}
a_imname<<nv[fdn];a_imptypes<<sig[0];a_imret<<sig[1];a_imcount[ii]+=1
}
}
$a_type_base(t:s):s{
basev:=t
~(|basev|>=2)&&has(" a m n r "," "+basev[0]+" "){
basev:=basev[1:]
?has(" i f s b "," "+basev+" "){^basev}
}
^basev
}
# embedded fields flatten karo (recursive); a_sfstart/a_sfcount set hota hai
$a_flatten(name:s,stack:as){
*a_sfname,a_sftype,a_sfstart,a_sfcount
si:=a_sidx(name)
?a_sfcount[si]>=0{^}
@s:stack{
?s==name{
a_fail("struct cycle hai: "+jn(stack," -> ")+" -> "+name+" (struct)",a_snode[si],"")
^
}
}
ns:as:=[]
@s:stack{ns<<s}
ns<<name
stmt:=a_snode[si]
fnames:as:=[]
ftypes:as:=[]
i:=0;~i<nkids(stmt){
fdn:=kidat(stmt,i);i+=1
?pre(nv[fdn],"+"){
emb:=nv[fdn][1:]
?a_sidx(emb)<0{
a_fail("struct '"+name+"' ka embedded '"+emb+"' define nahi hai (struct)",stmt,"Define it first: %"+emb+"{...}")
^
}
a_flatten(emb,ns)
?aerrmsg!=""{^}
esi:=a_sidx(emb)
k:=0;~k<a_sfcount[esi]{
fnames<<a_sfname[a_sfstart[esi]+k]
ftypes<<a_sftype[a_sfstart[esi]+k]
k+=1
}
}:{fnames<<nv[fdn];ftypes<<naux[fdn]}
}
i:=0;~i<|fnames|{
j:=i+1;~j<|fnames|{
?fnames[i]==fnames[j]{
a_fail("struct '"+name+"' mein duplicate field '"+fnames[i]+"' hai (embedded field se takra raha hai)",stmt,"")
^
}
j+=1
}
i+=1
}
a_sfstart[si]:=|a_sfname|
a_sfcount[si]:=|fnames|
@x:fnames{a_sfname<<x}
@x:ftypes{a_sftype<<x}
}
$a_collect(root:i){
*sname,a_sfstart,a_sfcount,a_sfname,a_sftype,a_sdone,a_snode
*iname,a_imstart,a_imcount,a_imname,a_imptypes,a_imret,a_inode
*a_embstruct,a_embname,a_implstruct,a_implname
*fnames,fnode,fret,a_fpstart,a_fpcount,a_fpname,a_fptype,a_fpann
*a_lname,a_ltype,a_lfn,a_lstart,a_lbase,a_ltail
# 1) interfaces (%%Name)
k:=0;~k<nkids(root){
stmt:=kidat(root,k);k+=1
?(nk[stmt]!="StructDef")||(pre(nv[stmt],"%")==false){~~}
nm:=nv[stmt][1:]
?(a_iidx(nm)>=0)||(a_sidx(nm)>=0){a_fail("interface '"+nm+"' do baar define hua hai",stmt,"");^}
?(a_isbuiltin(nm))||(a_isconst(nm)){a_fail("'"+nm+"' reserved naam hai",stmt,"");^}
iname<<nm;a_inode<<stmt
a_imstart<<|a_imname|;a_imcount<<0
}
ii:=0;~ii<|iname|{
empty:as:=[]
a_imstart[ii]=|a_imname|
a_add_iface_methods(iname[ii],ii,empty)
?aerrmsg!=""{^}
k:=0;~k<a_imcount[ii]{
pts:=a_imptypes[a_imstart[ii]+k]
retv:=a_imret[a_imstart[ii]+k]
alltypes:as:=[]
?pts!=""{@x:sp(pts,","){alltypes<<x}}
alltypes<<retv
@t:alltypes{
?(a_isin(t,"int float string bool void"))==false&&(a_iscomp(t))==false&&(a_isresult(t))==false&&(a_isiface(t))==false&&(ord(t,0)<65||ord(t,0)>90){
a_fail("interface '"+iname[ii]+"' ke method '"+a_imname[a_imstart[ii]+k]+"' ka type '"+t+"' define nahi hai (struct)",a_inode[ii],"");^
}
}
?has(","+pts+",",",void,"){
a_fail("interface '"+iname[ii]+"' ke method '"+a_imname[a_imstart[ii]+k]+"' ka parameter void nahi ho sakta",a_inode[ii],"");^
}
k+=1
}
ii+=1
}
# 2) structs (%Name[:Iface,...]{field:type,+Embedded})
k:=0;~k<nkids(root){
stmt:=kidat(root,k);k+=1
?(nk[stmt]!="StructDef")||pre(nv[stmt],"%"){~~}
parts:=sp(nv[stmt],":")
nm:=parts[0]
?(a_sidx(nm)>=0)||(a_iidx(nm)>=0){a_fail("struct '"+nm+"' do baar define hua hai",stmt,"");^}
?(a_isbuiltin(nm))||(a_isconst(nm)){a_fail("'"+nm+"' reserved naam hai",stmt,"");^}
sname<<nm;a_snode<<stmt;a_sdone<<false
a_sfstart<<0;a_sfcount<<-1
?|parts|>1{
@inn:sp(parts[1],","){a_implstruct<<nm;a_implname<<inn}
}
i:=0;~i<nkids(stmt){
fdn:=kidat(stmt,i)
?pre(nv[fdn],"+"){a_embstruct<<nm;a_embname<<nv[fdn][1:]}
i+=1
}
}
k:=0;~k<|a_implstruct|{
?a_iidx(a_implname[k])<0{
a_fail("struct '"+a_implstruct[k]+"' ka interface '"+a_implname[k]+"' define nahi hai (struct)",a_snode[a_sidx(a_implstruct[k])],"Define it first: %%"+a_implname[k]+"{...}");^
}
k+=1
}
# interface method types jo struct naam lete hain, ab verify karo
ii:=0;~ii<|iname|{
k:=0;~k<a_imcount[ii]{
pts:=a_imptypes[a_imstart[ii]+k]
alltypes:as:=[]
?pts!=""{@x:sp(pts,","){alltypes<<x}}
alltypes<<a_imret[a_imstart[ii]+k]
@t:alltypes{
basev:=a_type_base(t)
?(ord(basev,0)>=65)&&(ord(basev,0)<=90)&&(a_sidx(basev)<0)&&(a_iidx(basev)<0){
a_fail("interface '"+iname[ii]+"' ke method '"+a_imname[a_imstart[ii]+k]+"' ka type '"+t+"' define nahi hai (struct)",a_inode[ii],"");^
}
}
k+=1
}
ii+=1
}
# embedded fields flatten
si:=0;~si<|sname|{
empty:as:=[]
a_flatten(sname[si],empty)
?aerrmsg!=""{^}
si+=1
}
# 3) struct field types
si:=0;~si<|sname|{
k:=0;~k<a_sfcount[si]{
fname:=a_sfname[a_sfstart[si]+k];ftype:=a_sftype[a_sfstart[si]+k]
?(a_isin(ftype,"int float string bool void"))==false&&(a_iscomp(ftype))==false&&(a_isresult(ftype))==false&&(a_isstruct(ftype))==false&&(a_isiface(ftype))==false{
a_fail("struct '"+sname[si]+"' ke field '"+fname+"' ka type '"+ftype+"' define nahi hai (struct)",a_snode[si],"");^
}
?ftype=="void"{
a_fail("struct field '"+fname+"' void nahi ho sakta",a_snode[si],"");^
}
k+=1
}
si+=1
}
# by-value struct cycles
si:=0;~si<|sname|{
empty:as:=[]
a_visit_struct(sname[si],empty)
?aerrmsg!=""{^}
si+=1
}
# 4) functions
k:=0;~k<nkids(root){
stmt:=kidat(root,k);k+=1
?nk[stmt]!="FuncDef"{~~}
nm:=nv[stmt]
?(a_isbuiltin(nm))||(a_isconst(nm))||(a_isstruct(nm))||(a_isiface(nm)){
a_fail("'"+nm+"' reserved naam hai (built-in function)",stmt,"");^
}
?a_fnidx(nm)>=0{a_fail("function '"+nm+"' do baar define hua hai",stmt,"");^}
?has(nm,".")&&a_sidx(sp(nm,".")[0])<0{
?a_iidx(sp(nm,".")[0])>=0{
a_fail("method '"+nm+"' interface par define nahi hota; concrete struct par define karo (struct)",stmt,"");^
}
a_fail("method '"+nm+"' ka struct '"+sp(nm,".")[0]+"' define nahi hai (struct)",stmt,"");^
}
pc:=ti(naux2[stmt])
i:=0;~i<pc{
j:=i+1;~j<pc{
?nv[kidat(stmt,i)]==nv[kidat(stmt,j)]{
a_fail("function '"+nm+"' mein duplicate parameter hai",stmt,"");^
}
j+=1
}
i+=1
}
fnames<<nm;fnode<<stmt
rt:=naux[stmt];?rt==""{rt:="unknown"}
fret<<rt
a_fpstart<<|a_fpname|;a_fpcount<<pc
a_lstart<<0;a_lbase<<0
i:=0;~i<pc{
pm:=kidat(stmt,i)
a_fpname<<nv[pm];a_fpann<<naux[pm]
pt:=naux[pm];?pt==""{pt:="unknown"}
a_fptype<<pt
i+=1
}
}
# 5) main (global) vars: FuncDef ke alawa sab top-level statements
k:=0;~k<nkids(root){
stmt:=kidat(root,k);k+=1
?nk[stmt]!="FuncDef"{a_collect_stmt(stmt,-1)}
}
# 6) har function: *global decls + locals (params pehle)
fi:=0;~fi<|fnames|{
stmt:=fnode[fi]
i:=a_fpcount[fi]
~i<nkids(stmt){a_find_gdecls(kidat(stmt,i),fi);i+=1}
# *global checks (declaration order mein)
k:=0;~k<|a_gdname|{
?a_gdfn[k]==fi{
gn:=a_gdname[k]
?a_isparam(fi,gn){a_fail("*global '"+gn+"' parameter bhi hai",stmt,"");^}
?a_gidx(gn)<0{a_fail("*global '"+gn+"' top level par define nahi hai",stmt,"");^}
}
k+=1
}
a_lstart[fi]:=|a_lname|
i:=0;~i<a_fpcount[fi]{
a_lname<<a_fpname[a_fpstart[fi]+i]
pt:=a_fpann[a_fpstart[fi]+i];?pt==""{pt:="unknown"}
a_ltype<<pt;a_lfn<<fi;a_lbase[fi]+=1
i+=1
}
a_collect_stmts(stmt,a_fpcount[fi],fi)
fi+=1
}
a_ltail:=|a_lname|
}

# ---- inference --------------------------------------------------------------
$a_upd(fi:i,name:s,newt:s):b{
*gname,gtype,a_lname,a_ltype,a_lfn
?newt=="unknown"{^false}
?fi<0{
k:=a_gidx(name)
?k<0{gname<<name;gtype<<newt;^true}
merged:=a_unify(gtype[k],newt)
?gtype[k]!=merged{gtype[k]:=merged;^true}
^false
}
k:=a_lidx(fi,name)
?k<0{a_lname<<name;a_ltype<<newt;a_lfn<<fi;^true}
merged:=a_unify(a_ltype[k],newt)
?a_ltype[k]!=merged{a_ltype[k]:=merged;^true}
^false
}
# Python _has_value_return: Match cases ke andar nahi dekhta (parity ke liye waisa hi)
$a_hasvalret_block(node:i):b{
?node<0{^false}
?nk[node]=="Block"{^a_hasvalret_stmts(node,0)}
^a_hasvalret_stmt(node)
}
$a_hasvalret_stmts(parent:i,start:i):b{
c:=nkid[parent];k:=0
~k<start{c:=nnext[c];k+=1}
~c!=-1{
?a_hasvalret_stmt(c){^true}
c:=nnext[c]
}
^false
}
$a_hasvalret_stmt(stmt:i):b{
kind:=nk[stmt]
?(kind=="Return")&&(nkids(stmt)>0){^true}
?kind=="If"{
?a_hasvalret_block(kidat(stmt,1)){^true}
?nkids(stmt)>2{^a_hasvalret_block(kidat(stmt,2))}
^false
}
?(kind=="While")||(kind=="ForEach"){^a_hasvalret_block(kidat(stmt,1))}
?kind=="Try"{
?a_hasvalret_block(kidat(stmt,0)){^true}
?nkids(stmt)>1{^a_hasvalret_block(kidat(stmt,1))}
^false
}
?kind=="ForRange"{^a_hasvalret_block(kidat(stmt,nkids(stmt)-1))}
?kind=="Block"{^a_hasvalret_stmts(stmt,0)}
^false
}
# subtree ke saare Call sites se parameter types pin karo (Python _calls_in)
$a_calls_in(node:i,fi:i):b{
changed:=false
?node<0{^false}
?nk[node]=="Call"{
ti2:=a_fnidx(nv[node])
?ti2<0&&pre(nv[node],".")&&nkids(node)>0{
bt0:=a_typeof(kidat(node,0),fi)
?(a_isresult(bt0))&&has(" .map .then "," "+nv[node]+" ")&&(nkids(node)==2)&&(nk[kidat(node,1)]=="Name"){
ffi:=a_fnidx(nv[kidat(node,1)])
?(ffi>=0)&&(a_fpcount[ffi]==1)&&(a_fpann[a_fpstart[ffi]]==""){
merged:=a_unify(a_fptype[a_fpstart[ffi]],a_elem(bt0))
?a_fptype[a_fpstart[ffi]]!=merged{
a_fptype[a_fpstart[ffi]]:=merged;changed:=true
}
}
}:?a_isstruct(bt0){
owner:=a_resolve_method(bt0,nv[node][1:])
?owner!=""{ti2:=a_fnidx(owner+nv[node])}
}
}
?ti2>=0{
lim:=min(nkids(node),a_fpcount[ti2])
i:=0;~i<lim{
?a_fpann[a_fpstart[ti2]+i]==""{
t:=a_typeof(kidat(node,i),fi)
merged:=a_unify(a_fptype[a_fpstart[ti2]+i],t)
?a_fptype[a_fpstart[ti2]+i]!=merged{
a_fptype[a_fpstart[ti2]+i]:=merged;changed:=true
}
}
i+=1
}
}
}
c:=nkid[node]
~c!=-1{
nx:=nnext[c]
c2:=a_calls_in(c,fi)
?c2{changed:=true}
c:=nx
}
^changed
}
$a_infer_block(node:i,fi:i):b{
?node<0{^false}
?nk[node]=="Block"{^a_infer_stmts(node,0,fi)}
^a_infer_stmt(node,fi)
}
$a_infer_stmts(parent:i,start:i,fi:i):b{
changed:=false
c:=nkid[parent];k:=0
~k<start{c:=nnext[c];k+=1}
~c!=-1{
nx:=nnext[c]
c2:=a_infer_stmt(c,fi)
?c2{changed:=true}
c:=nx
}
^changed
}
$a_infer_stmt(stmt:i,fi:i):b{
changed:=false
kind:=nk[stmt]
?kind=="Assign"{
?(a_isgdecl(fi,nv[stmt]))==false{
t:=a_typeof(kidat(stmt,0),fi)
?naux[stmt]!="="{
cur:=a_scopetype(fi,nv[stmt]);?cur==""{cur:="unknown"}
# scope mein na ho to Python bhi unknown leta hai (global nahi)
?fi>=0{lk:=a_lidx(fi,nv[stmt]);?lk<0{cur:="unknown"}:{cur:=a_ltype[lk]}}
t:=a_binop(naux[stmt][0],cur,t)
}
use:=naux2[stmt];?use==""{use:=t}
c2:=a_upd(fi,nv[stmt],use);?c2{changed:=true}
}
}:?kind=="Return"{
?(fi>=0)&&(nkids(stmt)>0){
t:=a_typeof(kidat(stmt,0),fi)
merged:=a_unify(fret[fi],t)
?fret[fi]!=merged{fret[fi]:=merged;changed:=true}
}
}:?kind=="ForRange"{
c2:=a_upd(fi,nv[stmt],"int");?c2{changed:=true}
c3:=a_infer_block(kidat(stmt,nkids(stmt)-1),fi);?c3{changed:=true}
}:?kind=="ForEach"{
it:=a_typeof(kidat(stmt,0),fi)
elem:="unknown"
?a_isarray(it){elem:=a_elem(it)}:?a_ismap(it){elem:=a_keytype(it)}:?it=="string"{elem:="string"}
c2:=a_upd(fi,nv[stmt],elem);?c2{changed:=true}
c3:=a_infer_block(kidat(stmt,1),fi);?c3{changed:=true}
}:?kind=="PushStmt"{
basev:=kidat(stmt,0)
?(nk[basev]=="Name")&&(a_isgdecl(fi,nv[basev]))==false{
et:=a_typeof(kidat(stmt,1),fi)
at2:=a_arrtype(et)
?at2!=""{c2:=a_upd(fi,nv[basev],at2);?c2{changed:=true}}
}
}:?(kind=="If"){
c2:=a_infer_block(kidat(stmt,1),fi);?c2{changed:=true}
?nkids(stmt)>2{c3:=a_infer_block(kidat(stmt,2),fi);?c3{changed:=true}}
}:?kind=="While"{
c2:=a_infer_block(kidat(stmt,1),fi);?c2{changed:=true}
}:?kind=="Try"{
c2:=a_infer_block(kidat(stmt,0),fi);?c2{changed:=true}
?nkids(stmt)>1{c3:=a_infer_block(kidat(stmt,1),fi);?c3{changed:=true}}
}:?kind=="Match"{
k:=1;~k<nkids(stmt){
csn:=kidat(stmt,k)
c2:=a_infer_block(kidat(csn,nkids(csn)-1),fi);?c2{changed:=true}
k+=1
}
}:?kind=="Block"{
c2:=a_infer_stmts(stmt,0,fi);?c2{changed:=true}
}
?kind=="If"||kind=="While"||kind=="ForEach"||kind=="Match"{
c9:=a_calls_in(kidat(stmt,0),fi);?c9{changed:=true}
}:?kind=="ForRange"{
hk:=0;~hk<nkids(stmt)-1{
c9:=a_calls_in(kidat(stmt,hk),fi);?c9{changed:=true}
hk+=1
}
}:?kind!="Block"&&kind!="Try"{
# Block/Try: body stmts apne calls khud visit karte hain
c9:=a_calls_in(stmt,fi);?c9{changed:=true}
}
^changed
}
$a_infer_once(root:i):b{
changed:=false
k:=0;~k<nkids(root){
stmt:=kidat(root,k);k+=1
?nk[stmt]=="FuncDef"{
fi:=a_fnidx(nv[stmt])
c2:=a_infer_stmts(stmt,a_fpcount[fi],fi);?c2{changed:=true}
}:{
c2:=a_infer_stmt(stmt,-1);?c2{changed:=true}
}
}
^changed
}
$a_infer(root:i){
iter:=0
~iter<30{
iter+=1
?(a_infer_once(root))==false{!!}
}
# defaults: unknown -> int; return unknown -> void/int
k:=0;~k<|gtype|{?gtype[k]=="unknown"{gtype[k]:="int"};k+=1}
k:=0;~k<|a_ltype|{?a_ltype[k]=="unknown"{a_ltype[k]:="int"};k+=1}
fi:=0;~fi<|fnames|{
i:=0;~i<a_fpcount[fi]{
?a_fptype[a_fpstart[fi]+i]=="unknown"{a_fptype[a_fpstart[fi]+i]:="int"}
i+=1
}
?fret[fi]=="unknown"{
?a_hasvalret_stmts(fnode[fi],a_fpcount[fi]){fret[fi]:="int"}:{fret[fi]:="void"}
}
i:=0;~i<a_fpcount[fi]{
lk:=a_lidx(fi,a_fpname[a_fpstart[fi]+i])
?lk>=0{a_ltype[lk]:=a_fptype[a_fpstart[fi]+i]}
i+=1
}
fi+=1
}
}

# ---- check ------------------------------------------------------------------
$a_need(cond:b,name:s,msg:s,node:i){
?cond==false{a_fail("builtin '"+name+"': "+msg,node,"")}
}
$a_check_higher(node:i,at:as){
name:=nv[node];na:=nkids(node)
fnarg:=kidat(node,na-1)
?(nk[fnarg]!="Name")||(a_fnidx(nv[fnarg])<0){
a_fail("builtin '"+name+"' ka aakhri argument $function ka naam hona chahiye",node,"Define $f(x){...} first, then "+name+"(a,f).")
^
}
tfi:=a_fnidx(nv[fnarg]);fnm:=fnames[tfi]
?(a_isarray(at[0]))==false{
a_fail("builtin '"+name+"': pehla argument array chahiye",node,"");^
}
elem:=a_elem(at[0])
?a_isin(name,"map flt"){
?(a_fpcount[tfi]!=1)||(a_compat_exact(a_fptype[a_fpstart[tfi]],elem)==false){
a_fail("builtin '"+name+"': function '"+fnm+"' ko 1 "+elem+" argument chahiye",node,"");^
}
?name=="map"{
?fret[tfi]=="void"{
a_fail("builtin 'map': function '"+fnm+"' value wapas kare, "+fret[tfi]+" karta hai",node,"");^
}
}:{
?(a_isin(fret[tfi],"bool int"))==false{
a_fail("builtin 'flt': function '"+fnm+"' bool wapas kare, "+fret[tfi]+" karta hai",node,"");^
}
}
}:{
acc:=at[1]
?(a_fpcount[tfi]!=2)||(a_compat_exact(a_fptype[a_fpstart[tfi]],acc)==false)||(a_compat_exact(a_fptype[a_fpstart[tfi]+1],elem)==false)||(a_compat_exact(acc,fret[tfi])==false){
a_fail("builtin 'red': function '"+fnm+"' ko ("+acc+","+elem+")->"+acc+" hona chahiye",node,"");^
}
}
}
$a_check_builtin(node:i,fi:i){
name:=nv[node];na:=nkids(node);bi:=a_bidx(name)
?(na<bmin[bi])||(na>bmax[bi]){
a_fail("builtin '"+name+"' ko "+ts(bmin[bi])+" argument chahiye, "+ts(na)+" diye",node,"")
^
}
lim:=na
?a_isin(name,"map flt red sortcmp"){lim:=na-1}
k:=0;?a_isin(name,"spn fut futs"){k:=1}
~k<lim{
a_check_expr(kidat(node,k),fi)
?aerrmsg!=""{^}
k+=1
}
at:as:=[]
k:=0;~k<na{at<<a_typeof(kidat(node,k),fi);k+=1}
?a_isin(name,"abs sqrt floor ceil sin cos tan asin acos atan log log10 exp sinh cosh tanh sgn"){
a_need(a_isin(at[0],"int float"),name,"number chahiye",node);^
}
?a_isin(name,"min max pow atan2 hypot"){
okb:=true;@t:at{?a_isin(t,"int float")==false{okb:=false}}
a_need(okb,name,"numbers chahiye",node);^
}
?a_isin(name,"sort rev pop"){
a_need(a_isarray(at[0]),name,"array chahiye",node);?aerrmsg!=""{^}
?name=="sort"{
a_need(a_isin(at[0],"ai af as ab"),name,"sort sirf ai/af/as/ab par chalta hai (struct array nahi)",node);?aerrmsg!=""{^}
}
?a_isin(name,"sort rev"){
a_need(nk[kidat(node,0)]=="Name",name,"sort/rev sirf variable par chalta hai (in-place)",node)
}
^
}
?name=="sorted"{a_need(a_isin(at[0],"ai af as ab"),name,"sorted sirf ai/af/as/ab par chalta hai (struct array nahi)",node);^}
?name=="sortcmp"{
a_need(a_isin(at[0],"ai af as"),name,"sortcmp sirf ai/af/as par chalta hai",node);?aerrmsg!=""{^}
a_need(nk[kidat(node,0)]=="Name",name,"sortcmp sirf variable par chalta hai (in-place)",node);?aerrmsg!=""{^}
cmpnode:=kidat(node,1)
a_need(nk[cmpnode]=="Name"&&a_fnidx(nv[cmpnode])>=0,name,"sortcmp(a, cmp) mein cmp ek $function ka naam ho",node);?aerrmsg!=""{^}
cfi:=a_fnidx(nv[cmpnode]);elem:=a_elem(at[0])
a_need(a_fpcount[cfi]==2&&a_fptype[a_fpstart[cfi]]==elem&&a_fptype[a_fpstart[cfi]+1]==elem&&fret[cfi]=="int",name,"cmp ko ("+elem+","+elem+")->int hona chahiye",node)
^
}
?name=="jparse"{a_need(at[0]=="string",name,"jparse(string) chahiye",node);^}
?name=="jgeth"{a_need(at[0]=="int"&&at[1]=="string",name,"jgeth(handle, path) chahiye",node);^}
?name=="jfree"{a_need(at[0]=="int",name,"jfree(handle) chahiye",node);^}
?name=="memreset"{a_need(at[0]=="int",name,"memreset(mark) chahiye",node);^}
?name=="tlsset"{a_need(at[0]=="string"&&at[1]=="string",name,"tlsset(key, value) chahiye",node);^}
?name=="tlsget"{a_need(at[0]=="string",name,"tlsget(key) chahiye",node);^}
?name=="sum"{a_need(a_isin(at[0],"ai af"),name,"ai/af array chahiye",node);^}
?name=="sp"{a_need((at[0]=="string")&&(at[1]=="string"),name,"sp(string, separator) chahiye",node);^}
?name=="jn"{a_need((at[0]=="as")&&(at[1]=="string"),name,"jn(as array, separator) chahiye",node);^}
?name=="len"{a_need((a_iscomp(at[0]))||(at[0]=="string"),name,"array/map/string chahiye",node);^}
?name=="push"{
a_need(a_isarray(at[0]),name,"pehla argument array chahiye",node);?aerrmsg!=""{^}
a_need(nk[kidat(node,0)]=="Name",name,"push sirf variable par chalta hai",node);?aerrmsg!=""{^}
?a_isarray(at[0]){
a_need(a_compatvalue(a_elem(at[0]),kidat(node,1),fi),name,"array "+at[0]+" mein "+at[1]+" nahi daal sakte",node)
}
^
}
?a_isin(name,"ti tf"){a_need(a_isin(at[0],"int float bool string"),name,"number/string chahiye",node);^}
?name=="ts"{
a_need((at[0]!="void")&&(a_isstruct(at[0])==false)&&(a_iscomp(at[0])==false)&&(a_isresult(at[0])==false)&&(a_isiface(at[0])==false),name,"void/struct/array/map ko string nahi bana sakte",node);^
}
?name=="ok"{a_need(at[0]!="void",name,"ok(void) nahi ho sakta",node);^}
?name=="bad"{a_need(at[0]=="string",name,"bad(string message) chahiye",node);^}
?a_isin(name,"fr fx"){a_need(at[0]=="string",name,name+"(path) chahiye",node);^}
?a_isin(name,"fw fa"){
a_need((at[0]=="string")&&(at[1]=="string"),name,name+"(path, content) chahiye",node);^
}
?a_isin(name,"up lo tr env"){a_need(at[0]=="string",name,name+"(string) chahiye",node);^}
?a_isin(name,"has pre suf"){
a_need((at[0]=="string")&&(at[1]=="string"),name,name+"(string, string) chahiye",node);^
}
?name=="rep"{
a_need((at[0]=="string")&&(at[1]=="string")&&(at[2]=="string"),name,"rep(string, old, new) chahiye",node);^
}
?name=="idx"{
a_need(a_isarray(at[0]),name,"idx(array, value) chahiye",node);?aerrmsg!=""{^}
?a_isarray(at[0]){
a_need(a_compatvalue(a_elem(at[0]),kidat(node,1),fi),name,"idx value ka type array element jaisa hona chahiye",node)
}
^
}
?name=="err"{a_need(at[0]=="string",name,"err(string) chahiye",node);^}
?name=="sys"{a_need(at[0]=="string",name,"sys(string) chahiye",node);^}
?name=="ord"{
okb:=(at[0]=="string")&&((na==1)||a_isin(at[1],"int bool"))
a_need(okb,name,"ord(string[, index]) chahiye",node);^
}
?name=="chr"{a_need(a_isin(at[0],"int bool"),name,"chr(int code) chahiye",node);^}
?a_isin(name,"alp dig aln spc"){
a_need(a_isin(at[0],"string int bool"),name,name+"(char string ya code) chahiye",node);^
}
?a_isin(name,"js jesc hget hcode h2get h2ver date sh shc ls mkd rm isd base dir ext rvs cap ttl apth hhead sha256 md5 b64e b64d hex unhex fsz fmtm thr out"){
a_need(at[0]=="string",name,name+"(string) chahiye",node);^
}
?a_isin(name,"jget jnum jarr hpost h2post rxm rxf cp mv cnt"){
a_need((at[0]=="string")&&(at[1]=="string"),name,name+"(string, string) chahiye",node);^
}
?name=="jkeys"{
okb:=(at[0]=="string")&&((na==1)||(at[1]=="string"))
a_need(okb,name,"jkeys(json[, path]) chahiye",node);^
}
?name=="jobj"{a_need((at[0]=="as")&&(at[1]=="as"),name,"jobj(as keys, as values) chahiye",node);^}
?name=="rxr"{
a_need((at[0]=="string")&&(at[1]=="string")&&(at[2]=="string"),name,"rxr(string, pattern, replacement) chahiye",node);^
}
?name=="seed"{a_need(a_isin(at[0],"int bool"),name,"seed(int) chahiye",node);^}
?name=="rndi"{
a_need((a_isin(at[0],"int bool"))&&(a_isin(at[1],"int bool")),name,"rndi(int lo, int hi) chahiye",node);^
}
?a_isin(name,"csprng csprnghex csprngb64"){
a_need(a_isin(at[0],"int bool"),name,name+"(int n) chahiye",node);^
}
?a_isin(name,"csprng csprnghex csprngb64"){
a_need(a_isin(at[0],"int bool"),name,name+"(int n) chahiye",node);^
}
?name=="clamp"{
okb:=true;@t:at{?a_isin(t,"int float")==false{okb:=false}}
a_need(okb,name,"clamp(number, lo, hi) chahiye",node);^
}
?a_isin(name,"padl padr"){
a_need((at[0]=="string")&&a_isin(at[1],"int bool")&&(at[2]=="string"),name,name+"(string, width, pad) chahiye",node);^
}
?name=="rpt"{
a_need((at[0]=="string")&&a_isin(at[1],"int bool"),name,"rpt(string, count) chahiye",node);^
}
?name=="hgeth"{a_need((at[0]=="string")&&(at[1]=="as"),name,"hgeth(url, as headers) chahiye",node);^}
?name=="hposth"{
a_need((at[0]=="string")&&(at[1]=="string")&&(at[2]=="as"),name,"hposth(url, body, as headers) chahiye",node);^
}
?a_isin(name,"slp join"){a_need(a_isin(at[0],"int bool"),name,name+"(int) chahiye",node);^}
?a_isin(name,"spn fut"){
fnarg:=kidat(node,0)
?(nk[fnarg]!="Name")||(a_fnidx(nv[fnarg])<0){
a_fail("builtin '"+name+"' ka pehla argument $function ka naam hona chahiye",node,"Define $f(x:i):i{...} first, then "+name+"(f,arg).");^
}
tfi:=a_fnidx(nv[fnarg])
a_need((a_fpcount[tfi]==1)&&a_compat_exact(a_fptype[a_fpstart[tfi]],"int")&&a_compat_exact("int",fret[tfi]),name,name+" function '"+fnames[tfi]+"' ko (int)->int hona chahiye",node)
?aerrmsg!=""{^}
a_need(a_isin(at[1],"int bool"),name,name+"(f, int arg) chahiye",node);^
}
?a_isin(name,"mhas mdel"){
kt:="string";?a_ismap(at[0]){kt:=a_keytype(at[0])}
a_need((a_ismap(at[0]))&&((at[1]==kt)||((kt=="int")&&(at[1]=="bool"))),name,name+"(map, "+kt+" key) chahiye",node);^
}
?name=="mkeys"{a_need(a_ismap(at[0]),name,"mkeys(map) chahiye",node);^}
?name=="mget"{
kt:="string";?a_ismap(at[0]){kt:=a_keytype(at[0])}
a_need((a_ismap(at[0]))&&((at[1]==kt)||((kt=="int")&&(at[1]=="bool"))),name,"mget(map, "+kt+" key, default) chahiye",node);?aerrmsg!=""{^}
?a_ismap(at[0]){
a_need(a_compatvalue(a_elem(at[0]),kidat(node,2),fi),name,"mget default ka type map value jaisa hona chahiye",node)
}
^
}
?a_isin(name,"lock unlock ltry chnew chrecv chclose chnews chrecvs"){
a_need(a_isin(at[0],"int bool"),name,name+"(int handle) chahiye",node);^
}
?name=="chsend"{
a_need((a_isin(at[0],"int bool"))&&(a_isin(at[1],"int bool")),name,"chsend(channel, int value) chahiye",node);^
}
?name=="chsendt"{
a_need((a_isin(at[0],"int bool"))&&(a_isin(at[1],"int bool"))&&(a_isin(at[2],"int bool")),name,"chsendt(channel, int value, int timeout_ms) chahiye",node);^
}
?name=="chrecvt"{
a_need((a_isin(at[0],"int bool"))&&(a_isin(at[1],"int bool")),name,"chrecvt(channel, int timeout_ms) chahiye",node);^
}
?name=="chsends"{
a_need((a_isin(at[0],"int bool"))&&(at[1]=="string"),name,"chsends(channel, string value) chahiye",node);^
}
?name=="chsendts"{
a_need((a_isin(at[0],"int bool"))&&(at[1]=="string")&&(a_isin(at[2],"int bool")),name,"chsendts(channel, string value, int timeout_ms) chahiye",node);^
}
?name=="chrecvts"{
a_need((a_isin(at[0],"int bool"))&&(a_isin(at[1],"int bool")),name,"chrecvts(channel, int timeout_ms) chahiye",node);^
}
?name=="hush"{
a_need(a_isin(at[0],"bool int"),name,"hush(bool) chahiye",node);^
}
?a_isin(name,"tcplisten tcpaccept tcpclose tcpport uchr"){
a_need(a_isin(at[0],"int bool"),name,name+"(int) chahiye",node);^
}
?a_isin(name,"tcpacceptt tcprecv"){
a_need((a_isin(at[0],"int bool"))&&(a_isin(at[1],"int bool")),name,name+"(int, int) chahiye",node);^
}
?a_isin(name,"uat ucode"){
a_need((at[0]=="string")&&(a_isin(at[1],"int bool")),name,name+"(string, int) chahiye",node);^
}
?name=="tcpconnect"{
a_need((at[0]=="string")&&(a_isin(at[1],"int bool")),name,"tcpconnect(host:string, port:int) chahiye",node);^
}
?name=="tcpsend"{
a_need((a_isin(at[0],"int bool"))&&(at[1]=="string"),name,"tcpsend(fd:int, data:string) chahiye",node);^
}
?name=="tcpsendb"{
a_need((a_isin(at[0],"int bool"))&&(at[1]=="ai"),name,"tcpsendb(fd:int, bytes:ai) chahiye",node);^
}
?name=="tcprecvb"{
a_need((a_isin(at[0],"int bool"))&&(at[1]=="int"),name,"tcprecvb(fd:int, max:int) chahiye",node);^
}
?a_isin(name,"zdef zinf"){
a_need(at[0]=="ai",name,name+"(bytes:ai) chahiye",node);^
}
?a_isin(name,"zdefl zinfl"){
a_need((at[0]=="ai")&&(a_isin(at[1],"int bool")),name,name+"(bytes:ai, flag:bool) chahiye",node);^
}
?name=="udpconnect"{
a_need((at[0]=="string")&&(a_isin(at[1],"int bool")),name,"udpconnect(host:string, port:int) chahiye",node);^
}
?a_isin(name,"udpbind udpclose"){
a_need(a_isin(at[0],"int bool"),name,name+"(int) chahiye",node);^
}
?name=="udpsendb"{
a_need((a_isin(at[0],"int bool"))&&(at[1]=="ai"),name,"udpsendb(fd:int, bytes:ai) chahiye",node);^
}
?name=="udpsendto"{
a_need((a_isin(at[0],"int bool"))&&(at[1]=="string")&&(a_isin(at[2],"int bool"))&&(at[3]=="ai"),name,"udpsendto(fd:int, host:string, port:int, bytes:ai) chahiye",node);^
}
?name=="udprecvb"{
a_need((a_isin(at[0],"int bool"))&&(a_isin(at[1],"int bool"))&&(a_isin(at[2],"int bool")),name,"udprecvb(fd:int, max:int, timeout_ms:int) chahiye",node);^
}
?a_isin(name,"tcprecvt tlsrecvt tcprecvbt tlsrecvbt"){
a_need((a_isin(at[0],"int bool"))&&(a_isin(at[1],"int bool"))&&(a_isin(at[2],"int bool")),name,name+"(fd/handle:int, max:int, timeout_ms:int) chahiye",node);^
}
?a_isin(name,"ulen uvalid"){
a_need(at[0]=="string",name,name+"(string) chahiye",node);^
}
?name=="uslice"{
a_need((at[0]=="string")&&(a_isin(at[1],"int bool"))&&(a_isin(at[2],"int bool")),name,"uslice(string, int, int) chahiye",node);^
}
?name=="await"{
a_need(at[0]=="ui",name,"await(ui future) chahiye",node);^
}
?name=="futdone"{
a_need(a_isin(at[0],"ui us"),name,"futdone(ui/us future) chahiye",node);^
}
?name=="awaitt"{
a_need((at[0]=="ui")&&(a_isin(at[1],"int bool")),name,"awaitt(ui future, int timeout_ms) chahiye",node);^
}
?a_isin(name,"futall futrace"){
a_need(at[0]=="aui",name,name+"(aui futures) chahiye",node);^
}
?name=="futs"{
fnarg:=kidat(node,0)
?(nk[fnarg]!="Name")||(a_fnidx(nv[fnarg])<0){
a_fail("builtin 'futs' ka pehla argument $function ka naam hona chahiye",node,"Define $f(x:s):s{...} first, then futs(f,arg).");^
}
tfi:=a_fnidx(nv[fnarg])
a_need((a_fpcount[tfi]==1)&&(a_fptype[a_fpstart[tfi]]=="string")&&(fret[tfi]=="string"),name,"futs function '"+fnames[tfi]+"' ko (string)->string hona chahiye",node)
?aerrmsg!=""{^}
a_need(at[1]=="string",name,"futs(f, string arg) chahiye",node);^
}
?name=="awaits"{a_need(at[0]=="us",name,"awaits(us future) chahiye",node);^}
?name=="awaitts"{
a_need((at[0]=="us")&&a_isin(at[1],"int bool"),name,"awaitts(us future, int timeout_ms) chahiye",node);^
}
?a_isin(name,"futsall futsrace"){
a_need(at[0]=="aus",name,name+"(aus futures) chahiye",node);^
}
?name=="assert"{a_need(a_isin(at[0],"bool int"),name,"assert(bool condition) chahiye",node);^}
?name=="assertm"{
a_need(a_isin(at[0],"bool int")&&(at[1]=="string"),name,"assertm(bool condition, string message) chahiye",node);^
}
?a_isin(name,"hreq h2req"){
a_need((at[0]=="string")&&(at[1]=="string")&&(at[2]=="string")&&(at[3]=="as"),name,name+"(method, url, body, as headers) chahiye",node);^
}
?a_isin(name,"tlslisten tlslistenh2"){
a_need(a_isin(at[0],"int bool")&&(at[1]=="string")&&(at[2]=="string"),name,name+"(port:int, cert_path, key_path) chahiye",node);^
}
?a_isin(name,"tlsaccept tlsclose tlsport tlsalpn"){
a_need(a_isin(at[0],"int bool"),name,name+"(int handle) chahiye",node);^
}
?a_isin(name,"tlsacceptt tlsrecv"){
a_need(a_isin(at[0],"int bool")&&a_isin(at[1],"int bool"),name,name+"(int, int) chahiye",node);^
}
?a_isin(name,"tlsconnect tlsconnectv tlsconnecti tlsconnecth2 tlsconnecth2i"){
a_need((at[0]=="string")&&a_isin(at[1],"int bool"),name,name+"(host:string, port:int) chahiye",node);^
}
?a_isin(name,"tlsstart tlsstarti"){
a_need(a_isin(at[0],"int bool")&&(at[1]=="string"),name,name+"(fd:int, host:string) chahiye",node);^
}
?name=="tlssend"{
a_need(a_isin(at[0],"int bool")&&(at[1]=="string"),name,"tlssend(handle:int, data:string) chahiye",node);^
}
?name=="tlssendb"{
a_need(a_isin(at[0],"int bool")&&(at[1]=="ai"),name,"tlssendb(handle:int, bytes:ai) chahiye",node);^
}
?name=="tlsrecvb"{
a_need(a_isin(at[0],"int bool")&&a_isin(at[1],"int bool"),name,"tlsrecvb(handle:int, max:int) chahiye",node);^
}
?name=="sqlopen"{a_need(at[0]=="string",name,"sqlopen(path) chahiye",node);^}
?a_isin(name,"sqlexec sqlquery"){
a_need(a_isin(at[0],"int bool")&&(at[1]=="string"),name,name+"(db:int, sql:string) chahiye",node);^
}
?a_isin(name,"sqlexecp sqlqueryp"){
a_need(a_isin(at[0],"int bool")&&(at[1]=="string")&&(at[2]=="as"),name,name+"(db:int, sql:string, params:as) chahiye -- ? placeholders",node);^
}
?name=="sqlclose"{a_need(a_isin(at[0],"int bool"),name,"sqlclose(db:int) chahiye",node);^}
?a_isin(name,"map flt red"){a_check_higher(node,at);^}
# rd/rdi/rdf/eof/fe/args/cwd/pid: sirf arity check (upar ho gaya)
}
$a_check_cond(cond:i,fi:i){
a_check_expr(cond,fi);?aerrmsg!=""{^}
t:=a_typeof(cond,fi)
?(t=="string")||(a_iscomp(t))||(a_isstruct(t))||(a_isresult(t))||(a_isiface(t)){
a_fail("condition string/array nahi ho sakti (sach/jhooth chahiye), "+t+" diya",cond,"")
}
}
$a_check_expr(node:i,fi:i){
?node<0{^}
?aerrmsg!=""{^}
kind:=nk[node]
?kind=="StructLit"{
si:=a_sidx(nv[node])
?si<0{
sug:=a_suggest(nv[node],sname)
hint:="Define it first: %Name{field:type,...}"
?sug!=""{hint:="Did you mean '"+sug+"'?"}
a_fail("struct '"+nv[node]+"' define nahi hai",node,hint);^
}
?nkids(node)!=a_sfcount[si]{
a_fail("struct '"+nv[node]+"' ko "+ts(a_sfcount[si])+" argument chahiye, "+ts(nkids(node))+" diye",node,"");^
}
k:=0;~k<nkids(node){
v:=kidat(node,k)
a_check_expr(v,fi);?aerrmsg!=""{^}
ftype:=a_sftype[a_sfstart[si]+k];vt:=a_typeof(v,fi)
?(((nk[v]=="ArrayLit")||(nk[v]=="MapLit"))&&(nkids(v)==0)&&(a_iscomp(ftype)))==false{
?a_compatvalue(ftype,v,fi)==false{
a_fail("struct '"+nv[node]+"' ka field '"+a_sfname[a_sfstart[si]+k]+"' "+ftype+" hai, "+vt+" diya",v,"");^
}
}
k+=1
}
^
}
?kind=="Field"{
a_check_expr(kidat(node,0),fi);?aerrmsg!=""{^}
bt:=a_typeof(kidat(node,0),fi)
?a_isresult(bt){
?has(" ok val err "," "+nv[node]+" ")==false{
a_fail("Result mein field '"+nv[node]+"' nahi hai; .ok/.val/.err ya .orelse()/.map()/.then()/.must() use karo (struct)",node,"");^
}
^
}
?a_isiface(bt){
a_fail("interface '"+bt+"' ke field nahi hote, sirf method hain (struct)",node,"");^
}
?a_isstruct(bt)==false{
a_fail(bt+" struct nahi hai, ."+nv[node]+" field nahi hai",node,a_nonstructfieldhint(bt,nv[node]));^
}
isemb:=false
@embv:a_embeds_of(bt){?embv==nv[node]{isemb:=true}}
?(structfieldtype(bt,nv[node])=="")&&!isemb{
cands:=structfields(bt)
@embv:a_embeds_of(bt){cands<<embv}
a_fail("struct '"+bt+"' mein field '"+nv[node]+"' nahi hai",node,a_fieldhint(bt,nv[node],cands));^
}
^
}
?kind=="Name"{
?(a_isconst(nv[node]))&&(a_scopetype(fi,nv[node])==""){^}
?a_scopetype(fi,nv[node])==""{
a_fail("variable '"+nv[node]+"' define nahi hai (pehle '"+nv[node]+" := ...' likho)",node,a_varhint(nv[node],fi))
}
^
}
?kind=="ArrayLit"{
elem:="unknown"
k:=0;~k<nkids(node){
e:=kidat(node,k)
a_check_expr(e,fi);?aerrmsg!=""{^}
et:=a_typeof(e,fi)
?et=="void"{
a_fail("array ke andar void nahi hai",e,"");^
}
merged:=a_common(elem,et)
?(elem!="unknown")&&(et!="unknown")&&(merged=="unknown")&&(a_compatvalue(elem,e,fi)==false){
a_fail("array mein "+elem+" aur "+et+" mix nahi ho sakte",e,"");^
}
elem:=merged;k+=1
}
^
}
?kind=="MapLit"{
val:="unknown";keykind:=""
k:=0;~k<nkids(node){
kn:=kidat(node,k);e:=kidat(node,k+1)
a_check_expr(kn,fi);?aerrmsg!=""{^}
kkt:=a_typeof(kn,fi);kind2:=kkt;?a_isin(kkt,"int bool"){kind2:="int"}
?has(" string int "," "+kind2+" ")==false{
a_fail("map ki key sirf string ya int hoti hai",kn,"");^
}
?keykind==""{keykind:=kind2}:?kind2!=keykind{
a_fail("map ki keys ek hi type ki hon (string ya int, mix nahi)",kn,"");^
}
a_check_expr(e,fi);?aerrmsg!=""{^}
et:=a_typeof(e,fi)
?et=="void"{
a_fail("map ke andar void nahi hai",e,"");^
}
merged:=a_common(val,et)
?(val!="unknown")&&(et!="unknown")&&(merged=="unknown")&&(a_compatvalue(val,e,fi)==false){
a_fail("map mein "+val+" aur "+et+" mix nahi ho sakte",e,"");^
}
val:=merged;k+=2
}
^
}
?kind=="Index"{
a_check_expr(kidat(node,0),fi);?aerrmsg!=""{^}
a_check_expr(kidat(node,1),fi);?aerrmsg!=""{^}
bt:=a_typeof(kidat(node,0),fi)
?(a_iscomp(bt)==false)&&(bt!="string"){
a_fail(bt+" array/map nahi hai, index nahi ho sakta",node,"");^
}
it:=a_typeof(kidat(node,1),fi)
?(a_ismap(bt))&&(it!=a_keytype(bt))&&!((a_keytype(bt)=="int")&&(it=="bool")){
a_fail("map ki key sirf "+a_keytype(bt)+" hoti hai (m<val>=string key, n<val>=int key), "+it+" diya",kidat(node,1),"");^
}
?(a_ismap(bt)==false)&&(a_isin(it,"int bool")==false){
a_fail("index sirf int hota hai, "+it+" diya",kidat(node,1),"");^
}
^
}
?kind=="Slice"{
a_check_expr(kidat(node,0),fi);?aerrmsg!=""{^}
bt:=a_typeof(kidat(node,0),fi)
?(a_isarray(bt)==false)&&(bt!="string"){
a_fail(bt+" array nahi hai, slice nahi ho sakta (map ka slice nahi hota)",node,"");^
}
k:=1;~k<nkids(node){
bnd:=kidat(node,k)
a_check_expr(bnd,fi);?aerrmsg!=""{^}
?a_isin(a_typeof(bnd,fi),"int bool")==false{
a_fail("slice bound index sirf int hota hai, "+a_typeof(bnd,fi)+" diya",bnd,"");^
}
k+=1
}
^
}
?kind=="Length"{
a_check_expr(kidat(node,0),fi);?aerrmsg!=""{^}
bt:=a_typeof(kidat(node,0),fi)
?(a_iscomp(bt)==false)&&(bt!="string"){
a_fail("|...| length sirf array/map/string ki hoti hai, "+bt+" array nahi hai",node,"");^
}
^
}
?kind=="Call"{
?a_isbuiltin(nv[node]){a_check_builtin(node,fi);^}
?pre(nv[node],"."){
a_check_expr(kidat(node,0),fi);?aerrmsg!=""{^}
bt:=a_typeof(kidat(node,0),fi)
mn:=nv[node][1:]
?a_isresult(bt){
elem:=a_elem(bt)
?mn=="must"{
?nkids(node)!=1{a_fail("method '.must' ko 0 argument chahiye (struct)",node,"");^}
^
}
?mn=="orelse"{
?nkids(node)!=2{a_fail("method '.orelse' ko 1 argument chahiye (struct)",node,"");^}
a_check_expr(kidat(node,1),fi);?aerrmsg!=""{^}
?a_compatvalue(elem,kidat(node,1),fi)==false{
a_fail("method '.orelse' ka argument "+elem+" hai, "+a_typeof(kidat(node,1),fi)+" diya",kidat(node,1),"");^
}
^
}
?has(" map then "," "+mn+" "){
?(nkids(node)!=2)||(nk[kidat(node,1)]!="Name")||(a_fnidx(nv[kidat(node,1)])<0){
a_fail("method '."+mn+"' ka argument $function ka naam hona chahiye (struct)",node,"Define $f(x){...} first, then r."+mn+"(f).");^
}
ffi:=a_fnidx(nv[kidat(node,1)])
?(a_fpcount[ffi]!=1)||(a_compat_exact(a_fptype[a_fpstart[ffi]],elem)==false){
a_fail("method '."+mn+"': function '"+fnames[ffi]+"' ko 1 "+elem+" argument chahiye (struct)",node,"");^
}
?(mn=="map")&&(fret[ffi]=="void"){
a_fail("method '.map': function '"+fnames[ffi]+"' value wapas kare (struct)",node,"");^
}
?(mn=="then")&&(a_isresult(fret[ffi])==false){
a_fail("method '.then': function '"+fnames[ffi]+"' ko Result wapas karna hai, "+fret[ffi]+" karta hai (struct)",node,"");^
}
^
}
a_fail("Result ka method '"+mn+"' nahi hai; .orelse(d)/.map(f)/.then(f)/.must() use karo (struct)",node,"");^
}
?a_isiface(bt){
ii:=a_iidx(bt)
sigix:=-1
k:=0;~k<a_imcount[ii]{
?a_imname[a_imstart[ii]+k]==mn{sigix:=k}
k+=1
}
?sigix<0{
imethods:as:=[]
k2:=0;~k2<a_imcount[ii]{imethods<<a_imname[a_imstart[ii]+k2];k2+=1}
sug2:=a_suggest2(mn,imethods)
head2:="";?sug2!=""{head2:="Did you mean '"+sug2+"'? "}
a_fail("interface '"+bt+"' ka method '"+mn+"' define nahi hai (struct)",node,head2+"Methods of "+bt+": "+jn(imethods,", ")+".");^
}
pts:=a_imptypes[a_imstart[ii]+sigix]
ptlist:as:=[]
?pts!=""{ptlist:=sp(pts,",")}
?nkids(node)-1!=|ptlist|{
a_fail("method '"+bt+"."+mn+"' ko "+ts(|ptlist|)+" argument chahiye, "+ts(nkids(node)-1)+" diye",node,"");^
}
k:=1;~k<nkids(node){
arg:=kidat(node,k)
a_check_expr(arg,fi);?aerrmsg!=""{^}
t:=a_typeof(arg,fi);pt:=ptlist[k-1]
?a_compatvalue(pt,arg,fi)==false{
a_fail("method '"+bt+"."+mn+"' ka argument "+pt+" hai, "+t+" diya",arg,"");^
}
k+=1
}
^
}
owner:=""
?a_isstruct(bt){owner:=a_resolve_method(bt,mn)}
?a_ambig!=""{
a_fail("method '"+mn+"' ambiguous hai: "+a_ambig+" dono se aata hai (struct)",a_snode[a_sidx(bt)],"");^
}
?owner==""{
?a_isstruct(bt){
a_fail("'"+bt+"' ka method '"+mn+"' define nahi hai (struct)",node,a_methodhint(bt,mn));^
}
a_fail("'"+bt+"' ka method '"+mn+"' define nahi hai (struct)",node,a_nonstructmethodhint(bt,mn));^
}
tfi:=a_fnidx(owner+"."+mn)
?nkids(node)!=a_fpcount[tfi]{
a_fail("method '"+bt+nv[node]+"' ko "+ts(a_fpcount[tfi]-1)+" argument chahiye, "+ts(nkids(node)-1)+" diye",node,"");^
}
k:=1;~k<nkids(node){
arg:=kidat(node,k)
a_check_expr(arg,fi);?aerrmsg!=""{^}
t:=a_typeof(arg,fi);pt:=a_fptype[a_fpstart[tfi]+k]
?a_compatvalue(pt,arg,fi)==false{
a_fail("method '"+bt+nv[node]+"' ka argument "+pt+" hai, "+t+" diya",arg,"");^
}
k+=1
}
^
}
tfi:=a_fnidx(nv[node])
?tfi<0{
vt2:=a_scopetype(fi,nv[node])
?vt2!=""{
a_fail("function '"+nv[node]+"' define nahi hai",node,"'"+nv[node]+"' is a "+vt2+" variable, not a function: remove (...) or define $"+nv[node]+"(...){...} (rename one).");^
}
a_fail("function '"+nv[node]+"' define nahi hai",node,a_fnhint(nv[node],fi));^
}
?nkids(node)!=a_fpcount[tfi]{
a_fail("function '"+nv[node]+"' ko "+ts(a_fpcount[tfi])+" argument chahiye, "+ts(nkids(node))+" diye",node,"");^
}
k:=0;~k<nkids(node){
arg:=kidat(node,k)
a_check_expr(arg,fi);?aerrmsg!=""{^}
t:=a_typeof(arg,fi);pt:=a_fptype[a_fpstart[tfi]+k]
?a_compatvalue(pt,arg,fi)==false{
a_fail("function '"+nv[node]+"' ka argument "+pt+" hai, "+t+" diya",arg,"");^
}
k+=1
}
^
}
?kind=="BinOp"{
a_check_expr(kidat(node,0),fi);?aerrmsg!=""{^}
a_check_expr(kidat(node,1),fi);?aerrmsg!=""{^}
op:=nv[node]
lt:=a_typeof(kidat(node,0),fi);rt:=a_typeof(kidat(node,1),fi)
?(op=="%")&&((lt=="float")||(rt=="float")){
a_fail("'%' sirf int par chalta hai",node,"");^
}
?(a_iscomp(lt))||(a_iscomp(rt)){
both:=a_iscomp(lt)&&a_iscomp(rt)&&(|lt|>=1)&&(|rt|>=1)&&(lt[0]==rt[0])
lit:=has(" ArrayLit MapLit "," "+nk[kidat(node,0)]+" ")||has(" ArrayLit MapLit "," "+nk[kidat(node,1)]+" ")
?a_isin(op,"+ == !=")==false{
a_fail("array/map par '"+op+"' nahi chalta (sirf +, ==, !=)",node,"");^
}
?both==false{
a_fail("array ke saath sirf array, map ke saath sirf map jod/tulna sakte ho; ek element ke liye a<<v",node,"");^
}
?(lt!=rt)&&(lit==false){
a_fail(lt+" aur "+rt+" array/map nahi jod sakte",node,"");^
}
?a_isin(a_unify(lt,rt),lt+" "+rt)==false{
a_fail(lt+" aur "+rt+" array/map nahi jod sakte",node,"");^
}
}
eqok:b:=(lt==rt)||(a_compat(lt,rt))||(a_compat(rt,lt))
?((a_isresult(lt))&&(nk[kidat(node,1)]=="Call")&&(nv[kidat(node,1)]=="bad"))||((a_isresult(rt))&&(nk[kidat(node,0)]=="Call")&&(nv[kidat(node,0)]=="bad")){eqok=true}
?(a_isstruct(lt))||(a_isstruct(rt)){
?(a_isin(op,"== !=")==false)||(eqok==false){
a_fail("struct par sirf ==/!= chalta hai, woh bhi same struct se (struct)",node,"");^
}
}
?(a_isresult(lt))||(a_isresult(rt))||(a_isiface(lt))||(a_isiface(rt)){
?(a_isin(op,"== !=")==false)||(eqok==false){
a_fail("Result/interface par sirf ==/!= chalta hai, woh bhi same type se (struct)",node,"");^
}
}
?((lt=="string")||(rt=="string"))&&(a_isin(op,"+ == != < <= > >=")==false){
a_fail("string par '"+op+"' nahi chalta",node,"");^
}
?(op=="+")&&((lt=="string")!=(rt=="string")){
got2:=rt;?lt!="string"{got2:=lt}
a_fail("string ke saath sirf string jod sakte ho, "+got2+" diya",node,"");^
}
?(a_isin(op,"< <= > >="))&&((lt=="string")!=(rt=="string")){
a_fail("string ki tulna sirf string se hoti hai",node,"");^
}
^
}
?kind=="UnaryOp"{
a_check_expr(kidat(node,0),fi);?aerrmsg!=""{^}
ot:=a_typeof(kidat(node,0),fi)
?(nv[node]=="-")&&((ot=="string")||a_iscomp(ot)||a_isstruct(ot)||a_isresult(ot)||a_isiface(ot)){
a_fail("string/array/map par '-' nahi chalta",node,"")
}
^
}
}
$a_check_block(node:i,fi:i,depth:i){
?node<0{^}
?nk[node]=="Block"{a_check_stmts(node,0,fi,depth)}:{a_check_stmt(node,fi,depth)}
}
$a_check_stmts(parent:i,start:i,fi:i,depth:i){
c:=nkid[parent];k:=0
~k<start{c:=nnext[c];k+=1}
~c!=-1{
nx:=nnext[c]
a_check_stmt(c,fi,depth)
c:=nx
}
}
$a_check_stmt(stmt:i,fi:i,depth:i){
?aerrmsg!=""&&!a_collecting{^}
kind:=nk[stmt]
?a_isin(kind,"StructDef Import GlobalDecl FuncDef"){^}
?kind=="Match"{
a_check_expr(kidat(stmt,0),fi);?aerrmsg!=""{^}
st:=a_typeof(kidat(stmt,0),fi)
?(a_iscomp(st))||(a_isstruct(st))||(st=="void")||(a_isresult(st))||(a_isiface(st)){
a_fail("match subject sirf int/float/string/bool ho sakta hai (match pattern)",stmt,"");^
}
# pehle normal cases, phir default (Python order)
phase:=0;~phase<2{
k:=1;~k<nkids(stmt){
csn:=kidat(stmt,k);k+=1
isdef:=naux[csn]=="default"
?((phase==0)&&isdef)||((phase==1)&&(isdef==false)){~~}
i:=0;~i<nkids(csn)-1{
pat:=kidat(csn,i)
?(a_compat(st,naux[pat])==false)&&(a_compat(naux[pat],st)==false){
a_fail("match pattern "+naux[pat]+" hai, subject "+st+" hai",pat,"");^
}
i+=1
}
a_check_block(kidat(csn,nkids(csn)-1),fi,depth)
?aerrmsg!=""{^}
}
phase+=1
}
^
}
?kind=="FieldAssign"{
?(nk[kidat(stmt,0)]=="Field")&&a_isresult(a_typeof(kidat(kidat(stmt,0),0),fi)){
a_fail("Result ke field (.ok/.val/.err) read-only hain; naya ok()/bad() banao (struct)",stmt,"");^
}
a_check_expr(kidat(stmt,0),fi);?aerrmsg!=""{^}
a_check_expr(kidat(stmt,1),fi);?aerrmsg!=""{^}
ft:=a_typeof(kidat(stmt,0),fi);vt:=a_typeof(kidat(stmt,1),fi)
?(naux[stmt]=="%=")&&(ft=="float"){a_fail("'%' sirf int par chalta hai",stmt,"");^}
?(has(" = += "," "+naux[stmt]+" ")==false)&&((a_isstruct(ft))||(a_iscomp(ft))){
a_fail("struct/array field par augmented assignment nahi chalta (struct)",stmt,"");^
}
?(naux[stmt]=="+=")&&a_iscomp(ft)&&(a_compatvalue(ft,kidat(stmt,1),fi)==false){
a_fail("field "+ft+" hai, usme "+vt+" nahi jod sakte (struct)",stmt,"");^
}
?((naux[stmt]!="+=")||(a_iscomp(ft)==false))&&(a_compatvalue(ft,kidat(stmt,1),fi)==false){
a_fail("field "+ft+" hai, usme "+vt+" nahi daal sakte (struct)",stmt,"");^
}
^
}
?kind=="Assign"{
# v6.9: variables may shadow builtins (mv:=5); call position
# name(...) still resolves to the builtin.
v:=kidat(stmt,0);t:=a_typeof(v,fi)
a_check_expr(v,fi);?aerrmsg!=""{^}
cur:=a_scopetype(fi,nv[stmt])
?(nk[v]=="ArrayLit")&&(nkids(v)==0)&&(naux2[stmt]=="")&&(a_isarray(cur)==false){
a_fail("khaali array ka type samajh nahi aaya",stmt,"");^
}
?(nk[v]=="MapLit")&&(nkids(v)==0)&&(naux2[stmt]=="")&&(a_ismap(cur)==false){
a_fail("khaali array/map ka type samajh nahi aaya (m:mi:={} likho)",stmt,"");^
}
target:=cur;?target==""{target:="int"}
?(nk[v]=="Call")&&(nv[v]=="bad")&&(a_isresult(target)==false){
a_fail("bad() ka Result type samajh nahi aaya; annotate karo, jaise x:ri:=bad(\"msg\")",stmt,"");^
}
?(naux[stmt]=="%=")&&((target=="float")||(t=="float")){
a_fail("'%' sirf int par chalta hai",stmt,"");^
}
?(has(" = += "," "+naux[stmt]+" ")==false)&&a_iscomp(target){
a_fail("'"+nv[stmt]+"' "+target+" hai, us par sirf := ya += (concat/merge) chalta hai",stmt,"");^
}
?((t=="unknown")&&has(" ArrayLit MapLit "," "+nk[v]+" ")&&a_iscomp(target))==false{
?a_compatvalue(target,v,fi)==false{
a_fail("'"+nv[stmt]+"' "+target+" hai, usme "+t+" nahi daal sakte",stmt,"");^
}
}
^
}
?kind=="Print"{
k:=0;~k<nkids(stmt){
e:=kidat(stmt,k)
nerr:=|aerrmsgs|
a_check_expr(e,fi);?aerrmsg!=""{^}
?a_typeof(e,fi)=="void"{
a_fail("void function ka result bolo nahi kar sakte",e,"");^
}
?a_typeof(e,fi)=="unknown"&&|aerrmsgs|==nerr{
a_fail("khaali array/map ka type samajh nahi aaya",e,"");^
}
k+=1
}
^
}
?kind=="If"{
a_check_cond(kidat(stmt,0),fi);?aerrmsg!=""{^}
a_check_block(kidat(stmt,1),fi,depth);?aerrmsg!=""{^}
?nkids(stmt)>2{a_check_block(kidat(stmt,2),fi,depth)}
^
}
?kind=="While"{
a_check_cond(kidat(stmt,0),fi);?aerrmsg!=""{^}
a_check_block(kidat(stmt,1),fi,depth+1);^
}
?kind=="Try"{
a_check_block(kidat(stmt,0),fi,depth);?aerrmsg!=""{^}
?nkids(stmt)>1{a_check_block(kidat(stmt,1),fi,depth)}
^
}
?kind=="ForRange"{
lim:=nkids(stmt)-1
k:=0;~k<lim{
e:=kidat(stmt,k)
a_check_expr(e,fi);?aerrmsg!=""{^}
?a_isin(a_typeof(e,fi),"int bool")==false{
a_fail("dohrao range sirf int hoti hai",e,"");^
}
k+=1
}
a_check_block(kidat(stmt,nkids(stmt)-1),fi,depth+1);^
}
?kind=="ForEach"{
a_check_expr(kidat(stmt,0),fi);?aerrmsg!=""{^}
it:=a_typeof(kidat(stmt,0),fi)
?(a_iscomp(it)==false)&&(it!="string"){
a_fail("@x:... for-each sirf array/map/string par chalta hai, "+it+" array nahi hai",stmt,"");^
}
a_check_block(kidat(stmt,1),fi,depth+1);^
}
?kind=="PushStmt"{
basev:=kidat(stmt,0)
a_check_expr(basev,fi);?aerrmsg!=""{^}
a_check_expr(kidat(stmt,1),fi);?aerrmsg!=""{^}
bt:=a_typeof(basev,fi)
?a_isarray(bt)==false{
a_fail(bt+" array nahi hai, usme << push nahi ho sakta",stmt,"");^
}
et:=a_typeof(kidat(stmt,1),fi)
?a_compatvalue(a_elem(bt),kidat(stmt,1),fi)==false{
a_fail("array "+bt+" mein "+et+" nahi daal sakte",stmt,"");^
}
^
}
?kind=="IndexAssign"{
basev:=kidat(stmt,0)
a_check_expr(basev,fi);?aerrmsg!=""{^}
a_check_expr(kidat(stmt,1),fi);?aerrmsg!=""{^}
a_check_expr(kidat(stmt,2),fi);?aerrmsg!=""{^}
bt:=a_typeof(basev,fi)
?a_iscomp(bt)==false{
a_fail(bt+" array/map nahi hai, index assignment nahi ho sakta",stmt,"");^
}
it:=a_typeof(kidat(stmt,1),fi)
?(a_ismap(bt))&&(it!=a_keytype(bt))&&!((a_keytype(bt)=="int")&&(it=="bool")){
a_fail("map ki key sirf "+a_keytype(bt)+" hoti hai (m<val>=string key, n<val>=int key), "+it+" diya",kidat(stmt,1),"");^
}
?(a_ismap(bt)==false)&&(a_isin(it,"int bool")==false){
a_fail("index sirf int hota hai, "+it+" diya",kidat(stmt,1),"");^
}
et:=a_typeof(kidat(stmt,2),fi)
?(naux[stmt]=="%=")&&(a_elem(bt)=="float"){
a_fail("'%' sirf int par chalta hai",stmt,"");^
}
?(has(" = += "," "+naux[stmt]+" ")==false)&&a_iscomp(a_elem(bt)){
a_fail("array "+bt+" ke element par sirf := ya += chalta hai",stmt,"");^
}
?a_compatvalue(a_elem(bt),kidat(stmt,2),fi)==false{
a_fail("array "+bt+" ke element mein "+et+" nahi daal sakte",stmt,"");^
}
^
}
?kind=="Return"{
?fi<0{a_fail("'wapas' sirf kaam (function) ke andar hota hai",stmt,"");^}
?nkids(stmt)>0{
a_check_expr(kidat(stmt,0),fi);?aerrmsg!=""{^}
t:=a_typeof(kidat(stmt,0),fi)
?fret[fi]=="void"{
a_fail("function '"+fnames[fi]+"' void hai, value wapas nahi kar sakta",stmt,"");^
}
?a_compatvalue(fret[fi],kidat(stmt,0),fi)==false{
a_fail("function '"+fnames[fi]+"' "+fret[fi]+" wapas karta hai, "+t+" nahi",stmt,"");^
}
}:{
?fret[fi]!="void"{
a_fail("function '"+fnames[fi]+"' ko "+fret[fi]+" value wapas karni hai",stmt,"");^
}
}
^
}
?a_isin(kind,"Break Continue"){
?depth==0{a_fail("'roko'/'jaari' sirf loop ke andar hota hai",stmt,"")}
^
}
?kind=="Exit"{
?nkids(stmt)>0{
a_check_expr(kidat(stmt,0),fi);?aerrmsg!=""{^}
?a_isin(a_typeof(kidat(stmt,0),fi),"int bool")==false{
a_fail("⇥ exit code sirf int hota hai",stmt,"");^
}
}
^
}
?kind=="ExprStmt"{a_check_expr(kidat(stmt,0),fi);^}
?kind=="Block"{a_check_stmts(stmt,0,fi,depth);^}
}
$a_check(root:i){
k:=0;~k<|a_implstruct|{
probs:=a_iface_problems(a_implstruct[k],a_implname[k])
?probs!=""{
a_fail("struct '"+a_implstruct[k]+"' interface '"+a_implname[k]+"' ko satisfy nahi karta: "+probs+" (struct)",a_snode[a_sidx(a_implstruct[k])],"Method signatures annotate karo: $"+a_implstruct[k]+".method(args):retv{...}")
}
k+=1
}
k:=0;~k<nkids(root){
stmt:=kidat(root,k);k+=1
?nk[stmt]=="FuncDef"{
a_check_stmts(stmt,a_fpcount[a_fnidx(nv[stmt])],a_fnidx(nv[stmt]),0)
}:{
a_check_stmt(stmt,-1,0)
}
}
}

# ---- warnings ---------------------------------------------------------------
$a_used_walk(node:i,ctx:i){
*a_uname,a_ufn,a_cname
?node<0{^}
kind:=nk[node]
?kind=="GlobalDecl"{^}
?kind=="Name"{a_uname<<nv[node];a_ufn<<ctx}
?kind=="Call"{
a_cname<<nv[node]
?pre(nv[node],".")&&nkids(node)>0{
bt0:=a_typeof(kidat(node,0),ctx)
a_cname<<bt0+nv[node]
?a_isstruct(bt0){
owner:=a_resolve_method(bt0,nv[node][1:])
?owner!=""{a_cname<<owner+nv[node]}
}
?has(" .map .then "," "+nv[node]+" ")&&(nkids(node)==2)&&(nk[kidat(node,1)]=="Name"){
a_cname<<nv[kidat(node,1)]
}
}
?a_isin(nv[node],"map flt red sortcmp")&&(nkids(node)>0){
last:=kidat(node,nkids(node)-1)
?nk[last]=="Name"{a_cname<<nv[last]}
}
?a_isin(nv[node],"spn fut futs")&&(nkids(node)>0){
first:=kidat(node,0)
?nk[first]=="Name"{a_cname<<nv[first]}
}
}
c:=nkid[node];~c!=-1{nx:=nnext[c];a_used_walk(c,ctx);c:=nx}
}
$a_isused(ctx:i,name:s):b{
*a_usedset,a_usedn
~a_usedn<|a_uname|{
a_usedset[ts(a_ufn[a_usedn])+":"+a_uname[a_usedn]]:=1
a_usedset["*:"+a_uname[a_usedn]]:=1
a_usedn+=1
}
^mhas(a_usedset,ts(ctx)+":"+name)
}
$a_iscalled(name:s):b{
*a_callset,a_calln
~a_calln<|a_cname|{a_callset[a_cname[a_calln]]:=1;a_calln+=1}
^mhas(a_callset,name)
}
$a_always_stmt(stmt:i):b{
kind:=nk[stmt]
?kind=="Return"{^true}
?kind=="Block"{^a_always_stmts(stmt,0)}
?kind=="If"{
?nkids(stmt)<=2{^false}
?(a_always_block(kidat(stmt,1)))&&(a_always_block(kidat(stmt,2))){^true}
^false
}
?kind=="Try"{
?nkids(stmt)<=1{^false}
?(a_always_block(kidat(stmt,0)))&&(a_always_block(kidat(stmt,1))){^true}
^false
}
?kind=="Match"{
hasdef:=false
k:=1;~k<nkids(stmt){
csn:=kidat(stmt,k)
?naux[csn]=="default"{hasdef:=true}
?a_always_block(kidat(csn,nkids(csn)-1))==false{^false}
k+=1
}
^hasdef
}
^false
}
$a_always_block(node:i):b{
?node<0{^false}
^a_always_stmt(node)
}
$a_always_stmts(parent:i,start:i):b{
c:=nkid[parent];k:=0;last:=-1
~c!=-1{?k>=start{last:=c};k+=1;c:=nnext[c]}
?last<0{^false}
^a_always_stmt(last)
}
$a_warn_unreach_block(node:i){
?node<0{^}
?nk[node]=="Block"{a_warn_unreach_stmts(node,0)}:{a_warn_unreach_stmts(node,-1)}
}
$a_warn_unreach_stmts(parent:i,start:i){
# start=-1 matlab parent khud ek statement hai (Block nahi)
term:=false
k:=start;lim:=nkids(parent)
?start<0{k:=0;lim:=1}
~k<lim{
stmt:=parent
?start>=0{stmt:=kidat(parent,k)}
k+=1
?term{
a_warn("W204","ye statement kabhi nahi chalega (unreachable)",stmt,"Remove it, or move it before the ^/!!/~~/^^ that ends the block.")
term:=false
}
?a_isin(nk[stmt],"Return Break Continue Exit"){term:=true}
kind:=nk[stmt]
?kind=="If"{
a_warn_unreach_block(kidat(stmt,1))
?nkids(stmt)>2{a_warn_unreach_block(kidat(stmt,2))}
}:?kind=="While"{
a_warn_unreach_block(kidat(stmt,1))
}:?kind=="ForEach"{
a_warn_unreach_block(kidat(stmt,1))
}:?kind=="ForRange"{
a_warn_unreach_block(kidat(stmt,nkids(stmt)-1))
}:?kind=="Match"{
i:=1;~i<nkids(stmt){
csn:=kidat(stmt,i)
a_warn_unreach_block(kidat(csn,nkids(csn)-1))
i+=1
}
}:?kind=="Try"{
a_warn_unreach_block(kidat(stmt,0))
?nkids(stmt)>1{a_warn_unreach_block(kidat(stmt,1))}
}:?kind=="Block"{
a_warn_unreach_stmts(stmt,0)
}
}
}
a_toploop:as:=[]
$a_collect_toploop(node:i){
*a_toploop
?has(" ForRange ForEach "," "+nk[node]+" "){
?idx(a_toploop,nv[node])<0{a_toploop<<nv[node]}
}
c:=nkid[node];~c!=-1{nx:=nnext[c];a_collect_toploop(c);c:=nx}
}
$a_decl_walk(node:i){
*a_declmap
?has(" Assign ForRange ForEach "," "+nk[node]+" ")&&!mhas(a_declmap,nv[node]){
a_declmap[nv[node]]:=node
}
c:=nkid[node]
~c!=-1{nx:=nnext[c];a_decl_walk(c);c:=nx}
}
$a_find_decl(node:i,name:s):i{
*a_declmap,a_declbuilt
?!a_declbuilt{a_declmap:mi:={};a_decl_walk(node);a_declbuilt:=true}
^mget(a_declmap,name,-1)
}
# v7.4 lint: W206 duplicate match case, W207 constant condition, W208
# self-assignment, W209 no-op arithmetic (mirrors compiler.py).
$a_warn_lint(node:i){
?node<0{^}
kind:=nk[node]
?kind=="If"{
cond:=kidat(node,0)
?(nk[cond]=="Literal")&&(naux[cond]=="bool"){a_warn("W207","condition hamesha "+nv[cond]+" hai (constant condition)",node,"Remove the constant branch, or use a real condition.")}
}
?kind=="While"{
cond2:=kidat(node,0)
?(nk[cond2]=="Literal")&&(naux[cond2]=="bool")&&(nv[cond2]=="false"||nv[cond2]=="jhooth"||nv[cond2]=="0"){a_warn("W207","condition hamesha false hai (constant condition)",node,"Remove the constant branch, or use a real condition.")}
}
?kind=="Assign"{
v:=kidat(node,0)
?(naux[node]==":="||naux[node]=="=")&&(nk[v]=="Name")&&(nv[v]==nv[node]){a_warn("W208","'"+nv[node]+"' ko khud se assign kiya (self-assignment)",node,"Remove the self-assignment, or assign the intended value.")}
?(nk[v]=="Literal")&&(naux[v]=="int")&&(((naux[node]=="+="||naux[node]=="-=")&&nv[v]=="0")||(naux[node]=="*="&&nv[v]=="1")){a_warn("W209","'"+nv[node]+naux[node]+nv[v]+"' no-op hai",node,"Remove the no-op, or use the intended amount.")}
}
?kind=="Match"{
seen:as:=[]
ci:=1;~ci<nkids(node){
csn:=kidat(node,ci)
?naux[csn]!="default"{
pi:=0;~pi<nkids(csn)-1{
pat:=kidat(csn,pi)
?nk[pat]=="Literal"{
key:=naux[pat]+":"+nv[pat]
?idx(seen,key)>=0{a_warn("W206","match case "+nv[pat]+" do baar hai (duplicate case)",node,"Remove the duplicate case; the first matching case wins.")}
seen<<key
}
pi+=1
}
}
ci+=1
}
}
c:=nkid[node];~c!=-1{nx:=nnext[c];a_warn_lint(c);c:=nx}
}
$a_warnings(root:i){
*a_toploop
a_warn_lint(root)
a_toploop:=[]
k0:=0;~k0<nkids(root){
stmt0:=kidat(root,k0);k0+=1
?nk[stmt0]!="FuncDef"{a_collect_toploop(stmt0)}
}
k:=0;~k<nkids(root){
stmt:=kidat(root,k);k+=1
?nk[stmt]=="FuncDef"{
a_used_walk(stmt,a_fnidx(nv[stmt]))
}:{
a_used_walk(stmt,-1)
}
}
k:=0;~k<nkids(root){
stmt:=kidat(root,k);k+=1
?nk[stmt]=="FuncDef"{
fi:=a_fnidx(nv[stmt])
?a_iscalled(fnames[fi])==false{
a_warn("W202","function '"+fnames[fi]+"' kabhi call nahi hua",stmt,"Call it, or remove it; --strict makes warnings errors.")
}
i:=0;~i<a_fpcount[fi]{
pn:=a_fpname[a_fpstart[fi]+i]
?(pn=="self")&&has(fnames[fi],"."){i+=1;~~}
?(pn!="_")&&(a_isused(fi,pn)==false){
a_warn("W201","parameter '"+pn+"' use nahi hua",stmt,"Use it or remove it from the $header and call sites.")
}
i+=1
}
i:=0;~i<|a_lname|{
?a_lfn[i]==fi{
vn:=a_lname[i]
?(vn!="_")&&(a_isparam(fi,vn)==false)&&(a_isused(fi,vn)==false){
a_warn("W201","variable '"+vn+"' use nahi hua",stmt,"Use it or remove the assignment.")
}
?(a_gidx(vn)>=0)&&(idx(a_toploop,vn)<0)&&(a_isparam(fi,vn)==false){
a_warn("W205","local '"+vn+"' global ko shadow karta hai",stmt,"Rename the local, or declare *"+vn+" to write the global.")
}
}
i+=1
}
?(fret[fi]!="void")&&(a_always_stmts(stmt,a_fpcount[fi])==false){
a_warn("W203","function '"+fnames[fi]+"' har path par value wapas nahi karta",stmt,"Add ^value on every path (missing paths return the default 0/\"\"/false); check --strict makes this an error.")
}
a_warn_unreach_stmts(stmt,a_fpcount[fi])
}:{
a_warn_unreach_stmts(stmt,-1)
}
}
# globals: kahin bhi read na hue hon to W201
gi:=0;~gi<|gname|{
a_isused(-999999,"")
read:=mhas(a_usedset,"*:"+gname[gi])
?(read==false)&&(gname[gi]!="_"){
node:=a_find_decl(root,gname[gi])
?node<0{node:=root}
a_warn("W201","variable '"+gname[gi]+"' use nahi hua",node,"Use it or remove the assignment.")
}
gi+=1
}
}


# ---- generics: $id<T>(x:T):T monomorphization (v6.7), extended v6.8
# with return-context inference, generic methods ($Point.pick<T>),
# generic structs (%Box<T>{v:T}, Box<i> types, $Box<T>.get():T).
# Mirrors compiler.py _expand_generics exactly (discovery order children
# first, mangled names, syntactic + expected-type inference). Templates
# are removed after cloning. ----
g_tmplname:as:=[]
g_tmplnode:ai:=[]
g_stmplname:as:=[]
g_stmplnode:ai:=[]
g_gmnode:ai:=[]
g_vaname:as:=[]
g_vatype:as:=[]
g_frname:as:=[]
g_frtype:as:=[]
g_pfn:as:=[]
g_pidx:ai:=[]
g_pann:as:=[]
g_sfstruct:as:=[]
g_sffname:as:=[]
g_sfftype:as:=[]
g_clonename:as:=[]
g_clonebase:as:=[]
g_clonetypes:as:=[]
g_clones:as:=[]
g_root:i:=-1
g_changed:b:=false
g_defkind:s:=""
g_defnode:i:=-1
g_defbase:s:=""
g_defmissing:s:=""
g_litfrom:s:=""
g_litto:s:=""
$a_gen_set(names:as,types:as,name:s,t:s){
k:=idx(names,name)
?k>=0{types[k]:=t}:{names<<name;types<<t}
}
$a_gen_get(names:as,types:as,name:s):s{
k:=idx(names,name)
?k>=0{^types[k]}
^"unknown"
}
$a_gen_splitargs(s:s):as{
outv:as:=[];depth:=0;cur:=""
k:=0
~k<|s|{
ch:=s[k]
?ch=="<"{depth+=1}
?ch==">"{depth-=1}
?(ch==",")&&(depth==0){outv<<cur;cur:=""}:{cur+=ch}
k+=1
}
?cur!=""{outv<<cur}
^outv
}
$a_gen_code(t:s):s{
?has(t,"<")&&suf(t,">"){
bname2:=sp(t,"<")[0]
inners:=a_gen_splitargs(t[|bname2|+1:|t|-1])
codes:as:=[]
@x:inners{codes<<a_gen_code(x)}
^bname2+"__"+jn(codes,"_")
}
^a_typecode(t)
}
$a_gen_elem(t:s):s{
?has(" ai mi ni ri ui "," "+t+" "){^"int"}?has(" af mf nf rf "," "+t+" "){^"float"}
?has(" as ms ns rs us "," "+t+" "){^"string"}?has(" ab mb nb rb "," "+t+" "){^"bool"}
?|t|>=2{^t[1:]}
^"unknown"
}
$a_gen_resolved(t:s):b{
?t==""{^true}
?(|t|==1)&&(ord(t,0)>=65)&&(ord(t,0)<=90){^false}
?has(t,"<")&&suf(t,">"){
bname2:=sp(t,"<")[0]
@x:a_gen_splitargs(t[|bname2|+1:|t|-1]){?!a_gen_resolved(x){^false}}
^true
}
?(|t|>=2)&&has(" a m n r u "," "+t[0]+" "){^a_gen_resolved(a_gen_elem(t))}
^true
}
$a_gen_subst(t:s,tps:as,vals:as):s{
?t==""{^t}
k:=idx(tps,t)
?k>=0{^vals[k]}
?has(t,"<")&&suf(t,">"){
bname2:=sp(t,"<")[0]
inners:as:=[]
@x:a_gen_splitargs(t[|bname2|+1:|t|-1]){inners<<a_gen_subst(x,tps,vals)}
allres:=true
@x:inners{?!a_gen_resolved(x){allres:=false}}
?allres{
codes:as:=[]
@x:inners{codes<<a_gen_code(x)}
^bname2+"__"+jn(codes,"_")
}
^bname2+"<"+jn(inners,",")+">"
}
?(|t|>=2)&&has(" a m n r u "," "+t[0]+" "){
inner:=a_gen_subst(a_gen_elem(t),tps,vals)
?inner==a_gen_elem(t){^t}
^t[0]+a_gen_code(inner)
}
^t
}
$a_gen_decode(code:s):s{
?code=="i"{^"int"}?code=="f"{^"float"}?code=="s"{^"string"}
?code=="b"{^"bool"}?code=="v"{^"void"}
^code
}
$a_gen_match(pattern:s,actual:s,tps:as,vals:as,node:i){
?(pattern=="")||(actual=="")||(actual=="unknown"){^}
k:=idx(tps,pattern)
?k>=0{
?(vals[k]!="")&&(vals[k]!=actual){
a_fail("generic type parameter '"+pattern+"' ke do type hain: "+vals[k]+" aur "+actual,node,"Ek hi call mein ek type parameter ka ek hi type hona chahiye.")
^
}
vals[k]:=actual
^
}
?has(pattern,"<")&&suf(pattern,">"){
bname2:=sp(pattern,"<")[0]
inners:=a_gen_splitargs(pattern[|bname2|+1:|pattern|-1])
ainners:as:=[]
ci:=idx(g_clonename,actual)
?(ci>=0)&&(g_clonebase[ci]==bname2){
ainners:=sp(g_clonetypes[ci],";")
}:?pre(actual,bname2+"__"){
codes:=sp(actual[|bname2|+2:],"_")
?|codes|==|inners|{
@cd:codes{ainners<<a_gen_decode(cd)}
}
}:?has(actual,"<")&&suf(actual,">")&&(sp(actual,"<")[0]==bname2){
ainners:=a_gen_splitargs(actual[|bname2|+1:|actual|-1])
}
?|ainners|==|inners|{
j:=0
~j<|inners|{a_gen_match(inners[j],ainners[j],tps,vals,node);j+=1}
}
^
}
?(|pattern|>=2)&&has(" a m n r u "," "+pattern[0]+" ")&&(|actual|>=2)&&(actual[0]==pattern[0]){
a_gen_match(a_gen_elem(pattern),a_gen_elem(actual),tps,vals,node)
}
}
$a_gen_tpsof(name:s):as{
# tps from the final <...> of a template name
last:=0;k:=0
~k<|name|{?name[k]=="<"{last:=k};k+=1}
^a_gen_splitargs(name[last+1:|name|-1])
}
$a_gen_stmpl_tps(tmpl:i):as{
nm:=nv[tmpl]
^a_gen_splitargs(sp(sp(nm,"<")[1],">")[0])
}
$a_gen_istemplate(stmt:i):b{
?(nk[stmt]=="FuncDef")&&has(nv[stmt],"<"){^true}
?(nk[stmt]=="StructDef")&&has(nv[stmt],"<")&&!pre(nv[stmt],"%"){^true}
^false
}
$a_gen_clone(node:i,tps:as,vals:as):i{
n:=mk(nk[node],nv[node],naux[node],naux2[node],nl[node],nc[node])
?nk[node]=="Assign"{naux2[n]:=a_gen_subst(naux2[node],tps,vals)}
?nk[node]=="Param"{naux[n]:=a_gen_subst(naux[node],tps,vals)}
?nk[node]=="FieldDef"{naux[n]:=a_gen_subst(naux[node],tps,vals)}
?(nk[node]=="StructLit")&&(nv[node]==g_litfrom)&&(g_litfrom!=""){nv[n]:=g_litto}
c:=nkid[node]
~c!=-1{nx:=nnext[c];addkid(n,a_gen_clone(c,tps,vals));c:=nx}
^n
}
$a_gen_normwalk(node:i){
?nk[node]=="Assign"{
?naux2[node]!=""{naux2[node]:=a_gen_normalize(naux2[node],node)}
}
c:=nkid[node]
~c!=-1{nx:=nnext[c];a_gen_normwalk(c);c:=nx}
}
$a_gen_normalize(t:s,node:i):s{
?(t=="")||!has(t,"<")||!a_gen_resolved(t){^t}
?(has(" a m n r u "," "+t[0]+" "))&&has(t[1:],"<"){
^t[0]+a_gen_code(a_gen_normalize(t[1:],node))
}
bname2:=sp(t,"<")[0]
inners:as:=[]
@x:a_gen_splitargs(t[|bname2|+1:|t|-1]){inners<<a_gen_normalize(x,node)}
?idx(g_stmplname,bname2)>=0{
^a_gen_instantiate(bname2,inners,node)
}
codes:as:=[]
@x:inners{codes<<a_gen_code(x)}
^bname2+"__"+jn(codes,"_")
}
$a_gen_regfields(sname2:s,fieldsnode:i){
*g_sfstruct,g_sffname,g_sfftype
k:=0
~k<nkids(fieldsnode){
fd:=kidat(fieldsnode,k)
g_sfstruct<<sname2;g_sffname<<nv[fd];g_sfftype<<naux[fd]
k+=1
}
}
$a_gen_regfn(name:s,fnnode:i){
*g_frname,g_frtype,g_pfn,g_pidx,g_pann
pc:=ti(naux2[fnnode])
k:=0
~k<pc{
g_pfn<<name;g_pidx<<k;g_pann<<naux[kidat(fnnode,k)]
k+=1
}
?naux[fnnode]!=""{a_gen_set(g_frname,g_frtype,name,naux[fnnode])}
}
$a_gen_instantiate(bname2:s,types:as,node:i):s{
*g_clonename,g_clonebase,g_clonetypes,g_changed,g_litfrom,g_litto,g_tmplname,g_tmplnode,g_root
codes:as:=[]
@x:types{codes<<a_gen_code(x)}
clone:=bname2+"__"+jn(codes,"_")
?idx(g_clonename,clone)>=0{^clone}
tmpl:=g_stmplnode[idx(g_stmplname,bname2)]
tps:=a_gen_stmpl_tps(tmpl)
g_clonename<<clone;g_clonebase<<bname2;g_clonetypes<<jn(types,";")
g_litfrom:="";g_litto:=""
cdef:=a_gen_clone(tmpl,tps,types)
impl:=""
?has(nv[tmpl],">:"){impl:=sp(nv[tmpl],">:")[1]}
nv[cdef]:=clone
?impl!=""{nv[cdef]:=clone+":"+impl}
k:=0
~k<nkids(cdef){
fd:=kidat(cdef,k)
?!pre(nv[fd],"+"){naux[fd]:=a_gen_normalize(naux[fd],node)}
k+=1
}
addkid(g_root,cdef)
a_gen_regfields(clone,cdef)
g_changed:=true
# methods defined on the generic struct clone along with it
@gm:g_gmnode{
ownerpart:=sp(nv[gm],".")[0]
?sp(ownerpart,"<")[0]!=bname2{~~}
methodpart:=nv[gm][|ownerpart|+1:]
mname:=sp(methodpart,"<")[0]
g_litfrom:=bname2;g_litto:=clone
cfn:=a_gen_clone(gm,tps,types)
g_litfrom:="";g_litto:=""
pc:=ti(naux2[cfn])
?pc>0{naux[kidat(cfn,0)]:=clone}
k:=1
~k<pc{
pp:=kidat(cfn,k)
?naux[pp]!=""{naux[pp]:=a_gen_normalize(naux[pp],node)}
k+=1
}
?naux[cfn]!=""{naux[cfn]:=a_gen_normalize(a_gen_subst(naux[cfn],tps,types),node)}
a_gen_normwalk(cfn)
?has(methodpart,"<"){
nv[cfn]:=clone+"."+methodpart
g_tmplname<<clone+"."+mname;g_tmplnode<<cfn
}:{
nv[cfn]:=clone+"."+mname
addkid(g_root,cfn)
a_gen_regfn(nv[cfn],cfn)
}
}
^clone
}
$a_gen_fieldtype(bt:s,field:s,node:i):s{
ci:=idx(g_clonename,bt)
?ci>=0{
tmpl:=g_stmplnode[idx(g_stmplname,g_clonebase[ci])]
tps:=a_gen_stmpl_tps(tmpl)
types:=sp(g_clonetypes[ci],";")
k:=0
~k<nkids(tmpl){
fd:=kidat(tmpl,k)
?nv[fd]==field{^a_gen_normalize(a_gen_subst(naux[fd],tps,types),node)}
k+=1
}
^"unknown"
}
k:=0
~k<|g_sfstruct|{
?(g_sfstruct[k]==bt)&&(g_sffname[k]==field){^g_sfftype[k]}
k+=1
}
^"unknown"
}
$a_gen_calltype(tmpl:i,callnode:i):s{
tps:=a_gen_tpsof(nv[tmpl])
vals:as:=[]
@t:tps{vals<<""}
k:=0
~k<ti(naux2[tmpl])&&k<nkids(callnode){
a_gen_match(naux[kidat(tmpl,k)],a_gen_syntactic(kidat(callnode,k)),tps,vals,callnode)
k+=1
}
?aerrmsg!=""{aerrmsg:=""}
complete:=true
@v:vals{?v==""{complete:=false}}
?(complete)&&(naux[tmpl]!=""){^a_gen_normalize(a_gen_subst(naux[tmpl],tps,vals),callnode)}
^"unknown"
}
$a_gen_syntactic(node:i):s{
kind:=nk[node]
?kind=="Literal"{^naux[node]}
?kind=="Name"{^a_gen_get(g_vaname,g_vatype,nv[node])}
?kind=="StructLit"{
si:=idx(g_stmplname,nv[node])
?si>=0{
tmpl:=g_stmplnode[si]
tps:=a_gen_stmpl_tps(tmpl)
vals:as:=[]
@t:tps{vals<<""}
k:=0
~k<nkids(tmpl)&&k<nkids(node){
a_gen_match(naux[kidat(tmpl,k)],a_gen_syntactic(kidat(node,k)),tps,vals,node)
k+=1
}
?aerrmsg!=""{aerrmsg:="";^"unknown"}
complete:=true
@v:vals{?v==""{complete:=false}}
?!complete{^"unknown"}
codes:as:=[]
@v:vals{codes<<a_gen_code(v)}
^nv[node]+"__"+jn(codes,"_")
}
^nv[node]
}
?kind=="Field"{
bt:=a_gen_syntactic(kidat(node,0))
^a_gen_fieldtype(bt,nv[node],node)
}
?kind=="Length"{^"int"}
?kind=="ArrayLit"{
?nkids(node)==0{^"unknown"}
elem:=a_gen_syntactic(kidat(node,0))
k:=1;~k<nkids(node){?a_gen_syntactic(kidat(node,k))!=elem{^"unknown"};k+=1}
?elem=="unknown"{^"unknown"}
^"a"+a_gen_code(elem)
}
?kind=="MapLit"{
?nkids(node)==0{^"unknown"}
val:=a_gen_syntactic(kidat(node,1))
k:=3;~k<nkids(node){?a_gen_syntactic(kidat(node,k))!=val{^"unknown"};k+=2}
?val=="unknown"{^"unknown"}
kt:=a_gen_syntactic(kidat(node,0))
prefix:="m";?has(" int bool "," "+kt+" "){prefix:="n"}
^prefix+a_gen_code(val)
}
?kind=="Index"{
bt:=a_gen_syntactic(kidat(node,0))
?(|bt|>=2)&&has(" a m n r "," "+bt[0]+" "){^a_gen_elem(bt)}
?bt=="string"{^"string"}
^"unknown"
}
?kind=="Slice"{^a_gen_syntactic(kidat(node,0))}
?kind=="Call"{
?pre(nv[node],".")&&(nkids(node)>0){
owner:=a_gen_syntactic(kidat(node,0))
key:=owner+nv[node]
rt:=a_gen_get(g_frname,g_frtype,key)
?rt!="unknown"{^rt}
ti2:=idx(g_tmplname,key)
?ti2>=0{^a_gen_calltype(g_tmplnode[ti2],node)}
^"unknown"
}
rt:=a_gen_get(g_frname,g_frtype,nv[node])
?rt!="unknown"{^rt}
ti2:=idx(g_tmplname,nv[node])
?ti2>=0{^a_gen_calltype(g_tmplnode[ti2],node)}
?a_isin(nv[node],"tcprecv tcperr uat uchr uslice ts fr rd rln awaits futsrace hreq tlsrecv tlserr sqlerr h2get h2post h2req h2ver h2last tlsalpn csprnghex csprngb64 udperr"){^"string"}
?a_isin(nv[node],"ulen ucode await futrace ti"){^"int"}
?a_isin(nv[node],"awaitt futall csprng udprecvb tcprecvb tcprecvbt tlsrecvb tlsrecvbt zdef zinf zdefl zinfl"){^"ai"}
?nv[node]=="fut"{^"ui"}
?nv[node]=="futs"{^"us"}
?nv[node]=="tf"{^"float"}
?a_isin(nv[node],"sp args ls jarr jkeys awaitts futsall sqlquery sqlqueryp"){^"as"}
?a_isin(nv[node],"assert assertm"){^"bool"}
^"unknown"
}
?kind=="BinOp"{
lt:=a_gen_syntactic(kidat(node,0));rt:=a_gen_syntactic(kidat(node,1))
?(nv[node]=="+")&&((lt=="string")||(rt=="string")){^"string"}
?a_isin(nv[node],"== != < <= > >= && ||"){^"bool"}
?(lt=="float")||(rt=="float"){^"float"}
?(lt=="int")&&(rt=="int"){^"int"}
^"unknown"
}
?kind=="UnaryOp"{
?nv[node]=="!"{^"bool"}
^a_gen_syntactic(kidat(node,0))
}
^"unknown"
}
$a_gen_collectann(node:i){
?(nk[node]=="Assign")&&(naux2[node]!=""){
a_gen_set(g_vaname,g_vatype,nv[node],a_gen_normalize(naux2[node],node))
}
c:=nkid[node]
~c!=-1{nx:=nnext[c];a_gen_collectann(c);c:=nx}
}
$a_gen_collectsynth(node:i){
?(nk[node]=="Assign")&&(naux2[node]=="")&&(idx(g_vaname,nv[node])<0){
t:=a_gen_syntactic(kidat(node,0))
?t!="unknown"{a_gen_set(g_vaname,g_vatype,nv[node],t)}
}
c:=nkid[node]
~c!=-1{nx:=nnext[c];a_gen_collectsynth(c);c:=nx}
}
$a_gen_clonefn(tmpl:i,tps:as,vals:as,mangled:s,node:i){
*g_clones,g_changed,g_litfrom,g_litto
?idx(g_clones,mangled)>=0{^}
g_clones<<mangled
g_litfrom:="";g_litto:=""
clone:=a_gen_clone(tmpl,tps,vals)
nv[clone]:=mangled
pc:=ti(naux2[clone])
k:=0
~k<pc{
pp:=kidat(clone,k)
?naux[pp]!=""{naux[pp]:=a_gen_normalize(naux[pp],node)}
k+=1
}
?naux[clone]!=""{naux[clone]:=a_gen_normalize(a_gen_subst(naux[clone],tps,vals),node)}
a_gen_normwalk(clone)
addkid(g_root,clone)
a_gen_regfn(mangled,clone)
g_changed:=true
}
$a_gen_defer(kind:s,node:i,bname2:s,missing:as){
*g_defkind,g_defnode,g_defbase,g_defmissing
?g_defkind==""{
g_defkind:=kind;g_defnode:=node;g_defbase:=bname2;g_defmissing:=jn(missing,", ")
}
}
$a_gen_expand_call(node:i,expected:s){
*g_changed
ismethod:=pre(nv[node],".")&&(nkids(node)>0)
bname2:=nv[node]
?ismethod{
owner:=a_gen_syntactic(kidat(node,0))
bname2:=owner+nv[node]
}
ti2:=idx(g_tmplname,bname2)
?ti2<0{^}
tmpl:=g_tmplnode[ti2]
tps:=a_gen_tpsof(nv[tmpl])
np:=ti(naux2[tmpl])
?nkids(node)!=np{
shown:=nkids(node);want:=np
?ismethod{shown-=1;want-=1}
a_fail("generic function '"+bname2+"' ko "+ts(want)+" argument chahiye, "+ts(shown)+" diye",node,"")
^
}
vals:as:=[]
@t:tps{vals<<""}
k:=0
~k<np{
a_gen_match(naux[kidat(tmpl,k)],a_gen_syntactic(kidat(node,k)),tps,vals,node)
?aerrmsg!=""{^}
k+=1
}
missing:as:=[]
k:=0;~k<|tps|{?vals[k]==""{missing<<tps[k]};k+=1}
?(|missing|>0)&&(expected!="")&&(naux[tmpl]!=""){
a_gen_match(naux[tmpl],expected,tps,vals,node)
?aerrmsg!=""{^}
missing:=[]
k:=0;~k<|tps|{?vals[k]==""{missing<<tps[k]};k+=1}
}
?|missing|>0{
a_gen_defer("fn",node,bname2,missing)
^
}
codes:as:=[]
@v:vals{codes<<a_gen_code(v)}
mangled:=rep(bname2,".","_")+"__"+jn(codes,"_")
nv[node]:=mangled
g_changed:=true
a_gen_clonefn(tmpl,tps,vals,mangled,node)
}
$a_gen_expand_structlit(node:i,expected:s){
*g_changed
si:=idx(g_stmplname,nv[node])
?si<0{^}
tmpl:=g_stmplnode[si]
tps:=a_gen_stmpl_tps(tmpl)
vals:as:=[]
@t:tps{vals<<""}
k:=0
~k<nkids(tmpl)&&k<nkids(node){
a_gen_match(naux[kidat(tmpl,k)],a_gen_syntactic(kidat(node,k)),tps,vals,node)
?aerrmsg!=""{^}
k+=1
}
missing:as:=[]
k:=0;~k<|tps|{?vals[k]==""{missing<<tps[k]};k+=1}
?(|missing|>0)&&(expected!=""){
a_gen_match(nv[node]+"<"+jn(tps,",")+">",expected,tps,vals,node)
?aerrmsg!=""{^}
missing:=[]
k:=0;~k<|tps|{?vals[k]==""{missing<<tps[k]};k+=1}
}
?|missing|>0{
a_gen_defer("struct",node,nv[node],missing)
^
}
nv[node]:=a_gen_instantiate(nv[node],vals,node)
g_changed:=true
}
$a_gen_paramann(node:i,ix:i):s{
key:=nv[node]
?pre(key,".")&&(nkids(node)>0){
owner:=a_gen_syntactic(kidat(node,0))
key:=owner+key
}
k:=0
~k<|g_pfn|{
?(g_pfn[k]==key)&&(g_pidx[k]==ix){^g_pann[k]}
k+=1
}
ti2:=idx(g_tmplname,key)
?ti2>=0{
tmpl:=g_tmplnode[ti2]
?ix<ti(naux2[tmpl]){^naux[kidat(tmpl,ix)]}
}
^""
}
$a_gen_walk(node:i,expected:s,curret:s){
*g_changed
?aerrmsg!=""{^}
kind:=nk[node]
?kind=="Assign"{
expv:=naux2[node]
?expv==""{
expv:=a_gen_get(g_vaname,g_vatype,nv[node])
?expv=="unknown"{expv:=""}
}
?expv!=""{expv:=a_gen_normalize(expv,node)}
a_gen_walk(kidat(node,0),expv,curret)
?naux2[node]!=""{
ann:=a_gen_normalize(naux2[node],node)
?(idx(g_stmplname,ann)>=0)&&(nk[kidat(node,0)]=="StructLit")&&pre(nv[kidat(node,0)],ann+"__"){
ann:=nv[kidat(node,0)]
}
?ann!=naux2[node]{naux2[node]:=ann;g_changed:=true}
a_gen_set(g_vaname,g_vatype,nv[node],ann)
}
^
}
?kind=="Return"{
?nkids(node)>0{a_gen_walk(kidat(node,0),curret,curret)}
^
}
?kind=="Call"{
k:=0
~k<nkids(node){
pann:=a_gen_paramann(node,k)
?!(pann!=""&&a_gen_resolved(pann)){pann:=""}
a_gen_walk(kidat(node,k),pann,curret)
k+=1
}
a_gen_expand_call(node,expected)
^
}
?kind=="StructLit"{
k:=0
~k<nkids(node){
ft:=""
j:=0
~j<|g_sfstruct|{
?(g_sfstruct[j]==nv[node])&&(g_sffname[j]!=""){
# field order: nth registered field of this struct
seen:=0
j2:=0
~j2<|g_sfstruct|{
?g_sfstruct[j2]==nv[node]{
?seen==k{ft:=g_sfftype[j2]}
seen+=1
}
j2+=1
}
j:=|g_sfstruct|
}
j+=1
}
?!(ft!=""&&a_gen_resolved(ft)){ft:=""}
a_gen_walk(kidat(node,k),ft,curret)
k+=1
}
a_gen_expand_structlit(node,expected)
^
}
?kind=="ArrayLit"{
elemexp:=""
?(|expected|>=2)&&(expected[0]=="a"){elemexp:=a_gen_elem(expected)}
k:=0;~k<nkids(node){a_gen_walk(kidat(node,k),elemexp,curret);k+=1}
^
}
?kind=="MapLit"{
valexp:=""
?(|expected|>=2)&&has(" m n "," "+expected[0]+" "){valexp:=a_gen_elem(expected)}
k:=0
~k<nkids(node){
?k%2==1{a_gen_walk(kidat(node,k),valexp,curret)}:{a_gen_walk(kidat(node,k),"",curret)}
k+=1
}
^
}
?kind=="BinOp"{
expv:="";?nv[node]=="+"{expv:=expected}
a_gen_walk(kidat(node,0),expv,curret)
a_gen_walk(kidat(node,1),expv,curret)
^
}
c:=nkid[node]
~c!=-1{nx:=nnext[c];a_gen_walk(c,"",curret);c:=nx}
}
$a_expand_generics(root:i){
*g_tmplname,g_tmplnode,g_stmplname,g_stmplnode,g_gmnode
*g_vaname,g_vatype,g_frname,g_frtype,g_pfn,g_pidx,g_pann
*g_sfstruct,g_sffname,g_sfftype,g_clonename,g_clonebase,g_clonetypes
*g_clones,g_root,g_changed,g_defkind,g_defnode,g_defbase,g_defmissing
*nkid,nlast,nkidcount
g_tmplname:=[];g_tmplnode:=[];g_stmplname:=[];g_stmplnode:=[];g_gmnode:=[]
g_vaname:=[];g_vatype:=[];g_frname:=[];g_frtype:=[]
g_pfn:=[];g_pidx:=[];g_pann:=[]
g_sfstruct:=[];g_sffname:=[];g_sfftype:=[]
g_clonename:=[];g_clonebase:=[];g_clonetypes:=[];g_clones:=[]
g_root:=root
k:=0
~k<nkids(root){
stmt:=kidat(root,k)
?(nk[stmt]=="FuncDef")&&has(nv[stmt],"<"){
?(has(nv[stmt],"."))&&has(sp(nv[stmt],".")[0],"<"){
g_gmnode<<stmt
}:{
gbase:=sp(nv[stmt],"<")[0]
?idx(g_tmplname,gbase)>=0{
a_fail("generic function '"+gbase+"' do baar define hua hai",stmt,"")
^
}
g_tmplname<<gbase;g_tmplnode<<stmt
}
}
?(nk[stmt]=="StructDef")&&has(nv[stmt],"<")&&!pre(nv[stmt],"%"){
gbase:=sp(nv[stmt],"<")[0]
?idx(g_stmplname,gbase)>=0{
a_fail("generic struct '"+gbase+"' do baar define hua hai",stmt,"")
^
}
g_stmplname<<gbase;g_stmplnode<<stmt
}
k+=1
}
?(|g_tmplname|==0)&&(|g_stmplname|==0)&&(|g_gmnode|==0){^}
n0:=nkids(root)
k:=0
~k<n0{
stmt:=kidat(root,k)
?(nk[stmt]=="StructDef")&&!pre(nv[stmt],"%"){
skey:=sp(sp(nv[stmt],"<")[0],":")[0]
a_gen_regfields(skey,stmt)
}
?(nk[stmt]=="FuncDef")&&!a_gen_istemplate(stmt){
a_gen_regfn(nv[stmt],stmt)
}
a_gen_collectann(stmt)
k+=1
}
k:=0
~k<n0{
stmt:=kidat(root,k)
?(nk[stmt]=="FuncDef")&&!a_gen_istemplate(stmt){
j:=0
~j<ti(naux2[stmt]){
pp:=kidat(stmt,j)
?naux[pp]!=""{a_gen_set(g_vaname,g_vatype,nv[pp],a_gen_normalize(naux[pp],stmt))}
j+=1
}
}
k+=1
}
k:=0
~k<n0{a_gen_collectsynth(kidat(root,k));k+=1}
round:=0
~round<64{
g_changed:=false
g_defkind:="";g_defnode:=-1;g_defbase:="";g_defmissing:=""
n0=nkids(root)
k:=0
~k<n0{
stmt:=kidat(root,k)
?!a_gen_istemplate(stmt){
?nk[stmt]=="FuncDef"{
j:=0
~j<ti(naux2[stmt]){
pp:=kidat(stmt,j)
?naux[pp]!=""{
nann:=a_gen_normalize(naux[pp],stmt)
?nann!=naux[pp]{naux[pp]:=nann;g_changed:=true}
a_gen_set(g_vaname,g_vatype,nv[pp],naux[pp])
}
j+=1
}
?naux[stmt]!=""{
rann:=a_gen_normalize(naux[stmt],stmt)
?rann!=naux[stmt]{naux[stmt]:=rann;g_changed:=true}
}
a_gen_collectann(stmt)
j:=ti(naux2[stmt])
~j<nkids(stmt){a_gen_walk(kidat(stmt,j),"",naux[stmt]);j+=1}
}:?nk[stmt]=="StructDef"{
?!pre(nv[stmt],"%"){
j:=0
~j<nkids(stmt){
fd:=kidat(stmt,j)
?!pre(nv[fd],"+"){
nft:=a_gen_normalize(naux[fd],stmt)
?nft!=naux[fd]{naux[fd]:=nft;g_changed:=true}
}
j+=1
}
}
}:{a_gen_walk(stmt,"","")}
}
?aerrmsg!=""{^}
k+=1
}
?!g_changed{round:=64}:{round+=1}
}
?g_defkind!=""{
?g_defkind=="struct"{
a_fail("generic struct '"+g_defbase+"' ka type parameter "+g_defmissing+" infer nahi hua",g_defnode,"Field value annotate karo ya type likho, jaise x:"+g_defbase+"<i>:="+g_defbase+"{...}.")
}:{
a_fail("generic function '"+g_defbase+"' ka type parameter "+g_defmissing+" infer nahi hua",g_defnode,"Argument ko annotate karo (x:ai:=[...]), literal do, ya expected type do (xs:as:=f()).")
}
^
}
# bare generic-struct annotation with no instantiation context
k:=0
~k<nkids(root){
stmt:=kidat(root,k)
?!a_gen_istemplate(stmt){
anns:as:=[]
?nk[stmt]=="FuncDef"{
j:=0
~j<ti(naux2[stmt]){
?naux[kidat(stmt,j)]!=""{anns<<naux[kidat(stmt,j)]}
j+=1
}
?naux[stmt]!=""{anns<<naux[stmt]}
}
a_gen_collect_bare(stmt,anns)
@ann:anns{
?idx(g_stmplname,ann)>=0{
a_fail("generic struct '"+ann+"' ka type parameter infer nahi hua",stmt,"Type likho, jaise "+ann+"<i> ya "+ann+"<s>.")
^
}
}
}
k+=1
}
kept:ai:=[]
k:=0
~k<nkids(root){
stmt:=kidat(root,k)
?!a_gen_istemplate(stmt){kept<<stmt}
k+=1
}
nkid[root]:=-1;nlast[root]:=-1;nkidcount[root]:=0
@s:kept{nnext[s]:=-1;addkid(root,s)}
}
$a_gen_collect_bare(node:i,anns:as){
?(nk[node]=="Assign")&&(naux2[node]!=""){anns<<naux2[node]}
c:=nkid[node]
~c!=-1{nx:=nnext[c];a_gen_collect_bare(c,anns);c:=nx}
}


# ---- entry point --------------------------------------------------------------
$analyze(root:i):b{
*aerrmsg,aerrline,aerrcol,aerrhint,aerrmsgs,aerrlines,aerrcols,aerrhints,a_collecting
*fnames,fnode,fret,a_fpstart,a_fpcount,a_fpname,a_fptype,a_fpann
*gname,gtype,sname,a_sfstart,a_sfcount,a_sfname,a_sftype,a_sdone,a_snode
*iname,a_imstart,a_imcount,a_imname,a_imptypes,a_imret,a_inode
*a_embstruct,a_embname,a_implstruct,a_implname
*a_lname,a_ltype,a_lfn,a_lstart,a_lbase,a_ltail,a_gdname,a_gdfn
*warncode,warnmsg,warnline,warncol,warnhint,a_uname,a_ufn,a_cname
*a_fmap,a_fmapn,a_gmap,a_gmapn,a_smap,a_smapn,a_imap,a_imapn
*a_usedset,a_usedn,a_callset,a_calln,a_declmap,a_declbuilt
aerrmsg:="";aerrline:=0;aerrcol:=0;aerrhint:=""
aerrmsgs:=[];aerrlines:=[];aerrcols:=[];aerrhints:=[];a_collecting:=false
fnames:=[];fnode:=[];fret:=[];a_fpstart:=[];a_fpcount:=[]
a_fpname:=[];a_fptype:=[];a_fpann:=[]
gname:=[];gtype:=[]
sname:=[];a_sfstart:=[];a_sfcount:=[];a_sfname:=[];a_sftype:=[]
a_sdone:=[];a_snode:=[]
iname:=[];a_imstart:=[];a_imcount:=[];a_imname:=[];a_imptypes:=[]
a_imret:=[];a_inode:=[]
a_embstruct:=[];a_embname:=[];a_implstruct:=[];a_implname:=[]
a_lname:=[];a_ltype:=[];a_lfn:=[]
a_lstart:=[];a_lbase:=[];a_ltail:=1000000000
a_gdname:=[];a_gdfn:=[]
warncode:=[];warnmsg:=[];warnline:=[];warncol:=[];warnhint:=[]
a_fmap:mi:={};a_fmapn:=0;a_gmap:mi:={};a_gmapn:=0
a_smap:mi:={};a_smapn:=0;a_imap:mi:={};a_imapn:=0
a_usedset:mi:={};a_usedn:=0;a_callset:mi:={};a_calln:=0
a_declmap:mi:={};a_declbuilt:=false
a_uname:=[];a_ufn:=[];a_cname:=[]
a_expand_generics(root)
?aerrmsg!=""{^false}
a_collect(root)
?aerrmsg!=""{^false}
a_infer(root)
a_collecting:=true
a_check(root)
a_collecting:=false
?|aerrmsgs|>0{aerrmsg:=aerrmsgs[0];aerrline:=aerrlines[0];aerrcol:=aerrcols[0];aerrhint:=aerrhints[0];^false}
?aerrmsg!=""{^false}
a_warnings(root)
^true
}
