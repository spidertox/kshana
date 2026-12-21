# kcsv.ksh — CSV parse/write in pure KSHANA (v7.1.0, RFC 4180 subset).
# Import:  &"stdlib/kcsv.ksh"          (path relative to your file)
# Quoted fields, "" escapes, embedded commas/newlines, CRLF or LF.
# A trailing newline does not create an empty last row; a blank line
# in the middle is a row with one empty field. Unterminated quote
# throws (catchable ??{ }:{ }).
# API:
#   kcsvparse(s):aas        rows of fields
#   kcsvrow(row:as):s       one row, quoted only where needed
#   kcsvwrite(rows:aas):s   whole document, LF endings, trailing LF
#   kcsvmaps(s):ams         header row -> list of header->value maps
#                           (missing cells = "", extra cells dropped)
# v8.51: segment/ord hot path -- a field is sliced out of the input
# in literal runs, never built char by char (a 40k-char quoted field
# was quadratic/OOM before); kcsvwrite joins row parts once.

$kcsvparse(s:s):aas{
rows:aas:=[]
row:as:=[]
fparts:as:=[]
seg:=-1
i:=0
n:=|s|
quoted:=false
started:=false
~i<n{
c:=ord(s,i)
?quoted{
?c==34{
?seg>=0{fparts<<s[seg:i];seg:=-1}
?i+1<n&&ord(s,i+1)==34{
fparts<<"\""
i+=2
seg:=i
}:{
quoted:=false
i+=1
}
}:{
?seg<0{seg:=i}
i+=1
}
}:?c==34&&!started{
quoted:=true
started:=true
i+=1
seg:=i
}:?c==44{
?seg>=0{fparts<<s[seg:i];seg:=-1}
row<<jn(fparts,"")
fparts:as:=[]
started:=false
i+=1
}:?c==10||c==13{
?seg>=0{fparts<<s[seg:i];seg:=-1}
?c==13&&i+1<n&&ord(s,i+1)==10{i+=1}
row<<jn(fparts,"")
rows<<row
row:as:=[]
fparts:as:=[]
started:=false
i+=1
}:{
?seg<0{seg:=i}
started:=true
i+=1
}
}
?quoted{thr("kcsv: unterminated quoted field")}
?started||(|row|>0)||(|fparts|>0)||seg>=0{
?seg>=0{fparts<<s[seg:n]}
row<<jn(fparts,"")
rows<<row
}
^rows
}
$kcsvfield(f:s):s{
?has(f,",")||has(f,"\"")||has(f,"\n")||has(f,"\r"){
^"\""+rep(f,"\"","\"\"")+"\""
}
^f
}
$kcsvrow(row:as):s{
parts:as:=[]
@f:row{parts<<kcsvfield(f)}
^jn(parts,",")
}
$kcsvwrite(rows:aas):s{
?|rows|==0{^""}
parts:as:=[]
@r:rows{parts<<kcsvrow(r)}
^jn(parts,"\n")+"\n"
}
$kcsvmaps(s:s):ams{
rows:=kcsvparse(s)
out:ams:=[]
?|rows|==0{^out}
head:=rows[0]
@ri:1..|rows|-1{
m:ms:={}
@ci:0..|head|-1{
v:=""
?ci<|rows[ri]|{v:=rows[ri][ci]}
m[head[ci]]:=v
}
out<<m
}
^out
}
