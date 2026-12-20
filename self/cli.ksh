# KSHANA self-hosting Stage 5: CLI in KSHANA.
# Imports lexlib, astlib, analyze, codegen, fmtlib (in that order).
&"lexlib.ksh"
&"astlib.ksh"
&"analyze.ksh"
&"codegen.ksh"
&"fmtlib.ksh"
VERSION:s:="6.1.0"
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
$pkginstall(spec:s,force:b):i{
parts:=sp(spec,"/")
name:=parts[|parts|-1]
?suf(name,".git"){name:=name[0:|name|-4]}
?name==""||name=="."||name==".."{err("error: bad package spec '"+spec+"'");^1}
dest:=pkgdir()+"/"+name
?isd(dest){
?!force{
err("error: '"+name+"' already installed at "+dest+" (use --force to reinstall)")
^1
}
sys("rm -rf "+shquote(dest))
}
mkd(pkgdir())
?isd(spec){
rc:=sys("cp -r "+shquote(spec)+" "+shquote(dest)+" && rm -rf "+shquote(dest+"/.git"))
?rc!=0{err("error: copy fail hua");^1}
}:{
url:=""
?has(spec,"://")||pre(spec,"git@"){url:=spec}
:?cnt(spec,"/")==1{url:="https://github.com/"+spec+".git"}
:{
err("error: install spec hai <github-user/repo>, git URL, ya local directory")
^1
}
rc:=sys("git clone --depth 1 "+shquote(url)+" "+shquote(dest))
?rc!=0{err("error: git clone fail hua");^1}
}
entry:=pkgentry(name)
?entry==""{
err("warning: '"+name+"' installed at "+dest+" but no entry file ("+name+".ksh/main.ksh/lib.ksh/index.ksh); use &\"pkg:"+name+"/file.ksh\"")
}:{
!"installed "+name+" -> "+dest+" (entry "+base(entry)+"); use &\"pkg:"+name+"\""
}
^0
}
$pkglist():i{
?!isd(pkgdir()){!"(no packages installed)";^0}
names:as:=[]
@n:ls(pkgdir()){?isd(pkgdir()+"/"+n){names<<n}}
?|names|==0{!"(no packages installed)";^0}
@n:names{
e:=pkgentry(n)
?e==""{!n+"\t(no entry file)"}:{!n+"\t"+base(e)}
}
^0
}
$pkgremove(name:s):i{
?has(name,"/")||name==""||name=="."||name==".."{
err("error: bad package name '"+name+"'");^1
}
dest:=pkgdir()+"/"+name
?!isd(dest){err("error: '"+name+"' installed nahi hai");^1}
sys("rm -rf "+shquote(dest))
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
strictcanon:b:=false;debug:b:=false;force:b:=false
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
?pre(x,"-o="){output:=x[3:]}:?pre(x,"--output="){output:=x[9:]}:?pre(x,"--cc="){cc:=x[5:]}
}
}
}
k+=1
}
?cmd==""||cmd=="help"{
err("usage: kshana [--json-errors] [--canonical] [--strict] [--strict-canonical] [--debug] <build|run|check|emit-c|fmt|repl|install|list|remove> [file.ksh] [options]")
err("KSHANA -- a programming language designed exclusively for AI coding agents")
?cmd=="help"{^0}
^2
}
?cmd=="repl"{^runrepl()}
?cmd=="list"{^pkglist()}
?cmd=="install"{
?file==""{err("usage: kshana install <github-user/repo>");^2}
^pkginstall(file,force)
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
flags:=" -O2 -fwrapv -std=c11 -Wall -Wextra -Wno-unused-variable -Wno-unused-but-set-variable "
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
ok:="false";?rc3==0{ok:="true"}
!"{\"ok\":"+ok+",\"exit_code\":"+ts(rc3)+",\"stdout\":\""+jesc(fr(outf))+"\",\"stderr\":\""+jesc(fr(errf))+"\"}"
^rc3
}
^sys(runcmd)
}
err("unknown command: "+cmd)
^2
}
^^main()
