$work(n:i):i{t:=0;@i:1..5000000{t+=i%n}^t}
hs:ai:=[]
@k:0..7{hs<<spn(work,97+k)}
total:=0
@h:hs{total+=join(h)}
!total
