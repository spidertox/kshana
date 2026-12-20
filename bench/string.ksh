parts:as:=[]
@k:0..9999{parts<<("item-"+ts(k))}
s:=jn(parts,",")
t:=0
@k:0..99{t+=|sp(s,",")|;t+=cnt(s,"item-")}
!|s|,t
