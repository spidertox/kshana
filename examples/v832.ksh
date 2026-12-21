# v832.ksh — v8.32 demo: ktrie autocomplete in pure KSHANA.
&"../stdlib/ktrie.ksh"
t:=ktrnew()
@w:["kshana","kotlin","kubernetes"]{t.add(w)}
!"complete 'k':",t.complete("k")
