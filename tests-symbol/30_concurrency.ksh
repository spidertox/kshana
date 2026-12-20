$sq(n:i):i{slp(20);^n*n}
$sumto(n:i):i{t:=0;@i:1..n{t+=i}^t}
a:=spn(sq,7);b:=spn(sq,8);c:=spn(sumto,100)
!join(a),join(b),join(c)
!join(999),fe()
!nproc()>=1
