# v8.27: pure-KSHANA deque/ring kqueue
&"../stdlib/kqueue.ksh"
q:=kqnew()
q.addback("b");q.addfront("a");q.addback("c")
!q.items(),q.popfront(),q.size()
r:=krringnew(3)
@v:["a","b","c","d"]{r.add(v)}
!r.items(),r.full()
