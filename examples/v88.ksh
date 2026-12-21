# v88.ksh — v8.8 demo: kds set/heap/LRU in pure KSHANA.
&"../stdlib/kds.ksh"
h:=kheapnew()
@v:[5,1,9,3]{h.add(v)}
!"smallest:",h.pop(),h.pop()
c:=klrunew(2)
c.put("k","v")
!"cache:",c.get("k")
