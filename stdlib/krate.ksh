# krate.ksh — token bucket rate limiter in pure KSHANA (v8.37.0).
# Import:  &"stdlib/krate.ksh"       (path relative to your file)
# Caller supplies time in seconds (float) — deterministic and
# testable; use now() at the call site for wall-clock limiting.
# API:
#   krbnew(cap,rate):KRate  cap tokens max, rate tokens/second
#   r.allow(now):b          consume 1 token if available
#   r.allowcost(now,cost):b consume cost tokens if available
#   r.tokens(now):f         tokens available at now (no consume)
%KRate{capv:af,ratev:af,tok:af,last:af}
$krbnew(cap:f,rate:f):KRate{
?cap<0.0{cap:=0.0}
?rate<0.0{rate:=0.0}
^KRate{[cap],[rate],[cap],[-1.0]}
}
$KRate.refill(now:f){
?self.last[0]<0.0{self.last[0]:=now;^}
?now>self.last[0]{
self.tok[0]+=self.ratev[0]*(now-self.last[0])
?self.tok[0]>self.capv[0]{self.tok[0]:=self.capv[0]}
self.last[0]:=now
}
}
$KRate.allowcost(now:f,cost:f):b{
self.refill(now)
?self.tok[0]>=cost{self.tok[0]-=cost;^true}
^false
}
$KRate.allow(now:f):b{^self.allowcost(now,1.0)}
$KRate.tokens(now:f):f{self.refill(now);^self.tok[0]}
