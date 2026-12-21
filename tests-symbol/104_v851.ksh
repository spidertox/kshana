# v8.51: string/stdlib performance round 2 -- returned string
# accumulators use the builder (sealed on return), kcsv/kxml
# segment/ord hot paths, 64-entry length cache. Full coverage
# (oracles, alias safety, perf smoke) is in run_v851_tests.py.
&"../stdlib/kcsv.ksh"
&"../stdlib/kxml.ksh"
$report(n:i):s{
out:=""
@i:0..n-1{out+="row"+ts(i)+"\n"}
^out
}
r:=report(5)
!r
y:=r
r+="tail"
!|y|,|r|
rows:=kcsvparse("a,\"b,c\",\"d\"\"e\"\r\n1,2,3\n")
!rows
!kcsvwrite(rows)==kcsvwrite(kcsvparse(kcsvwrite(rows)))
x:=kxparse("<root a=\"1&amp;2\"><item>hi &lt;there&gt;</item><!--c--><![CDATA[raw <x>]]></root>")
!x.attrs["a"],x.kids[0].text,x.text
!kxstringify(x)
??{kxparse("<a></b>")}:{!ex()}
??{kcsvparse("\"unterminated")}:{!ex()}
