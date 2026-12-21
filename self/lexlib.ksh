# KSHANA self-hosting Stage 1: the lexer, written in KSHANA.
# Mirrors compiler.py Lexer token-for-token (kind, value, line, col).
# Usage: lexer file.ksh   (or pipe source on stdin)
# Output: KIND|value|line|col per line, value escaped (\, |, \n, \t, \r).
%Tok{kind:s,val:s,line:i,col:i}
toks:aTok:=[]
kwN:as:=["kaam","wapas","agar","warna","jabtak","dohrao","in","bolo","sach","jhooth","true","false","aur","ya","nahi","roko","jaari","kadam","if","else","while","for","return","print","and","or","not","break","continue","fn","ret","exit"]
kwK:as:=["KAAM","WAPAS","AGAR","WARNA","JABTAK","DOHRAO","IN","BOLO","SACH","JHOOTH","SACH","JHOOTH","AUR","YA","NAHI","ROKO","JAARI","KADAM","AGAR","WARNA","JABTAK","DOHRAO","WAPAS","BOLO","AUR","YA","NAHI","ROKO","JAARI","KAAM","WAPAS","EXIT"]
syT:as:=["ƒ","→","?","↻","⟳","∈","↗","∧","∨","¬","≤","≥","≠","≡","⊤","⊥","✕","↪","⇥","≔","←","…"]
syK:as:=["KAAM","ARROW","AGAR","DOHRAO","JABTAK","IN","KADAM","AUR","YA","NAHI","<=",">=","!=","==","SACH","JHOOTH","ROKO","JAARI","EXIT","=","=",".."]
tyT:as:=["ℤ","ℝ","𝕋","𝔹","∅"]
tyV:as:=["int","float","string","bool","void"]
failed:b:=false
failmsg:s:=""
failline:i:=0
failcol:i:=0
lexerrmsg:as:=[]
lexerrline:ai:=[]
lexerrcol:ai:=[]
lexquiet:b:=false
cmtline:ai:=[]
cmttext:as:=[]
sqline:ai:=[]
sqcol:ai:=[]
usline:ai:=[]
uscol:ai:=[]

$esc(s:s):s{^rep(rep(rep(rep(rep(s,"\\","\\\\"),"|","\\|"),"\n","\\n"),"\t","\\t"),"\r","\\r")}
$emit(k:s,v:s,ln:i,cl:i){*toks;toks<<Tok{k,v,ln,cl}}
$fail(msg:s,ln:i,cl:i){
*failed,failmsg,failline,failcol,lexerrmsg,lexerrline,lexerrcol
?failmsg==""{failmsg:=msg;failline:=ln;failcol:=cl}
dup:=false
@k:0..|lexerrmsg|-1{?lexerrline[k]==ln&&lexerrcol[k]==cl&&lexerrmsg[k]==msg{dup:=true}}
?!dup&&|lexerrmsg|<20{lexerrmsg<<msg;lexerrline<<ln;lexerrcol<<cl}
?!lexquiet{err("ERROR|"+msg+"|"+ts(ln)+"|"+ts(cl))}
failed:=true
}
$colof(line:s,idx:i):i{c:=1;@k:0..idx-1{b:=ord(line,k);?(b<128)||(b>=192){c+=1}}^c}
$charlen(line:s):i{^colof(line,|line|)-1}
$preat(line:s,i:i,pat:s):b{?i+|pat|>|line|{^false}^line[i:i+|pat|]==pat}
$expand(line:s):s{?!has(line,"\t"){^line};r:="";col:=0;@k:0..|line|-1{c:=line[k];?c=="\t"{n:=4-(col%4);m:=0;~m<n{r+=" ";m+=1};col+=n}:{r+=c;col+=1}}^r}
$strip(s:s):s{^tr(s)}
$kwkind(w:s):s{@k:0..|kwN|-1{?kwN[k]==w{^kwK[k]}}^"NAME"}

$lexline(line:s,ln:i){
i:=0;n:=|line|;previ:=0;clv:=1
~i<n&&!failed{
@pk:previ..i-1{b:=ord(line,pk);?(b<128)||(b>=192){clv+=1}}
previ:=i
c:=line[i];cl:=clv
?(c==" ")||(c=="\t"){i+=1;~~}
?(c=="#")||preat(line,i,"※")||preat(line,i,"//"){
*cmtline,cmttext
ctext:=tr(line[i:])
?pre(ctext,"//"){ctext:="#"+ctext[2:]}:?pre(ctext,"※"){ctext:="#"+ctext[1:]}
cmtline<<ln;cmttext<<ctext
^}
two:=line[i:i+2]
?two=="?="{emit("MATCH","?=",ln,cl);i+=2;~~}
?two=="??"{emit("TRY","??",ln,cl);i+=2;~~}
?(two=="!!")||(two=="~~")||(two=="^^"){
k:="ROKO";?two=="~~"{k:="JAARI"};?two=="^^"{k:="EXIT"}
emit(k,two,ln,cl);i+=2;~~}
?(c=="&")&&(i+1<n)&&((line[i+1]=="\"")||(line[i+1]=="'")){emit("IMPORT","&",ln,cl);i+=1;~~}
?(c=="$")||(c=="@")||(c=="~")||(c=="^"){
k:="KAAM";?c=="@"{k:="DOHRAO"};?c=="~"{k:="JABTAK"};?c=="^"{k:="WAPAS"}
emit(k,c,ln,cl);i+=1;~~}
hit:=false
?c=="?"{emit("AGAR","?",ln,cl);i+=1;~~}
?ord(line,i)>=128{
@kk:0..|syT|-1{?!hit&&preat(line,i,syT[kk]){emit(syK[kk],syT[kk],ln,cl);i+=|syT[kk]|;hit:=true}}
?hit{~~}
@kk:0..|tyT|-1{?!hit&&preat(line,i,tyT[kk]){emit("NAME",tyV[kk],ln,cl);i+=|tyT[kk]|;hit:=true}}
?hit{~~}
}
?alp(c){
j:=i;~j<n&&aln(line[j]){j+=1}
w:=line[i:j];emit(kwkind(w),w,ln,cl);i:=j;~~}
?dig(c){
j:=i;~j<n&&(dig(line[j])||(line[j]=="_")){j+=1}
isf:=false
?(j<n)&&(line[j]==".")&&(j+1<n)&&dig(line[j+1]){isf:=true;j+=1;~j<n&&(dig(line[j])||(line[j]=="_")){j+=1}}
?(j<n)&&((line[j]=="e")||(line[j]=="E")){
m:=j+1;?(m<n)&&((line[m]=="+")||(line[m]=="-")){m+=1}
?(m<n)&&dig(line[m]){isf:=true;j:=m;~j<n&&dig(line[j]){j+=1}}}
?has(line[i:j],"_"){*usline,uscol;usline<<ln;uscol<<cl}
txt:=rep(line[i:j],"_","")
?isf{
fv:=ts(tf(txt))
?fv=="inf"||fv=="-inf"||fv=="nan"{fail("float literal range se bahar hai: "+txt,ln,cl);^}
?!has(fv,".")&&!has(fv,"e")&&!has(fv,"E"){fv+=".0"}
emit("NUMBER",fv,ln,cl)}:{
digits:=txt;~|digits|>1&&pre(digits,"0"){digits=digits[1:]}
?|digits|>19||(|digits|==19&&digits>"9223372036854775807"){fail("int literal range se bahar hai (max 9223372036854775807): "+txt,ln,cl);^}
emit("NUMBER",ts(ti(txt)),ln,cl)}
i:=j;~~}
?(c=="\"")||(c=="'"){
?c=="'"{*sqline,sqcol;sqline<<ln;sqcol<<cl}
q:=c;j:=i+1;buf:="";closed:=false
~j<n&&!closed{
?(line[j]=="\\")&&(j+1<n){
e:=line[j+1]
?=e{"n"{buf+="\n"}"t"{buf+="\t"}"r"{buf+="\r"}"\\"{buf+="\\"}"\""{buf+="\""}"'" {buf+="'"}"0"{buf+=chr(0)}:{fail("unknown escape '\\"+e+"' string mein",ln,colof(line,j));^}}
j+=2
}:?line[j]==q{closed:=true;j+=1}:{buf+=line[j];j+=1}}
?!closed{fail("string band nahi hui (closing quote gayab hai)",ln,cl);^}
emit("STRING",buf,ln,cl);i:=j;~~}
ops:as:=["==","!=","<=",">=","&&","||","..","->","+=","-=","*=","/=","%=",":=",">>","<<","++","--","**"]
@kk:0..|ops|-1{?!hit&&(two==ops[kk]){
knd:=two;?two=="&&"{knd:="AUR"};?two=="||"{knd:="YA"};?two==":="{knd:="="};?two==">>"{knd:="BOLO"}
emit(knd,two,ln,cl);i+=2;hit:=true}}
?hit{~~}
?has("+-*/%=<>()!,:.{};[]|",c){emit(c,c,ln,cl);i+=1;~~}
fail("ye character samajh nahi aaya: '"+c+"'",ln,cl);^
}
}

$lexall(src:s):aTok{
*failed,failmsg,failline,failcol,toks,cmtline,cmttext,sqline,sqcol,usline,uscol,lexerrmsg,lexerrline,lexerrcol
failed:=false;failmsg:="";failline:=0;failcol:=0
lexerrmsg:=[];lexerrline:=[];lexerrcol:=[]
toks:=[]
cmtline:=[];cmttext:=[];sqline:=[];sqcol:=[];usline:=[];uscol:=[]
src:=rep(rep(src,"\r\n","\n"),"\r","\n")
lines:=sp(src,"\n")
?has(src,"{"){
@ln:1..|lines|{
raw:=lines[ln-1]
?strip(raw)!=""{
failed:=false
mark:=|toks|
lexline(expand(raw),ln)
?failed{toks:=toks[:mark]}:{emit("NEWLINE","\n",ln,charlen(raw)+1)}
}
}
failed:=|lexerrmsg|>0
emit("EOF","",|lines|,1)
}:{
stack:ai:=[0]
@ln:1..|lines|{
raw:=expand(lines[ln-1]);st:=strip(raw)
?pre(st,"#"){cmtline<<ln;cmttext<<st}
?(st!="")&&!pre(st,"#"){
ind:=0;~ind<|raw|&&raw[ind]==" "{ind+=1}
?ind>stack[|stack|-1]{stack<<ind;emit("INDENT",ts(ind),ln,1)}
?ind<stack[|stack|-1]{
~|stack|>0&&ind<stack[|stack|-1]{pop(stack);emit("DEDENT",ts(ind),ln,1)}
?(|stack|==0)||(stack[|stack|-1]!=ind){
fail("indent galat hai: ye level pehle kisi block se match nahi karta",ln,ind+1)
?ind>0{stack:=[0,ind]}:{stack:=[0]}
failed:=false
}
}
mark:=|toks|
lexline(raw,ln)
?failed{toks:=toks[:mark];failed:=false}:{emit("NEWLINE","\n",ln,charlen(raw)+1)}
}
}
~|stack|>1{pop(stack);emit("DEDENT","0",|lines|,1)}
failed:=|lexerrmsg|>0
emit("EOF","",|lines|,1)
}
^toks
}
