# KSHANA v6.6 demo: int-key maps, string channels, hush, --fast tail calls
# Run: kshana run examples/v66.ksh        (exact traces)
#      kshana --fast run examples/v66.ksh (inline/tail-call, approx trace)
scores:ni:={101:88,102:95}
scores[103]:=72
@roll:scores{!roll,scores[roll]}
!mkeys(scores),mget(scores,999,-1)
ch:=chnews(2)
$worker(x:i):i{
@k:1..3{chsends(ch,"job-"+ts(k)+" done")}
chclose(ch)
^x
}
h:=spn(worker,0)
??{
~true{!chrecvs(ch)}
}:{!ex()}
!join(h)
hush(true)
!"yeh print nahi hoga (dry-run)"
hush(false)
!"yeh hoga"
$countdown(n:i):i{?n<=0{^0}^countdown(n-1)}
!countdown(100000)
