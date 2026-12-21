# kcase.ksh — identifier case conversion in pure KSHANA (v8.26.0).
# Import:  &"stdlib/kcase.ksh"        (path relative to your file)
# Word splitting handles snake/kebab/space/camel/Pascal and
# acronym runs ("HTTPServer" -> ["http","server"]).
# API:
#   kcwords(s):as    split into lowercase words
#   kcsnake(s):s     hello_world
#   kckebab(s):s     hello-world
#   kccamel(s):s     helloWorld
#   kcpascal(s):s    HelloWorld
#   kcscream(s):s    HELLO_WORLD
#   kctitle(s):s     Hello World
$kcwords(s:s):as{
words:as:=[]
cur:=""
@i:0..|s|-1{
c:=s[i]
?c=="_"||c=="-"||c==" "||c=="."{
?cur!=""{words<<lo(cur);cur:=""}
~~
}
?c>="A"&&c<="Z"{
# boundary: prev lowercase/digit, or acronym end (next lower)
prevlower:=|cur|>0&&((cur[|cur|-1]>="a"&&cur[|cur|-1]<="z")||dig(cur[|cur|-1]))
acronymend:=|cur|>1&&cur[|cur|-1]>="A"&&cur[|cur|-1]<="Z"&&i+1<|s|&&s[i+1]>="a"&&s[i+1]<="z"
?prevlower||acronymend{
words<<lo(cur)
cur:=""
}
cur+=c
}:{
cur+=c
}
}
?cur!=""{words<<lo(cur)}
^words
}
$kcsnake(s:s):s{^jn(kcwords(s),"_")}
$kckebab(s:s):s{^jn(kcwords(s),"-")}
$kcscream(s:s):s{^up(jn(kcwords(s),"_"))}
$kccapword(w:s):s{
?|w|==0{^""}
^up(w[0])+w[1:]
}
$kcpascal(s:s):s{
out:=""
@w:kcwords(s){out+=kccapword(w)}
^out
}
$kccamel(s:s):s{
words:=kcwords(s)
?|words|==0{^""}
out:=words[0]
@i:1..|words|-1{out+=kccapword(words[i])}
^out
}
$kctitle(s:s):s{
parts:as:=[]
@w:kcwords(s){parts<<kccapword(w)}
^jn(parts," ")
}
