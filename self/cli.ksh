# KSHANA self-hosting Stage 5: CLI in KSHANA.
# Imports lexlib, astlib, analyze, codegen, fmtlib (in that order).
&"lexlib.ksh"
&"astlib.ksh"
&"analyze.ksh"
&"codegen.ksh"
&"fmtlib.ksh"
VERSION:s:="8.65.0"
clifile:s:=""
jsonerr:b:=false
$classify(msg:s):as{
m:=lo(msg)
?has(msg,"samajh nahi aaya: '&'"){^["E100","Import is &\"path.ksh\"; logical AND is && (a single & is not an operator)."]}
?has(msg,"samajh nahi aaya: '`'"){^["E100","No template strings: use \"text\"+ts(x) concatenation, or print parts: !\"text\",x."]}
?has(msg,"samajh nahi aaya: '\'"){^["E100","Backslash only appears in string escapes (\\n \\\\ \\\"); division is /, comments start with #."]}
?has(msg,"samajh nahi aaya: '#'"){^["E100","# starts a comment; print is !expr."]}
?has(msg,"samajh nahi aaya: '$'"){^["E100","$ defines a function: $name(args){...}; variables are plain names, x:=1."]}
?has(msg,"samajh nahi aaya: '@'"){^["E100","@ starts a loop: @i:1..10{...} or @x:arr{...}."]}
?has(msg,"samajh nahi aaya: '~'"){^["E100","~ starts a while loop: ~cond{...}; ~~ is continue inside a loop."]}
?has(msg,"samajh nahi aaya: '^'"){^["E100","^ returns from a $function: ^value; ^^code exits the process."]}
?has(msg,"samajh nahi aaya: '?'"){^["E100","? is if: ?cond{...}:{...}; ?=x{...} is match, ??{...}:{...} is try."]}
?has(m,"samajh nahi aaya:")&&|msg|>0{
tail:=tr(sp(msg,":")[|sp(msg,":")|-1])
?|tail|>=3&&ord(tail,1)>127{^["E100","Unicode glyphs are aliases only; use the ASCII sigil: $ ^ ? @ ~ ! := && || (docs/SYMBOLS.md)."]}
}
needles:as:=["literal range","utf-8 nahi","nesting bahut gehri","string band nahi","unknown escape","c compiler","statement ke baad","expected tha","expected thi","non-canonical","unknown type","result type samajh","block khaali","khaali array","value wapas karni","void","index sirf","array/map nahi hai","map ki key","condition","ka field","ka argument","match pattern","string ke saath","string par","string ki tulna","mix nahi","struct nahi hai","mein field","ka method","builtin","reserved naam","push sirf statement","define nahi hai","argument chahiye","nahi daal sakte","wapas karta hai","sirf int","indent","samajh nahi aaya","sirf loop ke andar","sirf kaam","top level","cycle hai","do baar define","duplicate","file nahi mili","import","array nahi hai","map nahi hai","khaali hai","struct","constant","string","argument"]
codes:as:=["E105","E100","E105","E102","E102","E900","E103","E103","E103","E104","E203","E203","E103","E203","E203","E203","E203","E203","E203","E203","E203","E203","E203","E203","E203","E203","E203","E203","E203","E201","E202","E205","E204","E201","E202","E203","E203","E203","E101","E100","E204","E204","E204","E206","E205","E205","E901","E206","E203","E203","E103","E203","E205","E203","E203"]
hints:as:=["Int literals fit in signed 64-bit (max 9223372036854775807; write INT64_MIN as -9223372036854775807-1) and float literals must be finite.","Source files must be UTF-8 text without NUL bytes.","Reduce expression/block nesting depth (limit 1000); split into $functions or intermediate variables.","Close the string with the matching quote on the same line: \"text\".","Valid escapes: \\n \\t \\r \\\\ \\\" \\' \\0. For a literal backslash write \\\\; regex patterns need doubled backslashes.","Check the C compiler works (kshana doctor); if it does, report this as a compiler bug.","One statement per line (or ; separator). Missing sigil? $f(){...} function, ?cond{...} if, @x:a{...} loop, !expr print, x:=value assign, ^value return.","Insert the expected symbol at this position; arguments are comma-separated f(a,b), blocks use { }. See docs/AGENT-QUICKSTART.md.","End the statement with ; or a newline, or close the block with }.","Use the canonical spelling in the message (one construct, one spelling), or run: kshana fmt -w <file.ksh>.","Canonical types: i f s b v, arrays ai/af/as/ab/aai, maps mi/ms/ni, Result ri/rs, or a %StructName. int->i, float->f, string->s, bool->b, void->v.","Annotate the Result type: r:ri:=bad(\"msg\") or return bad(...) from a function declared :ri.","A block needs at least one statement: ?cond{!0} -- or remove the empty block/branch.","Annotate an empty array/map: a:ai:=[], m:mi:={}, or push/assign so the type is inferred.","Return a value on every path: ^value. For no value, declare the function :v and use bare ^.","void (:v) means no value: call it as a statement f(), do not assign/print/return its result.","Index/slice bounds must be int: a[0], s[1:3]. Convert with ti(x); string keys only work on maps m[\"k\"].","Only arrays (ai/af/as/ab/aai/...), maps (mi/ms/...) and strings can be indexed; length is |x|.","String-key maps are m<val>: m[\"k\"]; int-key maps are n<val>: n[1]. Match the key type to the map type.","Conditions must be bool or int (0=false): write an explicit comparison, e.g. s!=\"\" or |a|>0.","Pass a value of the field's declared type (convert with ti/tf/ts if needed); fields are positional in %Name{...} order.","Pass an argument of the parameter's type (convert with ti/tf/ts if needed).","Match patterns are literals of the subject type, or :{ } for default: ?=x{1{...}:{{...}}}.","Convert the other side first: \"a\"+ts(1), or print separately: !\"a\",1.","Strings support +, ==/!=, </>, index s[0], slice s[1:3], sp/jn. Convert numbers with ts(x).","Compare strings with strings: convert with ts(x), or parse the string with ti(s)/tf(s).","Arrays/maps are homogeneous: make every element the same type (convert with ts/ti/tf) or use separate variables.",".field/.method() only work on %structs. Length is |a|, push is a<<v, other operations are builtins f(x).","Use one of the struct's fields (listed in the hint), or add the field to the %Name{...} definition.","Use a method listed in the hint, or define $Type.name(...){...} first. Builtins are called as f(x), not x.f().","Check the built-in name and argument count in docs/CHEATSHEET.md; fixed arity everywhere, no defaults.","Built-in names (abs/min/max/sort/rd/...) cannot be redefined as functions/structs; rename it. Variables may shadow builtins, but avoid that too.","Use a<<value as a statement on its own line, not inside an expression.","Define it before use: name:=value, $name(...){...} for a function, %Name{...} for a struct. Check spelling against the hint.","Pass exactly the declared number of arguments (no defaults, no varargs); struct fields are positional in definition order.","Assign a value of the variable's declared/inferred type (convert with ti/tf/ts), or rename for a new variable of the other type.","Return a value of the function's declared return type (convert with ti/tf/ts), or change the :type in the $header.","Use int operands here (range bounds @i:a..b and % are int-only); convert with ti(x).","Use { } blocks (canonical symbol syntax, indentation ignored) or consistent 4-space indent.","Remove/replace this character; canonical sigils: $ ^ ? @ ~ ! := && ||. See docs/AGENT-QUICKSTART.md.","!! (break) and ~~ (continue) are only valid inside @/~ loops.","^ (return) is only valid inside a $ function body; at top level use ^^code to exit.","Define $ functions, %structs and &imports only at file top level.","Remove the cycle: imports must form a DAG, structs cannot contain themselves by value.","Rename or remove the duplicate definition (one definition per name).","Give each parameter/field/case a unique name/value.","Check the path: imports are &\"relative/path.ksh\" (relative to the importing file), &\"stdlib/kjson.ksh\", or &\"pkg:name\" after kshana install.","Import with &\"path.ksh\" relative to the importing file; cycles are rejected.","Only arrays (ai/af/as/ab/aai/...) can be pushed/sliced/iterated like that; maps use m[\"k\"], strings use s[lo:hi].","Maps are mi/ms/mai/... (string keys) or ni/ns/... (int keys): m[\"k\"], |m|, @k:m{...}, mhas/mdel/mkeys/mget.","A block needs at least one statement: ?cond{!0} -- or remove the empty block/branch.","Structs: %Name{field:type} defines, Name{v,...} constructs (positional), p.field reads, $Name.m(){...} defines a method.","pi/tau/eu are reserved math constants and cannot be assigned; rename the variable.","Check operand types; strings support +, ==/!=, </>, index, slice, sp/jn. Convert with ts(x)/ti(s).","Pass an argument of the parameter's type (convert with ti/tf/ts if needed)."]
@k:0..|needles|-1{?has(m,needles[k]){^[codes[k],hints[k]]}}
^["E999","See docs/AGENT-QUICKSTART.md for canonical forms; kshana check --canonical --json-errors <file> gives the machine-readable error."]
}

$q1(msg:s):s{
parts:=sp(msg,"'")
?|parts|>=3{^parts[1]}
^""
}
$lastword(t:s):s{
w:=sp(t," ")
^w[|w|-1]
}
$firstword(t:s):s{
^sp(t," ")[0]
}
$expgot(msg:s):as{
?has(msg," expected tha, lekin "){
parts:=sp(msg," expected tha, lekin ")
got:=parts[1]
?has(got," mila"){got:=got[0:|got|-5]}
^[parts[0],got]
}
?has(msg," argument chahiye, "){
parts:=sp(msg," argument chahiye, ")
^[lastword(parts[0])+" arguments",firstword(parts[1])+" arguments"]
}
?has(msg," argument chahiye"){
parts:=sp(msg," argument chahiye")
^[lastword(parts[0])+" arguments",""]
}
?has(msg," hai, usme ")&&has(msg," nahi daal"){
parts:=sp(msg," hai, usme ")
^[lastword(parts[0]),firstword(parts[1])]
}
?(has(msg," ka argument ")||has(msg," ka field "))&&has(msg," hai, ")&&has(msg," diya"){
parts:=sp(msg," hai, ")
^[lastword(parts[0]),firstword(parts[1])]
}
?has(msg," wapas karta hai, "){
parts:=sp(msg," wapas karta hai, ")
^[lastword(parts[0]),firstword(parts[1])]
}
?has(msg," value wapas karni hai"){
parts:=sp(msg," ko ")
^[firstword(parts[1])+" value","bare ^ (no value)"]
}
?has(msg,"index sirf int hota hai, "){
parts:=sp(msg,"index sirf int hota hai, ")
^["int",firstword(parts[1])]
}
?has(msg,"map ki key sirf "){
exp:=firstword(sp(msg,"map ki key sirf ")[1])
got:=""
?has(msg,", "){
tail:=sp(msg,", ")[|sp(msg,", ")|-1]
got:=firstword(tail)
}
^[exp,got]
}
?has(msg,"string ke saath sirf string jod sakte ho, "){
parts:=sp(msg,"string ke saath sirf string jod sakte ho, ")
^["string",firstword(parts[1])]
}
?has(msg,"condition ")&&has(msg," diya"){
tail:=sp(msg,", ")[|sp(msg,", ")|-1]
^["bool or int",firstword(tail)]
}
?has(msg,"mein field '"){
qs:=sp(msg,"'")
^["field of "+qs[1],qs[3]]
}
?has(msg,"' ka method '"){
qs:=sp(msg,"'")
^["method of "+qs[1],qs[3]]
}
?has(msg," define nahi hai")&&(pre(msg,"function '")||pre(msg,"variable '")||pre(msg,"struct '")||pre(msg,"interface '")){
^["defined "+firstword(msg),q1(msg)]
}
?has(msg,"import file nahi mili: "){
^["existing .ksh file",sp(msg,"import file nahi mili: ")[1]]
}
?has(msg,"reserved naam hai"){
^["non-reserved name",q1(msg)]
}
?has(msg,"unknown type '"){
^["i/f/s/b/v/ai/mi/StructName",q1(msg)]
}
?has(msg,"canonical hai '"){
qs:=sp(msg,"'")
^[qs[3],qs[1]]
}
?has(msg,"match pattern "){
got:=firstword(sp(msg,"match pattern ")[1])
exp:=firstword(sp(msg,"subject ")[1])
^[exp,got]
}
^["",""]
}
$errjson1(msg:s,line:i,col:i,hint:s):s{
ch:=classify(msg);code:=ch[0];?hint==""{hint:=ch[1]}
eg:=expgot(msg);expv:=eg[0];got:=eg[1]
ctx:=""
?clifile!=""&&line>0{
srclines:=sp(fr(clifile),"\n")
?line<=|srclines|{ctx:=tr(srclines[line-1])}
}
^"{\"file\":\""+jesc(clifile)+"\",\"line\":"+ts(line)+",\"col\":"+ts(col)+",\"code\":\""+code+"\",\"severity\":\"error\",\"message\":\""+jesc(msg)+"\",\"hint\":\""+jesc(hint)+"\",\"expected\":\""+jesc(expv)+"\",\"got\":\""+jesc(got)+"\",\"context\":\""+jesc(ctx)+"\"}"
}
$emitlexerrors(){
*aerrmsgs,aerrlines,aerrcols,aerrhints
aerrmsgs:=lexerrmsg;aerrlines:=lexerrline;aerrcols:=lexerrcol
aerrhints:=[]
@k:0..|lexerrmsg|-1{aerrhints<<""}
emiterror(failmsg,failline,failcol,"","")
}
$emitparseerror(){
?|lexerrmsg|>0{emitlexerrors();^}
?|perrmsgs|>1{
*aerrmsgs,aerrlines,aerrcols,aerrhints
aerrmsgs:=perrmsgs;aerrlines:=perrlines;aerrcols:=perrcols
aerrhints:=[]
@k:0..|perrmsgs|-1{aerrhints<<""}
emiterror(perrmsg,perrline,perrcol,"","")
^
}
emiterror(perrmsg,perrline,perrcol,"","")
}
$emiterror(msg:s,line:i,col:i,code:s,hint:s){
*clifile,jsonerr
?|aerrmsgs|>0&&msg==aerrmsgs[0]{
?jsonerr{
parts:as:=[]
@k:0..|aerrmsgs|-1{parts<<errjson1(aerrmsgs[k],aerrlines[k],aerrcols[k],aerrhints[k])}
err("{\"ok\":false,\"error\":"+parts[0]+",\"errors\":["+jn(parts,",")+"]}")
}:{
@k:0..|aerrmsgs|-1{
ch:=classify(aerrmsgs[k]);h2:=aerrhints[k];?h2==""{h2:=ch[1]}
loc:="";?clifile!=""{loc:=clifile+":"}
?aerrlines[k]>0{loc+=ts(aerrlines[k])+":"+ts(aerrcols[k])+": "}
err(loc+"error["+ch[0]+"]: "+aerrmsgs[k])
eg2:=expgot(aerrmsgs[k])
?eg2[0]!=""||eg2[1]!=""{err("  expected: "+eg2[0]+", got: "+eg2[1])}
?h2!=""{err("  hint: "+h2)}
}
?|aerrmsgs|>1{err("  ("+ts(|aerrmsgs|)+" errors)")}
}
^
}
?code==""{ch:=classify(msg);code:=ch[0];?hint==""{hint:=ch[1]}}
eg:=expgot(msg);expv:=eg[0];got:=eg[1]
?jsonerr{
ctx:=""
?clifile!=""&&line>0{
srclines:=sp(fr(clifile),"\n")
?line<=|srclines|{ctx:=tr(srclines[line-1])}
}
one:="{\"file\":\""+jesc(clifile)+"\",\"line\":"+ts(line)+",\"col\":"+ts(col)+",\"code\":\""+code+"\",\"severity\":\"error\",\"message\":\""+jesc(msg)+"\",\"hint\":\""+jesc(hint)+"\",\"expected\":\""+jesc(expv)+"\",\"got\":\""+jesc(got)+"\",\"context\":\""+jesc(ctx)+"\"}"
err("{\"ok\":false,\"error\":"+one+",\"errors\":["+one+"]}")
}:{
loc:=""
?clifile!=""{loc:=clifile+":"}
?line>0{?col>0{loc+=ts(line)+":"+ts(col)+": "}:{loc+=ts(line)+": "}}
err(loc+"error["+code+"]: "+msg)
?expv!=""||got!=""{err("  expected: "+expv+", got: "+got)}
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
$warnerrjson1(w:i):s{
^"{\"file\":\""+jesc(clifile)+"\",\"line\":"+ts(warnline[w])+",\"col\":"+ts(warncol[w])+",\"code\":\""+warncode[w]+"\",\"severity\":\"error\",\"message\":\""+jesc(warnmsg[w])+"\",\"hint\":\""+jesc(warnhint[w])+"\",\"expected\":\"\",\"got\":\"\",\"context\":\"\"}"
}
$warnerrjson():s{
r:="["
@w:0..|warncode|-1{
?w>0{r+=","}
r+=warnerrjson1(w)
}
^r+"]"
}
$iswin():b{^env("OS")=="Windows_NT"&&(env("SystemRoot")!=""||env("WINDIR")!="")}
$dirname(p:s):s{
q:=p;?iswin(){q:=rep(q,"\\","/")}
last:=-1
@k:0..|q|-1{?q[k]=="/"{last:=k}}
?last<0{^"."}
?last==0{^"/"}
?iswin()&&last==2&&q[1]==":"{^q[0:3]}
^q[0:last]
}
$normpath(p:s):s{
q:=p;?iswin(){q:=rep(q,"\\","/")}
drive:=""
?iswin()&&|q|>=2&&q[1]==":"{drive:=q[0:2];q:=q[2:]}
absp:=pre(q,"/")
parts:=sp(q,"/");outv:as:=[]
@part:parts{
?part==""||part=="."{~~}
?part==".."{
?|outv|>0&&outv[|outv|-1]!=".."{pop(outv)}:?absp{~~}:{outv<<part}
}:{outv<<part}
}
r:=jn(outv,"/")
?absp{r:="/"+r}
?drive!=""{r:=drive+r}
?r==""{r:="."}
^r
}
$abspath(p:s):s{
?pre(p,"/")||(iswin()&&|p|>=2&&p[1]==":"){^normpath(p)}
^normpath(cwd()+"/"+p)
}
seenpaths:as:=[]
stackpaths:as:=[]
loaderr:b:=false
$pkgdir():s{^home()+"/.kshana/packages"}
# --- security validation (v6.4): package names, git urls/refs, source text
$validpkgname(name:s):b{
?|name|==0|| |name|>128||has(name,".."){^false}
@k:0..|name|-1{c:=name[k];?!(aln(c)||c=="."||c=="-"||c=="_"){^false}}
?has(" con prn aux nul com1 com2 com3 com4 com5 com6 com7 com8 com9 lpt1 lpt2 lpt3 lpt4 lpt5 lpt6 lpt7 lpt8 lpt9 "," "+lo(sp(name,".")[0])+" "){^false}
^aln(name[0])&&name[0]!="_"
}
# plaintext http/git source: MITM can swap installed code (v8.52)
$plaintextwarn(url:s){
low:=lo(url)
?pre(low,"http://")||pre(low,"git://"){
rest:=sp(url,"://")[1]
host:=sp(rest,"/")[0]
atparts:=sp(host,"@")
host=sp(atparts[|atparts|-1],":")[0]
?lo(host)!="localhost"&&host!="127.0.0.1"&&host!="[::1]"{
err("warning: plaintext source "+url+" -- network attacker can substitute package code; https/ssh use karo")
}
}
}
$validentrypath(entry:s):b{
?entry==""||pre(entry,"/")||has(entry,"\\"){^false}
@part:sp(entry,"/"){?part==".."{^false}}
@k:0..|entry|-1{?ord(entry,k)<=32{^false}}
^true
}
$validgiturl(url:s):b{
?url==""||pre(url,"-"){^false}
@k:0..|url|-1{?ord(url,k)<=32||ord(url,k)==127{^false}}
low:=lo(url)
?pre(low,"ext::")||pre(low,"fd::"){^false}
colonparts:=sp(url,"::")
?|colonparts|>1&&!has(colonparts[0],"://"){^false}
?has(url,"://"){
scheme:=lo(sp(url,"://")[0])
^scheme=="https"||scheme=="http"||scheme=="git"||scheme=="ssh"||scheme=="git+ssh"||scheme=="file"
}
^true
}
$validref(ref:s):b{
?ref==""||pre(ref,"-")||has(ref,"..")||suf(ref,"/")||suf(ref,".lock"){^false}
@k:0..|ref|-1{?has(" ~^:?*[\\",ref[k]){^false}}
^true
}
$validcommit(c:s):b{
?|c|<7|| |c|>64{^false}
@k:0..|c|-1{?!(dig(c[k])||has("abcdefABCDEF",c[k])){^false}}
^true
}
$validutf8(src:s):b{
# C builtin uvalid is strict (overlong/surrogate/truncated reject) and
# was 44% of self-compile time as a pure-KSHANA byte loop (v7.1 profile)
^uvalid(src)
}
$readsource(path:s):s{
*srcerr
srcerr:=""
src:=fr(path)
?fe()!=""{srcerr:="file nahi mili: "+path;^""}
?fsz(path)!=|src|{srcerr:="source file UTF-8 nahi hai (NUL byte mila)";^""}
?!validutf8(src){srcerr:="source file UTF-8 nahi hai";^""}
^src
}
srcerr:s:=""
$pkgentry(name:s):s{
?!validpkgname(name){^""}
basev:=pkgdir()+"/"+name
expected:=apth(pkgdir())+"/"+name
cands:as:=[name+".ksh","main.ksh","lib.ksh","index.ksh"]
@c:cands{
# entry symlink must stay inside the package dir (v8.52)
?fx(basev+"/"+c)&&apth(basev+"/"+c)==expected+"/"+c{^basev+"/"+c}
}
^""
}

# --- stdlib search path (v8.53 first-run audit) ---
# &"stdlib/kjson.ksh" used to resolve ONLY relative to the importing
# file, so a program outside the repo root (or an installed binary
# with stdlib in share/kshana/stdlib, e.g. Termux) could not import
# any stdlib module. Relative path still wins; then $KSHANA_STDLIB,
# exe-relative stdlib/ and ../share/kshana/stdlib, ~/.kshana/stdlib,
# ~/.local/share/kshana/stdlib, ./stdlib.
$exepath():s{
e:=exe()
?has(e,"/")||(iswin()&&has(e,"\\")){^abspath(e)}
w:=whichcmd(e)
?w!=""{^abspath(w)}
^abspath(e)
}
$stdlibdirs():as{
outv:as:=[]
envdir:=env("KSHANA_STDLIB")
?envdir!=""{
~|envdir|>1&&suf(envdir,"/"){envdir:=envdir[0:|envdir|-1]}
outv<<envdir
}
exedir:=dirname(exepath())
outv<<exedir+"/stdlib"
outv<<normpath(exedir+"/../share/kshana/stdlib")
outv<<normpath(exedir+"/../stdlib")
?home()!=""{
outv<<home()+"/.kshana/stdlib"
outv<<home()+"/.local/share/kshana/stdlib"
}
outv<<cwd()+"/stdlib"
^outv
}
$stdlibdir():s{
@d:stdlibdirs(){
?isd(d){
@n:ls(d){?suf(n,".ksh"){^d}}
}
}
^""
}
$resolveimport(path:s,fromfile:s):s{
?pre(path,"pkg:"){
rest:=path[4:]
slash:=findch(rest,"/")
name:=rest;sub:=""
?slash>=0{name=rest[0:slash];sub=rest[slash+1:]}
?!validpkgname(name){^pkgdir()+"/__invalid_pkg_name__"}
?sub!=""{
?has(sub,"\\")||pre(sub,"/"){^pkgdir()+"/__invalid_pkg_name__"}
target:=normpath(pkgdir()+"/"+name+"/"+sub)
?!pre(target,pkgdir()+"/"+name+"/")&&target!=pkgdir()+"/"+name{^pkgdir()+"/__invalid_pkg_name__"}
?fx(target){
expected:=apth(pkgdir())+"/"+name
a:=apth(target)
?a!=expected&&!pre(a,expected+"/"){^pkgdir()+"/__invalid_pkg_name__"}
}
^target
}
e:=pkgentry(name)
?e!=""{^e}
cand:=pkgdir()+"/"+name+"/"+name+".ksh"
?fx(cand)&&apth(cand)!=apth(pkgdir())+"/"+name+"/"+name+".ksh"{^pkgdir()+"/__invalid_pkg_name__"}
^cand
}
?pre(path,"/"){^normpath(path)}
rel:=normpath(dirname(abspath(fromfile))+"/"+path)
?fx(rel){^rel}
?pre(path,"stdlib/"){
rest:=path[7:]
?rest!=""&&!has(rest,"\\"){
@d:stdlibdirs(){
target:=normpath(d+"/"+rest)
?fx(target)&&pre(apth(target),apth(d)+"/"){^target}
}
}
}
^rel
}
$loadprog(path:s):i{
*seenpaths,stackpaths,loaderr,clifile
absp:=abspath(path)
seenpaths:=[absp];stackpaths:=[absp];loaderr:=false
src:=readsource(path)
?srcerr!=""{
emiterror(srcerr,0,0,"","")
loaderr:=true;^-1
}
root:=parseprog(src)
?pfailed{
emitparseerror()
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
?pre(nv[c],"std:"){hint:="Stdlib imports look like &\"stdlib/kjson.ksh\" (stdlib files are k*.ksh); there is no std: prefix. Relative imports are &\"path.ksh\", packages &\"pkg:name\"."}
?pre(nv[c],"stdlib/"){hint:="Stdlib module not found in the search path. Run 'kshana doctor' to see where stdlib was looked for, reinstall with ./install.sh --prefix ~/.local, or set KSHANA_STDLIB to the stdlib directory."}
?!pre(nv[c],"pkg:")&&!pre(nv[c],"std:")&&!pre(nv[c],"stdlib/"){
?has(nv[c],":")||!suf(nv[c],".ksh"){hint:="Canonical import forms: &\"relative/path.ksh\", &\"stdlib/kjson.ksh\", &\"pkg:name\"."}
nearby:as:=[]
@e:ls(dirname(path)){?suf(e,".ksh"){nearby<<e}}
?|nearby|>0&&|nearby|<=10{hint+=" Nearby .ksh files: "+jn(nearby,", ")+"."}
}
emiterror("import file nahi mili: "+nv[c],nl[c],nc[c],"E901",hint)
loaderr:=true;^-1
}
seenpaths<<target;stackpaths<<target
subsrc:=readsource(target)
?srcerr!=""{
emiterror(srcerr,0,0,"","")
loaderr:=true;^-1
}
sub:=parseprogkeep(subsrc)
?pfailed{
emitparseerror()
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
$canonadd(msg:s,line:i,col:i,hint:s){
*aerrmsgs,aerrlines,aerrcols,aerrhints
aerrmsgs<<msg;aerrlines<<line;aerrcols<<col;aerrhints<<hint
}
$canonviolations(src:s,strict:b):i{
words:as:=["kaam","wapas","agar","warna","jabtak","dohrao","in","bolo","sach","jhooth","aur","ya","nahi","roko","jaari","kadam","if","else","while","for","return","print","and","or","not","break","continue","fn","ret","exit","len","push","int","float","string","bool","void"]
repl:as:=["$","^","?",":","~","@",":","!","true","false","&&","||","!","!!","~~",";step","?",":","~","@","^","!","&&","||","!","!!","~~","$","^","^^","|a|","a<<v","i","f","s","b","v"]
ts2:=lexall(src)
?failed{emitlexerrors();^1}
count:=0
*aerrmsgs,aerrlines,aerrcols,aerrhints
aerrmsgs:=[];aerrlines:=[];aerrcols:=[];aerrhints:=[]
?strict{
@k:0..|sqline|-1{
canonadd("non-canonical single-quote string; canonical hai double quote",sqline[k],sqcol[k],"Use \"text\" (one construct, one spelling).")
count+=1
}
@k:0..|usline|-1{
canonadd("non-canonical number underscore; canonical hai plain digits",usline[k],uscol[k],"Write 1000000, not 1_000_000.")
count+=1
}
@t:ts2{
?(t.kind=="++")||(t.kind=="--"){
canonadd("non-canonical '"+t.kind+"'; canonical hai '+=1'/'-=1'",t.line,t.col,"Use a+=1 (one construct, one spelling).")
count+=1
}
?t.kind=="->"{
canonadd("non-canonical return-type '->'; canonical hai ':type'",t.line,t.col,"Use $f(x):i{...}.")
count+=1
}
}
}
@t:ts2{
ix:=idx(words,t.val)
?ix>=0&&t.kind!="STRING"{
canonadd("non-canonical spelling '"+t.val+"'; canonical hai '"+repl[ix]+"'",t.line,t.col,"Replace '"+t.val+"' with '"+repl[ix]+"' (one construct, one spelling).")
count+=1;~~
}
uni:=false
@k:0..|t.val|-1{?ord(t.val,k)>=128{uni:=true}}
?uni&&t.kind!="STRING"{
canonadd("non-canonical Unicode symbol '"+t.val+"'; ASCII sigil use karo",t.line,t.col,"Unicode glyphs split into multiple LLM tokens; use the ASCII sigil from DESIGN-AI.md.")
count+=1;~~
}
?t.kind=="="&&t.val=="="{
canonadd("non-canonical assignment '='; canonical hai ':='",t.line,t.col,"Use := for declare/assign so == comparison is never confused.")
count+=1;~~
}
?t.kind=="BOLO"&&t.val==">>"{
canonadd("non-canonical print '>>'; canonical hai '!'",t.line,t.col,"Use !expr to print.")
count+=1;~~
}
?t.kind=="INDENT"{
canonadd("non-canonical indent block; canonical hai { } block",t.line,t.col,"Wrap the block in { } so indentation carries no meaning.")
count+=1
}
}
?count>0{emiterror(aerrmsgs[0],aerrlines[0],aerrcols[0],"",aerrhints[0])}
^count
}
$depwarn(src:s){
# W210 deprecation warnings (v7.5): legacy Hinglish + sach/jhooth.
*warncode,warnmsg,warnline,warncol,warnhint
words:as:=["kaam","wapas","agar","warna","jabtak","dohrao","in","bolo","sach","jhooth","aur","ya","nahi","roko","jaari","kadam"]
repl:as:=["$","^","?",":","~","@",":","!","true","false","&&","||","!","!!","~~",";step"]
ts2:=lexall(src)
?failed{^}
@t:ts2{
ix:=idx(words,t.val)
?ix>=0&&t.kind!="STRING"{
warncode<<"W210"
warnmsg<<"'"+t.val+"' deprecated hai; canonical '"+repl[ix]+"' use karo (kshana migrate se auto-fix)"
warnline<<t.line;warncol<<t.col;warnhint<<"Run: kshana migrate --write <file.ksh>"
}
}
}
$migchanges(src:s):i{
# Count canonical-form violations (strict set), silently (v7.5 migrate).
words:as:=["kaam","wapas","agar","warna","jabtak","dohrao","in","bolo","sach","jhooth","aur","ya","nahi","roko","jaari","kadam","if","else","while","for","return","print","and","or","not","break","continue","fn","ret","exit","len","push","int","float","string","bool","void"]
ts2:=lexall(src)
?failed{^0}
count:=|sqline|+|usline|
@t:ts2{
?(t.kind=="++")||(t.kind=="--")||(t.kind=="->"){count+=1;~~}
?idx(words,t.val)>=0&&t.kind!="STRING"{count+=1;~~}
uni:=false
@k:0..|t.val|-1{?ord(t.val,k)>=128{uni:=true}}
?uni&&t.kind!="STRING"{count+=1;~~}
?t.kind=="="&&t.val=="="{count+=1;~~}
?t.kind=="BOLO"&&t.val==">>"{count+=1;~~}
?t.kind=="INDENT"{count+=1}
}
^count
}
$shquote(s:s):s{
?iswin(){
?s!=""&&!has(s," ")&&!has(s,"\t")&&!has(s,"\"")&&!has(s,"&")&&!has(s,"|")&&!has(s,"<")&&!has(s,">")&&!has(s,"^")&&!has(s,"(")&&!has(s,")"){^s}
^"\""+rep(s,"\"","\"\"")+"\""
}
^"'"+rep(s,"'","'\\''")+"'"
}
# Temp dir: TMPDIR (Termux/Android: $PREFIX/tmp, /tmp nahi hota), warna /tmp.
$exesuffix():s{
?env("OS")=="Windows_NT"{^".exe"}
^""
}
$winlibs():s{
# v7.5: Winsock2 link on Windows (sockets are real there now)
?iswin(){^" -lws2_32"}
^""
}
$tmpdir():s{
?iswin(){
t:=env("TEMP")
?t==""{t:=env("TMP")}
?t==""{td:=env("TMPDIR");?td!=""&&!pre(td,"/"){t:=td}}
?t==""{^"."}
t:=rep(t,"/","\\")
~|t|>1&&suf(t,"\\")&&!(|t|==3&&t[1]==":"){t:=t[0:|t|-1]}
^t
}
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
?iswin(){@c:cands{?sys("where "+c+" >NUL 2>&1")==0{^c}};^""}
@c:cands{?sys("command -v "+c+" >/dev/null 2>&1")==0{^c}}
^""
}
# Binary cache + incremental compilation (v8.50 audit): cache key =
# SHA-256 of generated C (imports already expanded into it, so source/
# module change changes the key) + cc name AND --version fingerprint +
# exact flags + mode tags + OS/arch + version. Unchanged program ->
# cached binary reused, no C compile. Changed program -> only the user
# translation unit recompiles; the runtime is a cached object.
# Default jagah per-user ~/.cache/kshana (0700), shared
# $TMPDIR/kshana-cache NAHI (doosra local user binary plant na kar sake).
# Band karo: --no-cache ya KSHANA_NO_CACHE=1. Jagah: KSHANA_CACHE_DIR.
$cachedir():s{
t:=env("KSHANA_CACHE_DIR")
?t!=""{
~|t|>1&&suf(t,"/"){t:=t[0:|t|-1]}
^t
}
h:=home()
?h!=""{^h+"/.cache/kshana"}
^tmpdir()+"/kshana-cache"
}
$hashkey(s:s):s{^sha256(s)}
$ccfingerprint(cc:s):s{
errnull:=" 2>/dev/null"
?iswin(){errnull:=" 2>NUL"}
outv:=sh(shquote(cc)+" --version"+errnull)
?outv==""{outv:=sh(shquote(cc)+" --version 2>&1")}
lines:=sp(outv,"\n")
?|lines|>0{^tr(lines[0])}
^""
}
$platformtag():s{
?env("OS")!=""{^env("OS")+"-"+env("PROCESSOR_ARCHITECTURE")}
^tr(rep(sh("uname -s -m 2>/dev/null")," ","-"))
}
$findch(s:s,c:s):i{
?|s|>0{@k:0..|s|-1{?s[k]==c{^k}}}
^-1
}
$runtimeheader(rt:s):s{
outv:as:=[];incomment:b:=false;ininline:b:=false
@l:sp(rt,"\n"){
?ininline{outv<<l;?l=="}"{ininline:=false};~~}
?pre(l,"static inline "){outv<<l;ininline:=true;~~}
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
# v8.54 cold-start: a cold cache used to block the first run ~3.4s
# while cc -O2 optimised the whole de-static'd runtime TU (376
# functions, most unused by the program; measured cold 3.65s vs
# single-TU static-runtime dead-stripped ~0.31s, warm hit 18ms,
# changed-with-rt.o ~0.15s). Now cold = single-TU compile (like
# --no-cache) + rt.o warmed in a detached, nice'd, lock-guarded
# background process (atomic rename, same v8.50 cache key/trust
# model); the next changed program takes the incremental path.
# KSHANA_NO_WARM=1 opts out, KSHANA_WARM_SYNC=1 forces the old
# synchronous split build, KSHANA_WARM_BG=1 forces background warming
# on single-core machines (skipped there and on Windows by default).
$warmbg(cc:s,flags:s,rt:s,rtobj:s):b{
?env("OS")=="Windows_NT"||env("KSHANA_NO_WARM")!=""{^false}
?env("KSHANA_WARM_BG")==""&&nproc()<2{^false}
lock:=rtobj+".lock";src:=rtobj+".c";tmpobj:=cachedir()+"/rt-tmp-"+ts(pid())+".o"
?isd(lock)&&now()-fmtm(lock)>180{sys("rm -rf "+shquote(lock))}
?sys("mkdir "+shquote(lock)+" 2>/dev/null")!=0{^false}
?!fw(src,runtimec(rt)){sys("rmdir "+shquote(lock)+" 2>/dev/null");^false}
script:="(sleep 2;NICE=\"\";command -v nice >/dev/null 2>&1&&NICE=\"nice -n 19\";$NICE "+cc+flags+"-c "+shquote(src)+" -o "+shquote(tmpobj)+" >/dev/null 2>&1&&mv "+shquote(tmpobj)+" "+shquote(rtobj)+";rm -f "+shquote(src)+" "+shquote(tmpobj)+";rmdir "+shquote(lock)+" 2>/dev/null) >/dev/null 2>&1 &"
sys(script)
^true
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
parts:as:=["hush(true);seed(12345)"]
@d:decls{parts<<d}
@st:stmts{parts<<st}
parts<<"hush(false)"
parts<<form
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
idxremote:b:=false
lkbad:b:=false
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
?ix>=0{
# strict prerelease (v8.52): dot-separated [0-9A-Za-z-] ids
?prev==""|| |prev|>128||pre(prev,".")||suf(prev,".")||has(prev,".."){^[]}
@k:0..|prev|-1{c:=prev[k];?!(aln(c)||c=="-"||c=="."){^[]}}
}
nums:as:=[]
@p:parts{
?p==""|| |p|>9{^[]}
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
# hosted registry index (v7.2, docs/REGISTRY.md): local file, local
# registry dir (index.json inside), http(s) URL, or git URL (cloned/
# pulled into ~/.kshana/registry/<sha256[:16]>)
$fetchindex(spec:s):s{
*idxremote
?spec==""{^""}
?(pre(spec,"http://")||pre(spec,"https://"))&&!suf(spec,".git"){
plaintextwarn(spec)
t:=hget(spec)
?fe()!=""{^""}
?|t|>4194304{err("warning: registry index 4MiB se bada hai, ignore kiya");^""}
idxremote=true
^t
}
?suf(spec,".git")||pre(spec,"git@"){
?!validgiturl(spec){^""}
plaintextwarn(spec)
cache:=home()+"/.kshana/registry/"+sha256(spec)[:16]
# cache poisoning guard: planted symlink / foreign repo (v8.52)
?fx(cache)&&apth(cache)!=apth(home()+"/.kshana/registry")+"/"+base(cache){^""}
?isd(cache+"/.git"){
origin:=gitout("git -C "+shquote(cache)+" remote get-url origin 2>/dev/null")
?origin!=spec{err("warning: registry cache origin match nahi karta, ignore kiya");^""}
shc("git -C "+shquote(cache)+" pull -q --ff-only 2>/dev/null")
}:{
mkd(home()+"/.kshana/registry")
rc:=shc("git clone -q --depth 1 -- "+shquote(spec)+" "+shquote(cache)+" 2>/dev/null")
?rc!=0{^""}
}
idxremote=true
^readjson(cache+"/index.json")
}
t:=readjson(spec)
?t!=""{^t}
^readjson(spec+"/index.json")
}
$loadindex(indexpath:s){
*idxjson,idxremote
idxjson=""
idxremote=false
cands:as:=[]
?indexpath!=""{cands<<indexpath}
?env("KSHANA_INDEX")!=""{cands<<env("KSHANA_INDEX")}
?env("KSHANA_REGISTRY")!=""{cands<<env("KSHANA_REGISTRY")}
cands<<cwd()+"/kshana-index.json"
cands<<home()+"/.kshana/index.json"
@c:cands{
t:=fetchindex(c)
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
tmpf:=tmpdir()+"/kshana-tags-"+ts(pid())+"-"+csprnghex(8)
tmpe:=tmpf+".err"
?!validgiturl(url){gterr="unsafe git url: "+url;^false}
rc:=shc("git ls-remote --tags -- "+shquote(url)+" > "+shquote(tmpf)+" 2> "+shquote(tmpe))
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
tmpf:=tmpdir()+"/kshana-git-"+ts(pid())+"-"+csprnghex(8)
shc(cmd+" > "+shquote(tmpf)+" 2>/dev/null")
^tr(fr(tmpf))
}
# first symlink inside dest resolving outside dest, or "" (v8.52)
$scanlinks(dirpath:s,rel:s,realdest:s):s{
@e:ls(dirpath){
?rel==""&&e==".git"{~~}
p:=dirpath+"/"+e
r:=e
?rel!=""{r=rel+"/"+e}
a:=apth(p)
?a!=realdest+"/"+r{
?!pre(a,realdest+"/"){^p}
# internal symlink: do not recurse (cycle risk)
}:?isd(p){
bad:=scanlinks(p,r,realdest)
?bad!=""{^bad}
}
}
^""
}
# Ek package install karo. Error string ya "" ; info io* globals me.
$installone(name:s,source:s,constraint:s,branch:s,entryjson:s,force:b,lockedidx:i):s{
*ioversion,ioref,iocommit,ioalready
ioversion="";ioref=branch;iocommit="";ioalready=false
?!validpkgname(name){^"bad package name '"+name+"'"}
?branch!=""&&!validref(branch){^"bad branch/ref '"+branch+"'"}
dest:=pkgdir()+"/"+name
src:=source
?pre(src,"~/"){src=home()+src[1:]}
islocal:=isd(src)&&!((constraint!=""||branch!="")&&isd(src+"/.git"))
url:=""
?has(source,"://")||pre(source,"git@"){url=source}
:?isd(src)&&!islocal{url=src}
:?cnt(source,"/")==1&&!islocal{
parts:=sp(source,"/")
?!validpkgname(parts[0])||!validpkgname(parts[1]){^"bad github spec '"+source+"' (user/repo)"}
url="https://github.com/"+source+".git"
}
:?islocal{url=""}
:{^"install spec hai <github-user/repo>, git URL, local directory, ya registry index ka naam"}
?url!=""&&!validgiturl(url){^"unsafe git url: "+url}
?url!=""{plaintextwarn(url)}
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
tmpe:=tmpdir()+"/kshana-clone-"+ts(pid())+"-"+csprnghex(8)+".err"
?ref!=""&&!validref(ref){^"bad branch/ref '"+ref+"'"}
cmd:="git clone --depth 1 "
?ref!=""{cmd+="--branch "+shquote(ref)+" "}
cmd+="-- "+shquote(url)+" "+shquote(dest)+" 2> "+shquote(tmpe)
rc:=shc(cmd)
?rc!=0&&pre(ref,"v"){
sys("rm -rf "+shquote(dest))
cmd2:="git clone --depth 1 --branch "+shquote(ref[1:])+" -- "+shquote(url)+" "+shquote(dest)+" 2> "+shquote(tmpe)
rc=shc(cmd2)
?rc==0{ref=ref[1:]}
}
?rc!=0{
sys("rm -rf "+shquote(dest))
^"git clone fail hua:\n"+tr(fr(tmpe))
}
?lockedidx>=0&&lkcommit[lockedidx]!=""&&!validcommit(lkcommit[lockedidx]){
sys("rm -rf "+shquote(dest))
^"locked commit hex nahi hai"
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
badlink:=scanlinks(dest,"",apth(dest))
?badlink!=""{
sys("rm -rf "+shquote(dest))
^"'"+name+"' mein package ke bahar jaane wala symlink hai ("+base(badlink)+"); install roka"
}
mname:=jstr(manifestof(dest),"name")
?mname!=""&&mname!=name{
sys("rm -rf "+shquote(dest))
^"manifest name '"+mname+"' requested '"+name+"' se match nahi karta; install roka"
}
mver:=jstr(manifestof(dest),"version")
?mver!=""&&|svparts(mver)|==0{
sys("rm -rf "+shquote(dest))
^"'"+name+"' manifest version semver nahi hai: '"+mver+"'"
}
mentry:=jstr(manifestof(dest),"entry")
?mentry!=""&&!validentrypath(mentry){
sys("rm -rf "+shquote(dest))
^"'"+name+"' manifest entry path unsafe hai: '"+mentry+"'"
}
?version==""{version=mver}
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
metap:=dest+"/.kshana-meta.json"
?fx(metap)&&apth(metap)!=apth(dest)+"/.kshana-meta.json"{rm(metap)}
fw(metap,metaout)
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
?idxremote&&!has(source,"://")&&!pre(source,"git@")&&(cnt(source,"/")!=1||isd(source)){
^"remote registry index ka source local path nahi ho sakta: '"+source+"'"
}
}
?name==""{name=pkgnameof(source)}
?!validpkgname(name){
^"bad package name '"+name+"' (spec '"+spec+"')"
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
?!validpkgname(depname){^"'"+name+"' ki dependency invalid hai: '"+depname+"'"}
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
?!validpkgname(n){~~}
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
*lkname,lksource,lkversion,lkref,lkcommit,lkconstraint,lkbad
lkname=[];lksource=[];lkversion=[];lkref=[];lkcommit=[];lkconstraint=[]
lkbad=false
locktext:=readjson(cwd()+"/kshana.lock")
pkgs:=jsub(locktext,"packages")
?pkgs==""{^false}
@n:jtopkeys(pkgs){
sub:=jsub(pkgs,n)
?sub==""||!validpkgname(n)||(jstr(sub,"ref")!=""&&!validref(jstr(sub,"ref")))||(jstr(sub,"commit")!=""&&!validcommit(jstr(sub,"commit")))||(jstr(sub,"version")!=""&&|svparts(jstr(sub,"version"))|==0){
lkbad=true
err("error: kshana.lock entry invalid hai: '"+n+"'")
^false
}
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
?!lkbad{err("error: kshana.lock nahi mila (--locked ke liye chahiye)")}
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
?!validpkgname(pkgname){
err("error: bad package name '"+pkgname+"'")
^1
}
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
?!validpkgname(name){
err("error: bad package name '"+name+"'")
^1
}
dest:=pkgdir()+"/"+name
?!isd(dest)&&!fx(dest){err("error: '"+name+"' installed nahi hai");^1}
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
# ---- v7.2 publish + dependency graph -------------------------------
$pkgpublish(registry:s,dryrun:b,source:s,push:b):i{
manifest:=readjson(cwd()+"/kshana.json")
?manifest==""{
err("error: ./kshana.json nahi mila (package dir se chalao)")
^1
}
name:=jstr(manifest,"name")
version:=jstr(manifest,"version")
?!validpkgname(name){
err("error: kshana.json name invalid hai: '"+name+"'")
^1
}
?|svparts(version)|==0{
err("error: kshana.json version semver nahi hai: '"+version+"'")
^1
}
entry:=jstr(manifest,"entry")
?entry!=""&&!validentrypath(entry){
err("error: kshana.json entry path unsafe hai: '"+entry+"'")
^1
}
cands:as:=[name+".ksh","main.ksh","lib.ksh","index.ksh"]
?entry!=""{cands=[entry]}
found:=false
@c:cands{?fx(cwd()+"/"+c){found:=true}}
?!found{
err("error: entry file nahi mili ("+jn(cands,", ")+")")
^1
}
?source==""{source:=gitout("git remote get-url origin 2>/dev/null")}
?source==""{
err("error: source maloom nahi (git remote origin set karo ya --source do)")
^1
}
?!validgiturl(source){
err("error: unsafe git url: "+source)
^1
}
plaintextwarn(source)
commit:=gitout("git rev-parse HEAD 2>/dev/null")
ref:="v"+version
desc:=jstr(manifest,"description")
?dryrun{
outv:="{\n  \""+jesc(name)+"\": {\n"
?desc!=""{outv+="    \"description\": \""+jesc(desc)+"\",\n"}
outv+="    \"source\": \""+jesc(source)+"\",\n"
outv+="    \"versions\": {\""+jesc(version)+"\": {\"commit\": \""+jesc(commit)+"\", \"ref\": \""+jesc(ref)+"\"}}\n  }\n}"
!outv
^0
}
?registry==""{registry:=env("KSHANA_REGISTRY")}
?registry==""{
err("error: registry do (--registry <dir|git-url> ya $KSHANA_REGISTRY)")
^1
}
regdir:=registry
tmp:=""
?suf(registry,".git")||pre(registry,"git@"){
?!validgiturl(registry){
err("error: unsafe git url: "+registry)
^1
}
plaintextwarn(registry)
tmp:=tmpdir()+"/kshana-registry-"+ts(pid())+"-"+csprnghex(8)
mkd(tmp)
rc:=shc("git clone -q -- "+shquote(registry)+" "+shquote(tmp+"/reg")+" 2>/dev/null")
?rc!=0{
err("error: registry clone fail hua")
sys("rm -rf "+shquote(tmp))
^1
}
regdir:=tmp+"/reg"
}:{
mkd(regdir)
}
?fx(regdir+"/index.json")&&apth(regdir+"/index.json")!=apth(regdir)+"/index.json"{
err("error: registry index.json symlink hai; publish roka")
?tmp!=""{sys("rm -rf "+shquote(tmp))}
^1
}
index:=readjson(regdir+"/index.json")
pkgs:=jsub(index,"packages")
?pkgs==""{pkgs="{}"}
existing:=jsub(pkgs,name)
versraw:=jsub(existing,"versions")
vernames:as:=[]
verinfo:ms:={}
?pre(versraw,"{"){
@v:jtopkeys(versraw){
vernames<<v
verinfo[v]:=jsub(versraw,v)
}
}:?pre(versraw,"["){
@v2:jarr(existing,"versions"){
vernames<<v2
verinfo[v2]="{\"ref\": \"v"+jesc(v2)+"\"}"
}
}
?mhas(verinfo,version){
oldcommit:=jstr(verinfo[version],"commit")
?oldcommit!=""&&oldcommit!=commit{
err("error: "+name+"@"+version+" pehle se published hai (alag commit); version badhao")
?tmp!=""{sys("rm -rf "+shquote(tmp))}
^1
}
}:{vernames<<version}
verinfo[version]="{\"commit\": \""+jesc(commit)+"\", \"ref\": \""+jesc(ref)+"\"}"
sort(vernames)
entryjson:="{"
?desc!=""{entryjson+="\"description\": \""+jesc(desc)+"\", "}
entryjson+="\"source\": \""+jesc(source)+"\", \"versions\": {"
@vi:0..|vernames|-1{
?vi>0{entryjson+=", "}
entryjson+="\""+jesc(vernames[vi])+"\": "+verinfo[vernames[vi]]
}
entryjson+="}}"
names:as:=[]
@n:jtopkeys(pkgs){?n!=name{names<<n}}
names<<name
sort(names)
outidx:="{\n  \"packages\": {"
@ni:0..|names|-1{
?ni>0{outidx+=","}
outidx+="\n    \""+jesc(names[ni])+"\": "
?names[ni]==name{outidx+=entryjson}:{outidx+=jsub(pkgs,names[ni])}
}
outidx+="\n  },\n  \"version\": 1\n}\n"
fw(regdir+"/index.json",outidx)
?isd(regdir+"/.git"){
shc("git -C "+shquote(regdir)+" add index.json")
rc2:=shc("git -C "+shquote(regdir)+" commit -q -m "+shquote("publish "+name+"@"+version)+" 2>/dev/null")
?rc2!=0{
st:=gitout("git -C "+shquote(regdir)+" status --porcelain")
?st!=""{
err("error: registry commit fail hua (git identity set hai?)")
?tmp!=""{sys("rm -rf "+shquote(tmp))}
^1
}
}
?tmp!=""||push{
rc3:=shc("git -C "+shquote(regdir)+" push -q 2>/dev/null")
?rc3!=0{
err("error: registry push fail hua")
?tmp!=""{sys("rm -rf "+shquote(tmp))}
^1
}
}
}
?tmp!=""{sys("rm -rf "+shquote(tmp))}
short:=commit
?|short|>12{short:=short[:12]}
?short==""{short:="-"}
!"published "+name+"@"+version+" -> "+registry+" (ref "+ref+", commit "+short+")"
^0
}
grfrom:as:=[]
grto:as:=[]
grconstraint:as:=[]
grseen:as:=[]
grprinted:as:=[]
$grversion(name:s):s{
lock:=jsub(readjson(cwd()+"/kshana.lock"),"packages")
?lock!=""&&jsub(lock,name)!=""{^jstr(jsub(lock,name),"version")}
v:=jstr(metajson(name),"version")
?v==""{v:=jstr(manifestof(pkgdir()+"/"+name),"version")}
^v
}
$grwalk(name:s,deps:s,path:as){
*grfrom,grto,grconstraint,grseen
?deps==""{^}
dnames:=jtopkeys(deps)
sort(dnames)
@dep:dnames{
parsespec(jstr(deps,dep))
grfrom<<name
grto<<dep
grconstraint<<psconstraint
?idx(path,dep)>=0||idx(grseen,dep)>=0{~~}
grseen<<dep
sub:=jsub(manifestof(pkgdir()+"/"+dep),"dependencies")
grwalk(dep,sub,path+[dep])
}
}
$grtree(deps:s,prefix:s,path:as){
*grprinted
?deps==""{^}
dnames:=jtopkeys(deps)
sort(dnames)
@i:0..|dnames|-1{
dep:=dnames[i]
last:=i==|dnames|-1
parsespec(jstr(deps,dep))
ver:=grversion(dep)
label:=dep
?ver!=""{label+="@" + ver}:{label+=" (not installed)"}
?psconstraint!=""{label+=" ["+psconstraint+"]"}
note:=""
?idx(path,dep)>=0{note:=" (cycle)"}:?idx(grprinted,dep)>=0{note:=" (*)"}
branch:="├── "
?last{branch:="└── "}
!prefix+branch+label+note
?note!=""{~~}
grprinted<<dep
sub:=jsub(manifestof(pkgdir()+"/"+dep),"dependencies")
ext:="│   "
?last{ext:="    "}
grtree(sub,prefix+ext,path+[dep])
}
}
$pkggraph(fmt:s):i{
*grfrom,grto,grconstraint,grseen,grprinted
grfrom=[];grto=[];grconstraint=[];grseen=[];grprinted=[]
manifest:=readjson(cwd()+"/kshana.json")
rootname:=jstr(manifest,"name")
?rootname==""{rootname:="(root)"}
rootver:=jstr(manifest,"version")
deps:=jsub(manifest,"dependencies")
?fmt=="json"{
grwalk(rootname,deps,[rootname])
nodes:as:=[]
@n:grto{?idx(nodes,n)<0{nodes<<n}}
sort(nodes)
outv:="{\n  \"edges\": ["
@e:0..|grfrom|-1{
?e>0{outv+=","}
outv+="\n    {\"constraint\": \""+jesc(grconstraint[e])+"\", \"from\": \""+jesc(grfrom[e])+"\", \"to\": \""+jesc(grto[e])+"\"}"
}
?|grfrom|>0{outv+="\n  "}
outv+="],\n  \"nodes\": ["
@ni:0..|nodes|-1{
?ni>0{outv+=","}
outv+="\n    {\"name\": \""+jesc(nodes[ni])+"\", \"version\": \""+jesc(grversion(nodes[ni]))+"\"}"
}
?|nodes|>0{outv+="\n  "}
outv+="],\n  \"root\": {\"name\": \""+jesc(rootname)+"\", \"version\": \""+jesc(rootver)+"\"}\n}"
!outv
^0
}
?fmt=="dot"{
grwalk(rootname,deps,[rootname])
!"digraph kshana {"
!"  \""+rootname+"\" [shape=box];"
@e:0..|grfrom|-1{
line:="  \""+grfrom[e]+"\" -> \""+grto[e]+"\""
?grconstraint[e]!=""{line+=" [label=\""+grconstraint[e]+"\"]"}
!line+";"
}
!"}"
^0
}
?rootver!=""{!rootname+"@"+rootver}:{!rootname}
grtree(deps,"",[rootname])
?|grprinted|>0{!"(*) upar dikhaya gaya hai"}
^0
}
# ---- v6.3 LSP server: `kshana lsp` (stdio JSON-RPC) -----------------------
# Diagnostics from the real parser+analyzer (imports expanded), hover
# (builtin docs + document symbols), completion (builtins/keywords/types/
# snippets/document symbols), document symbols, formatting (fmtlib).
# Full-document sync. Positions are byte offsets (canonical KSHANA is
# ASCII; multi-byte UTF-8 in strings/comments counts bytes, documented).
lspuri:as:=[]
lsptext:as:=[]
lspshutdown:b:=false
lsproot:s:=""
lspwuri:as:=[]
lspwtext:as:=[]
lspwstart:i:=0
lspwend:i:=0
lspsname:as:=[]
lspskind:ai:=[]
lspsline:ai:=[]
lspscol:ai:=[]
lspsdetail:as:=[]
lspkw:as:=["true","false","pi","tau","eu","i","f","s","b","v","ai","af","as","ab","ui"]
lspkwdoc:as:=["true — boolean literal","false — boolean literal","pi:f — 3.141592653589793","tau:f — 6.283185307179586","eu:f — 2.718281828459045 (Euler)","i — int type","f — float type","s — string type","b — bool type","v — void type","ai — array of int (recursive: aai, aaPoint, ...)","af — array of float","as — array of string","ab — array of bool","ui — future of int (fut/await); aui = array of futures","us — future of string (futs/awaits); aus = array of string futures"]
lspbname:as:=["abs","min","max","sqrt","pow","floor","ceil","sort","rev","sum","pop","sp","jn","rd","rdi","rdf","eof","ti","tf","ts","len","push","fr","fw","fa","fx","fe","up","lo","tr","has","rep","pre","suf","map","flt","red","idx","args","err","ord","chr","alp","dig","aln","spc","sys","pid","cwd","env","js","jget","jnum","jarr","jkeys","jesc","jobj","hget","hpost","hcode","now","today","date","clock","rnd","rndi","seed","rxm","rxf","rxr","sh","shc","ls","mkd","rm","cp","mv","isd","base","dir","ext","sin","cos","tan","asin","acos","atan","atan2","log","log10","exp","sinh","cosh","tanh","hypot","sgn","clamp","padl","padr","rpt","rvs","cap","ttl","cnt","fsz","fmtm","apth","home","tmpd","exe","slp","hgeth","hposth","hhead","sha256","md5","b64e","b64d","hex","unhex","uuid","thr","ex","spn","join","nproc","rln","tty","out","mhas","mdel","mkeys","mget","lnew","lock","unlock","ltry","chnew","chsend","chrecv","chsendt","chrecvt","chclose","ok","bad","trace","rdb","chnews","chsends","chrecvs","chsendts","chrecvts","hush","tcplisten","tcpaccept","tcpacceptt","tcpconnect","tcpsend","tcprecv","tcpclose","tcpport","tcperr","ulen","uat","ucode","uchr","uslice","uvalid","fut","await","awaitt","futdone","futall","futrace","futs","awaits","awaitts","futsall","futsrace","assert","assertm","hreq","tlslisten","tlsaccept","tlsacceptt","tlsconnect","tlsconnectv","tlssend","tlsrecv","tlsclose","tlsport","tlserr","sqlopen","sqlexec","sqlquery","sqlclose","sqlerr","sorted","sortcmp","jparse","jgeth","jfree","memmark","memreset","memstat","tlsset","tlsget","sha1","memcheck","tcpsendb","tcprecvb","tlssendb","tlsrecvb","zdef","zinf","zdefl","zinfl","tcprecvt","tlsrecvt","h2get","h2post","h2req","h2ver","h2last","tlslistenh2","tlsconnecth2","tlsconnecth2i","tlsalpn","csprng","csprnghex","csprngb64","udpconnect","udpbind","udpsendb","udpsendto","udprecvb","udpclose","udperr","tcprecvbt","tlsstart","tlsstarti","tlsrecvbt"]
lspbdoc:as:=["abs(x) — absolute value","min(a,b) — smaller value","max(a,b) — larger value","sqrt(x):f — square root","pow(a,b):f — a raised to b","floor(x):f — round down","ceil(x):f — round up","sort(a) — sort ai/af/as/ab in place (void); sorted(a) returns a copy","rev(a) — reverse array in place, returns a","sum(a) — sum of numeric array","pop(a) — remove and return last element","sp(s,sep):as — split string (sep \"\" = chars... note: empty sep does not split)","jn(a,sep):s — join string array","rd():s — read one stdin line (loads all stdin)","rdi():i — read int from stdin","rdf():f — read float from stdin","eof():b — stdin exhausted?","ti(x):i — to int","tf(x):f — to float","ts(x):s — to string","len(a):i — length (canonical: |a|)","push(a,v) — append (canonical: a<<v)","fr(path):s — read file, \"\"+fe() on error","fw(path,s):b — write file","fa(path,s):b — append to file","fx(path):b — file exists?","fe():s — last I/O error message, \"\" if ok","up(s):s — uppercase","lo(s):s — lowercase","tr(s):s — trim whitespace","has(s,sub):b — contains substring","rep(s,old,new):s — replace all","pre(s,p):b — starts with prefix","suf(s,p):b — ends with suffix","map(a,f) — apply $f to each element","flt(a,f) — keep elements where $f(x) is true","red(a,f,init) — fold/reduce","idx(a,v):i — index of v or -1 (also idx(as,s) substring search in strings via has)","args():as — command-line arguments after --","err(s) — print to stderr","ord(s[,i]):i — byte code at i","chr(n):s — one-char string from code","alp(c):b — is letter/underscore","dig(c):b — is digit","aln(c):b — is alphanumeric","spc(c):b — is whitespace","sys(cmd):i — run shell command, exit code","pid():i — process id","cwd():s — current directory","env(name):s — environment variable","js(s):b — is valid JSON?","jget(json,path):s — value at dotted path a.b.0.c","jnum(json,path):f — numeric value at path","jarr(json,path):as — array elements as strings","jkeys(json[,path]):as — object keys","jesc(s):s — JSON-escape string contents","jobj(keys:as,vals:as):s — build JSON object","hget(url):s — HTTP GET via curl","hpost(url,body):s — HTTP POST via curl","hcode(url):i — HTTP status code","now():i — unix time seconds","today():s — YYYY-MM-DD","date(fmt):s — strftime format","clock():f — monotonic seconds","rnd():f — random [0,1)","rndi(lo,hi):i — random int inclusive","seed(n) — seed RNG (deterministic)","rxm(s,pat):b — POSIX regex match","rxf(s,pat):s — first regex match or \"\"","rxr(s,pat,repl):s — regex replace (& = match)","sh(cmd):s — shell capture stdout","shc(cmd):i — shell exit code","ls(dir):as — sorted directory entries","mkd(path):b — mkdir -p","rm(path):b — remove file/empty dir","cp(src,dst):b — copy file","mv(src,dst):b — move/rename","isd(path):b — is directory?","base(path):s — basename","dir(path):s — dirname","ext(path):s — extension without dot","sin(x):f — sine (radians)","cos(x):f — cosine","tan(x):f — tangent","asin(x):f — arc sine","acos(x):f — arc cosine","atan(x):f — arc tangent","atan2(y,x):f — atan2","log(x):f — natural log","log10(x):f — log base 10","exp(x):f — e^x","sinh(x):f — hyperbolic sine","cosh(x):f — hyperbolic cosine","tanh(x):f — hyperbolic tangent","hypot(a,b):f — sqrt(a*a+b*b)","sgn(x):i — sign -1/0/1","clamp(x,lo,hi) — clamp to range","padl(s,n,c):s — left-pad to width n","padr(s,n,c):s — right-pad to width n","rpt(s,n):s — repeat string","rvs(s):s — reverse string","cap(s):s — capitalize","ttl(s):s — title case","cnt(s,sub):i — count occurrences","fsz(path):i — file size, -1 on error","fmtm(path):i — file mtime, -1 on error","apth(path):s — absolute/canonical path","home():s — home directory","tmpd():s — temp directory","exe():s — argv[0]","slp(ms) — sleep milliseconds","hgeth(url,headers:as):s — GET with headers","hposth(url,body,headers:as):s — POST with headers","hhead(url):s — HEAD response headers","sha256(s):s — hex digest","md5(s):s — hex digest","b64e(s):s — base64 encode","b64d(s):s — base64 decode","hex(s):s — hex encode","unhex(s):s — hex decode","uuid():s — random UUID v4","thr(msg) — throw, catch with ??{ }:{ }","ex():s — caught exception message","spn(f,arg):i — spawn thread running $f(i):i, returns handle","join(h):i — join thread, result","nproc():i — CPU count","rln():s — read one line interactively (fe()==\"eof\" at EOF)","tty():b — stdin is a terminal?","out(s) — print without newline, flushed","mhas(m,k):b — map has key","mdel(m,k):b — delete map key","mkeys(m):as — map keys","mget(m,k,default) — map value or default","lnew():i — new errorcheck mutex lock handle","lock(h) — acquire lock (R106 on misuse)","unlock(h) — release lock","ltry(h):b — try acquire, false if held","chnew(cap):i — new int channel (0=rendezvous)","chsend(ch,v) — send (blocks; R107 if closed)","chrecv(ch):i — receive (blocks)","chsendt(ch,v,ms):b — timed send","chrecvt(ch,ms):ai — timed receive [ok,value]","chclose(ch) — close channel","ok(v) — Result success value","bad(msg) — Result error value (needs expected r<T> type)","trace():s — last error stack trace / current stack","rdb(n):s — read exactly n bytes from stdin (fe()==\"eof\" if short)","chnews(cap):i — new string channel (0=rendezvous)","chsends(ch,s) — send string (blocks; R107 closed, R111 wrong kind)","chrecvs(ch):s — receive string (blocks)","chsendts(ch,s,ms):b — timed string send","chrecvts(ch,ms):as — timed string receive [\"1\",value]/[\"0\",\"\"]","hush(b):b — dry-run mode: suppress !/out/err, side-effect builtins no-op; returns previous","tcplisten(port):i — TCP listen socket fd, -1+tcperr() on error (port 0 = ephemeral)","tcpaccept(srv):i — accept one client (blocks), fd or -1","tcpacceptt(srv,ms):i — accept with timeout, -1 + tcperr()==\"timeout\"","tcpconnect(host,port):i — connect to host:port, fd or -1+tcperr()","tcpsend(fd,data):i — send all bytes, count or -1","tcprecv(fd,max):s — receive up to max bytes, \"\" on close/error","tcpclose(fd):b — close socket","tcpport(fd):i — bound local port (after tcplisten(0))","tcperr():s — last socket error, \"\" when ok","ulen(s):i — UTF-8 codepoint count (not bytes)","uat(s,i):s — codepoint string at index i (negative from end), \"\" out of range","ucode(s,i):i — codepoint value at index i, -1 out of range","uchr(cp):s — one-codepoint UTF-8 string, \"\" if invalid","uslice(s,lo,hi):s — codepoint slice [lo,hi), clamped","uvalid(s):b — strict UTF-8 validity","fut(f,arg):ui — start $f(i):i on a thread, future handle","await(f):i — join future, result (consumes it)","awaitt(f,ms):ai — timed await [1,value]/[0,0]","futdone(f):b — future finished? (peek, does not consume)","futall(fs:aui):ai — await all futures in order","futrace(fs:aui):i — await first future to finish","futs(f,arg):us — start $f(s):s on a thread, string future handle","awaits(f):s — join string future, result (consumes it)","awaitts(f,ms):as — timed await [\"1\",value]/[\"0\",\"\"]","futsall(fs:aus):as — await all string futures in order","futsrace(fs:aus):s — await first string future to finish","assert(cond):b — R112 error if false (catchable, test framework)","assertm(cond,msg):b — assert with message","hreq(method,url,body,headers:as):s — generic HTTP request via curl","tlslisten(port,cert,key):i — TLS server handle (PEM files), -1+tlserr()","tlsaccept(srv):i — accept TLS client (blocks), handle or -1","tlsacceptt(srv,ms):i — accept TLS client with timeout","tlsconnect(host,port):i — TLS connect (no cert verify), handle or -1","tlsconnectv(host,port):i — TLS connect with CA+hostname verify","tlssend(h,data):i — send over TLS, bytes or -1","tlsrecv(h,max):s — receive over TLS, \"\" on close/error","tlsclose(h):b — close TLS handle","tlsport(h):i — bound local port of TLS server","tlserr():s — last TLS error, \"\" when ok","sqlopen(path):i — open SQLite db (\":memory:\" ok), -1+sqlerr()","sqlexec(db,sql):b — execute SQL statement(s)","sqlquery(db,sql):as — rows, columns tab-joined","sqlclose(db):b — close SQLite db","sqlerr():s — last SQLite error, \"\" when ok","sorted(a):ai/af/as/ab — sorted copy, original unchanged","sortcmp(a,cmp) — in-place sort with $cmp(x,y):i, returns a","jparse(json):i — parse+validate once, handle or -1+fe()","jgeth(h,path):s — lookup in parsed JSON handle","jfree(h):b — release JSON handle","memmark():i — arena mark handle for scoped reset, -1 if table full","memreset(mark):i — free arena chunks after mark, freed bytes or -1 (no live pointers from after mark!)","memstat():s — arena stats JSON (allocs/live_bytes/chunks/peak_chunks/resets/freed_bytes)","tlsset(key,value):b — thread-local string slot (32 keys/thread)","tlsget(key):s — thread-local string slot, \"\" if unset","sha1(s):s — hex digest (websocket accept)","memcheck():s — arena debug JSON (KSHANA_MEM_DEBUG=1 canary+poison)","tcpsendb(fd,bytes:ai):i — send raw bytes 0-255 (NUL-safe)","tcprecvb(fd,max):ai — receive raw bytes 0-255, [] on close","tlssendb(h,bytes:ai):i — send raw bytes 0-255 over TLS (NUL-safe, wss)","tlsrecvb(h,max):ai — receive raw bytes 0-255 over TLS, [] on close","zdef(bytes:ai):ai — raw DEFLATE compress (zlib), [] + fe() on error","zinf(bytes:ai):ai — raw DEFLATE decompress (zlib), [] + fe() on error","zdefl(bytes:ai,sync:b):ai — DEFLATE; sync=true = Z_SYNC_FLUSH (websocket)","zinfl(bytes:ai,partial:b):ai — inflate; partial=true accepts sync-flushed stream","tcprecvt(fd,max,ms):s — receive with timeout, \"\" + tcperr()=\"timeout\"","tlsrecvt(handle,max,ms):s — TLS receive with timeout, \"\" + tlserr()=\"timeout\"","h2get(url):s — HTTP/2 GET via curl --http2; body only if HTTP/2 negotiated, else \"\" + fe() (h2last() tells actual version)","h2post(url,body):s — HTTP/2 JSON POST, strict like h2get","h2req(method,url,body,headers:as):s — generic HTTP/2 request, strict like h2get","h2ver(url):s — probe negotiated HTTP version \"2\"/\"1.1\"/\"1.0\", \"\" + fe() on failure","h2last():s — version of last h2* request on this thread, \"\" if none/failed","tlslistenh2(port,cert,key):i — TLS server with ALPN (h2 preferred, http/1.1 fallback), -1+tlserr()","tlsconnecth2(host,port):i — TLS connect offering ALPN h2/http1.1, CA+hostname verify","tlsconnecth2i(host,port):i — ALPN TLS connect WITHOUT cert verify (explicit insecure, self-signed dev only)","tlsalpn(h):s — negotiated ALPN protocol \"h2\"/\"http/1.1\", \"\" if none","csprng(n):ai — n OS secure random bytes 0-255 (getrandom/getentropy//dev/urandom/BCryptGenRandom/WASI random_get), [] + fe() on failure, never weak fallback; n 1..1048576; hush suppresses","csprnghex(n):s — n secure random bytes as 2n lowercase hex chars, \"\" + fe() on failure (see csprng)","csprngb64(n):s — n secure random bytes as standard base64 with padding, \"\" + fe() on failure (see csprng)","udpconnect(host,port):i — connected UDP socket fd, -1+udperr() on error","udpbind(port):i — bound UDP server socket fd (port 0 = ephemeral, tcpport reads it), -1+udperr()","udpsendb(fd,bytes:ai):i — send one datagram on a connected UDP socket, count or -1","udpsendto(fd,host,port,bytes:ai):i — send one datagram to host:port, count or -1","udprecvb(fd,max,ms):ai — receive one datagram, [] + udperr()=\"timeout\" on timeout (ms<0 blocks)","udpclose(fd):b — close UDP socket","udperr():s — last socket error (shared with tcperr), \"\" when ok","tcprecvbt(fd,max,ms):ai — receive raw bytes with timeout, [] + tcperr()=\"timeout\"","tlsstart(fd,host):i — STARTTLS upgrade of a connected TCP fd, CA+hostname verify, TLS handle or -1 (fd closed on failure)","tlsstarti(fd,host):i — STARTTLS upgrade WITHOUT cert verify (explicit insecure, self-signed dev only)","tlsrecvbt(handle,max,ms):ai — TLS receive raw bytes with timeout, [] + tlserr()=\"timeout\""]
lspsnip:as:=["$fn","?if","?else","@for","@each","~while","!print","^ret","%struct","%%iface","?=match","??try","&import","arr","maplit","result","method"]
lspsnipins:as:=["$${1:name}(${2:args}){\n\t$0\n}","?${1:cond}{\n\t$0\n}","?${1:cond}{$2}:{$0}","@${1:i}:${2:1}..${3:10}{\n\t$0\n}","@${1:x}:${2:arr}{\n\t!$1$0\n}","~${1:cond}{\n\t$0\n}","!$0","^$0","%${1:Name}{\n\t${2:field}:${3:i}\n}","%%${1:Name}{\n\t${2:method}():${3:i}\n}","?=${1:x}{\n\t${2:1}{!$3}:{$0}\n}","??{\n\t$1\n}:{!ex()$0}","&\"${1:mod}.ksh\"","${1:a}:${2:ai}:=[$0]","${1:m}:${2:mi}:={\"${3:k}\":$0}","${1:r}:${2:ri}:=ok($0)","$${1:Type}.${2:method}():${3:i}{\n\t^self.$0\n}"]
$lsp_send(body:s){
out("Content-Length: "+ts(|body|)+"\r\n\r\n"+body)
}
$lsp_reply(idraw:s,result:s){
lsp_send("{\"jsonrpc\":\"2.0\",\"id\":"+idraw+",\"result\":"+result+"}")
}
$lsp_notify(method:s,params:s){
lsp_send("{\"jsonrpc\":\"2.0\",\"method\":\""+method+"\",\"params\":"+params+"}")
}
$lsp_idraw(msg:s):s{
ix:=0
found:=-1
~ix+3<|msg|{
?msg[ix:ix+4]=="\"id\""{found:=ix;!!}
ix+=1
}
?found<0{^""}
p:=found+4
~p<|msg|&&has(" \t:",msg[p]){p+=1}
?p>=|msg|{^""}
?msg[p]=="\""{
q:=p+1
~q<|msg|{
?msg[q]=="\\"{q+=2;~~}
?msg[q]=="\""{^msg[p:q+1]}
q+=1
}
^msg[p:]
}
q:=p
~q<|msg|&&!has(",}] \t\n",msg[q]){q+=1}
^msg[p:q]
}
# LSP file-URI conversion (v8.39): one canonical form in both
# compilers. Path -> URI percent-encodes every byte except unreserved
# (A-Za-z0-9-._~), "/" and the Windows drive ":" (RFC 3986, UTF-8
# bytes, uppercase hex). URI -> path percent-decodes byte-wise;
# invalid "%" sequences stay literal. "file://localhost/..." is
# local; any other authority (UNC/remote) returns "" (unsupported).
# Mirror of bootstrap/compiler.py _lsp_uripath/_lsp_pathuri/
# _lsp_canon_uri -- keep byte-identical.
$lsp_isdrive(p:s):b{
^|p|>=2&&has("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",p[0])&&p[1]==":"
}
$lsp_uripath(uri:s):s{
?!pre(lo(uri),"file:"){^""}
p:=uri[5:]
?pre(p,"//"){
rest:=p[2:]
?pre(rest,"/"){p:=rest}:{
slash:=-1
@k:0..|rest|-1{?slash<0&&rest[k]=="/"{slash:=k}}
auth:=rest
?slash>=0{auth:=rest[0:slash]}
?lo(auth)!="localhost"{^""}
p:="/"
?slash>=0{p:=rest[slash:]}
}
}
r:=""
k:=0
~k<|p|{
?p[k]=="%"&&k+2<|p|{
h:=lo(p[k+1:k+3])
v:=0;okv:=true
@di:0..1{
d:=h[di]
?dig(d){v:=v*16+ti(d)}:?has("abcdef",d){v:=v*16+10+findch("abcdef",d)}:{okv:=false}
}
?okv{r+=chr(v);k+=3;~~}
}
r+=p[k];k+=1
}
?|r|>2&&r[0]=="/"&&lsp_isdrive(r[1:]){r:=r[1:]}
^r
}
$lsp_pathuri(path:s):s{
drive:=lsp_isdrive(path)
?drive{
np:=""
@k:0..|path|-1{?path[k]=="\\"{np+="/"}:{np+=path[k]}}
path:=normpath(np)
?|path|==2{path+="/"}:?path[2]!="/"{path:=path[0:2]+"/"+path[2:]}
}:?pre(path,"/"){path:=normpath(path)}:{path:=abspath(path)}
tab:="0123456789ABCDEF"
out:="file://"
?drive{out+="/"}
@k:0..|path|-1{
c:=ord(path,k)
ch:=path[k]
?has("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789/._-~",ch)||(drive&&k==1&&ch==":"){out+=ch}:{out+="%"+tab[c/16]+tab[c%16]}
}
^out
}
# Canonical form of a client file URI (lowercase hex, %7E, localhost
# authority, encoded drive colon all normalize), so an open document
# matches the workspace-scan URI for the same file. Non-file and
# remote-authority URIs pass through unchanged.
$lsp_canonuri(uri:s):s{
?!pre(lo(uri),"file:"){^uri}
p:=lsp_uripath(uri)
?p==""{^uri}
^lsp_pathuri(p)
}
$lsp_diag1(line:i,col:i,sev:i,msg:s,code:s):s{
l:=line-1;?l<0{l:=0}
c:=col-1;?c<0{c:=0}
^"{\"range\":{\"start\":{\"line\":"+ts(l)+",\"character\":"+ts(c)+"},\"end\":{\"line\":"+ts(l)+",\"character\":"+ts(c+1)+"}},\"severity\":"+ts(sev)+",\"code\":\""+jesc(code)+"\",\"source\":\"kshana\",\"message\":\""+jesc(msg)+"\"}"
}
$lsp_diags(uri:s,text:s):s{
*seenpaths,stackpaths,loaderr
root:=parseprog(text)
?pfailed{
# v8.4: publish every lex/parse error, not just the first
parts:as:=[]
?|lexerrmsg|>0{
@k:0..|lexerrmsg|-1{
ch:=classify(lexerrmsg[k])
msg:=lexerrmsg[k];?ch[1]!=""{msg+=" — hint: "+ch[1]}
parts<<lsp_diag1(lexerrline[k],lexerrcol[k],1,msg,ch[0])
}
}:?|perrmsgs|>0{
@k:0..|perrmsgs|-1{
ch:=classify(perrmsgs[k])
msg:=perrmsgs[k];?ch[1]!=""{msg+=" — hint: "+ch[1]}
parts<<lsp_diag1(perrlines[k],perrcols[k],1,msg,ch[0])
}
}:{
ch:=classify(perrmsg)
parts<<lsp_diag1(perrline,perrcol,1,perrmsg,ch[0])
}
^"["+jn(parts,",")+"]"
}
path:=lsp_uripath(uri)
?path!=""{
seenpaths:=[abspath(path)];stackpaths:=[abspath(path)];loaderr:=false
root:=expandimports(root,path)
?loaderr{
^"["+lsp_diag1(1,1,1,"import error (see server stderr); fix the & import path","E206")+"]"
}
}
?analyze(root){
r:="[";first:=true
@k:0..|warncode|-1{
?!first{r+=","}
first:=false
r+=lsp_diag1(warnline[k],warncol[k],2,warnmsg[k],warncode[k])
}
^r+"]"
}
?|aerrmsgs|>0{
parts:as:=[]
@k:0..|aerrmsgs|-1{
ch:=classify(aerrmsgs[k]);hint:=aerrhints[k];?hint==""{hint:=ch[1]}
msg:=aerrmsgs[k];?hint!=""{msg+=" — hint: "+hint}
parts<<lsp_diag1(aerrlines[k],aerrcols[k],1,msg,ch[0])
}
^"["+jn(parts,",")+"]"
}
ch:=classify(aerrmsg)
hint:=aerrhint;?hint==""{hint:=ch[1]}
msg:=aerrmsg;?hint!=""{msg+=" — hint: "+hint}
^"["+lsp_diag1(aerrline,aerrcol,1,msg,ch[0])+"]"
}
$lsp_publish(uri:s,text:s){
lsp_notify("textDocument/publishDiagnostics","{\"uri\":\""+jesc(uri)+"\",\"diagnostics\":"+lsp_diags(uri,text)+"}")
}
$lsp_setdoc(uri:s,text:s){
*lspuri,lsptext
ix:=idx(lspuri,uri)
?ix>=0{lsptext[ix]:=text}:{lspuri<<uri;lsptext<<text}
}
$lsp_getdoc(uri:s):s{
ix:=idx(lspuri,uri)
?ix>=0{^lsptext[ix]}
path:=lsp_uripath(uri)
?path!=""&&fx(path){^fr(path)}
^""
}
$lsp_isword(c:s):b{
^alp(c)||dig(c)||c=="."
}
$lsp_word(text:s,line:i,ch:i):s{
*lspwstart,lspwend
lines:=sp(text,"\n")
?line<0||line>=|lines|{^""}
ln:=lines[line]
?ch>|ln|{ch:=|ln|}
a:=ch
~a>0&&lsp_isword(ln[a-1]){a-=1}
b:=ch
~b<|ln|&&lsp_isword(ln[b]){b+=1}
~a<b&&ln[a]=="."{a+=1}
~b>a&&ln[b-1]=="."{b-=1}
lspwstart:=a;lspwend:=b
?b<=a{^""}
^ln[a:b]
}
$lsp_collect(text:s){
*lspsname,lspskind,lspsline,lspscol,lspsdetail
lspsname:=[];lspskind:=[];lspsline:=[];lspscol:=[];lspsdetail:=[]
root:=parseprog(text)
?pfailed{^}
c:=nkid[root]
~c!=-1{
k:=nk[c]
?k=="FuncDef"{
np:=ti(naux2[c])
detail:="$"+nv[c]+"("
start:=0;?has(nv[c],"."){start:=1}
@ix:start..np-1{
?ix>start{detail+=","}
p:=kidat(c,ix);detail+=nv[p]
?naux[p]!=""{detail+=":"+fmttype(naux[p])}
}
detail+=")"
?naux[c]!=""{detail+=":"+fmttype(naux[c])}
kind:=12;?has(nv[c],"."){kind:=6}
lspsname<<nv[c];lspskind<<kind;lspsline<<nl[c];lspscol<<nc[c];lspsdetail<<detail
}
?k=="StructDef"{
name:=nv[c];kind:=23;detail:="struct "+name
?pre(name,"%"){name:=name[1:];kind:=11;detail:="interface "+name}
fields:as:=[]
fc:=nkid[c]
~fc!=-1{
?pre(nv[fc],"+"){fields<<nv[fc]}:?has(naux[fc],">"){
sig:=sp(naux[fc],">")
fields<<nv[fc]+"("+sig[0]+"):"+fmttype(sig[1])
}:{fields<<nv[fc]+":"+fmttype(naux[fc])}
fc:=nnext[fc]
}
?|fields|>0{detail+=" { "+jn(fields,", ")+" }"}
lspsname<<name;lspskind<<kind;lspsline<<nl[c];lspscol<<nc[c];lspsdetail<<detail
}
?k=="Assign"&&idx(lspsname,nv[c])<0{
detail:="variable "+nv[c]
?naux2[c]!=""{detail+=":"+fmttype(naux2[c])}
lspsname<<nv[c];lspskind<<13;lspsline<<nl[c];lspscol<<nc[c];lspsdetail<<detail
}
c:=nnext[c]
}
}
$lsp_hoverjson(md:s):s{
^"{\"contents\":{\"kind\":\"markdown\",\"value\":\""+jesc(md)+"\"}}"
}
$lsp_hover(text:s,line:i,ch:i):s{
word:=lsp_word(text,line,ch)
?word==""{^"null"}
ix:=idx(lspbname,word)
?ix>=0{^lsp_hoverjson("```kshana\n"+lspbdoc[ix]+"\n```\n\nKSHANA builtin")}
ix:=idx(lspkw,word)
?ix>=0{^lsp_hoverjson("```kshana\n"+lspkwdoc[ix]+"\n```")}
lsp_collect(text)
@k:0..|lspsname|-1{
?lspsname[k]==word||suf(lspsname[k],"."+word){
^lsp_hoverjson("```kshana\n"+lspsdetail[k]+"\n```\n\ndefined at line "+ts(lspsline[k]))
}
}
^"null"
}
$lsp_completion(text:s):s{
items:as:=[]
@k:0..|lspbname|-1{
ins:=lspbname[k]+"()"
?bmax[k]>0{ins:=lspbname[k]+"($1)"}
items<<"{\"label\":\""+lspbname[k]+"\",\"kind\":3,\"detail\":\""+jesc(lspbdoc[k])+"\",\"documentation\":{\"kind\":\"markdown\",\"value\":\""+jesc(lspbdoc[k])+"\"},\"insertText\":\""+jesc(ins)+"\",\"insertTextFormat\":2}"
}
@k:0..|lspkw|-1{
kind:=14;?k>=5{kind:=25}
items<<"{\"label\":\""+lspkw[k]+"\",\"kind\":"+ts(kind)+",\"detail\":\""+jesc(lspkwdoc[k])+"\"}"
}
@k:0..|lspsnip|-1{
items<<"{\"label\":\""+jesc(lspsnip[k])+"\",\"kind\":15,\"detail\":\"KSHANA snippet\",\"insertText\":\""+jesc(lspsnipins[k])+"\",\"insertTextFormat\":2}"
}
lsp_collect(text)
@k:0..|lspsname|-1{
kind:=6
?lspskind[k]==12{kind:=3}:?lspskind[k]==6{kind:=2}:?lspskind[k]==23{kind:=22}:?lspskind[k]==11{kind:=8}
items<<"{\"label\":\""+jesc(lspsname[k])+"\",\"kind\":"+ts(kind)+",\"detail\":\""+jesc(lspsdetail[k])+"\"}"
}
^"["+jn(items,",")+"]"
}
$lsp_docsymbols(text:s):s{
lsp_collect(text)
nlines:=|sp(text,"\n")|
items:as:=[]
@k:0..|lspsname|-1{
sl:=lspsline[k]-1;?sl<0{sl:=0}
sc:=lspscol[k]-1;?sc<0{sc:=0}
el:=nlines-1
?k+1<|lspsname|{el:=lspsline[k+1]-2}
?el<sl{el:=sl}
items<<"{\"name\":\""+jesc(lspsname[k])+"\",\"detail\":\""+jesc(lspsdetail[k])+"\",\"kind\":"+ts(lspskind[k])+",\"range\":{\"start\":{\"line\":"+ts(sl)+",\"character\":"+ts(sc)+"},\"end\":{\"line\":"+ts(el)+",\"character\":0}},\"selectionRange\":{\"start\":{\"line\":"+ts(sl)+",\"character\":"+ts(sc)+"},\"end\":{\"line\":"+ts(sl)+",\"character\":"+ts(sc+|lspsname[k]|)+"}}}"

}
^"["+jn(items,",")+"]"
}
$lsp_offset(text:s,line:i,ch:i):i{
lines:=sp(text,"\n")
?line<0{line:=0}
?line>=|lines|{line:=|lines|-1}
?ch<0{ch:=0}
?ch>|lines[line]|{ch:=|lines[line]|}
off:=0;k:=0;~k<line{off+=|lines[k]|+1;k+=1}
^off+ch
}
$lsp_apply(text:s,body:s,k:i):s{
bpath:="params.contentChanges."+ts(k)
newtext:=jget(body,bpath+".text")
?jget(body,bpath+".range.start.line")==""{^newtext}
sl:=ti(jnum(body,bpath+".range.start.line"));sc:=ti(jnum(body,bpath+".range.start.character"))
el:=ti(jnum(body,bpath+".range.end.line"));ec:=ti(jnum(body,bpath+".range.end.character"))
start:=lsp_offset(text,sl,sc);endv:=lsp_offset(text,el,ec)
?endv<start{tmpv:=start;start:=endv;endv:=tmpv}
^text[0:start]+newtext+text[endv:]
}
$lsp_definition(uri:s,text:s,line:i,ch:i):s{
word:=lsp_word(text,line,ch)
?word==""{^"null"}
lsp_collect(text)
@k:0..|lspsname|-1{
?lspsname[k]==word||suf(lspsname[k],"."+word){
sl:=lspsline[k]-1;?sl<0{sl:=0}
sc:=lspscol[k]-1;?sc<0{sc:=0}
^"{\"uri\":\""+jesc(uri)+"\",\"range\":{\"start\":{\"line\":"+ts(sl)+",\"character\":"+ts(sc)+"},\"end\":{\"line\":"+ts(sl)+",\"character\":"+ts(sc+|lspsname[k]|)+" }}}"
}
}
^"null"
}
$lsp_wordtail(word:s):s{
last:=-1;k:=0
~k<|word|{?word[k]=="."{last:=k};k+=1}
?last>=0{^word[last+1:]}
^word
}
$lsp_occs(text:s,word:s):ai{
outv:ai:=[]
?word==""{^outv}
lines:=sp(text,"\n")
lno:=0
~lno<|lines|{
line:=lines[lno];i:=0;n:=|line|
~i<n{
c:=line[i]
?c=="#"{
i:=n
}:?c=="\""{
i+=1
~i<n&&line[i]!="\""{?line[i]=="\\"{i+=2}:{i+=1}}
i+=1
}:?(alp(c))||(dig(c))||(c=="_"){
j:=i
~j<n&&((alp(line[j]))||(dig(line[j]))||(line[j]=="_")){j+=1}
?line[i:j]==word{outv<<lno;outv<<i;outv<<j}
i:=j
}:{
i+=1
}
}
lno+=1
}
^outv
}
$lsp_rangejson(l:i,a:i,b:i):s{
^"{\"start\":{\"line\":"+ts(l)+",\"character\":"+ts(a)+"},\"end\":{\"line\":"+ts(l)+",\"character\":"+ts(b)+"}}"
}
$lsp_references(uri:s,text:s,line:i,ch:i):s{
word:=lsp_wordtail(lsp_word(text,line,ch))
occs:=lsp_occs(text,word)
items:as:=[]
k:=0
~k<|occs|{
items<<"{\"uri\":\""+jesc(uri)+"\",\"range\":"+lsp_rangejson(occs[k],occs[k+1],occs[k+2])+"}"
k+=3
}
^"["+jn(items,",")+"]"
}
$lsp_prepare_rename(text:s,line:i,ch:i):s{
word:=lsp_wordtail(lsp_word(text,line,ch))
?(word=="")||(idx(bname,word)>=0){^"null"}
occs:=lsp_occs(text,word)
k:=0
~k<|occs|{
?(occs[k]==line)&&(occs[k+1]<=ch)&&(ch<=occs[k+2]){^lsp_rangejson(occs[k],occs[k+1],occs[k+2])}
k+=3
}
^"null"
}
$lsp_rename(uri:s,text:s,line:i,ch:i,newname:s):s{
word:=lsp_wordtail(lsp_word(text,line,ch))
?(word=="")||(idx(bname,word)>=0){^"null"}
?newname==""{^"null"}
?!((alp(newname[0]))||(newname[0]=="_")){^"null"}
k:=0
~k<|newname|{
?!((aln(newname[k]))||(newname[k]=="_")){^"null"}
k+=1
}
?(idx(bname,newname)>=0)||a_isin(newname,"kaam wapas agar warna jabtak dohrao in bolo sach jhooth aur ya nahi roko jaari kadam if else while for return print and or not break continue fn ret exit true false"){^"null"}
occs:=lsp_occs(text,word)
?|occs|==0{^"null"}
items:as:=[]
k:=0
~k<|occs|{
items<<"{\"range\":"+lsp_rangejson(occs[k],occs[k+1],occs[k+2])+",\"newText\":\""+jesc(newname)+"\"}"
k+=3
}
^"{\"changes\":{\""+jesc(uri)+"\":["+jn(items,",")+"]}}"
}
$lsp_format(text:s):s{
root:=parseprog(text)
?pfailed{^"[]"}
formatted:=fmtprog(root)
?formatted==text{^"[]"}
lines:=sp(text,"\n")
el:=|lines|-1;ec:=|lines[el]|
^"[{\"range\":{\"start\":{\"line\":0,\"character\":0},\"end\":{\"line\":"+ts(el)+",\"character\":"+ts(ec)+"}},\"newText\":\""+jesc(formatted)+"\"}]"
}
# ---- workspace-wide symbols/references (v7.4) ----------------------
# Disk scan under the initialize root (cap 500 .ksh, .git/node_modules
# skipped); open documents override disk. URIs are percent-encoded
# file:// URIs (lsp_pathuri), so space/# /Hindi paths match the
# client's encoded URI for the same open document.
$lsp_ws_scan(dirpath:s){
*lspwuri,lspwtext
?|lspwuri|>=500{^}
@e:ls(dirpath){
full:=dirpath+"/"+e
?suf(dirpath,"/"){full:=dirpath+e}
?isd(full){
?e!=".git"&&e!="node_modules"{lsp_ws_scan(full)}
}:?suf(e,".ksh")&&|lspwuri|<500{
lspwuri<<lsp_pathuri(full)
lspwtext<<fr(full)
}
}
}
$lsp_ws_collect(){
*lspwuri,lspwtext
lspwuri:=[];lspwtext:=[]
?lsproot!=""&&isd(lsproot){lsp_ws_scan(lsproot)}
?|lspuri|>0{@k:0..|lspuri|-1{
ix:=idx(lspwuri,lspuri[k])
?ix>=0{lspwtext[ix]:=lsptext[k]}:{lspwuri<<lspuri[k];lspwtext<<lsptext[k]}
}}
}
$lsp_ws_symbols(query:s):s{
lsp_ws_collect()
q:=lo(query)
items:as:=[]
?|lspwuri|>0{@k:0..|lspwuri|-1{
lsp_collect(lspwtext[k])
?|lspsname|>0{@j:0..|lspsname|-1{
?q==""||has(lo(lspsname[j]),q){
sl:=lspsline[j]-1;?sl<0{sl:=0}
sc:=lspscol[j]-1;?sc<0{sc:=0}
items<<"{\"name\":\""+jesc(lspsname[j])+"\",\"kind\":"+ts(lspskind[j])+",\"location\":{\"uri\":\""+jesc(lspwuri[k])+"\",\"range\":"+lsp_rangejson(sl,sc,sc+|lspsname[j]|)+"},\"containerName\":\""+jesc(lspsdetail[j])+"\"}"
?|items|>=1000{^"["+jn(items,",")+"]"}
}
}
}}}
^"["+jn(items,",")+"]"
}
$lsp_ws_references(uri:s,text:s,line:i,ch:i):s{
word:=lsp_wordtail(lsp_word(text,line,ch))
lsp_ws_collect()
items:as:=[]
?|lspwuri|>0{@k:0..|lspwuri|-1{
occs:=lsp_occs(lspwtext[k],word)
j:=0
~j<|occs|{
items<<"{\"uri\":\""+jesc(lspwuri[k])+"\",\"range\":"+lsp_rangejson(occs[j],occs[j+1],occs[j+2])+"}"
j+=3
}
}}
^"["+jn(items,",")+"]"
}
$lsp_ws_rename(uri:s,text:s,line:i,ch:i,newname:s):s{
single:=lsp_rename(uri,text,line,ch,newname)
?single=="null"{^"null"}
word:=lsp_wordtail(lsp_word(text,line,ch))
lsp_ws_collect()
parts:as:=[]
?|lspwuri|>0{@k:0..|lspwuri|-1{
occs:=lsp_occs(lspwtext[k],word)
?|occs|>0{
items:as:=[]
j:=0
~j<|occs|{
items<<"{\"range\":"+lsp_rangejson(occs[j],occs[j+1],occs[j+2])+",\"newText\":\""+jesc(newname)+"\"}"
j+=3
}
parts<<"\""+jesc(lspwuri[k])+"\":["+jn(items,",")+"]"
}
}}
^"{\"changes\":{"+jn(parts,",")+"}}"
}
$lsp_ws_definition(uri:s,text:s,line:i,ch:i):s{
single:=lsp_definition(uri,text,line,ch)
?single!="null"{^single}
word:=lsp_word(text,line,ch)
?word==""{^"null"}
lsp_ws_collect()
?|lspwuri|>0{@k:0..|lspwuri|-1{
?lspwuri[k]!=uri{
lsp_collect(lspwtext[k])
?|lspsname|>0{@j:0..|lspsname|-1{
?lspsname[j]==word||suf(lspsname[j],"."+word){
sl:=lspsline[j]-1;?sl<0{sl:=0}
sc:=lspscol[j]-1;?sc<0{sc:=0}
^"{\"uri\":\""+jesc(lspwuri[k])+"\",\"range\":"+lsp_rangejson(sl,sc,sc+|lspsname[j]|)+"}"
}
}
}
}}}
^"null"
}
$runlsp():i{
*lspshutdown,lspuri,lsptext,lsproot
~true{
clen:=-1
~true{
hline:=rln()
?fe()=="eof"{^0}
?hline==""{!!}
?pre(lo(hline),"content-length:"){clen:=ti(tr(hline[15:]))}
}
?clen<0{^0}
body:=rdb(clen)
?fe()=="eof"&&|body|<clen{^0}
method:=jget(body,"method")
idraw:=lsp_idraw(body)
?method=="exit"{
?lspshutdown{^0}
^1
}
uri:=lsp_canonuri(jget(body,"params.textDocument.uri"))
?=method{
"initialize"{
lsproot:=lsp_uripath(jget(body,"params.rootUri"))
?lsproot==""{lsproot:=jget(body,"params.rootPath")}
?lsproot==""{lsproot:=lsp_uripath(jget(body,"params.workspaceFolders.0.uri"))}
lsp_reply(idraw,"{\"capabilities\":{\"positionEncoding\":\"utf-8\",\"textDocumentSync\":2,\"hoverProvider\":true,\"completionProvider\":{\"triggerCharacters\":[\".\",\"$\",\"%\",\"&\"]},\"documentSymbolProvider\":true,\"definitionProvider\":true,\"referencesProvider\":true,\"renameProvider\":{\"prepareProvider\":true},\"documentFormattingProvider\":true,\"workspaceSymbolProvider\":true},\"serverInfo\":{\"name\":\"kshana-lsp\",\"version\":\""+VERSION+"\"}}")
}
"shutdown"{
lspshutdown:=true
lsp_reply(idraw,"null")
}
"textDocument/didOpen"{
text:=jget(body,"params.textDocument.text")
lsp_setdoc(uri,text)
lsp_publish(uri,text)
}
"textDocument/didChange"{
text:=lsp_getdoc(uri)
k:=0
~jget(body,"params.contentChanges."+ts(k))!=""{
text:=lsp_apply(text,body,k)
k+=1
}
lsp_setdoc(uri,text)
lsp_publish(uri,text)
}
"textDocument/didSave"{
text:=jget(body,"params.text")
?text!=""{
lsp_setdoc(uri,text)
lsp_publish(uri,text)
}
}
"textDocument/didClose"{
ix:=idx(lspuri,uri)
?ix>=0{
lspuri:=lspuri[0:ix]+lspuri[ix+1:]
lsptext:=lsptext[0:ix]+lsptext[ix+1:]
}
lsp_notify("textDocument/publishDiagnostics","{\"uri\":\""+jesc(uri)+"\",\"diagnostics\":[]}")
}
"textDocument/hover"{
text:=lsp_getdoc(uri)
line:=ti(jnum(body,"params.position.line"))
ch:=ti(jnum(body,"params.position.character"))
lsp_reply(idraw,lsp_hover(text,line,ch))
}
"textDocument/completion"{
lsp_reply(idraw,lsp_completion(lsp_getdoc(uri)))
}
"textDocument/documentSymbol"{
lsp_reply(idraw,lsp_docsymbols(lsp_getdoc(uri)))
}
"textDocument/formatting"{
lsp_reply(idraw,lsp_format(lsp_getdoc(uri)))
}
"textDocument/definition"{
text:=lsp_getdoc(uri)
line:=ti(jnum(body,"params.position.line"))
ch:=ti(jnum(body,"params.position.character"))
lsp_reply(idraw,lsp_ws_definition(uri,text,line,ch))
}
"textDocument/references"{
text:=lsp_getdoc(uri)
line:=ti(jnum(body,"params.position.line"))
ch:=ti(jnum(body,"params.position.character"))
lsp_reply(idraw,lsp_ws_references(uri,text,line,ch))
}
"textDocument/prepareRename"{
text:=lsp_getdoc(uri)
line:=ti(jnum(body,"params.position.line"))
ch:=ti(jnum(body,"params.position.character"))
lsp_reply(idraw,lsp_prepare_rename(text,line,ch))
}
"textDocument/rename"{
text:=lsp_getdoc(uri)
line:=ti(jnum(body,"params.position.line"))
ch:=ti(jnum(body,"params.position.character"))
lsp_reply(idraw,lsp_ws_rename(uri,text,line,ch,jget(body,"params.newName")))
}
"workspace/symbol"{
lsp_reply(idraw,lsp_ws_symbols(jget(body,"params.query")))
}
:{
?idraw!=""&&!has(" initialized $/cancelRequest $/setTrace workspace/didChangeConfiguration workspace/didChangeWatchedFiles "," "+method+" "){
lsp_send("{\"jsonrpc\":\"2.0\",\"id\":"+idraw+",\"error\":{\"code\":-32601,\"message\":\"method not found: "+jesc(method)+"\"}}")
}
}
}
}
^0
}
# ---- test framework (v6.8): kshana test [file|dir] -------------------------
# Discovery: *_test.ksh / test_*.ksh recursively; each $test_*() runs in
# a try/catch (assert failures caught), PASS/FAIL per test + summary.
# A file with no $test_* functions runs as-is (top-level asserts).
$testnames(src:s):as{
names:as:=[]
@line:sp(src,"\n"){
t:=tr(line)
?pre(t,"$test_"){
nm:="";k:=1
~k<|t|&&(aln(t[k])||t[k]=="_"){nm+=t[k];k+=1}
?idx(names,nm)<0{names<<nm}
}
}
^names
}
$discovertests(path:s,outv:as){
@e:ls(path){
full:=path+"/"+e
?isd(full){
?e!=".git"{discovertests(full,outv)}
}:?(suf(e,"_test.ksh"))||(pre(e,"test_")&&suf(e,".ksh")){
outv<<full
}
}
}
$runtests(path:s,jsonout:b):i{
files:as:=[]
?isd(path){
discovertests(path,files)
sort(files)
}:?fx(path){
files<<path
}:{
err("error[E901]: file nahi mili: "+path)
^1
}
passed:=0;failed:=0
results:as:=[]
@f:files{
src:=fr(f)
names:=testnames(src)
plain:=|names|==0
wrapper:=src
?plain{
names:=[base(f)]
}:{
@nm:names{
wrapper+="\n??{"+nm+"();!\"PASS "+nm+"\"}:{!\"FAIL "+nm+": \"+ex()}"
}
wrapper+="\n"
}
tmp:=dirname(f)+"/.kshana-test-"+ts(pid())+".ksh"
fw(tmp,wrapper)
outf:=tmp+".out";errf:=tmp+".err"
selfexe:=exe()
?fx(abspath(selfexe)){selfexe:=abspath(selfexe)}
rc:=sys(shquote(selfexe)+" run "+shquote(tmp)+" >"+shquote(outf)+" 2>"+shquote(errf))
outv:=fr(outf);errv:=fr(errf)
rm(tmp);rm(outf);rm(errf)
passnames:as:=[]
failnames:as:=[]
faildetails:as:=[]
@line:sp(outv,"\n"){
?pre(line,"PASS "){passnames<<tr(line[5:])}
?pre(line,"FAIL "){
rest:=line[5:]
failnames<<tr(sp(rest,":")[0])
faildetails<<rest
}
}
@nm:names{
okv:=false;detail:=""
?plain{
okv:=rc==0
?!okv{detail:=tr(errv);?detail==""{detail:=tr(outv)}}
}:?idx(passnames,nm)>=0{
okv:=true
}:?idx(failnames,nm)>=0{
detail:=faildetails[idx(failnames,nm)]
}:{
detail:=nm+": no result (exit "+ts(rc)+") "+tr(errv)
}
?okv{passed+=1}:{failed+=1}
oktxt:="false";?okv{oktxt:="true"}
results<<"{\"file\":\""+jesc(f)+"\",\"test\":\""+jesc(nm)+"\",\"ok\":"+oktxt+",\"detail\":\""+jesc(detail)+"\"}"
?!jsonout{
?okv{!f+": PASS "+nm}:{!f+": FAIL "+nm+" -- "+detail}
}
}
}
?jsonout{
oktxt:="false";?(failed==0)&&(passed>0){oktxt:="true"}
!"{\"ok\":"+oktxt+",\"passed\":"+ts(passed)+",\"failed\":"+ts(failed)+",\"results\":["+jn(results,",")+"]}"
}:{
!"test: "+ts(passed)+" passed, "+ts(failed)+" failed"
}
?(failed==0)&&(passed>0){^0}
^1
}
$cleanuptemps(tmpbase:s,bin:s){
# v6.9 P0.2: build/run temp files hamesha saaf (cache alag hai)
@sfx:[".c","-rt.c","-user.c","-user.o",".gccerr",".out",".err"]{rm(tmpbase+sfx)}
?pre(bin,tmpbase){rm(bin)}
}

# --- first-run CLI (v8.53): help / doctor / did-you-mean ---
$cmdnames():as{^["run","build","check","fmt","migrate","repl","debug","test","prof","emit-c","lsp","install","update","list","remove","publish","graph","doctor","version","help"]}
$cmddescs():as{^["compile + run a .ksh file","compile to a native binary (-o name)","static verifier (syntax/type/canonical)","rewrite to canonical symbol form (-w in place)","migrate legacy syntax to canonical (--check/--write)","interactive REPL (:q quit)","interactive debugger (b/c/s/n/p/bt)","run *_test.ksh tests","profile per-function calls+ms","print generated C","language server (stdio JSON-RPC)","install a package (user/repo@^1.2.0, or manifest deps)","re-resolve installed packages","list installed packages","remove an installed package","publish to a registry (docs/REGISTRY.md)","dependency graph (--dot/--json)","check this installation (cc/curl/git/cache/stdlib)","print version","this help (help <command> for one command)"]}
$editdist(a:s,b:s):i{
row:ai:=[]
@j:0..|b|{row<<j}
@i:1..|a|{
prev:=row[0];row[0]:=i
@j:1..|b|{
old:=row[j]
cost:=1;?a[i-1]==b[j-1]{cost:=0}
row[j]:=min(min(row[j]+1,row[j-1]+1),prev+cost)
prev:=old
}
}
^row[|b|]
}
$cmdsuggest(cmd:s):s{
best:="";bestd:=3
@c:cmdnames(){
d:=editdist(cmd,c)
?pre(c,cmd)||pre(cmd,c){d:=1}
?d<bestd{bestd:=d;best:=c}
}
?bestd<=2{^best}
^""
}
$printhelp(topic:s):i{
names:=cmdnames();descs:=cmddescs()
?topic!=""{
ix:=idx(names,topic)
?ix<0{
sug:=cmdsuggest(topic)
err("unknown command: "+topic)
?sug!=""{err("  did you mean 'kshana "+sug+"'?")}
err("  run 'kshana --help' for all commands")
^2
}
!"kshana "+topic+" -- "+descs[ix]
?=topic{
"run"{!"  usage: kshana run file.ksh [-- program-args...]";!"  options: --json --fast --debug --break <line|fn> --no-cache --cc <cc>"}
"build"{!"  usage: kshana build file.ksh [-o name] [--keep-c] [--json]"}
"check"{!"  usage: kshana check [--canonical] [--strict] [--json-errors] file.ksh"}
"install"{!"  usage: kshana install [user/repo[@^1.2.0]] [--index <registry>] [--locked] [--save]";!"  no spec: install kshana.json manifest deps and write kshana.lock"}
"doctor"{!"  usage: kshana doctor [--json]";!"  checks version, C compiler, curl, git, cache dir, packages, stdlib search path"}
"test"{!"  usage: kshana test [file|dir] [--json]"}
:{!"  usage: kshana "+topic+" [file.ksh] [options]  (see docs/CHEATSHEET.md)"}
}
^0
}
!"KSHANA "+VERSION+" -- a programming language designed exclusively for AI coding agents"
!"usage: kshana <command> [file.ksh] [options] [-- program-args...]"
!""
!"commands:"
@k:0..|names|-1{
pad:="";~|names[k]|+|pad|<9{pad+=" "}
!"  "+names[k]+pad+descs[k]
}
!""
!"global options: --json-errors --canonical --strict --strict-canonical --debug --fast --prof --coverage --check-overflow --release --break <line|fn> --version"
!""
!"first run:"
!"  echo '!\"hello\",40+2' > hello.ksh"
!"  kshana run hello.ksh        # hello 42"
!"  kshana doctor               # is this installation healthy?"
!"  kshana check --canonical --json-errors hello.ksh"
^0
}
$whichcmd(name:s):s{
?has(name,"/")||(iswin()&&has(name,"\\")){?fx(name){^name};^""}
?iswin(){
lines:=sp(sh("where "+shquote(name)+" 2>NUL"),"\n")
?|lines|>0{^tr(lines[0])}
^""
}
^tr(sh("command -v "+shquote(name)+" 2>/dev/null"))
}
$doctor(jsonout:b):i{
cc:=defaultcc()
ccpath:="";ccver:=""
?cc!=""{ccpath:=whichcmd(cc)}
?ccpath!=""{ccver:=ccfingerprint(cc)}
curlpath:=whichcmd("curl");gitpath:=whichcmd("git")
cache:=cachedir()
cacheok:=false;cacheprobe:=cache
@up:0..8{
?!cacheok{
?isd(cacheprobe){cacheok:=sys("test -w "+shquote(cacheprobe)+" 2>/dev/null")==0}
cacheprobe:=dirname(cacheprobe)
}
}
rtcount:=0
?isd(cache){@n:ls(cache){?pre(n,"rt-")&&suf(n,".o")&&fsz(cache+"/"+n)>0{rtcount+=1}}}
sdir:=stdlibdir();scount:=0
?sdir!=""{@n:ls(sdir){?suf(n,".ksh"){scount+=1}}}
pcount:=0
?isd(pkgdir()){@n:ls(pkgdir()){?isd(pkgdir()+"/"+n){pcount+=1}}}
okv:=ccpath!=""&&cacheok
warns:as:=[]
?curlpath==""{warns<<"curl not found: hget/hpost/h2* HTTP builtins will fail (install curl)"}
?gitpath==""{warns<<"git not found: kshana install/publish of git packages will fail (install git)"}
?sdir==""{warns<<"stdlib not found: &\"stdlib/...\" imports will fail (reinstall with ./install.sh --prefix ~/.local or set KSHANA_STDLIB)"}
?jsonout{
ccoktxt:="false";?ccpath!=""{ccoktxt:="true"}
cacheoktxt:="false";?cacheok{cacheoktxt:="true"}
rtwarmtxt:="false";?rtcount>0{rtwarmtxt:="true"}
oktxt:="false";?okv{oktxt:="true"}
wparts:as:=[]
@w:warns{wparts<<"\""+jesc(w)+"\""}
!"{\"ok\":"+oktxt+",\"version\":\""+VERSION+"\",\"exe\":\""+jesc(exepath())+"\",\"platform\":\""+jesc(platformtag())+"\",\"cc\":{\"name\":\""+jesc(cc)+"\",\"path\":\""+jesc(ccpath)+"\",\"version\":\""+jesc(ccver)+"\",\"ok\":"+ccoktxt+"},\"curl\":\""+jesc(curlpath)+"\",\"git\":\""+jesc(gitpath)+"\",\"cache_dir\":\""+jesc(cache)+"\",\"cache_ok\":"+cacheoktxt+",\"runtime_cache_warm\":"+rtwarmtxt+",\"runtime_cache_objects\":"+ts(rtcount)+",\"packages_dir\":\""+jesc(pkgdir())+"\",\"packages\":"+ts(pcount)+",\"stdlib_dir\":\""+jesc(sdir)+"\",\"stdlib_modules\":"+ts(scount)+",\"home\":\""+jesc(home())+"\",\"tmp_dir\":\""+jesc(tmpdir())+"\",\"warnings\":["+jn(wparts,",")+"]}"
?okv{^0}
^1
}
!"kshana "+VERSION+" ("+platformtag()+")"
!"  exe:      "+exepath()
?ccpath!=""{!"  ok   cc:  "+ccpath+" ("+ccver+")"}:{!"  FAIL cc:  no C compiler found (cc/gcc/clang) -- install one, e.g. apt install gcc / pkg install clang / xcode-select --install; kshana compiles via C"}
?curlpath!=""{!"  ok   curl: "+curlpath}:{!"  warn curl: not found (hget/hpost/h2* need it)"}
?gitpath!=""{!"  ok   git:  "+gitpath}:{!"  warn git:  not found (package install/publish need it)"}
?cacheok{!"  ok   cache: "+cache}:{!"  FAIL cache: "+cache+" is not writable (set KSHANA_CACHE_DIR to a writable dir)"}
?rtcount>0{!"  runtime cache: warm ("+ts(rtcount)+" object(s); first build warms it in the background, v8.54)"}:{!"  runtime cache: cold (0 object(s); first build warms it in the background, v8.54)"}
!"  packages: "+pkgdir()+" ("+ts(pcount)+" installed)"
?sdir!=""{!"  ok   stdlib: "+sdir+" ("+ts(scount)+" modules)"}:{!"  warn stdlib: not found in search path (reinstall: ./install.sh --prefix ~/.local, or set KSHANA_STDLIB)"}
@w:warns{err("  warn: "+w)}
?okv{!"doctor: ok -- try: kshana run examples/agent.ksh";^0}
err("doctor: problems found (see FAIL lines above)")
^1
}
$main():i{
*clifile,jsonerr,cgdebug,cgfast,cgprof,cgcov,cgchkof,cgrel
a:=args()
progargs:as:=[]
cut:=idx(a,"--")
?cut>=0{
@k:cut+1..|a|-1{progargs<<a[k]}
a:=a[0:cut]
}
cmd:="";file:="";output:="";cc:="";badflag:="";extra:as:=[]
keepc:b:=false;nocache:b:=false;jsonout:b:=false;canonical:b:=false;strict:b:=false;writefmt:b:=false
strictcanon:b:=false;fmtexpand:b:=false;fmtindent:i:=-1;fmtmaxline:i:=-1;debug:b:=false;fast:b:=false;prof:b:=false;coverage:b:=false;chkof:b:=false;release:b:=false;force:b:=false;locked:b:=false;savepkg:b:=false;indexpath:s:=""
registry:s:="";pkgsource:s:="";dryrun:b:=false;pushreg:b:=false;dotgraph:b:=false;checkflag:b:=false
breaks:as:=[];dbginteractive:b:=false
k:=0
~k<|a|{
x:=a[k]
?=x{
"--version"{!"Kshana "+VERSION;^0}
"--json-errors"{jsonerr:=true}
"--canonical"{canonical:=true}
"--strict"{strict:=true}
"--strict-canonical"{strictcanon:=true}
"--fmt-expand"{fmtexpand:=true}
"--fmt-indent"{k+=1;?k<|a|{fmtindent:=ti(a[k])}}
"--fmt-max-line"{k+=1;?k<|a|{fmtmaxline:=ti(a[k])}}
"--debug"{debug:=true}
"--fast"{fast:=true}
"--prof"{prof:=true}
"--coverage"{coverage:=true}
"--check-overflow"{chkof:=true}
"--release"{release:=true;fast:=true}
"--break"{k+=1;?k<|a|{breaks<<a[k]}}
"--force"{force:=true}
"--locked"{locked:=true}
"--save"{savepkg:=true}
"--index"{k+=1;?k<|a|{indexpath:=a[k]}}
"--registry"{k+=1;?k<|a|{registry:=a[k]}}
"--source"{k+=1;?k<|a|{pkgsource:=a[k]}}
"--dry-run"{dryrun:=true}
"--push"{pushreg:=true}
"--dot"{dotgraph:=true}
"--check"{checkflag:=true}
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
?pre(x,"--fmt-indent="){fmtindent:=ti(x[13:])}:?pre(x,"--fmt-max-line="){fmtmaxline:=ti(x[15:])}:?pre(x,"--break="){breaks<<x[8:]}:?pre(x,"-o="){output:=x[3:]}:?pre(x,"--output="){output:=x[9:]}:?pre(x,"--cc="){cc:=x[5:]}:?pre(x,"--index="){indexpath:=x[8:]}:?pre(x,"-")&&x!="-"{?badflag==""{badflag:=x}}:?cmd==""{cmd:=x}:?file==""{file:=x}:{extra<<x}
}
}
k+=1
}
?badflag!=""{
err("unknown option: "+badflag)
err("  run 'kshana --help' for valid options")
^2
}
?cmd==""{
err("usage: kshana <command> [file.ksh] [options]")
err("  try: kshana --help   (all commands)   kshana doctor   (check installation)")
^2
}
?cmd=="help"{^printhelp(file)}
?idx(cmdnames(),cmd)<0{
err("unknown command: "+cmd)
sug:=cmdsuggest(cmd)
?sug!=""{err("  did you mean 'kshana "+sug+"'?")}
err("  run 'kshana --help' for all commands")
^2
}
?|extra|>0{
err("unexpected argument: "+extra[0]+" (one file/spec per command; program arguments go after --)")
err("  usage: kshana "+cmd+" [file.ksh] [options] [-- program-args...]")
^2
}
?cmd=="version"{!"Kshana "+VERSION;^0}
?cmd=="doctor"{
?file!=""{err("usage: kshana doctor [--json]");^2}
^doctor(jsonout)
}
?cmd=="repl"||cmd=="lsp"||cmd=="list"||cmd=="publish"||cmd=="graph"{
?file!=""{err("usage: kshana "+cmd+" (no file argument)");^2}
}
?cmd=="repl"{^runrepl()}
?cmd=="lsp"{^runlsp()}
?cmd=="debug"{cmd:="run";debug:=true;dbginteractive:=true}
?|breaks|>0{debug:=true;dbginteractive:=true}
?cmd=="test"{
?file==""{file:="."}
^runtests(file,jsonout)
}
?cmd=="prof"{cmd:="run";prof:=true}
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
?cmd=="publish"{
^pkgpublish(registry,dryrun,pkgsource,pushreg)
}
?cmd=="graph"{
fmt:="tree"
?jsonout{fmt:="json"}:?dotgraph{fmt:="dot"}
^pkggraph(fmt)
}
?file==""{
err("usage: kshana "+cmd+" file.ksh")
err("  example: kshana "+cmd+" hello.ksh")
^2
}
clifile:=file
?isd(file){
emiterror("directory hai, .ksh file chahiye: "+file,0,0,"E901","Pass a .ksh file, e.g. kshana run "+file+"/main.ksh -- or 'kshana test "+file+"' to run tests in a directory.")
^1
}
?!fx(file){
emiterror("file nahi mili: "+file,0,0,"E901","Check the path (relative to the current directory "+cwd()+"); create it first or run 'kshana --help'.")
^1
}
src:=readsource(file)
?srcerr!=""{
emiterror(srcerr,0,0,"","")
^1
}
?canonical||strictcanon{
?canonviolations(src,strictcanon)>0{^1}
}
root:=loadprog(file)
?loaderr{^1}
?!analyze(root){
emiterror(aerrmsg,aerrline,aerrcol,"",aerrhint)
^1
}
depwarn(src)
?strict&&(cmd=="build"||cmd=="run"||cmd=="check")&&|warncode|>0{
?jsonerr{
err("{\"ok\":false,\"error\":"+warnerrjson1(0)+",\"errors\":"+warnerrjson()+",\"warnings\":"+warnjson()+"}")
}:{
@w:0..|warncode|-1{
err(file+":"+ts(warnline[w])+":"+ts(warncol[w])+": warning["+warncode[w]+"]: "+warnmsg[w])
?warnhint[w]!=""{err("  hint: "+warnhint[w])}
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
?warnhint[w]!=""{err("  hint: "+warnhint[w])}
}
!file+": OK"
}
^0
}
?cmd=="fmt"{
root:=loadprog(file)
?loaderr{^1}
lexall(src)
formatted:=fmtprog(root)
# .kshana-fmt.json upward from file dir (v7.4); flags override
cfgexpand:=fmtexpand
cfgindent:=2
cfgmaxline:=0
cfgfinalnl:=true
cfgdir:=dirname(abspath(file))
cfgfound:=false
@up:0..31{
?!cfgfound{
cand:=cfgdir+"/.kshana-fmt.json"
?fx(cand){
cfgfound:=true
cfgtext:=fr(cand)
?js(cfgtext){
?jget(cfgtext,"expand")=="true"{cfgexpand:=true}
?jget(cfgtext,"indent")!=""{cfgindent:=ti(jnum(cfgtext,"indent"))}
?jget(cfgtext,"max_line")!=""{cfgmaxline:=ti(jnum(cfgtext,"max_line"))}
?jget(cfgtext,"final_newline")=="false"{cfgfinalnl:=false}
}
}
parent:=dirname(cfgdir)
?parent==cfgdir{cfgfound:=true}
cfgdir:=parent
}
}
?fmtindent>=0{cfgindent:=fmtindent}
?fmtmaxline>=0{cfgmaxline:=fmtmaxline}
formatted:=fmtapplycfg(formatted,cfgexpand,cfgmaxline,cfgindent,cfgfinalnl)
?writefmt{fw(file,formatted)}
?jsonout{
!"{\"ok\":true,\"file\":\""+jesc(file)+"\",\"formatted\":\""+jesc(formatted)+"\"}"
}:?!writefmt{
?|formatted|>0&&formatted[|formatted|-1]=="\n"{!formatted[0:|formatted|-1]}:{out(formatted)}
}
^0
}
?cmd=="migrate"{
nchanges:=migchanges(src)
root:=loadprog(file)
?loaderr{^1}
lexall(src)
migrated:=fmtprog(root)
changed:=migrated!=src
written:=false
?writefmt&&changed&&!checkflag{
fw(file+".bak",src)
fw(file,migrated)
written:=true
}
?jsonout{
chv:="false";?changed{chv:="true"}
wrv:="false";?written{wrv:="true"}
!"{\"ok\":true,\"file\":\""+jesc(file)+"\",\"changed\":"+chv+",\"changes\":"+ts(nchanges)+",\"written\":"+wrv+",\"migrated\":\""+jesc(migrated)+"\"}"
}:?checkflag{
?changed{!"migrate: "+ts(nchanges)+" change(s) chahiye"}:{!"migrate: "+file+" pehle se canonical hai"}
}:?written{
!"migrate: "+file+" canonical form mein likha ("+ts(nchanges)+" change(s), backup "+file+".bak)"
}:?writefmt{
!"migrate: "+file+" pehle se canonical hai"
}:{
err("migrate: "+ts(nchanges)+" change(s) (--write se file update karo)")
?|migrated|>0&&migrated[|migrated|-1]=="\n"{!migrated[0:|migrated|-1]}:{out(migrated)}
}
?checkflag&&changed{^1}
^0
}
cgdebug:=debug;cgfast:=fast;cgprof:=prof;cgcov:=coverage;cgchkof:=chkof;cgrel:=release
ccode:=gencode(root)
?cmd=="emit-c"{
!ccode[0:|ccode|-1]
^0
}
?cmd=="build"||cmd=="run"{
?cc==""{cc:=defaultcc()}
?cc==""||(!has(cc," ")&&whichcmd(cc)==""){
emiterror("C compiler nahi mila (cc/gcc/clang) -- kshana compiles via C",0,0,"E900","Install a C compiler (apt install gcc / pkg install clang / xcode-select --install), or set CC / pass --cc <compiler>. Run 'kshana doctor' to verify.")
^1
}
outv:=output
?outv==""{outv:=stripksh(file)}
?outv==file{outv:=file+".out"}
?exesuffix()!=""&&!suf(lo(outv),".exe"){outv+=exesuffix()}
tmpsep:="/";?iswin(){tmpsep:="\\"}
tmpbase:=tmpdir()+tmpsep+"kshana-"+ts(pid())+"-"+ts(now())
gccerr:=tmpbase+".gccerr"
flags:=" -O2 -fwrapv -std=c11 -Wall -Wextra -Wno-unused-variable -Wno-unused-but-set-variable -Wno-unused-function -Wno-parentheses-equality -fno-omit-frame-pointer -fno-optimize-sibling-calls "
fasttag:=""
?fast{
flags:=" -O2 -fwrapv -std=c11 -Wall -Wextra -Wno-unused-variable -Wno-unused-but-set-variable -Wno-unused-function -Wno-parentheses-equality "
fasttag:="|fast"
}
?release{
flags:=" -O3 -fwrapv -DKSHANA_UNCHECKED -std=c11 -Wall -Wextra -Wno-unused-variable -Wno-unused-but-set-variable -Wno-unused-function -Wno-parentheses-equality "
}
cacheon:b:=!nocache&&env("KSHANA_NO_CACHE")==""
cachebin:=""
bin:=outv
?cmd=="run"{bin:=tmpbase+"-prog"+exesuffix()}
hit:b:=false
ccfp:=""
flagkey:=jn(sorted(sp(tr(flags)," "))," ")
modetag:=""
?debug{modetag+="|debug"}
?fast{modetag+="|fast"}
?prof{modetag+="|prof"}
?coverage{modetag+="|cov"}
?chkof{modetag+="|chkof"}
?release{modetag+="|release"}
?cacheon{
ccfp:=ccfingerprint(cc)
mkd(cachedir())
?!iswin(){sys("chmod 700 "+shquote(cachedir())+" 2>/dev/null")}
cachebin:=cachedir()+"/bin-"+hashkey(ccode+"|"+cc+"|"+ccfp+"|"+flagkey+"|"+platformtag()+"|"+VERSION+modetag)+exesuffix()
?fx(cachebin)&&fsz(cachebin)>0{
hit:=true
?cmd=="build"{
cp(cachebin,outv)
?!iswin(){sys("chmod +x "+shquote(outv)+" 2>/dev/null")}
?keepc{fw(stripksh(outv)+".c",ccode)}
}:{bin:=cachebin}
}
}
?!hit{
?keepc&&cmd=="build"{fw(stripksh(outv)+".c",ccode)}
parts:=sp(ccode,"/* kshana:runtime-end */\n")
done:b:=false
rtobj:s:="";rt:s:="";usercode:s:=""
?cacheon&&|parts|>=2{
rt:=parts[0]
usercode:=jn(parts[1:],"/* kshana:runtime-end */\n")
rtobj:=cachedir()+"/rt-"+hashkey(rt+"|"+cc+"|"+ccfp+"|"+flagkey+"|"+platformtag())+".o"
}
rtwarm:b:=rtobj!=""&&fx(rtobj)&&fsz(rtobj)>0
?rtobj!=""&&(rtwarm||env("KSHANA_WARM_SYNC")!=""){
rc:=0
?!rtwarm{
fw(tmpbase+"-rt.c",runtimec(rt))
rc:=sys(cc+flags+"-c "+shquote(tmpbase+"-rt.c")+" -o "+shquote(cachedir()+"/rt-tmp-"+ts(pid())+".o")+" 2>"+shquote(gccerr))
?rc==0{mv(cachedir()+"/rt-tmp-"+ts(pid())+".o",rtobj)}
}
?rc==0{
fw(tmpbase+"-user.c",runtimeheader(rt)+usercode)
rc:=sys(cc+flags+"-c "+shquote(tmpbase+"-user.c")+" -o "+shquote(tmpbase+"-user.o")+" 2>"+shquote(gccerr))
?rc==0{rc:=sys(cc+" "+shquote(rtobj)+" "+shquote(tmpbase+"-user.o")+" -o "+shquote(bin)+" -lm -pthread"+winlibs()+" 2>"+shquote(gccerr))}
}
?rc!=0{
emiterror("C compiler ("+cc+") fail hua:\n"+tr(fr(gccerr)),0,0,"","")
cleanuptemps(tmpbase,bin)
^1
}
done:=true
}
?!done{
fw(tmpbase+".c",ccode)
rc2:=sys(cc+flags+shquote(tmpbase+".c")+" -o "+shquote(bin)+" -lm -pthread"+winlibs()+" 2>"+shquote(gccerr))
?rc2!=0{
emiterror("C compiler ("+cc+") fail hua:\n"+tr(fr(gccerr)),0,0,"","")
cleanuptemps(tmpbase,bin)
^1
}
?rtobj!=""{warmbg(cc,flags,rt,rtobj)}
}
?cacheon{
tmpbin:=cachedir()+"/bin-tmp-"+ts(pid())
cp(bin,tmpbin)
mv(tmpbin,cachebin)
}
}
?cmd=="build"{
cleanuptemps(tmpbase,bin)
?jsonout{!"{\"ok\":true,\"binary\":\""+jesc(outv)+"\"}"}:{!"binary taiyaar: "+outv}
^0
}
runcmd:=shquote(bin)
?dbginteractive{
runcmd="KSHANA_DBG=1 "+runcmd
?|breaks|>0{runcmd="KSHANA_BREAK="+shquote(jn(breaks,","))+" "+runcmd}
}
@p:progargs{runcmd+=" "+shquote(p)}
?jsonout{
outf:=tmpbase+".out";errf:=tmpbase+".err"
jcmd:=runcmd+" >"+shquote(outf)+" 2>"+shquote(errf)
?iswin()&&pre(jcmd,"\""){jcmd="call "+jcmd}
rc3:=sys(jcmd)
okv:="false";?rc3==0{okv:="true"}
!"{\"ok\":"+okv+",\"exit_code\":"+ts(rc3)+",\"stdout\":\""+jesc(fr(outf))+"\",\"stderr\":\""+jesc(fr(errf))+"\"}"
cleanuptemps(tmpbase,bin)
^rc3
}
?iswin()&&pre(runcmd,"\""){runcmd="call "+runcmd}
rc4:=sys(runcmd)
cleanuptemps(tmpbase,bin)
^rc4
}
err("unknown command: "+cmd)
err("  run 'kshana --help' for all commands")
^2
}
^^main()
