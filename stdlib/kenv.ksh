# kenv.ksh — .env parsing + typed config in pure KSHANA (v8.10.0).
# Import:  &"stdlib/kenv.ksh"         (path relative to your file)
# Grammar: KEY=value lines, # comments, blank lines, optional
# "export " prefix, single/double-quoted values (double quotes
# process \n \t \\ \" escapes), inline # comment after unquoted
# value when preceded by space. Later keys override earlier.
# API:
#   keparse(text:s):ms     parse .env text to map
#   keread(path:s):ms      read+parse file ({} + fe() if missing)
#   keget(m,key,def):s     map value, else env(key), else def
#   keint(m,key,def):i     typed int (def on missing/bad)
#   kebool(m,key,def):b    true/1/yes/on, false/0/no/off
#   kerequire(m,keys):as   missing keys (map+env), for startup checks
$keunquote(v:s):s{
?|v|>=2&&v[0]=="\""&&v[|v|-1]=="\""{
inner:=v[1:|v|-1]
out:=""
i:=0
~i<|inner|{
?inner[i]=="\\"&&i+1<|inner|{
n:=inner[i+1]
?n=="n"{out+="\n"}:?n=="t"{out+="\t"}:?n=="r"{out+="\r"}:{out+=n}
i+=2
}:{
out+=inner[i]
i+=1
}
}
^out
}
?|v|>=2&&v[0]=="'"&&v[|v|-1]=="'"{
^v[1:|v|-1]
}
# unquoted: strip inline comment " #..."
i:=0
~i+1<|v|{
?v[i]==" "&&v[i+1]=="#"{
^tr(v[:i])
}
i+=1
}
^tr(v)
}
$keparse(text:s):ms{
m:ms:={}
@line:sp(text,"\n"){
t:=tr(line)
?|t|==0{~~}
?t[0]=="#"{~~}
?pre(t,"export "){t:=tr(t[7:])}
eq:=-1
@k:0..|t|-1{?t[k]=="="&&eq<0{eq:=k}}
?eq<=0{~~}
key:=tr(t[:eq])
?|key|==0{~~}
m[key]:=keunquote(tr(t[eq+1:]))
}
^m
}
$keread(path:s):ms{
text:=fr(path)
?text==""&&fe()!=""{
^ {}
}
^keparse(text)
}
$keget(m:ms,key:s,def:s):s{
?mhas(m,key){^m[key]}
e:=env(key)
?e!=""{^e}
^def
}
$keint(m:ms,key:s,def:i):i{
v:=keget(m,key,"")
?v==""{^def}
# strict int check: optional -, digits only
i:=0
?v[0]=="-"{i:=1}
?i>=|v|{^def}
~i<|v|{
?!dig(v[i]){^def}
i+=1
}
^ti(v)
}
$kebool(m:ms,key:s,def:b):b{
v:=lo(keget(m,key,""))
?v=="true"||v=="1"||v=="yes"||v=="on"{^true}
?v=="false"||v=="0"||v=="no"||v=="off"{^false}
^def
}
$kerequire(m:ms,keys:as):as{
missing:as:=[]
@k:keys{
?!mhas(m,k)&&env(k)==""{missing<<k}
}
^missing
}
