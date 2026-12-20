# v6.9: bool true/false, builtin shadow, sorted/sortcmp, JSON handle,
# owned string builder (alias-safe), array growth
!true,false,ts(true),[true,false]
mv:=5
dir:="x"
!mv,dir
a:=[3,1,2]
!sorted(a),a
$desc(x:i,y:i):i{^y-x}
!sortcmp(a,desc),a
w:=["pear","apple","fig"]
!sorted(w)
h:=jparse("{\"a\":{\"b\":42},\"c\":[1,2]}")
!h>=0,jgeth(h,"a.b"),jgeth(h,"c.1"),jfree(h),jgeth(h,"a.b")==""
!jparse("{bad")<0
s:="a"
t:=s
s+="b"
!s,t
u:=""
@i:1..1000{u+="x"}
!|u|,u[999]
arr:ai:=[]
@i:1..10000{arr<<i}
!|arr|,arr[0],arr[9999],sum(arr)
@_:1..3{!1}
