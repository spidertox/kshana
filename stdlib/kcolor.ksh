# kcolor.ksh — ANSI terminal colors in pure KSHANA (v8.22.0).
# Import:  &"stdlib/kcolor.ksh"       (path relative to your file)
# Honors NO_COLOR env and non-tty stdout (tty() builtin):
# kcol() returns plain text when color is disabled.
# API:
#   kcol(s,style):s   style names space-separated: bold dim
#                     italic underline red green yellow blue
#                     magenta cyan white gray bgred bggreen ...
#   kstrip(s):s       remove ANSI escape sequences
#   kcolenabled():b   color active?
#   kcolforce(on:b)   override detection (tests/CI)
kc_force:i:=-1
$kcolforce(on:b){
*kc_force
?on{kc_force:=1}:{kc_force:=0}
}
$kcolenabled():b{
?kc_force>=0{^kc_force==1}
?env("NO_COLOR")!=""{^false}
^tty()
}
$kc_code(name:s):s{
codes:ms:={"bold":"1","dim":"2","italic":"3","underline":"4","black":"30","red":"31","green":"32","yellow":"33","blue":"34","magenta":"35","cyan":"36","white":"37","gray":"90","bgblack":"40","bgred":"41","bggreen":"42","bgyellow":"43","bgblue":"44","bgmagenta":"45","bgcyan":"46","bgwhite":"47"}
^mget(codes,name,"")
}
$kcol(s:s,style:s):s{
?!kcolenabled(){^s}
parts:as:=[]
@name:sp(style," "){
code:=kc_code(name)
?code!=""{parts<<code}
}
?|parts|==0{^s}
esc:=chr(27)
^esc+"["+jn(parts,";")+"m"+s+esc+"[0m"
}
$kstrip(s:s):s{
out:=""
i:=0
~i<|s|{
?ord(s[i])==27&&i+1<|s|&&s[i+1]=="["{
j:=i+2
~j<|s|&&!(s[j]>="@"&&s[j]<="~"){j+=1}
i:=j+1
}:{
out+=s[i]
i+=1
}
}
^out
}
