# v8.32: pure-KSHANA prefix trie ktrie
&"../stdlib/ktrie.ksh"
t:=ktrnew()
@w:["apple","app","banana"]{t.add(w)}
!t.size(),t.has("app"),t.complete("app")
