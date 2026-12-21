# v851.ksh — v8.51 demo: string/stdlib performance round 2.
# The natural accumulator pattern out+=...; ^out is now a
# capacity-doubling builder (sealed on return, alias-safe),
# kcsv/kxml parse big inputs in linear time, and the string
# length cache no longer evicts itself on parser workloads.
&"../stdlib/kcsv.ksh"
&"../stdlib/kxml.ksh"
$report(n:i):s{
out:=""
@i:0..n-1{out+="row"+ts(i)+"\n"}
^out
}
r:=report(20000)
!"accumulator bytes:",|r|
y:=r
r+="tail"
!"alias untouched:",|y|<|r|
rows:aas:=[]
@i:0..19999{rows<<["id"+ts(i),"name"+ts(i),"note, with comma"]}
doc:=kcsvwrite(rows)
back:=kcsvparse(doc)
!"csv roundtrip:",|back|,back[19999][2]
parts:as:=["<root>"]
@i:0..9999{parts<<"<item id=\""+ts(i)+"\"><name>n"+ts(i)+"</name></item>"}
parts<<"</root>"
x:=kxparse(jn(parts,""))
!"xml items:",|x.kids|,x.kids[9999].kids[0].text
!"xml roundtrip bytes:",|kxstringify(x)|
