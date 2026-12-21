# v838.ksh — v8.38 demo: kret retry + circuit breaker in pure KSHANA.
&"../stdlib/kret.ksh"
r:=krtnew(4,0.5,2.0,3.0,1)
@i:1..4{!"retry",i,"delay:",r.delayfor(i)}
b:=kbrnew(2,10.0)
b.recordfail(0.0)
b.recordfail(1.0)
!"breaker:",b.mode(5.0),"allow:",b.allowcall(5.0),"probe at 11:",b.allowcall(11.0)
