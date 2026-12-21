# v8.38: pure-KSHANA retry + circuit breaker kret
&"../stdlib/kret.ksh"
r:=krtnew(4,0.5,2.0,3.0,1)
!r.delayfor(1),r.delayfor(2),r.delayfor(3),r.delayfor(4)
!r.recordfail(),r.nextdelay(),r.recordfail(),r.recordfail(),r.recordfail(),r.shouldretry()
b:=kbrnew(2,10.0)
b.recordfail(0.0)
b.recordfail(1.0)
!b.mode(5.0),b.allowcall(5.0),b.allowcall(11.0),b.mode(11.0)
b.recordok()
!b.mode(11.0),b.failcount()
