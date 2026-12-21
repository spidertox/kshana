# kexpr.ksh — safe arithmetic evaluator in pure KSHANA (v8.31.0).
# Import:  &"stdlib/kexpr.ksh"        (path relative to your file)
# Recursive descent, no eval: numbers, + - * / % ** (right assoc),
# parentheses, unary minus, variables from map, functions
# sqrt/abs/floor/ceil/min/max (min/max take 2 args).
# Errors throw (catchable): bad token, unknown var/fn, div by 0.
# API:
#   kxeval(expr:s,vars:mf):f
#   kxvalid(expr:s):b    parse-only check with dummy vars? No:
#                        evaluates with empty vars; unknown var
#                        makes it false. Use kxeval for real work.
kx_src:s:=""
kx_pos:ai:=[0]
kx_vars:mf:={}
$kxskip(){
~kx_pos[0]<|kx_src|&&kx_src[kx_pos[0]]==" "{
kx_pos[0]+=1
}
}
$kxpeek():s{
kxskip()
?kx_pos[0]>=|kx_src|{^""}
^kx_src[kx_pos[0]]
}
$kxexpr():f{
v:=kxterm()
~true{
c:=kxpeek()
?c=="+"{
kx_pos[0]+=1
v+=kxterm()
}:?c=="-"{
kx_pos[0]+=1
v-=kxterm()
}:{
^v
}
}
}
$kxterm():f{
v:=kxpower()
~true{
c:=kxpeek()
?c=="*"{
# not ** (handled in power)
?kx_pos[0]+1<|kx_src|&&kx_src[kx_pos[0]+1]=="*"{
^v
}
kx_pos[0]+=1
v*=kxpower()
}:?c=="/"{
kx_pos[0]+=1
d:=kxpower()
?d==0.0{thr("kexpr: division by zero")}
v/=d
}:?c=="%"{
kx_pos[0]+=1
d:=kxpower()
?d==0.0{thr("kexpr: modulo by zero")}
v:=v-d*floor(v/d)
}:{
^v
}
}
}
$kxpower():f{
base:=kxunary()
?kxpeek()=="*"&&kx_pos[0]+1<|kx_src|&&kx_src[kx_pos[0]+1]=="*"{
kx_pos[0]+=2
^pow(base,kxpower())
}
^base
}
$kxunary():f{
?kxpeek()=="-"{
kx_pos[0]+=1
^-kxunary()
}
?kxpeek()=="+"{
kx_pos[0]+=1
^kxunary()
}
^kxatom()
}
$kxatom():f{
c:=kxpeek()
?c==""{thr("kexpr: unexpected end")}
?c=="("{
kx_pos[0]+=1
v:=kxexpr()
?kxpeek()!=")"{thr("kexpr: expected )")}
kx_pos[0]+=1
^v
}
?dig(c)||c=="."{
start:=kx_pos[0]
~kx_pos[0]<|kx_src|&&(dig(kx_src[kx_pos[0]])||kx_src[kx_pos[0]]=="."){
kx_pos[0]+=1
}
^tf(kx_src[start:kx_pos[0]])
}
?alp(c)||c=="_"{
start:=kx_pos[0]
~kx_pos[0]<|kx_src|&&(aln(kx_src[kx_pos[0]])||kx_src[kx_pos[0]]=="_"){
kx_pos[0]+=1
}
name:=kx_src[start:kx_pos[0]]
?kxpeek()=="("{
kx_pos[0]+=1
arg:=kxexpr()
arg2:=0.0
has2:=false
?kxpeek()==","{
kx_pos[0]+=1
arg2:=kxexpr()
has2:=true
}
?kxpeek()!=")"{thr("kexpr: expected ) in call")}
kx_pos[0]+=1
?name=="sqrt"{^sqrt(arg)}
?name=="abs"{^abs(arg)}
?name=="floor"{^floor(arg)}
?name=="ceil"{^ceil(arg)}
?name=="min"&&has2{^min(arg,arg2)}
?name=="max"&&has2{^max(arg,arg2)}
thr("kexpr: unknown function "+name)
}
?mhas(kx_vars,name){^kx_vars[name]}
thr("kexpr: unknown variable "+name)
}
thr("kexpr: unexpected character "+c)
^0.0
}
$kxeval(expr:s,vars:mf):f{
*kx_src
*kx_vars
kx_src:=expr
kx_vars:=vars
kx_pos[0]:=0
v:=kxexpr()
kxskip()
?kx_pos[0]<|kx_src|{
thr("kexpr: trailing characters at "+ts(kx_pos[0]))
}
^v
}
