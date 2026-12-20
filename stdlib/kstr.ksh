# kstr.ksh — string utilities written in KSHANA itself (v6.5.0).
# Import:  &"stdlib/kstr.ksh"         (path relative to your file)
# Only what the C runtime does not already provide as a builtin
# (up/lo/tr/has/pre/suf/rep/cap/ttl/cnt/padl/padr/rpt/rvs stay builtins).
# All functions are byte/ASCII based, like the rest of KSHANA strings.
# API:
#   kslev(a,b):i        Levenshtein edit distance
#   ksslug(s):s         "Hello, World!" -> "hello-world"
#   kswords(s):as       split on whitespace runs (no empty pieces)
#   kswrap(s,width):s   word-wrap to width, lines joined with \n
#   kscenter(s,width):s center-pad with spaces (no truncation)
#   kstrunc(s,n):s      truncate to n bytes, last 3 become "..." if cut
#   ksrevwords(s):s     reverse word order
$kslev(a:s,b:s):i{la:=|a|;lb:=|b|;?la==0{^lb}?lb==0{^la}
prev:ai:=[];@j:0..lb{prev<<j}
@i:1..la{cur:ai:=[i];@j:1..lb{cost:=1;?a[i-1]==b[j-1]{cost:=0}
best:=prev[j]+1;?cur[j-1]+1<best{best:=cur[j-1]+1}?prev[j-1]+cost<best{best:=prev[j-1]+cost}cur<<best}prev:=cur}
^prev[lb]}
$kswords(s:s):as{words:as:=[];cur:="";@i:0..|s|{?i==|s|{?cur!=""{words<<cur}}:{c:=s[i];?c==" "||c=="\t"||c=="\n"||c=="\r"{?cur!=""{words<<cur;cur:=""}}:{cur+=c}}}^words}
$ksslug(s:s):s{?|s|==0{^""}acc:="";dash:=false;@i:0..|s|-1{c:=lo(s[i]);?alp(c)||dig(c){?dash&&acc!=""{acc+="-"}dash:=false;acc+=c}:{dash:=true}}^acc}
$kswrap(s:s,width:i):s{?width<1{width:=1}lines:as:=[];cur:="";@w:kswords(s){?cur==""{cur:=w}:?|cur|+1+|w|<=width{cur+=" "+w}:{lines<<cur;cur:=w}}?cur!=""{lines<<cur}^jn(lines,"\n")}
$kscenter(s:s,width:i):s{?|s|>=width{^s}pad:=width-|s|;^rpt(" ",pad/2)+s+rpt(" ",pad-pad/2)}
$kstrunc(s:s,n:i):s{?|s|<=n{^s}?n<4{^s[:n]}^s[:n-3]+"..."}
$ksrevwords(s:s):s{w:=kswords(s);rev(w);^jn(w," ")}
