# KSHANA v6 demo: methods, try/catch, crypto, concurrency, pow operator
%Point{x:i,y:i}
$Point.dist2():i{^self.x*self.x+self.y*self.y}
$Point.scale(k:i):Point{^Point{self.x*k,self.y*k}}
p:=Point{3,4}
!p.dist2(),p.scale(2),2**10
??{thr("boom")}:{!ex()}
!sha256("abc")
!b64e("hello"),padl("7",3,"0"),ttl("hELLO wORLD")
$sq(n:i):i{slp(10);^n*n}
a:=spn(sq,7);b:=spn(sq,8)
!join(a),join(b)
