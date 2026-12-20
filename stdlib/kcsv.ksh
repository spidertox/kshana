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

$kcsvparse(s:s):aas{
rows:aas:=[]
row:as:=[]
field:=""
i:=0
n:=|s|
quoted:=false
started:=false
~i<n{
c:=s[i]
?quoted{
?c=="\""{
?i+1<n&&s[i+1]=="\""{
field+="\""
i+=2
}:{
quoted:=false
i+=1
}
}:{
field+=c
i+=1
}
}:?c=="\""&&|field|==0&&!started{
quoted:=true
started:=true
i+=1
}:?c==","{
row<<field
field:=""
started:=false
i+=1
}:?c=="\n"||c=="\r"{
?c=="\r"&&i+1<n&&s[i+1]=="\n"{i+=1}
row<<field
rows<<row
row:as:=[]
field:=""
started:=false
i+=1
}:{
field+=c
started:=true
i+=1
}
}
?quoted{thr("kcsv: unterminated quoted field")}
?started||(|row|>0)||(|field|>0){
row<<field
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
out:=""
@r:rows{out+=kcsvrow(r)+"\n"}
^out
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
