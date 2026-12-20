# KSHANA self-hosting Stage 5: CLI in KSHANA.
# Imports lexlib, astlib, analyze, codegen, fmtlib (in that order).
&"lexlib.ksh"
&"astlib.ksh"
&"analyze.ksh"
&"codegen.ksh"
&"fmtlib.ksh"
VERSION:s:="5.0.0"
clifile:s:=""
jsonerr:b:=false
$jesc(s:s):s{
r:=""
@k:0..|s|-1{
c:=s[k];code:=ord(s,k)
?=c{"\\"{r+="\\\\"}"\""{r+="\\\""}"\n"{r+="\\n"}"\t"{r+="\\t"}"\r"{r+="\\r"}:{
?code<32{r+="\\u00"+chr(48+code/16)+chr(48+code%16)}:{r+=c}
}}}
^r
}
$classify(msg:s):as{
m:=lo(msg)
needles:as:=["c compiler","index sirf","array nahi hai","builtin","reserved naam","khaali array","push sirf statement","define nahi hai","argument chahiye","nahi daal sakte","wapas karta hai","sirf int","string","argument","indent","string band nahi","unknown escape","expected tha","expected thi","samajh nahi aaya","sirf loop ke andar","sirf kaam","top level","do baar define","duplicate parameter","khaali hai","file nahi mili","struct","import","match pattern","constant"]
codes:as:=["E900","E203","E203","E202","E205","E203","E204","E201","E202","E203","E203","E203","E203","E203","E101","E102","E102","E103","E103","E100","E204","E204","E204","E205","E205","E103","E901","E203","E206","E203","E205"]
hints:as:=["The generated C failed to compile; report this as a compiler bug.","Index/slice bounds must be int: a[0], s[1:3].","Only arrays (ai/af/as/ab) and strings can be indexed, pushed or iterated.","Check the built-in name and argument count in DESIGN-AI.md.","Built-in names (absp/min/max/sort/rd/...) cannot be redefined.","Annotate an empty array: a:ai:=[], or push an element so the type is inferred.","Use a<<value as a statement, not inside an expression.","Define it before use: name := value, or $name(...) { ... } for a function.","Call the function with exactly the declared number of arguments.","Assign a value of the variable's inferred/declared type.","Return a value of the function's return type.","Use int operands here (range bounds and % are int-only).","Check operand types; strings support +, ==/!=, </>, index, slice, sp/jn.","Pass an argument of the parameter's type.","Use { } blocks (symbol syntax) or consistent 4-space indent.","Close the string with the matching quote on the same line.","Valid escapes: \\n \\t \\r \\\\ \\\" \\' \\0.","Insert the expected symbol at this position; see DESIGN-AI.md symbol table.","End the statement with ; or a newline, or close the block with }.","Remove/replace this character; see DESIGN-AI.md for valid symbols.","!! (break) and ~~ (continue) are only valid inside @/~ loops.","^ (return) is only valid inside a $ function body.","Define $ functions only at file top level.","Rename or remove the duplicate definition.","Give each parameter a unique name.","A block needs at least one statement.","Check the source file path.","Structs: %Name{field:type} defines, Name{v,...} constructs, p.field reads.","Import with &\"path.ksh\" relative to the importing file; cycles are rejected.","Match patterns are literals of the subject type, or :{ } for default.","pi/tau/eu are reserved math constants and cannot be assigned."]
@k:0..|needles|-1{?has(m,needles[k]){^[codes[k],hints[k]]}}
^["E999","See DESIGN-AI.md / SPEC.md for the valid syntax."]
}
$emiterror(msg:s,line:i,col:i,code:s,hint:s){
*clifile,jsonerr
?code==""{ch:=classify(msg);code:=ch[0];?hint==""{hint:=ch[1]}}
exp:="";got:=""
?has(msg," expected tha, lekin "){
parts:=sp(msg," expected tha, lekin ")
exp:=parts[0];got:=parts[1]
?has(got," mila"){got:=got[0:|got|-5]}
}
?jsonerr{
err("{\"ok\":false,\"error\":{\"file\":\""+jesc(clifile)+"\",\"line\":"+ts(line)+",\"col\":"+ts(col)+",\"code\":\""+code+"\",\"message\":\""+jesc(msg)+"\",\"hint\":\""+jesc(hint)+"\",\"expected\":\""+jesc(exp)+"\",\"got\":\""+jesc(got)+"\"}}")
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
parts:=sp(p,"/");out:as:=[]
@part:parts{
?part==""||part=="."{~~}
?part==".."{
?|out|>0&&out[|out|-1]!=".."{pop(out)}:?absp{~~}:{out<<part}
}:{out<<part}
}
r:=jn(out,"/")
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
out:=mk("Program","","","",1,1)
c:=nkid[root]
~c!=-1&&!loaderr{
nx:=nnext[c]
?nk[c]=="Import"{
target:=normpath(dirname(abspath(path))+"/"+nv[c])
?idx(stackpaths,target)>=0{
emiterror("import cycle hai: "+nv[c]+" khud ko import karta hai",nl[c],nc[c],"E206","Remove the circular & import; modules must form a DAG.")
loaderr:=true;^-1
}
?idx(seenpaths,target)<0{
?!fx(target){
emiterror("import file nahi mili: "+nv[c],nl[c],nc[c],"E901","Path is relative to the importing .ksh file.")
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
~sc!=-1{snx:=nnext[sc];nnext[sc]:=-1;addkid(out,sc);sc:=snx}
pop(stackpaths)
}
}:{
nnext[c]:=-1;addkid(out,c)
}
c:=nx
}
^out
}
$canonviolations(src:s):i{
words:as:=["kaam","wapas","agar","warna","jabtak","dohrao","in","bolo","sach","jhooth","aur","ya","nahi","roko","jaari","kadam","if","else","while","for","return","print","and","or","not","break","continue","fn","ret","exit","len","push","int","float","string","bool","void"]
repl:as:=["$","^","?",":","~","@",":","!","true","false","&&","||","!","!!","~~",";step","?",":","~","@","^","!","&&","||","!","!!","~~","$","^","^^","|a|","a<<v","i","f","s","b","v"]
ts2:=lexall(src)
?failed{emiterror("lex error",0,0,"","");^1}
count:=0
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
$stripksh(p:s):s{
?suf(p,".ksh"){^p[0:|p|-4]}
^p
}
$main():i{
*clifile,jsonerr
a:=args()
progargs:as:=[]
cut:=idx(a,"--")
?cut>=0{
@k:cut+1..|a|-1{progargs<<a[k]}
a:=a[0:cut]
}
cmd:="";file:="";output:="";cc:="gcc"
keepc:b:=false;jsonout:b:=false;canonical:b:=false;strict:b:=false;writefmt:b:=false
?env("CC")!=""{cc:=env("CC")}
k:=0
~k<|a|{
x:=a[k]
?=x{
"--version"{!"Kshana "+VERSION;^0}
"--json-errors"{jsonerr:=true}
"--canonical"{canonical:=true}
"--strict"{strict:=true}
"--json"{jsonout:=true;jsonerr:=true}
"--keep-c"{keepc:=true}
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
err("usage: kshana [--json-errors] [--canonical] [--strict] <build|run|check|emit-c|fmt> file.ksh [options]")
err("KSHANA -- a programming language designed exclusively for AI coding agents")
?cmd=="help"{^0}
^2
}
?file==""{err("usage: kshana "+cmd+" file.ksh");^2}
clifile:=file
?!fx(file){
emiterror("file nahi mili: "+file,0,0,"","")
^1
}
src:=fr(file)
?canonical{
?canonviolations(src)>0{^1}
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
formatted:=fmtprog(root)
?writefmt{fw(file,formatted)}
?jsonout{
!"{\"ok\":true,\"file\":\""+jesc(file)+"\",\"formatted\":\""+jesc(formatted)+"\"}"
}:?!writefmt{
!formatted[0:|formatted|-1]
}
^0
}
ccode:=gencode(root)
?cmd=="emit-c"{
!ccode[0:|ccode|-1]
^0
}
?cmd=="build"||cmd=="run"{
out:=output
?out==""{out:=stripksh(file)}
?out==file{out:=file+".out"}
tmpc:="/tmp/kshana-"+ts(pid())+".c"
?keepc&&cmd=="build"{tmpc:=stripksh(out)+".c"}
fw(tmpc,ccode)
bin:=out
?cmd=="run"{bin:="/tmp/kshana-"+ts(pid())+"-prog"}
gcccmd:=cc+" -O2 -std=c11 -Wall -Wextra -Wno-unused-variable -Wno-unused-but-set-variable "+shquote(tmpc)+" -o "+shquote(bin)+" -lm 2>/tmp/kshana-"+ts(pid())+".gccerr"
rc:=sys(gcccmd)
?rc!=0{
emiterror("C compiler ("+cc+") fail hua:\n"+tr(fr("/tmp/kshana-"+ts(pid())+".gccerr")),0,0,"","")
^1
}
?cmd=="build"{
?jsonout{!"{\"ok\":true,\"binary\":\""+jesc(out)+"\"}"}:{!"binary taiyaar: "+out}
^0
}
runcmd:=shquote(bin)
@p:progargs{runcmd+=" "+shquote(p)}
?jsonout{
outf:="/tmp/kshana-"+ts(pid())+".out";errf:="/tmp/kshana-"+ts(pid())+".err"
rc2:=sys(runcmd+" >"+shquote(outf)+" 2>"+shquote(errf))
ok:="false";?rc2==0{ok:="true"}
!"{\"ok\":"+ok+",\"exit_code\":"+ts(rc2)+",\"stdout\":\""+jesc(fr(outf))+"\",\"stderr\":\""+jesc(fr(errf))+"\"}"
^rc2
}
^sys(runcmd)
}
err("unknown command: "+cmd)
^2
}
^^main()
