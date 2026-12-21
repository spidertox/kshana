# kglob.ksh — glob matching in pure KSHANA (v8.15.0).
# Import:  &"stdlib/kglob.ksh"        (path relative to your file)
# Patterns: * (any chars except /), ? (one char except /),
# ** (any chars incl /), [abc] [a-z] [!abc] character classes.
# API:
#   kgmatch(pat:s,path:s):b
#   kgfilter(pat:s,paths:as):as   matching subset, order kept
#   kgany(pats:as,path:s):b       any pattern matches
$kgclass(pat:s,pi:i,c:s):ai{
# pat[pi]=='['; returns [matched(0/1), next_pi] or [] invalid
j:=pi+1
neg:=false
?j<|pat|&&(pat[j]=="!"||pat[j]=="^"){
neg:=true
j+=1
}
matched:=false
first:=true
~j<|pat|&&(pat[j]!="]"||first){
first:=false
?j+2<|pat|&&pat[j+1]=="-"&&pat[j+2]!="]"{
?c>=pat[j]&&c<=pat[j+2]{matched:=true}
j+=3
}:{
?pat[j]==c{matched:=true}
j+=1
}
}
?j>=|pat|{^[]}
?neg{matched:=!matched}
?matched{^[1,j+1]}
^[0,j+1]
}
$kgmatchat(pat:s,pi:i,path:s,si:i):b{
~pi<|pat|{
c:=pat[pi]
?c=="*"{
?pi+1<|pat|&&pat[pi+1]=="*"{
# ** : consume rest of pattern after stars/slash
np:=pi+2
?np<|pat|&&pat[np]=="/"{np+=1}
?np>=|pat|{^true}
k:=si
~k<=|path|{
?kgmatchat(pat,np,path,k){^true}
k+=1
}
^false
}
# single *: no slash crossing
k:=si
~true{
?kgmatchat(pat,pi+1,path,k){^true}
?k>=|path|{^false}
?path[k]=="/"{^false}
k+=1
}
}
?si>=|path|{^false}
?c=="?"{
?path[si]=="/"{^false}
pi+=1
si+=1
~~
}
?c=="["{
r:=kgclass(pat,pi,path[si])
?|r|==0{
# literal [
?path[si]!="["{^false}
pi+=1
si+=1
~~
}
?r[0]==0{^false}
?path[si]=="/"{^false}
pi:=r[1]
si+=1
~~
}
?pat[pi]!=path[si]{^false}
pi+=1
si+=1
}
^si>=|path|
}
$kgmatch(pat:s,path:s):b{^kgmatchat(pat,0,path,0)}
$kgfilter(pat:s,paths:as):as{
out:as:=[]
@p:paths{?kgmatch(pat,p){out<<p}}
^out
}
$kgany(pats:as,path:s):b{
@p:pats{?kgmatch(p,path){^true}}
^false
}
