# v830.ksh — v8.30 demo: kgraph algorithms in pure KSHANA.
&"../stdlib/kgraph.ksh"
g:mas:={"home":["work","gym"],"work":["gym"],"gym":[]}
!"path:",kgpath(g,"home","gym")
