# kdiff.ksh — line diff (LCS) in pure KSHANA (v8.14.0).
# Import:  &"stdlib/kdiff.ksh"        (path relative to your file)
# API:
#   kdlines(a:as,b:as):as   diff lines: "  same", "- removed",
#                           "+ added" (LCS-based, minimal-ish)
#   kdtext(a:s,b:s):s       diff two texts, lines joined with \n
#   kdsame(a:as,b:as):b     identical?
#   kdstat(a:as,b:as):ai    [added, removed, same] counts
# O(n*m) DP table; fine for config/code-sized inputs.
$kdlcs(a:as,b:as):aai{
n:=|a|
m:=|b|
dp:aai:=[]
@i:0..n{
row:ai:=[]
@j:0..m{row<<0}
dp<<row
}
i:=n-1
~i>=0{
j:=m-1
~j>=0{
?a[i]==b[j]{
dp[i][j]:=dp[i+1][j+1]+1
}:{
?dp[i+1][j]>=dp[i][j+1]{
dp[i][j]:=dp[i+1][j]
}:{
dp[i][j]:=dp[i][j+1]
}
}
j-=1
}
i-=1
}
^dp
}
$kdlines(a:as,b:as):as{
dp:=kdlcs(a,b)
out:as:=[]
i:=0
j:=0
~i<|a|&&j<|b|{
?a[i]==b[j]{
out<<"  "+a[i]
i+=1
j+=1
}:?dp[i+1][j]>=dp[i][j+1]{
out<<"- "+a[i]
i+=1
}:{
out<<"+ "+b[j]
j+=1
}
}
~i<|a|{
out<<"- "+a[i]
i+=1
}
~j<|b|{
out<<"+ "+b[j]
j+=1
}
^out
}
$kdtext(a:s,b:s):s{
^jn(kdlines(sp(a,"\n"),sp(b,"\n")),"\n")
}
$kdsame(a:as,b:as):b{
?|a|!=|b|{^false}
@i:0..|a|-1{?a[i]!=b[i]{^false}}
^true
}
$kdstat(a:as,b:as):ai{
added:=0
removed:=0
same:=0
@l:kdlines(a,b){
?l[0]=="+"{added+=1}
?l[0]=="-"{removed+=1}
?l[0]==" "{same+=1}
}
^[added,removed,same]
}
