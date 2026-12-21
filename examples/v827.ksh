# v827.ksh — v8.27 demo: kqueue deque in pure KSHANA.
&"../stdlib/kqueue.ksh"
q:=kqnew()
q.addback("first");q.addback("second")
!"next:",q.popfront(),"left:",q.size()
