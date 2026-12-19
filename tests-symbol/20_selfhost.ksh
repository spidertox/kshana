count:=0
items:as:=[]
$bump(){*count,items;count+=1;items<<chr(64+count)}
bump();bump()
!count,items,|args()|
!ord("A"),ord("abc",2),chr(66)
!alp("x"),alp("_"),dig("7"),aln("a1"[1]),spc(" "),alp("7")
err("to stderr")
