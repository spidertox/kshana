# KSHANA self-hosting Stage 1b: expression parser in KSHANA.
# Mirrors compiler.py Parser.parse_expr precedence; prints S-expression.
# Usage: expr "1+2*3"   (or pipe one expression on stdin)
&"lexlib.ksh"
ptoks:aTok:=[]
ppos:i:=0
$cur():Tok{^ptoks[min(ppos,|ptoks|-1)]}
$peekk():s{^cur().kind}
$adv():Tok{*ppos;t:=cur();?ppos<|ptoks|-1{ppos+=1};^t}
$expect(k:s){?peekk()!=k{*failed;failed:=true;err("ERROR|expected "+k+" got "+peekk())};adv()}
$parseexpr():s{^parseor()}
$parseor():s{l:=parseand();~peekk()=="YA"{adv();r:=parseand();l:="(bin || "+l+" "+r+")"};^l}
$parseand():s{l:=parseeq();~peekk()=="AUR"{adv();r:=parseeq();l:="(bin && "+l+" "+r+")"};^l}
$parseeq():s{l:=parsecmp();~(peekk()=="==")||(peekk()=="!="){op:=adv().kind;r:=parsecmp();l:="(bin "+op+" "+l+" "+r+")"};^l}
$parsecmp():s{l:=parseadd();~(peekk()=="<")||(peekk()=="<=")||(peekk()==">")||(peekk()==">="){op:=adv().kind;r:=parseadd();l:="(bin "+op+" "+l+" "+r+")"};^l}
$parseadd():s{l:=parsemul();~(peekk()=="+")||(peekk()=="-"){op:=adv().kind;r:=parsemul();l:="(bin "+op+" "+l+" "+r+")"};^l}
$parsemul():s{l:=parseunary();~(peekk()=="*")||(peekk()=="/")||(peekk()=="%"){op:=adv().kind;r:=parseunary();l:="(bin "+op+" "+l+" "+r+")"};^l}
$parseunary():s{
?(peekk()=="-")||(peekk()=="NAHI")||(peekk()=="!"){
op:="!";?peekk()=="-"{op:="-"}
adv();^"(un "+op+" "+parseunary()+")"
}
^parseatom()
}
$argslist(close:s):s{
r:=""
?peekk()!=close{
r:=parseexpr()
~peekk()==","{adv();?peekk()==close{!!};r+=" "+parseexpr()}
}
expect(close);^r
}
$postfix(e:s):s{
~true{
?(peekk()==".")&&(ptoks[min(ppos+1,|ptoks|-1)].kind=="NAME"){
adv();f:=adv();e:="(field "+e+" "+f.val+")";~~}
?peekk()!="["{^e}
adv();lob:="_";hib:="_";isslice:=false
?peekk()!=":"{lob:=parseexpr()}
?peekk()==":"{isslice:=true;adv();?peekk()!="]"{hib:=parseexpr()}}
expect("]")
?isslice{e:="(slice "+e+" "+lob+" "+hib+")"}:{e:="(idx "+e+" "+lob+")"}
}
^e
}
$parseatom():s{
t:=cur()
?t.kind=="NUMBER"{adv();^postfix("(num "+t.val+")")}
?t.kind=="STRING"{adv();^postfix("(str "+esc(t.val)+")")}
?(t.kind=="SACH")||(t.kind=="JHOOTH"){adv();v:="false";?t.kind=="SACH"{v:="true"};^postfix("(bool "+v+")")}
?t.kind=="("{adv();e:=parseexpr();expect(")");^postfix(e)}
?t.kind=="["{adv();^postfix("(arr"+argslist2()+")")}
?t.kind=="|"{adv();e:=parseexpr();expect("|");^postfix("(len "+e+")")}
?t.kind=="NAME"{
adv()
code:=ord(t.val,0)
?(code>=65)&&(code<=90)&&(peekk()=="{"){
adv();vals:=argslist("}");r:="(struct "+t.val;?vals!=""{r+=" "+vals};^postfix(r+")")}
?peekk()=="("{
adv();vals:=argslist(")");r:="(call "+t.val;?vals!=""{r+=" "+vals};^postfix(r+")")}
^postfix("(name "+t.val+")")
}
*failed;failed:=true;err("ERROR|expression expected, got "+t.kind);adv();^"(err)"
}
$argslist2():s{
r:=""
?peekk()!="]"{
r:=" "+parseexpr()
~peekk()==","{adv();?peekk()=="]"{!!};r+=" "+parseexpr()}
}
expect("]");^r
}
a:=args();src:=""
?|a|>=1{src:=jn(a," ")}:{src:=rd()}
all:=lexall(src)
?failed{^^1}
@tt:all{?(tt.kind!="NEWLINE")&&(tt.kind!="INDENT")&&(tt.kind!="DEDENT"){ptoks<<tt}}
result:=parseexpr()
?failed{^^1}
?peekk()!="EOF"{err("ERROR|trailing tokens: "+peekk());^^1}
!result
