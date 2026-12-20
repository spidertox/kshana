# KSHANA v7.0 demo: SQLite ? param binding, sortcmp merge sort, bigint.
&"../stdlib/kbig.ksh"
$desc(a:i,b:i):i{^b-a}
a:=[3,1,2]
!sorted(a),sortcmp(a,desc)
db:=sqlopen(":memory:")
sqlexec(db,"create table t(name text,n text)")
sqlexecp(db,"insert into t values(?,?)",["x'); drop table t;--","42"])
!sqlqueryp(db,"select name,n from t where n=?",["42"])
!kbpow("2",200)
# tlsconnect verifies certs by default now; tlsconnecti = insecure opt-out.
