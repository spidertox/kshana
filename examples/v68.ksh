# KSHANA v6.8 demo: generic structs/methods, return-context inference,
# string futures (us), SQLite, assert. Run: kshana run examples/v68.ksh
# Profiling: kshana prof --coverage examples/v68.ksh
# Tests:     kshana test examples/math_test.ksh
$empty<T>():aT{^[]}
xs:as:=empty()
xs<<"namaste"
!xs
%Box<T>{v:T}
$Box<T>.get():T{^self.v}
b:=Box{42}
c:Box<s>:=Box{"hi"}
!b.get(),c.get()
$unwrap<T>(x:Box<T>):T{^x.v}
!unwrap(b),unwrap(c)
%Point{x:i,y:i}
$Point.pick<T>(v:T):T{^v}
p:=Point{3,4}
!p.pick("x"),p.pick(9)
$fetch(u:s):s{slp(30);^"body:"+u}
fs:aus:=[futs(fetch,"a"),futs(fetch,"b")]
!futsall(fs)
db:=sqlopen(":memory:")
assert(db>=0)
sqlexec(db,"create table t(a,b)")
sqlexec(db,"insert into t values(1,'namaste'),(2,'duniya')")
!sqlquery(db,"select a,b from t order by a")
sqlclose(db)
assertm(1+1==2,"math theek hai")
!"v6.8 ok"
