# v8.36: pure-KSHANA union-find kuf
&"../stdlib/kuf.ksh"
u:=kufnew(4)
u.union(0,1);u.union(2,3)
!u.components(),u.connected(0,1),u.connected(0,2)
