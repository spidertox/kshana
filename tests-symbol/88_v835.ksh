# v8.35: pure-KSHANA priority queue kheap
&"../stdlib/kheap.ksh"
h:=khpnew()
h.add(3,"c");h.add(1,"a");h.add(2,"b")
!h.pop(),h.pop(),h.size(),h.peek()
