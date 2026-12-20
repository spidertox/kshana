# KSHANA v6/v6.1 demo: methods, try/catch, crypto, concurrency, nested arrays, maps, locks/channels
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
grid:=[[1,2],[3,4]];grid[0][1]:=9;grid[1]<<6;!grid
m:={"x":1};m["z"]:=3;!m,|m|,mget(m,"no",42)
total:=0
lk:=lnew()
$worker(n:i):i{*total,lk;@k:1..1000{lock(lk);total+=1;unlock(lk)};^n}
w1:=spn(worker,1);w2:=spn(worker,2);!join(w1),join(w2),total
ch:=chnew(2);chsend(ch,7);chsend(ch,8);!chrecv(ch),chrecv(ch)
