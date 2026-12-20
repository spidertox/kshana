# KSHANA self-hosting Stage 5: CLI in KSHANA.
# Imports lexlib, astlib, analyze, codegen, fmtlib (in that order).
&"lexlib.ksh"
&"astlib.ksh"
&"analyze.ksh"
&"codegen.ksh"
&"fmtlib.ksh"
VERSION:s:="6.2.0"
clifile:s:=""
jsonerr:b:=false
$classify(msg:s):as{
m:=lo(msg)
needles:as:=["c compiler","index sirf","array nahi hai","builtin","reserved naam","khaali array","push sirf statement","define nahi hai","argument chahiye","nahi daal sakte","wapas karta hai","sirf int","string","argument","indent","string band nahi","unknown escape","expected tha","expected thi","samajh nahi aaya","sirf loop ke andar","sirf kaam","top level","do baar define","duplicate parameter","khaali hai","file nahi mili","struct","import","match pattern","constant"]
codes:as:=["E900","E203","E203","E202","E205","E203","E204","E201","E202","E203","E203","E203","E203","E203","E101","E102","E102","E103","E103","E100","E204","E204","E204","E205","E205","E103","E901","E203","E206","E203","E205"]
hints:as:=["The generated C failed to compile; report this as a compiler bug.","Index/slice bounds must be int: a[0], s[1:3].","Only arrays (ai/aai/...), maps (mi/mai/...) and strings can be indexed or iterated; push needs an array.","Check the built-in name and argument count in DESIGN-AI.md.","Built-in names (absp/min/max/sort/rd/...) cannot be redefined.","Annotate an empty array/map: a:ai:=[], m:mi:={}, or push an element so the type is inferred.","Use a<<value as a statement, not inside an expression.","Define it before use: name := value, or $name(...) { ... } for a function.","Call the function with exactly the declared number of arguments.","Assign a value of the variable's inferred/declared type.","Return a value of the function's return type.","Use int operands here (range bounds and % are int-only).","Check operand types; strings support +, ==/!=, </>, index, slice, sp/jn.","Pass an argument of the parameter's type.","Use { } blocks (symbol syntax) or consistent 4-space indent.","Close the string with the matching quote on the same line.","Valid escapes: \\n \\t \\r \\\\ \\\" \\' \\0.","Insert the expected symbol at this position; see DESIGN-AI.md symbol table.","End the statement with ; or a newline, or close the block with }.","Remove/replace this character; see DESIGN-AI.md for valid symbols.","!! (break) and ~~ (continue) are only valid inside @/~ loops.","^ (return) is only valid inside a $ function body.","Define $ functions only at file top level.","Rename or remove the duplicate definition.","Give each parameter a unique name.","A block needs at least one statement.","Check the source file path.","Structs: %Name{field:type} defines, Name{v,...} constructs, p.field reads.","Import with &\"path.ksh\" relative to the importing file; cycles are rejected.","Match patterns are literals of the subject type, or :{ } for default.","pi/tau/eu are reserved math constants and cannot be assigned."]
@k:0..|needles|-1{?has(m,needles[k]){^[codes[k],hints[k]]}}
^["E999","See DESIGN-AI.md / SPEC.md for the valid syntax."]
}
$emiterror(msg:s,line:i,col:i,code:s,hint:s){
*clifile,jsonerr
?code==""{ch:=classify(msg);code:=ch[0];?hint==""{hint:=ch[1]}}
expv:="";got:=""
?has(msg," expected tha, lekin "){
parts:=sp(msg," expected tha, lekin ")
expv:=parts[0];got:=parts[1]
?has(got," mila"){got:=got[0:|got|-5]}
}
?jsonerr{
ctx:=""
?clifile!=""&&line>0{
srclines:=sp(fr(clifile),"\n")
?line<=|srclines|{ctx:=tr(srclines[line-1])}
}
err("{\"ok\":false,\"error\":{\"file\":\""+jesc(clifile)+"\",\"line\":"+ts(line)+",\"col\":"+ts(col)+",\"code\":\""+code+"\",\"severity\":\"error\",\"message\":\""+jesc(msg)+"\",\"hint\":\""+jesc(hint)+"\",\"expected\":\""+jesc(expv)+"\",\"got\":\""+jesc(got)+"\",\"context\":\""+jesc(ctx)+"\"}}")
}:{
loc:=""
?clifile!=""{loc:=clifile+":"}
?line>0{?col>0{loc+=ts(line)+":"+ts(col)+": "}:{loc+=ts(line)+": "}}
err(loc+"error["+code+"]: "+msg)
?hint!=""{err("  hint: "+hint)}
}
}
$warnjson():s{
r:="["
@k:0..|warncode|-1{
?k>0{r+=","}
r+="{\"code\":\""+warncode[k]+"\",\"message\":\""+jesc(warnmsg[k])+"\",\"line\":"+ts(warnline[k])+",\"col\":"+ts(warncol[k])+",\"hint\":\""+jesc(warnhint[k])+"\"}"
}
^r+"]"
}
$dirname(p:s):s{
ix:=idx(sp(p,""),"/")
last:=-1
@k:0..|p|-1{?p[k]=="/"{last:=k}}
?last<0{^"."}
?last==0{^"/"}
^p[0:last]
}
$normpath(p:s):s{
absp:=pre(p,"/")
parts:=sp(p,"/");outv:as:=[]
@part:parts{
?part==""||part=="."{~~}
?part==".."{
?|outv|>0&&outv[|outv|-1]!=".."{pop(outv)}:?absp{~~}:{outv<<part}
}:{outv<<part}
}
r:=jn(outv,"/")
?absp{r:="/"+r}
?r==""{r:="."}
^r
}
$abspath(p:s):s{
?pre(p,"/"){^normpath(p)}
^normpath(cwd()+"/"+p)
}
seenpaths:as:=[]
stackpaths:as:=[]
loaderr:b:=false
$pkgdir():s{^home()+"/.kshana/packages"}
$pkgentry(name:s):s{
basev:=pkgdir()+"/"+name
cands:as:=[name+".ksh","main.ksh","lib.ksh","index.ksh"]
@c:cands{?fx(basev+"/"+c){^basev+"/"+c}}
^""
}
$resolveimport(path:s,fromfile:s):s{
?pre(path,"pkg:"){
rest:=path[4:]
?has(rest,"/"){^pkgdir()+"/"+rest}
e:=pkgentry(rest)
?e!=""{^e}
^pkgdir()+"/"+rest+"/"+rest+".ksh"
}
^normpath(dirname(abspath(fromfile))+"/"+path)
}
$loadprog(path:s):i{
*seenpaths,stackpaths,loaderr,clifile
absp:=abspath(path)
seenpaths:=[absp];stackpaths:=[absp];loaderr:=false
src:=fr(path)
?fe()!=""{
emiterror("file nahi mili: "+path,0,0,"","")
loaderr:=true;^-1
}
root:=parseprog(src)
?pfailed{
emiterror(perrmsg,perrline,perrcol,"","")
loaderr:=true;^-1
}
^expandimports(root,path)
}
$expandimports(root:i,path:s):i{
*seenpaths,stackpaths,loaderr
outv:=mk("Program","","","",1,1)
c:=nkid[root]
~c!=-1&&!loaderr{
nx:=nnext[c]
?nk[c]=="Import"{
target:=resolveimport(nv[c],path)
?idx(stackpaths,target)>=0{
emiterror("import cycle hai: "+nv[c]+" khud ko import karta hai",nl[c],nc[c],"E206","Remove the circular & import; modules must form a DAG.")
loaderr:=true;^-1
}
?idx(seenpaths,target)<0{
?!fx(target){
hint:="Path is relative to the importing .ksh file."
?pre(nv[c],"pkg:"){hint:="Install it first: kshana install <user/repo>, then &\"pkg:name\"."}
emiterror("import file nahi mili: "+nv[c],nl[c],nc[c],"E901",hint)
loaderr:=true;^-1
}
seenpaths<<target;stackpaths<<target
sub:=parseprogkeep(fr(target))
?pfailed{
emiterror(perrmsg,perrline,perrcol,"","")
loaderr:=true;^-1
}
subexp:=expandimports(sub,target)
?loaderr{^-1}
sc:=nkid[subexp]
~sc!=-1{snx:=nnext[sc];nnext[sc]:=-1;addkid(outv,sc);sc:=snx}
pop(stackpaths)
}
}:{
nnext[c]:=-1;addkid(outv,c)
}
c:=nx
}
^outv
}
$canonviolations(src:s,strict:b):i{
words:as:=["kaam","wapas","agar","warna","jabtak","dohrao","in","bolo","sach","jhooth","aur","ya","nahi","roko","jaari","kadam","if","else","while","for","return","print","and","or","not","break","continue","fn","ret","exit","len","push","int","float","string","bool","void"]
repl:as:=["$","^","?",":","~","@",":","!","true","false","&&","||","!","!!","~~",";step","?",":","~","@","^","!","&&","||","!","!!","~~","$","^","^^","|a|","a<<v","i","f","s","b","v"]
ts2:=lexall(src)
?failed{emiterror("lex error",0,0,"","");^1}
count:=0
?strict{
@k:0..|sqline|-1{
emiterror("non-canonical single-quote string; canonical hai double quote",sqline[k],sqcol[k],"E104","Use \"text\" (one construct, one spelling).")
count+=1
}
@k:0..|usline|-1{
emiterror("non-canonical number underscore; canonical hai plain digits",usline[k],uscol[k],"E104","Write 1000000, not 1_000_000.")
count+=1
}
@t:ts2{
?(t.kind=="++")||(t.kind=="--"){
emiterror("non-canonical '"+t.kind+"'; canonical hai '+=1'/'-=1'",t.line,t.col,"E104","Use a+=1 (one construct, one spelling).")
count+=1
}
?t.kind=="->"{
emiterror("non-canonical return-type '->'; canonical hai ':type'",t.line,t.col,"E104","Use $f(x):i{...}.")
count+=1
}
}
}
@t:ts2{
ix:=idx(words,t.val)
?ix>=0&&t.kind!="STRING"{
emiterror("non-canonical spelling '"+t.val+"'; canonical hai '"+repl[ix]+"'",t.line,t.col,"E104","Replace '"+t.val+"' with '"+repl[ix]+"' (one construct, one spelling).")
count+=1;~~
}
uni:=false
@k:0..|t.val|-1{?ord(t.val,k)>=128{uni:=true}}
?uni&&t.kind!="STRING"{
emiterror("non-canonical Unicode symbol '"+t.val+"'; ASCII sigil use karo",t.line,t.col,"E104","Unicode glyphs split into multiple LLM tokens; use the ASCII sigil from DESIGN-AI.md.")
count+=1;~~
}
?t.kind=="="&&t.val=="="{
emiterror("non-canonical assignment '='; canonical hai ':='",t.line,t.col,"E104","Use := for declare/assign so == comparison is never confused.")
count+=1;~~
}
?t.kind=="BOLO"&&t.val==">>"{
emiterror("non-canonical print '>>'; canonical hai '!'",t.line,t.col,"E104","Use !expr to print.")
count+=1;~~
}
?t.kind=="INDENT"{
emiterror("non-canonical indent block; canonical hai { } block",t.line,t.col,"E104","Wrap the block in { } so indentation carries no meaning.")
count+=1
}
}
^count
}
$shquote(s:s):s{^"'"+rep(s,"'","'\\''")+"'"}
# Temp dir: TMPDIR (Termux/Android: $PREFIX/tmp, /tmp nahi hota), warna /tmp.
$tmpdir():s{
t:=env("TMPDIR")
?t==""{^"/tmp"}
~|t|>1&&suf(t,"/"){t:=t[0:|t|-1]}
^t
}
# Default C compiler: env CC, warna cc/gcc/clang me se jo mile
# (Termux me aam taur par sirf clang hota hai, gcc nahi). --cc isse upar hai.
$defaultcc():s{
?env("CC")!=""{^env("CC")}
cands:as:=["cc","gcc","clang"]
@c:cands{?sys("command -v "+c+" >/dev/null 2>&1")==0{^c}}
^"cc"
}
# Binary cache + incremental compilation: cache key = hash of generated C
# (imports already expanded into it) + C compiler + version. Unchanged
# program -> cached binary reused, no C compile. Changed program -> only
# the user translation unit recompiles; the runtime is a cached object.
# Band karo: --no-cache ya KSHANA_NO_CACHE=1. Jagah: KSHANA_CACHE_DIR.
$cachedir():s{
t:=env("KSHANA_CACHE_DIR")
?t!=""{
~|t|>1&&suf(t,"/"){t:=t[0:|t|-1]}
^t
}
^tmpdir()+"/kshana-cache"
}
$hashkey(s:s):s{
h1:=5381;h2:=52711
@line:sp(s,"\n"){
pos:=0
~pos<|line|{
chunk:=line[pos:pos+256]
@k:0..|chunk|-1{b:=ord(chunk,k);h1:=(h1*131+b)%1000000007;h2:=(h2*137+b)%998244353}
pos+=256
}
h1:=(h1*131+10)%1000000007;h2:=(h2*137+10)%998244353
}
^ts(h1)+"-"+ts(h2)+"-"+ts(|s|)
}
$findch(s:s,c:s):i{
?|s|>0{@k:0..|s|-1{?s[k]==c{^k}}}
^-1
}
$runtimeheader(rt:s):s{
outv:as:=[];incomment:b:=false
@l:sp(rt,"\n"){
?incomment{?has(l,"*/"){incomment:=false};~~}
?pre(l,"/*"){?!has(l,"*/"){incomment:=true};~~}
?pre(l,"#")||pre(l,"typedef"){outv<<l;~~}
?pre(l,"static "){
body:=l[7:]
?has(body,"("){
?suf(body,";")&&!has(body,"{"){outv<<body}:{outv<<tr(body[0:findch(body,"{")])+";"}
}:{
@d:sp(body[0:|body|-1],"; "){
dd:=d
?pre(dd,"static "){dd:=dd[7:]}
eq:=findch(dd,"=")
?eq>=0{dd:=tr(dd[0:eq])}
outv<<"extern "+dd+";"
}
}
}
}
^jn(outv,"\n")+"\n"
}
$runtimec(rt:s):s{
outv:as:=[]
@l:sp(rt,"\n"){
x:=l
?pre(x,"static "){x:=x[7:]}
outv<<rep(x,"; static ","; ")
}
^jn(outv,"\n")
}
$stripksh(p:s):s{
?suf(p,".ksh"){^p[0:|p|-4]}
^p
}
$repl_isdecl(e:s):b{
t:=tr(e);?t==""{^false}
^has("$%&",t[0])
}
$repl_isstmt(e:s):b{
t:=tr(e);?t==""{^true}
?has("$%&!?~@*^",t[0]){^true}
^has(e,":=")||has(e,"+=")||has(e,"-=")||has(e,"*=")||has(e,"/=")||has(e,"%=")||has(e,"<<")
}
$runrepl():i{
decls:as:=[];stmts:as:=[];prev:=""
?tty(){err("KSHANA "+VERSION+" repl -- :q quit, :reset clear, :help")}
~true{
?tty(){out("ksh> ")}
line:=rln()
?fe()=="eof"{^0}
entry:=line
~cnt(entry,"{")>cnt(entry,"}"){
?tty(){out("... ")}
more:=rln()
?fe()=="eof"{!!}
entry+="\n"+more
}
entry:=tr(entry)
?entry==""{~~}
?entry==":q"||entry==":quit"||entry=="exit"{^0}
?entry==":reset"{decls:=[];stmts:=[];prev:="";~~}
?entry==":help"{
err("Type KSHANA: x:=5, !x, bare expression prints, $f(n){^n*n}, ??{...}:{!ex()}. :q :reset")
~~
}
isdecl:=repl_isdecl(entry)
forms:as:=[entry]
?!repl_isstmt(entry){forms:=["!("+entry+")",entry]}
committed:=false;lasterr:=""
@form:forms{
?committed{!!}
parts:as:=[]
@d:decls{parts<<d}
?isdecl{parts<<form}
@st:stmts{parts<<st}
?!isdecl{parts<<form}
prog:=jn(parts,"\n")+"\n"
tmp:=tmpdir()+"/kshana-repl-"+ts(pid())+".ksh"
fw(tmp,prog)
outf:=tmp+".out";errf:=tmp+".err"
rc:=sys(shquote(exe())+" run "+shquote(tmp)+" >"+shquote(outf)+" 2>"+shquote(errf))
outtxt:=fr(outf);errtxt:=fr(errf)
suffix:=outtxt
?pre(outtxt,prev){suffix:=outtxt[|prev|:]}
?rc==0{
out(suffix)
?errtxt!=""{err(tr(errtxt))}
prev:=outtxt
?isdecl{decls<<entry}:{stmts<<entry}
committed:=true
}:{
lasterr:=tr(errtxt)
?lasterr==""{lasterr:="exit code "+ts(rc)}
?!has(errtxt,"error["){
?suffix!=""{out(suffix)}
!!
}
}
}
?!committed&&lasterr!=""{err(lasterr)}
}
^0
}
# ---- package manager v6.2: semver, lockfile, registry index ----
# Spec: user/repo[@constraint][#branch] | git-url[@constraint][#branch]
#       local-dir[@constraint] | bare-name[@constraint] (registry index)
# Manifest ./kshana.json, lockfile ./kshana.lock, index kshana-index.json.
# Note: manifest rewrite preserves name/version/entry/dependencies only.
pkname:as:=[]
pksource:as:=[]
pkversion:as:=[]
pkref:as:=[]
pkcommit:as:=[]
pkconstraint:as:=[]
pkalready:ai:=[]
cnname:as:=[]
cnlist:as:=[]
lkname:as:=[]
lksource:as:=[]
lkversion:as:=[]
lkref:as:=[]
lkcommit:as:=[]
lkconstraint:as:=[]
idxjson:s:=""
jvend:i:=0
pssource:s:=""
psconstraint:s:=""
psbranch:s:=""
gtver:as:=[]
gttag:as:=[]
gterr:s:=""
rvversion:s:=""
rvref:s:=""
rverr:s:=""
ioversion:s:=""
ioref:s:=""
iocommit:s:=""
ioalready:b:=false
$jskipws(s:s,pos:i):i{
~pos<|s|&&has(" \t\n\r",s[pos]){pos+=1}
^pos
}
$jparsestr(s:s,pos:i):s{
*jvend
outv:=""
pos+=1
~pos<|s|{
c:=s[pos]
?c=="\""{
jvend:=pos+1
^outv
}
?c=="\\"&&pos+1<|s|{
n:=s[pos+1]
?n=="n"{outv+="\n"}:?n=="t"{outv+="\t"}:?n=="r"{outv+="\r"}:{outv+=n}
pos+=2
}:{outv+=c;pos+=1}
}
jvend:=pos
^outv
}
$jskipval(s:s,pos:i):i{
pos=jskipws(s,pos)
?pos>=|s| {^pos}
c:=s[pos]
?c=="\""{
jparsestr(s,pos)
^jvend
}
?c=="{"||c=="["{
depth:=0
~pos<|s|{
ch:=s[pos]
?ch=="\""{
jparsestr(s,pos)
pos=jvend
~~
}
?ch=="{"||ch=="["{depth+=1}
?ch=="}"||ch=="]"{
depth-=1
pos+=1
?depth==0{^pos}
~~
}
pos+=1
}
^pos
}
~pos<|s|&&!has(",}] \t\n\r",s[pos]){pos+=1}
^pos
}
# Top-level object me key ka raw JSON value (dotted keys bhi chalte hain).
$jsub(s:s,key:s):s{
pos:=jskipws(s,0)
?pos>=|s| || s[pos]!="{"{^""}
pos+=1
~pos<|s|{
pos=jskipws(s,pos)
?pos<|s|&&s[pos]=="}"{^""}
?pos>=|s| || s[pos]!="\""{^""}
k:=jparsestr(s,pos)
pos=jskipws(s,jvend)
?pos<|s|&&s[pos]==":"{pos+=1}
pos=jskipws(s,pos)
vend:=jskipval(s,pos)
?k==key{^s[pos:vend]}
pos=jskipws(s,vend)
?pos<|s|&&s[pos]==","{pos+=1}
}
^""
}
$jstr(s:s,key:s):s{
?jsub(s,key)==""{^""}
^jget(s,key)
}
$jtopkeys(s:s):as{
outv:as:=[]
pos:=jskipws(s,0)
?pos>=|s| || s[pos]!="{"{^outv}
pos+=1
~pos<|s|{
pos=jskipws(s,pos)
?pos<|s|&&s[pos]=="}"{^outv}
?pos>=|s| || s[pos]!="\""{^outv}
k:=jparsestr(s,pos)
outv<<k
pos=jskipws(s,jvend)
?pos<|s|&&s[pos]==":"{pos+=1}
pos=jskipws(s,jskipval(s,pos))
?pos<|s|&&s[pos]==","{pos+=1}
}
^outv
}
$readjson(path:s):s{
?!fx(path){^""}
t:=fr(path)
?fe()!=""{^""}
^t
}
$svparts(t:s):as{
t=tr(t)
?pre(t,"v")||pre(t,"V"){t=t[1:]}
core:=t;prev:=""
ix:=findch(t,"-")
?ix>=0{core=t[0:ix];prev=t[ix+1:]}
parts:=sp(core,".")
?|parts|<1|| |parts|>3{^[]}
nums:as:=[]
@p:parts{
?p==""{^[]}
@k:0..|p|-1{?!dig(ord(p,k)){^[]}}
nums<<ts(ti(p))
}
nparts:=|parts|
~|nums|<3{nums<<"0"}
nums<<ts(nparts)
nums<<prev
^nums
}
$svcmp(a:as,b:as):i{
@k:0..2{
?ti(a[k])<ti(b[k]){^-1}
?ti(a[k])>ti(b[k]){^1}
}
^0
}
$constraintok(constraint:s,version:s):b{
?constraint==""||constraint=="*"||constraint=="x"||constraint=="latest"{^true}
sv:=svparts(version)
?|sv|==0{^false}
@rawpart:sp(constraint,","){
part:=tr(rawpart)
?part==""||part=="*"||part=="x"{~~}
op:="="
@cand:[">=","<=" ,">","<","=","^","~"]{
?pre(part,cand){
op=cand
part=tr(part[|cand|:])
!!
}
}
?suf(part,".x")||suf(part,".*"){
baseparts:=sp(part[0:|part|-2],".")
okv:=true
@k:0..|baseparts|-1{
?baseparts[k]==""{okv=false}
@j:0..|baseparts[k]|-1{?!dig(ord(baseparts[k],j)){okv=false}}
?okv&&ti(sv[k])!=ti(baseparts[k]){okv=false}
}
?!okv{^false}
~~
}
cv:=svparts(part)
?|cv|==0{^false}
cmp:=svcmp(sv,cv)
?op=="="&&cmp!=0{^false}
?op==">="&&cmp<0{^false}
?op=="<="&&cmp>0{^false}
?op==">"&&cmp<=0{^false}
?op=="<"&&cmp>=0{^false}
?op=="~"{
hi:as:=[]
?ti(cv[3])==1{hi=[ts(ti(cv[0])+1),"0","0","3",""]}:{hi=[cv[0],ts(ti(cv[1])+1),"0","3",""]}
?cmp<0||svcmp(sv,hi)>=0{^false}
}
?op=="^"{
hi2:as:=[]
?ti(cv[0])>0{hi2=[ts(ti(cv[0])+1),"0","0","3",""]}
:?ti(cv[1])>0{hi2=["0",ts(ti(cv[1])+1),"0","3",""]}
:{hi2=["0","0",ts(ti(cv[2])+1),"3",""]}
?cmp<0||svcmp(sv,hi2)>=0{^false}
}
}
^true
}
$parsespec(spec:s){
*pssource,psconstraint,psbranch
psbranch=""
ix:=findch(spec,"#")
?ix>=0{
psbranch=spec[ix+1:]
spec=spec[0:ix]
}
psconstraint=""
at:=-1;slash:=-1
@k:0..|spec|-1{
?spec[k]=="@"{at=k}
?spec[k]=="/"{slash=k}
}
?at>slash&&at>0{
psconstraint=spec[at+1:]
spec=spec[0:at]
}
pssource=spec
}
$pkgnameof(source:s):s{
~|source|>0&&suf(source,"/"){source=source[0:|source|-1]}
parts:=sp(source,"/")
name:=parts[|parts|-1]
?suf(name,".git"){name=name[0:|name|-4]}
^name
}
$metajson(name:s):s{^readjson(pkgdir()+"/"+name+"/.kshana-meta.json")}
$manifestof(dest:s):s{^readjson(dest+"/kshana.json")}
$loadindex(indexpath:s){
*idxjson
idxjson=""
cands:as:=[]
?indexpath!=""{cands<<indexpath}
?env("KSHANA_INDEX")!=""{cands<<env("KSHANA_INDEX")}
cands<<cwd()+"/kshana-index.json"
cands<<home()+"/.kshana/index.json"
@c:cands{
t:=readjson(c)
?t!=""{
sub:=jsub(t,"packages")
?sub!=""{idxjson=sub}:{idxjson=t}
^
}
}
}
$gittags(url:s):b{
*gtver,gttag,gterr
gtver=[];gttag=[];gterr=""
tmpf:=tmpdir()+"/kshana-tags-"+ts(pid())
tmpe:=tmpf+".err"
rc:=shc("git ls-remote --tags "+shquote(url)+" > "+shquote(tmpf)+" 2> "+shquote(tmpe))
?rc!=0{
gterr=tr(fr(tmpe))
^false
}
@line:sp(fr(tmpf),"\n"){
tab:=findch(line,"\t")
?tab<0{~~}
ref:=line[tab+1:]
?pre(ref,"refs/tags/")&&!suf(ref,"^{}"){
tag:=ref[10:]
?|svparts(tag)|>0{
ver:=tag
?pre(tag,"v")||pre(tag,"V"){ver=tag[1:]}
gtver<<ver
gttag<<tag
}
}
}
^true
}
$resolveversion(source:s,url:s,constraint:s,entryjson:s){
*rvversion,rvref,rverr
rvversion="";rvref="";rverr=""
vers:as:=[]
refs:as:=[]
?gittags(url){
vers=gtver;refs=gttag
}:{
?entryjson!=""{
raw:=jsub(entryjson,"versions")
?pre(raw,"["){
@v:jarr(entryjson,"versions"){vers<<v;refs<<"v"+v}
}:?pre(raw,"{"){
@v:jkeys(entryjson,"versions"){
vers<<v
r:=jstr(jsub(raw,v),"ref")
?r==""{r="v"+v}
refs<<r
}
}
}
?|vers|==0{
rverr="git ls-remote fail hua: "+gterr
^
}
}
best:=-1
@k:0..|vers|-1{
?constraintok(constraint,vers[k]){
?best<0{best=k}:{
sv:=svparts(vers[k]);bv:=svparts(vers[best])
cmp:=svcmp(sv,bv)
?cmp>0{best=k}
?cmp==0&&sv[4]==""&&bv[4]!=""{best=k}
?cmp==0&&sv[4]!=""&&bv[4]!=""&&sv[4]>bv[4]{best=k}
}
}
}
?best<0{
# available sorted by semver (simple selection sort)
sortedv:=vers
@a:0..|sortedv|-1{
@b:a+1..|sortedv|-1{
?svcmp(svparts(sortedv[b]),svparts(sortedv[a]))<0{
tmpv:=sortedv[a];sortedv[a]=sortedv[b];sortedv[b]=tmpv
}
}
}
avail:=jn(sortedv,", ")
?avail==""{avail="(koi tag nahi)"}
rverr="'"+source+"' ka koi version constraint '"+constraint+"' satisfy nahi karta; available: "+avail
^
}
rvversion=vers[best]
rvref=refs[best]
}
$gitout(cmd:s):s{
tmpf:=tmpdir()+"/kshana-git-"+ts(pid())
shc(cmd+" > "+shquote(tmpf)+" 2>/dev/null")
^tr(fr(tmpf))
}
# Ek package install karo. Error string ya "" ; info io* globals me.
$installone(name:s,source:s,constraint:s,branch:s,entryjson:s,force:b,lockedidx:i):s{
*ioversion,ioref,iocommit,ioalready
ioversion="";ioref=branch;iocommit="";ioalready=false
dest:=pkgdir()+"/"+name
src:=source
?pre(src,"~/"){src=home()+src[1:]}
islocal:=isd(src)&&!((constraint!=""||branch!="")&&isd(src+"/.git"))
url:=""
?has(source,"://")||pre(source,"git@"){url=source}
:?isd(src)&&!islocal{url=src}
:?cnt(source,"/")==1&&!islocal{url="https://github.com/"+source+".git"}
:?islocal{url=""}
:{^"install spec hai <github-user/repo>, git URL, local directory, ya registry index ka naam"}
version:="";ref:=branch
?lockedidx>=0{
version=lkversion[lockedidx]
ref=lkref[lockedidx]
}:?constraint!=""&&branch==""&&!islocal{
resolveversion(source,url,constraint,entryjson)
?rverr!=""{^rverr}
version=rvversion
ref=rvref
}
?isd(dest){
meta:=metajson(name)
cur:=jstr(meta,"version")
?cur==""{cur=jstr(manifestof(dest),"version")}
satisfied:b:=(constraint==""||constraintok(constraint,cur))&&(branch==""||jstr(meta,"ref")==branch)
?lockedidx>=0{
satisfied=satisfied&&(jstr(meta,"commit")==lkcommit[lockedidx]||cur==version)
}
?satisfied&&!force&&(constraint!=""||branch!=""||lockedidx>=0){
ioversion=cur
ioref=jstr(meta,"ref")
?ioref==""{ioref=ref}
iocommit=jstr(meta,"commit")
ioalready=true
^""
}
?!force&&constraint==""&&branch==""&&lockedidx<0{
^"'"+name+"' already installed at "+dest+" (use --force to reinstall)"
}
?!satisfied||force{
sys("rm -rf "+shquote(dest))
}:{
ioversion=cur
ioref=jstr(meta,"ref")
?ioref==""{ioref=ref}
iocommit=jstr(meta,"commit")
ioalready=true
^""
}
}
mkd(pkgdir())
?islocal{
rc:=sys("cp -r "+shquote(src)+" "+shquote(dest)+" && rm -rf "+shquote(dest+"/.git")+" "+shquote(dest+"/__pycache__"))
?rc!=0{^"copy fail hua"}
}:{
tmpe:=tmpdir()+"/kshana-clone-"+ts(pid())+".err"
cmd:="git clone --depth 1 "
?ref!=""{cmd+="--branch "+shquote(ref)+" "}
cmd+=shquote(url)+" "+shquote(dest)+" 2> "+shquote(tmpe)
rc:=shc(cmd)
?rc!=0&&pre(ref,"v"){
sys("rm -rf "+shquote(dest))
cmd2:="git clone --depth 1 --branch "+shquote(ref[1:])+" "+shquote(url)+" "+shquote(dest)+" 2> "+shquote(tmpe)
rc=shc(cmd2)
?rc==0{ref=ref[1:]}
}
?rc!=0{
sys("rm -rf "+shquote(dest))
^"git clone fail hua:\n"+tr(fr(tmpe))
}
?lockedidx>=0&&lkcommit[lockedidx]!=""{
head:=gitout("git -C "+shquote(dest)+" rev-parse HEAD")
?head!=lkcommit[lockedidx]{
shc("git -C "+shquote(dest)+" fetch --depth 1 origin "+shquote(lkcommit[lockedidx])+" 2>/dev/null")
rc=shc("git -C "+shquote(dest)+" checkout -q "+shquote(lkcommit[lockedidx])+" 2>/dev/null")
?rc!=0{^"locked commit "+lkcommit[lockedidx]+" checkout fail hua"}
}
}
}
?version==""{version=jstr(manifestof(dest),"version")}
?constraint!=""&&branch==""{
?version==""{
sys("rm -rf "+shquote(dest))
^"'"+name+"' ke kshana.json mein version nahi hai; constraint '"+constraint+"' verify nahi ho sakta"
}
?!constraintok(constraint,version){
sys("rm -rf "+shquote(dest))
^"'"+name+"' version "+version+" constraint '"+constraint+"' satisfy nahi karta"
}
}
commit:=""
?isd(dest+"/.git"){
commit=gitout("git -C "+shquote(dest)+" rev-parse HEAD")
}
ioversion=version;ioref=ref;iocommit=commit
metaout:="{\n  \"commit\": \""+jesc(commit)+"\",\n  \"constraint\": \""+jesc(constraint)+"\",\n  \"name\": \""+jesc(name)+"\",\n  \"ref\": \""+jesc(ref)+"\",\n  \"source\": \""+jesc(source)+"\",\n  \"version\": \""+jesc(version)+"\"\n}\n"
fw(dest+"/.kshana-meta.json",metaout)
^""
}
$pkindex(name:s):i{
@k:0..|pkname|-1{?pkname[k]==name{^k}}
^-1
}
$pkrecord(name:s,source:s,constraint:s){
*pkname,pksource,pkversion,pkref,pkcommit,pkconstraint,pkalready
k:=pkindex(name)
?k<0{
pkname<<name;pksource<<source;pkversion<<ioversion;pkref<<ioref
pkcommit<<iocommit;pkconstraint<<constraint
?ioalready{pkalready<<1}:{pkalready<<0}
}:{
pksource[k]=source;pkversion[k]=ioversion;pkref[k]=ioref
pkcommit[k]=iocommit;pkconstraint[k]=constraint
?ioalready{pkalready[k]=1}:{pkalready[k]=0}
}
}
# specs: parallel qname/qspec. Error string ya "".
$installwithdeps(qname:as,qspec:as,force:b,uselock:b):s{
*cnname,cnlist
cnname=[];cnlist=[]
qi:=0
rounds:=0
~qi<|qname|{
rounds+=1
?rounds>200{^"dependency resolution loop (cycle?)"}
name:=qname[qi]
spec:=qspec[qi]
qi+=1
parsespec(spec)
source:=pssource;constraint:=psconstraint;branch:=psbranch
lockedidx:=-1
?uselock{
@k:0..|lkname|-1{?lkname[k]==name{lockedidx=k}}
?lockedidx>=0{
source=lksource[lockedidx]
constraint=lkconstraint[lockedidx]
}
}
entryjson:=""
?!has(source,"/")&&!has(source,"://")&&!isd(source){
entryjson=jsub(idxjson,source)
?entryjson==""{
^"'"+source+"' registry index mein nahi hai (kshana-index.json / --index / $KSHANA_INDEX dekho)"
}
name=source
source=jstr(entryjson,"source")
?source==""{^"index entry '"+name+"' mein source nahi hai"}
}
?name==""{name=pkgnameof(source)}
?name==""||name=="."||name==".."||has(name,"/"){
^"bad package spec '"+spec+"'"
}
?constraint!=""{
ci:=idx(cnname,name)
?ci<0{
cnname<<name;cnlist<<constraint
}:{cnlist[ci]+=","+constraint}
}
combined:=""
ci2:=idx(cnname,name)
?ci2>=0{combined=cnlist[ci2]}
existing:=pkindex(name)
?existing>=0&&lockedidx<0{
?constraintok(combined,pkversion[existing]){~~}
errv:=installone(name,source,combined,branch,entryjson,true,-1)
?errv!=""{^errv}
}:{
errv2:=installone(name,source,combined,branch,entryjson,force,lockedidx)
?errv2!=""{^errv2}
}
pkrecord(name,source,combined)
label:=name
?ioversion!=""{label=name+"@"+ioversion}
?ioalready{
!"already installed "+label
}:{
entry:=pkgentry(name)
?entry==""{
err("warning: '"+name+"' installed at "+pkgdir()+"/"+name+" but no entry file ("+name+".ksh/main.ksh/lib.ksh/index.ksh); use &\"pkg:"+name+"/file.ksh\"")
}:{
!"installed "+label+" -> "+pkgdir()+"/"+name+" (entry "+base(entry)+"); use &\"pkg:"+name+"\""
}
}
depsjson:=jsub(manifestof(pkgdir()+"/"+name),"dependencies")
?depsjson!=""{
@depname:jtopkeys(depsjson){
depspec:=jstr(depsjson,depname)
need:=true
di:=pkindex(depname)
?di>=0{
parsespec(depspec)
allc:=psconstraint
dci:=idx(cnname,depname)
?dci>=0{
?allc!=""{allc=cnlist[dci]+","+allc}:{allc=cnlist[dci]}
}
?constraintok(allc,pkversion[di]){need=false}
}
?need{
qname<<depname
qspec<<depspec
}
}
}
}
^""
}
$writelock(){
# purana lock merge karo, phir pk* se update
names:as:=[]
srcs:as:=[]
vers:as:=[]
refs:as:=[]
commits:as:=[]
cons:as:=[]
old:=readjson(cwd()+"/kshana.lock")
pkgs:=jsub(old,"packages")
?pkgs!=""{
@n:jtopkeys(pkgs){
sub:=jsub(pkgs,n)
names<<n
srcs<<jstr(sub,"source")
vers<<jstr(sub,"version")
refs<<jstr(sub,"ref")
commits<<jstr(sub,"commit")
cons<<jstr(sub,"constraint")
}
}
@k:0..|pkname|-1{
ix:=idx(names,pkname[k])
?ix<0{
names<<pkname[k];srcs<<pksource[k];vers<<pkversion[k]
refs<<pkref[k];commits<<pkcommit[k];cons<<pkconstraint[k]
}:{
srcs[ix]=pksource[k];vers[ix]=pkversion[k];refs[ix]=pkref[k]
commits[ix]=pkcommit[k];cons[ix]=pkconstraint[k]
}
}
sort(names)
outv:="{\n  \"packages\": {"
?|names|==0{
outv="{\n  \"packages\": {},\n  \"version\": 1\n}\n"
fw(cwd()+"/kshana.lock",outv)
^
}
@k:0..|names|-1{
n:=names[k]
# sorted names ke hisaab se values dhoondo (names sort ho chuke)
# isliye pehle index map banao: yahan linear search original lists par
# nahi chalega kyunki sort in-place hai; neeche wala tareeka dekho.
outv+="\n    \""+jesc(n)+"\": {"
outv+="\n      \"commit\": \""+jesc(lockval(n,"commit"))+"\","
outv+="\n      \"constraint\": \""+jesc(lockval(n,"constraint"))+"\","
outv+="\n      \"ref\": \""+jesc(lockval(n,"ref"))+"\","
outv+="\n      \"source\": \""+jesc(lockval(n,"source"))+"\","
outv+="\n      \"version\": \""+jesc(lockval(n,"version"))+"\""
outv+="\n    }"
?k<|names|-1{outv+=","}
}
outv+="\n  },\n  \"version\": 1\n}\n"
fw(cwd()+"/kshana.lock",outv)
}
# writelock ke liye: pk* pehle, warna purana lock
$lockval(name:s,field:s):s{
k:=pkindex(name)
?k>=0{
?field=="source"{^pksource[k]}
?field=="version"{^pkversion[k]}
?field=="ref"{^pkref[k]}
?field=="commit"{^pkcommit[k]}
^pkconstraint[k]
}
old:=readjson(cwd()+"/kshana.lock")
sub:=jsub(jsub(old,"packages"),name)
^jstr(sub,field)
}
$writemanifest(depname:s,depspec:s,removedep:b){
mpath:=cwd()+"/kshana.json"
old:=readjson(mpath)
mname:=jstr(old,"name")
mversion:=jstr(old,"version")
mentry:=jstr(old,"entry")
dnames:as:=[]
dspecs:as:=[]
deps:=jsub(old,"dependencies")
?deps!=""{
@n:jtopkeys(deps){
dnames<<n
dspecs<<jstr(deps,n)
}
}
?depname!=""{
ix:=idx(dnames,depname)
?removedep{
?ix>=0{
dnames=dnames[0:ix]+dnames[ix+1:]
dspecs=dspecs[0:ix]+dspecs[ix+1:]
}
}:?ix<0{
dnames<<depname;dspecs<<depspec
}:{dspecs[ix]=depspec}
}
# sorted deps (pair sort)
@a:0..|dnames|-1{
@b:a+1..|dnames|-1{
?dnames[b]<dnames[a]{
tn:=dnames[a];dnames[a]=dnames[b];dnames[b]=tn
ts2:=dspecs[a];dspecs[a]=dspecs[b];dspecs[b]=ts2
}
}
}
parts:as:=[]
?|dnames|==0{
parts<<"  \"dependencies\": {}"
}:{
d:="  \"dependencies\": {"
@k:0..|dnames|-1{
d+="\n    \""+jesc(dnames[k])+"\": \""+jesc(dspecs[k])+"\""
?k<|dnames|-1{d+=","}
}
d+="\n  }"
parts<<d
}
?mentry!=""{parts<<"  \"entry\": \""+jesc(mentry)+"\""}
?mname!=""{parts<<"  \"name\": \""+jesc(mname)+"\""}
?mversion!=""{parts<<"  \"version\": \""+jesc(mversion)+"\""}
fw(mpath,"{\n"+jn(parts,",\n")+"\n}\n")
}
$pkreset(){
*pkname,pksource,pkversion,pkref,pkcommit,pkconstraint,pkalready
pkname=[];pksource=[];pkversion=[];pkref=[];pkcommit=[];pkconstraint=[];pkalready=[]
}
$loadlock():b{
*lkname,lksource,lkversion,lkref,lkcommit,lkconstraint
lkname=[];lksource=[];lkversion=[];lkref=[];lkcommit=[];lkconstraint=[]
locktext:=readjson(cwd()+"/kshana.lock")
pkgs:=jsub(locktext,"packages")
?pkgs==""{^false}
@n:jtopkeys(pkgs){
sub:=jsub(pkgs,n)
lkname<<n
lksource<<jstr(sub,"source")
lkversion<<jstr(sub,"version")
lkref<<jstr(sub,"ref")
lkcommit<<jstr(sub,"commit")
lkconstraint<<jstr(sub,"constraint")
}
^|lkname|>0
}
$pkginstall(spec:s,force:b,indexpath:s,locked:b,save:b):i{
loadindex(indexpath)
pkreset()
?locked{
?!loadlock(){
err("error: kshana.lock nahi mila (--locked ke liye chahiye)")
^1
}
errv:=installwithdeps(copyas(lkname),copyas(lksource),force,true)
?errv!=""{err("error: "+errv);^1}
^0
}
?spec==""{
manifest:=readjson(cwd()+"/kshana.json")
deps:=jsub(manifest,"dependencies")
?deps==""|| |jtopkeys(deps)|==0{
err("error: kshana.json mein dependencies nahi hain (ya spec do: kshana install user/repo[@^1.2.0])")
^1
}
qname:as:=[]
qspec:as:=[]
@n:jtopkeys(deps){
qname<<n
qspec<<jstr(deps,n)
}
errv2:=installwithdeps(qname,qspec,force,false)
?errv2!=""{err("error: "+errv2);^1}
writelock()
!"lockfile likha: "+cwd()+"/kshana.lock"
^0
}
parsespec(spec)
name:=pssource
?has(pssource,"/"){name=pkgnameof(pssource)}
errv3:=installwithdeps([name],[spec],force,false)
?errv3!=""{err("error: "+errv3);^1}
?save||fx(cwd()+"/kshana.json"){
writemanifest(name,spec,false)
writelock()
!"manifest+lockfile update: "+cwd()+"/kshana.json, "+cwd()+"/kshana.lock"
}
^0
}
$copyas(a:as):as{
outv:as:=[]
@x:a{outv<<x}
^outv
}
$pkgupdate(name:s,indexpath:s):i{
loadindex(indexpath)
manifest:=readjson(cwd()+"/kshana.json")
deps:=jsub(manifest,"dependencies")
names:as:=[]
?name!=""{
names<<name
}:?isd(pkgdir()){
@n:ls(pkgdir()){?isd(pkgdir()+"/"+n){names<<n}}
sort(names)
}
?|names|==0{
!"(no packages installed)"
^0
}
pkreset()
@pkgname:names{
?!isd(pkgdir()+"/"+pkgname){
err("error: '"+pkgname+"' installed nahi hai")
^1
}
meta:=metajson(pkgname)
spec:=jstr(deps,pkgname)
?spec==""{
source:=jstr(meta,"source")
?source==""{
!"skip "+pkgname+": source maloom nahi (meta/manifest nahi hai)"
~~
}
spec=source
mref:=jstr(meta,"ref")
?mref!=""&&|svparts(mref)|==0{
spec+="#"+mref
}:?jstr(meta,"constraint")!=""{
spec+="@"+jstr(meta,"constraint")
}:{spec+="@*"}
}
before:=jstr(meta,"version")
?before==""{before=jstr(manifestof(pkgdir()+"/"+pkgname),"version")}
beforecommit:=jstr(meta,"commit")
errv:=installwithdeps([pkgname],[spec],true,false)
?errv!=""{err("error: "+errv);^1}
k:=pkindex(pkgname)
after:=pkversion[k]
?after==before&&pkcommit[k]==beforecommit{
!pkgname+"@"+after+" already up to date"
}:{
b2:=before;?b2==""{b2="?"}
a2:=after;?a2==""{a2="?"}
!"updated "+pkgname+": "+b2+" -> "+a2
}
}
?fx(cwd()+"/kshana.json")||fx(cwd()+"/kshana.lock"){
writelock()
}
^0
}
$pkglist():i{
?!isd(pkgdir()){!"(no packages installed)";^0}
names:as:=[]
@n:ls(pkgdir()){?isd(pkgdir()+"/"+n){names<<n}}
?|names|==0{!"(no packages installed)";^0}
sort(names)
@n:names{
e:=pkgentry(n)
version:=jstr(metajson(n),"version")
?version==""{version=jstr(manifestof(pkgdir()+"/"+n),"version")}
?version==""{version="-"}
?e==""{!n+"\t"+version+"\t(no entry file)"}:{!n+"\t"+version+"\t"+base(e)}
}
^0
}
$pkgremove(name:s):i{
?has(name,"/")||name==""||name=="."||name==".."{
err("error: bad package name '"+name+"'")
^1
}
dest:=pkgdir()+"/"+name
?!isd(dest){err("error: '"+name+"' installed nahi hai");^1}
sys("rm -rf "+shquote(dest))
manifest:=readjson(cwd()+"/kshana.json")
deps:=jsub(manifest,"dependencies")
?deps!=""&&jsub(deps,name)!=""{
writemanifest(name,"",true)
}
locktext:=readjson(cwd()+"/kshana.lock")
pkgs:=jsub(locktext,"packages")
?pkgs!=""&&jsub(pkgs,name)!=""{
# lock se entry hatao: pkreset karke baaki ko pk me daalo, phir writelock
# purana lock merge karega isliye pehle lock file se hata kar likho
names:as:=[]
@n:jtopkeys(pkgs){?n!=name{names<<n}}
sort(names)
outv:="{\n  \"packages\": {"
?|names|==0{
outv="{\n  \"packages\": {},\n  \"version\": 1\n}\n"
}:{
@k:0..|names|-1{
sub:=jsub(pkgs,names[k])
outv+="\n    \""+jesc(names[k])+"\": {"
outv+="\n      \"commit\": \""+jesc(jstr(sub,"commit"))+"\","
outv+="\n      \"constraint\": \""+jesc(jstr(sub,"constraint"))+"\","
outv+="\n      \"ref\": \""+jesc(jstr(sub,"ref"))+"\","
outv+="\n      \"source\": \""+jesc(jstr(sub,"source"))+"\","
outv+="\n      \"version\": \""+jesc(jstr(sub,"version"))+"\""
outv+="\n    }"
?k<|names|-1{outv+=","}
}
outv+="\n  },\n  \"version\": 1\n}\n"
}
fw(cwd()+"/kshana.lock",outv)
}
!"removed "+name
^0
}
$main():i{
*clifile,jsonerr,cgdebug
a:=args()
progargs:as:=[]
cut:=idx(a,"--")
?cut>=0{
@k:cut+1..|a|-1{progargs<<a[k]}
a:=a[0:cut]
}
cmd:="";file:="";output:="";cc:=""
keepc:b:=false;nocache:b:=false;jsonout:b:=false;canonical:b:=false;strict:b:=false;writefmt:b:=false
strictcanon:b:=false;debug:b:=false;force:b:=false;locked:b:=false;savepkg:b:=false;indexpath:s:=""
k:=0
~k<|a|{
x:=a[k]
?=x{
"--version"{!"Kshana "+VERSION;^0}
"--json-errors"{jsonerr:=true}
"--canonical"{canonical:=true}
"--strict"{strict:=true}
"--strict-canonical"{strictcanon:=true}
"--debug"{debug:=true}
"--force"{force:=true}
"--locked"{locked:=true}
"--save"{savepkg:=true}
"--index"{k+=1;?k<|a|{indexpath:=a[k]}}
"--json"{jsonout:=true;jsonerr:=true}
"--keep-c"{keepc:=true}
"--no-cache"{nocache:=true}
"-w"{writefmt:=true}
"--write"{writefmt:=true}
"-o"{k+=1;?k<|a|{output:=a[k]}}
"--output"{k+=1;?k<|a|{output:=a[k]}}
"--cc"{k+=1;?k<|a|{cc:=a[k]}}
"-h"{cmd:="help"}
"--help"{cmd:="help"}
:{
?cmd==""{cmd:=x}:?file==""{file:=x}:{
?pre(x,"-o="){output:=x[3:]}:?pre(x,"--output="){output:=x[9:]}:?pre(x,"--cc="){cc:=x[5:]}:?pre(x,"--index="){indexpath:=x[8:]}
}
}
}
k+=1
}
?cmd==""||cmd=="help"{
err("usage: kshana [--json-errors] [--canonical] [--strict] [--strict-canonical] [--debug] <build|run|check|emit-c|fmt|repl|install|update|list|remove> [file.ksh] [options]")
err("KSHANA -- a programming language designed exclusively for AI coding agents")
?cmd=="help"{^0}
^2
}
?cmd=="repl"{^runrepl()}
?cmd=="list"{^pkglist()}
?cmd=="install"{
^pkginstall(file,force,indexpath,locked,savepkg)
}
?cmd=="update"{
^pkgupdate(file,indexpath)
}
?cmd=="remove"{
?file==""{err("usage: kshana remove <name>");^2}
^pkgremove(file)
}
?file==""{err("usage: kshana "+cmd+" file.ksh");^2}
clifile:=file
?!fx(file){
emiterror("file nahi mili: "+file,0,0,"","")
^1
}
src:=fr(file)
?canonical||strictcanon{
?canonviolations(src,strictcanon)>0{^1}
}
root:=loadprog(file)
?loaderr{^1}
?!analyze(root){
emiterror(aerrmsg,aerrline,aerrcol,"",aerrhint)
^1
}
?strict&&(cmd=="build"||cmd=="run"||cmd=="check")&&|warncode|>0{
?jsonerr{
err("{\"ok\":false,\"warnings\":"+warnjson()+"}")
}:{
@w:0..|warncode|-1{
err(file+":"+ts(warnline[w])+":"+ts(warncol[w])+": warning["+warncode[w]+"]: "+warnmsg[w])
}
}
^1
}
?cmd=="check"{
?jsonout{
!"{\"ok\":true,\"file\":\""+jesc(file)+"\",\"warnings\":"+warnjson()+"}"
}:{
@w:0..|warncode|-1{
err(file+":"+ts(warnline[w])+":"+ts(warncol[w])+": warning["+warncode[w]+"]: "+warnmsg[w])
}
!file+": OK"
}
^0
}
?cmd=="fmt"{
lexall(src)
formatted:=fmtprog(root)
?writefmt{fw(file,formatted)}
?jsonout{
!"{\"ok\":true,\"file\":\""+jesc(file)+"\",\"formatted\":\""+jesc(formatted)+"\"}"
}:?!writefmt{
!formatted[0:|formatted|-1]
}
^0
}
cgdebug:=debug
ccode:=gencode(root)
?cmd=="emit-c"{
!ccode[0:|ccode|-1]
^0
}
?cmd=="build"||cmd=="run"{
?cc==""{cc:=defaultcc()}
outv:=output
?outv==""{outv:=stripksh(file)}
?outv==file{outv:=file+".out"}
tmpbase:=tmpdir()+"/kshana-"+ts(pid())
gccerr:=tmpbase+".gccerr"
flags:=" -O2 -fwrapv -std=c11 -Wall -Wextra -Wno-unused-variable -Wno-unused-but-set-variable -fno-omit-frame-pointer -fno-optimize-sibling-calls "
cacheon:b:=!nocache&&env("KSHANA_NO_CACHE")==""
cachebin:=""
bin:=outv
?cmd=="run"{bin:=tmpbase+"-prog"}
hit:b:=false
?cacheon{
mkd(cachedir())
cachebin:=cachedir()+"/bin-"+hashkey(ccode+"|"+cc+"|"+VERSION)
?fx(cachebin){
hit:=true
?cmd=="build"{cp(cachebin,outv)}:{bin:=cachebin}
}
}
?!hit{
?keepc&&cmd=="build"{fw(stripksh(outv)+".c",ccode)}
parts:=sp(ccode,"/* kshana:runtime-end */\n")
done:b:=false
?cacheon&&|parts|>=2{
rt:=parts[0]
ucode:=jn(parts[1:],"/* kshana:runtime-end */\n")
rtobj:=cachedir()+"/rt-"+hashkey(rt+"|"+cc)+".o"
rc:=0
?!fx(rtobj){
fw(tmpbase+"-rt.c",runtimec(rt))
rc:=sys(cc+flags+"-c "+shquote(tmpbase+"-rt.c")+" -o "+shquote(cachedir()+"/rt-tmp-"+ts(pid())+".o")+" 2>"+shquote(gccerr))
?rc==0{mv(cachedir()+"/rt-tmp-"+ts(pid())+".o",rtobj)}
}
?rc==0{
fw(tmpbase+"-user.c",runtimeheader(rt)+ucode)
rc:=sys(cc+flags+"-c "+shquote(tmpbase+"-user.c")+" -o "+shquote(tmpbase+"-user.o")+" 2>"+shquote(gccerr))
?rc==0{rc:=sys(cc+" "+shquote(rtobj)+" "+shquote(tmpbase+"-user.o")+" -o "+shquote(bin)+" -lm -pthread 2>"+shquote(gccerr))}
}
?rc!=0{
emiterror("C compiler ("+cc+") fail hua:\n"+tr(fr(gccerr)),0,0,"","")
^1
}
done:=true
}
?!done{
fw(tmpbase+".c",ccode)
rc2:=sys(cc+flags+shquote(tmpbase+".c")+" -o "+shquote(bin)+" -lm -pthread 2>"+shquote(gccerr))
?rc2!=0{
emiterror("C compiler ("+cc+") fail hua:\n"+tr(fr(gccerr)),0,0,"","")
^1
}
}
?cacheon{
tmpbin:=cachedir()+"/bin-tmp-"+ts(pid())
cp(bin,tmpbin)
mv(tmpbin,cachebin)
}
}
?cmd=="build"{
?jsonout{!"{\"ok\":true,\"binary\":\""+jesc(outv)+"\"}"}:{!"binary taiyaar: "+outv}
^0
}
runcmd:=shquote(bin)
@p:progargs{runcmd+=" "+shquote(p)}
?jsonout{
outf:=tmpbase+".out";errf:=tmpbase+".err"
rc3:=sys(runcmd+" >"+shquote(outf)+" 2>"+shquote(errf))
okv:="false";?rc3==0{okv:="true"}
!"{\"ok\":"+okv+",\"exit_code\":"+ts(rc3)+",\"stdout\":\""+jesc(fr(outf))+"\",\"stderr\":\""+jesc(fr(errf))+"\"}"
^rc3
}
^sys(runcmd)
}
err("unknown command: "+cmd)
^2
}
^^main()
