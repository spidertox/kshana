$desc(a:i,b:i):i{^b-a}
a:ai:=[]
@k:0..199999{a<<200000-k}
sortcmp(a,desc)
!a[0],a[199999],sum(a)%1000000007
