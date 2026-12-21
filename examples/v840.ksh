# v840.ksh — v8.40 demo: ORM exact round-trip completion.
# kormfind/kormall already round-tripped tab/newline values (v7.6
# hex-encoded reads). v8.40 closes the rest: kqrunm returns exact
# values from the query builder (raw kqrun rows stay tab-joined),
# and generated SQL double-quotes identifiers, so SQLite keywords
# work as table/column names.
&"../stdlib/korm.ksh"
db:=sqlopen(":memory:")
kormtable(db,"order",["select","from","note"])
id:=korminsert(db,"order",{"select":"a\tb","from":"l1\nl2","note":"हिंदी क्षण"})
row:=kormfind(db,"order",id)
!"keyword table round-trip: "+ts(row["select"]=="a\tb"&&row["from"]=="l1\nl2"&&row["note"]=="हिंदी क्षण")
q:=kqwhere(kqselect("order",["select","from"]),"note","=","हिंदी क्षण")
rows:=kqrunm(db,q)
!"kqrunm exact: "+ts(|rows|==1&&rows[0]["select"]=="a\tb"&&rows[0]["from"]=="l1\nl2")
!"builder sql: "+q.sql
