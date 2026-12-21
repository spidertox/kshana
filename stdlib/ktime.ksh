# ktime.ksh — durations + retry backoff in pure KSHANA (v8.11.0).
# Import:  &"stdlib/ktime.ksh"        (path relative to your file)
# API:
#   ktdur(s):i        parse "1h30m", "90s", "2d", "500ms", "1.5h"
#                     to milliseconds; -1 on bad input.
#                     Units: ms s m h d w. Bare number = seconds.
#   ktfmt(ms):s       5400000 -> "1h30m", 90000 -> "1m30s",
#                     500 -> "500ms", 0 -> "0s"
#   ktago(then,now):s "5m ago" / "in 2h" / "just now" (epoch secs)
#   ktbackoff(attempt,base_ms,cap_ms):i
#                     exponential backoff with deterministic jitter
#                     (seeded by attempt; no RNG state needed)
$ktunit(u:s):i{
?u=="ms"{^1}
?u=="s"{^1000}
?u=="m"{^60000}
?u=="h"{^3600000}
?u=="d"{^86400000}
?u=="w"{^604800000}
^-1
}
$ktdur(s:s):i{
t:=tr(lo(s))
?|t|==0{^-1}
total:=0.0
i:=0
parts:=0
~i<|t|{
# number part (digits + optional fraction)
start:=i
~i<|t|&&(dig(t[i])||t[i]=="."){i+=1}
?i==start{^-1}
num:=tf(t[start:i])
# unit part (letters)
ustart:=i
~i<|t|&&alp(t[i]){i+=1}
?ustart==i{
# bare number = seconds, only as whole input
?parts>0||i<|t|{^-1}
total+=num*1000.0
}:{
mult:=ktunit(t[ustart:i])
?mult<0{^-1}
total+=num*mult
}
parts+=1
~i<|t|&&t[i]==" "{i+=1}
}
?parts==0{^-1}
^ti(total+0.5)
}
$ktfmt(ms:i):s{
?ms<0{^"-"+ktfmt(-ms)}
?ms==0{^"0s"}
?ms<1000{^ts(ms)+"ms"}
units:as:=["w","d","h","m","s"]
sizes:ai:=[604800000,86400000,3600000,60000,1000]
out:=""
rem:=ms
@k:0..4{
?rem>=sizes[k]{
out+=ts(rem/sizes[k])+units[k]
rem:=rem%sizes[k]
}
}
?rem>0{out+=ts(rem)+"ms"}
^out
}
$ktago(then:i,now:i):s{
diff:=now-then
?diff>=-5&&diff<=5{^"just now"}
?diff>0{
^ktfmt(diff*1000)+" ago"
}
^"in "+ktfmt(-diff*1000)
}
$ktbackoff(attempt:i,base_ms:i,cap_ms:i):i{
?attempt<0{attempt:=0}
?base_ms<1{base_ms:=1}
delay:=base_ms
@k:0..attempt-1{
delay*=2
?delay>=cap_ms{delay:=cap_ms;!!}
}
?delay>cap_ms{delay:=cap_ms}
# deterministic jitter: +-25% from attempt hash
h:=(attempt*2654435761)%1000
?h<0{h:=-h}
jitter:=delay*(h%501-250)/1000
out:=delay+jitter
?out<0{out:=0}
?out>cap_ms{out:=cap_ms}
^out
}
