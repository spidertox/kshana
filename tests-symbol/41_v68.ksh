# v6.8: generic struct/method, return-context inference, string futures,
# SQLite, assert
$empty<T>():aT{^[]}
xs:as:=empty()
xs<<"namaste"
!xs
$mk():ai{^empty()}
!mk()
%Box<T>{v:T}
$Box<T>.get():T{^self.v}
$Box<T>.pick<U>(v:U):U{^v}
b:=Box{42}
c:Box<s>:=Box{"hi"}
!b.v,b.get(),c.v,c.get(),b.pick(1.5)
$unwrap<T>(x:Box<T>):T{^x.v}
!unwrap(b),unwrap(c)
$wrap<T>(x:T):Box<T>{^Box{x}}
w:=wrap("z")
!w.v,w.get()
boxes:aBox<i>:=[Box{1},Box{2}]
!boxes[1].v,boxes[0].get()
%Point{x:i,y:i}
$Point.pick<T>(v:T):T{^v}
p:=Point{3,4}
!p.pick("x"),p.pick(9),p.x
$fetch(u:s):s{slp(20);^"body:"+u}
f:=futs(fetch,"x")
!awaitts(f,2000),futdone(f)
fs:aus:=[futs(fetch,"a"),futs(fetch,"b")]
!futsall(fs)
assert(1<2)
assertm(2==2,"math")
??{assertm(1==2,"ek do nahi")}:{!ex()}
db:=sqlopen(":memory:")
!db>=0,sqlexec(db,"create table t(a,b)"),sqlexec(db,"insert into t values(1,'namaste'),(2,'duniya')")
!sqlquery(db,"select a,b from t order by a")
!sqlexec(db,"bad sql"),sqlerr()!=""
!sqlclose(db),tlserr()==""
