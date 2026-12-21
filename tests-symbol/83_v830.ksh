# v8.30: pure-KSHANA graph algorithms kgraph
&"../stdlib/kgraph.ksh"
g:mas:={"a":["b","c"],"b":["d"],"c":["d"],"d":[]}
!kgbfs(g,"a"),kgpath(g,"a","d"),kgtopo(g)
w:mi:={"a>b":1,"b>c":2,"a>c":4}
!kgdijkstra(w,"a","c")
