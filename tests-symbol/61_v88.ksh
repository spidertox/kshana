# v8.8: pure-KSHANA data structures kds (set/heap/LRU)
&"../stdlib/kds.ksh"
a:=kssetnew();a.add("x");a.add("y");a.add("x")
b:=kssetnew();b.add("y");b.add("z")
!a.size(),a.union(b).items(),a.inter(b).items(),a.diff(b).items()
h:=kheapnew()
@v:[5,1,9,3,7,2]{h.add(v)}
out:ai:=[]
~h.size()>0{out<<h.pop()}
!out
c:=klrunew(2)
c.put("a","1");c.put("b","2");x:=c.get("a");c.put("c","3")
!x,c.has("b"),c.keys()
