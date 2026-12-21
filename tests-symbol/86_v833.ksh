# v8.33: pure-KSHANA LRU cache klru
&"../stdlib/klru.ksh"
c:=klrunew(2)
c.put("a","1");c.put("b","2")
!c.get("a")
c.put("c","3")
!c.keys(),c.has("b"),c.size()
