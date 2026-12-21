# v835.ksh — v8.35 demo: kheap priority queue in pure KSHANA.
&"../stdlib/kheap.ksh"
h:=khpnew()
h.add(3,"write docs")
h.add(1,"fix crash")
h.add(2,"ship release")
~!h.empty(){!"next:",h.pop()}
