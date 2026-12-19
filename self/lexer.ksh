# KSHANA self-hosting Stage 1: lexer CLI (library in lexlib.ksh).
# Usage: lexer file.ksh   (or pipe source on stdin)
# Output: KIND|value|line|col per line, value escaped.
&"lexlib.ksh"
a:=args();src:=""
?|a|>=1{src:=fr(a[0]);?fe()!=""{err("ERROR|cannot read "+a[0]);^^1}
}:{
parts:as:=[]
~!eof(){parts<<rd()}
src:=jn(parts,"\n")
}
result:=lexall(src)
?failed{^^1}
@t:result{!t.kind+"|"+esc(t.val)+"|"+ts(t.line)+"|"+ts(t.col)}
