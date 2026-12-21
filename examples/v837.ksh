# v837.ksh — v8.37 demo: krate token bucket in pure KSHANA.
&"../stdlib/krate.ksh"
r:=krbnew(3.0,1.0)
@i:0..4{!"t=0 allow:",r.allow(0.0)}
!"t=2 allow:",r.allow(2.0),"tokens:",r.tokens(2.0)
