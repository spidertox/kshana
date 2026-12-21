# ktable.ksh — ASCII table rendering in pure KSHANA (v8.16.0).
# Import:  &"stdlib/ktable.ksh"       (path relative to your file)
# API:
#   ktrender(headers:as,rows:aas):s
#     +----+-----+
#     | id | name|
#     +----+-----+
#     | 1  | ram |
#     +----+-----+
#     Short rows padded with "", extra cells ignored.
#     Width = max codepoint length (ulen) per column.
#   ktmd(headers,rows):s   Markdown table
$ktwidths(headers:as,rows:aas):ai{
w:ai:=[]
@h:headers{w<<ulen(h)}
@row:rows{
@i:0..|headers|-1{
?i<|row|&&ulen(row[i])>w[i]{w[i]:=ulen(row[i])}
}
}
^w
}
$ktborder(w:ai):s{
out:="+"
@x:w{out+=rpt("-",x+2)+"+"}
^out
}
$ktrow(cells:as,w:ai):s{
out:="|"
@i:0..|w|-1{
cell:=""
?i<|cells|{cell:=cells[i]}
out+=" "+cell+rpt(" ",w[i]-ulen(cell))+" |"
}
^out
}
$ktrender(headers:as,rows:aas):s{
?|headers|==0{^""}
w:=ktwidths(headers,rows)
lines:as:=[ktborder(w),ktrow(headers,w),ktborder(w)]
@row:rows{lines<<ktrow(row,w)}
lines<<ktborder(w)
^jn(lines,"\n")
}
$ktmd(headers:as,rows:aas):s{
?|headers|==0{^""}
w:=ktwidths(headers,rows)
lines:as:=[ktrow(headers,w)]
sep:="|"
@x:w{sep+=" "+rpt("-",x)+" |"}
lines<<sep
@row:rows{lines<<ktrow(row,w)}
^jn(lines,"\n")
}
