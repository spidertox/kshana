# kret.ksh — retry policy + circuit breaker in pure KSHANA (v8.38.0).
# Import:  &"stdlib/kret.ksh"       (path relative to your file)
# For AI-agent tool-call retries: exponential backoff with
# deterministic seeded jitter, plus a circuit breaker. The caller
# supplies time in seconds (float) — deterministic and testable;
# use now() at the call site for wall-clock behaviour. Sleeping is
# the caller's job (slp(delay)); this module only decides.
# API:
#   krtnew(maxatt,base,mult,capv,seed):KRetry
#     maxatt = max total attempts incl. the first (>=1);
#     delay before retry n (1-based) =
#       min(capv, base*mult^(n-1) * (1 + jitter)), capv<=0 = no cap,
#     jitter in [0, 7/16] from a seeded hash of (seed,n), so the
#     same policy always yields the same schedule.
#   r.delayfor(n):f     delay before retry n (n<1 -> 0)
#   r.recordfail():b    note a failed attempt; true = retry allowed
#   r.shouldretry():b   failures so far < maxatt
#   r.nextdelay():f     delay before the next attempt (0 if none)
#   r.recordok()        success: failure count resets
#   r.attempts():i      failures recorded since last success/reset
#   r.reset()
#   kbrnew(thr,cool):KBreaker
#     thr = consecutive failures that open the breaker (>=1);
#     cool = seconds open before one half-open probe is allowed.
#   b.allowcall(now):b  closed: true; open: false until cooldown,
#                       then exactly one probe; half-open: false
#                       while that probe is outstanding
#   b.recordfail(now)   failure; opens at thr, probe failure reopens
#   b.recordok()        success: closes, failure count resets
#   b.mode(now):s       "closed" / "open" / "half-open" at now
#   b.failcount():i     consecutive failures
#   b.waituntil(now):f  seconds until a probe is allowed (0 if now)
%KRetry{maxv:ai,basev:af,multv:af,capv:af,seedv:ai,att:ai}
$krtnew(maxatt:i,base:f,mult:f,capv:f,seed:i):KRetry{
?maxatt<1{maxatt:=1}
?base<0.0{base:=0.0}
?mult<1.0{mult:=1.0}
seed:=((seed%997)+997)%997
^KRetry{[maxatt],[base],[mult],[capv],[seed],[0]}
}
$KRetry.delayfor(n:i):f{
?n<1{^0.0}
d:=self.basev[0]
@i:1..n-1{d*=self.multv[0]}
h:=(self.seedv[0]*31+n*17)%8
d*=1.0+tf(h)/16.0
?self.capv[0]>0.0&&d>self.capv[0]{d:=self.capv[0]}
^d
}
$KRetry.shouldretry():b{^self.att[0]<self.maxv[0]}
$KRetry.recordfail():b{self.att[0]+=1;^self.shouldretry()}
$KRetry.nextdelay():f{
?self.att[0]<1||!self.shouldretry(){^0.0}
^self.delayfor(self.att[0])
}
$KRetry.recordok(){self.att[0]:=0}
$KRetry.reset(){self.att[0]:=0}
$KRetry.attempts():i{^self.att[0]}
%KBreaker{thrv:ai,coolv:af,fails:ai,opened:af,modev:ai,probe:ai}
$kbrnew(thr:i,cool:f):KBreaker{
?thr<1{thr:=1}
?cool<0.0{cool:=0.0}
^KBreaker{[thr],[cool],[0],[0.0],[0],[0]}
}
$KBreaker.allowcall(now:f):b{
?self.modev[0]==0{^true}
?self.modev[0]==1{
?now-self.opened[0]>=self.coolv[0]{
self.modev[0]:=2
self.probe[0]:=1
^true
}
^false
}
?self.probe[0]==1{^false}
self.probe[0]:=1
^true
}
$KBreaker.recordfail(now:f){
self.fails[0]+=1
self.probe[0]:=0
?self.modev[0]==2||self.fails[0]>=self.thrv[0]{
self.modev[0]:=1
self.opened[0]:=now
}
}
$KBreaker.recordok(){
self.fails[0]:=0
self.modev[0]:=0
self.probe[0]:=0
}
$KBreaker.mode(now:f):s{
?self.modev[0]==0{^"closed"}
?self.modev[0]==2{^"half-open"}
?now-self.opened[0]>=self.coolv[0]{^"half-open"}
^"open"
}
$KBreaker.failcount():i{^self.fails[0]}
$KBreaker.waituntil(now:f):f{
?self.modev[0]!=1{^0.0}
w:=self.opened[0]+self.coolv[0]-now
?w<0.0{w:=0.0}
^w
}
