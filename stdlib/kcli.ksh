# kcli.ksh — CLI argument parsing in pure KSHANA (v8.7.0).
# Import:  &"stdlib/kcli.ksh"         (path relative to your file)
# Parses args() (or any as) into flags, options and positionals.
# Grammar:
#   --name value | --name=value   option (kcget)
#   --flag                        boolean flag (kchas)
#   -abc                          short flags a,b,c (kchas "a")
#   -o value | -o=value | -o123   short option (kcget "o")
#   --                            everything after is positional
#   anything else                 positional (kcpos)
# Unknown options are still collected; kcknown() lets the caller
# reject typos. Repeated options: last value wins, kcall() keeps
# every value in order.
# API:
#   kcparse(argv:as)          parse (call once; state is global)
#   kchas(name:s):b           --flag or -f present?
#   kcget(name:s,def:s):s     option value or def
#   kcall(name:s):as          all values for an option, in order
#   kcpos():as                positional arguments
#   kcknown(names:as):as      unknown option/flag names (for errors)
#   kchelp(prog:s,lines:as):s usage text from "name  description" lines
kcopts:ms:={}
kcflags:mi:={}
kcvals:mas:={}
kcpositionals:as:=[]
$kcset(name:s,val:s){
*kcopts
*kcvals
kcopts[name]:=val
?mhas(kcvals,name){kcvals[name]<<val}:{kcvals[name]:=[val]}
}
$kcparse(argv:as){
*kcopts
*kcflags
*kcvals
*kcpositionals
kcopts:={}
kcflags:={}
kcvals:={}
kcpositionals:=[]
i:=0
onlypos:=false
~i<|argv|{
a:=argv[i]
?onlypos{kcpositionals<<a;i+=1;~~}
?a=="--"{onlypos:=true;i+=1;~~}
?|a|>2&&a[:2]=="--"{
body:=a[2:]
eq:=-1
@k:0..|body|-1{?body[k]=="="&&eq<0{eq:=k}}
?eq>=0{
kcset(body[:eq],body[eq+1:])
i+=1
}:{
# --name value when next exists and is not another option,
# else boolean flag. A value starting with "-" needs = form.
?i+1<|argv|&&!(|argv[i+1]|>1&&argv[i+1][0]=="-"){
kcset(body,argv[i+1])
i+=2
}:{
kcflags[body]:=1
i+=1
}
}
~~
}
?|a|>1&&a[0]=="-"&&a!="-"{
# short cluster: -abc flags, last may take attached/next value
j:=1
~j<|a|{
c:=a[j]
?j+1<|a|{
# attached value form only when the rest is not all letters
rest:=a[j+1:]
allalpha:=true
@k:0..|rest|-1{?!alp(rest[k]){allalpha:=false}}
?rest[0]=="="{
kcset(c,rest[1:])
j:=|a|
}:?allalpha{
kcflags[c]:=1
j+=1
}:{
kcset(c,rest)
j:=|a|
}
}:{
# last short: value from next arg if present and not option
?i+1<|argv|&&!(|argv[i+1]|>1&&argv[i+1][0]=="-"){
kcset(c,argv[i+1])
i+=1
}:{
kcflags[c]:=1
}
j+=1
}
}
i+=1
~~
}
kcpositionals<<a
i+=1
}
}
$kchas(name:s):b{^mhas(kcflags,name)||mhas(kcopts,name)}
$kcget(name:s,def:s):s{^mget(kcopts,name,def)}
$kcall(name:s):as{?mhas(kcvals,name){^kcvals[name]}^[]}
$kcpos():as{^kcpositionals}
$kcknown(names:as):as{
bad:as:=[]
@k:mkeys(kcopts){?idx(names,k)<0{bad<<k}}
@k:mkeys(kcflags){?idx(names,k)<0&&idx(bad,k)<0{bad<<k}}
sort(bad)
^bad
}
$kchelp(prog:s,lines:as):s{
out:="Usage: "+prog+" [options] [args]\n"
@l:lines{out+="  "+l+"\n"}
^out
}
