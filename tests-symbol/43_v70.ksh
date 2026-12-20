# v7.0: generics, sorted/sortcmp merge, SQLite ? binding, bigint stdlib
&"../stdlib/kbig.ksh"
$id<T>(x:T):T{^x}
$desc(a:i,b:i):i{^b-a}
a:=[3,1,2]
!id(7),sorted(a),a
!sortcmp(a,desc)
!true,false
db:=sqlopen(":memory:")
sqlexec(db,"create table t(name text,n text)")
sqlexecp(db,"insert into t values(?,?)",["x'); drop table t;--","42"])
!sqlqueryp(db,"select name,n from t where n=?",["42"])
!kbpow("2",64),kbfact(20)
