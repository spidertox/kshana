# v811.ksh — v8.11 demo: ktime durations in pure KSHANA.
&"../stdlib/ktime.ksh"
!"1h30m =",ktdur("1h30m"),"ms =",ktfmt(ktdur("1h30m"))
!"backoff:",ktbackoff(3,100,5000),"ms"
