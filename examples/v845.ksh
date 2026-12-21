# v845.ksh — v8.45 demo: kcron cron expressions in pure KSHANA.
# Deterministic: the caller supplies epoch + fixed offset
# (330 = IST), so this prints the same on every run. In real
# code pass now() instead of the fixed base epoch, then slp()
# until the fire time and run the job yourself.
&"../stdlib/kcron.ksh"
&"../stdlib/kdate.ksh"
base:=1767225600
!"base:",ktformat(base,330)
!"desc:",kcrondesc("*/15 9-17 * * MON-FRI")
!"next weekday 09:00 IST:",ktformat(kcronnext("0 9 * * MON-FRI",base,330),330)
!"next 3 @daily IST:"
@i:0..2{
!" ",ktformat(kcronnextn("@daily",base,330,3)[i],330)
}
!"next Feb 29:",ktdate(kcronnext("0 0 29 2 *",base,0),0)
!"valid @daily:",kcronvalid("@daily"),"valid 61 min:",kcronvalid("61 * * * *")
