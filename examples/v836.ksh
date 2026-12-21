# v836.ksh — v8.36 demo: kuf union-find in pure KSHANA.
&"../stdlib/kuf.ksh"
u:=kufnew(5)
u.union(0,1);u.union(1,2);u.union(3,4)
!"components:",u.components(),"0~2:",u.connected(0,2),"0~3:",u.connected(0,3)
