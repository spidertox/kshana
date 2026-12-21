# v8.40: ORM exact round-trip — kqrunm + keyword identifiers
&"../stdlib/korm.ksh"
db:=sqlopen(":memory:")
!kormtable(db,"order",["select","from","note"])
id:=korminsert(db,"order",{"select":"a\tb","from":"l1\nl2","note":"हिंदी"})
row:=kormfind(db,"order",id)
!row["select"]=="a\tb",row["from"]=="l1\nl2",row["note"]
q:=kqwhere(kqselect("order",["select","from"]),"note","=","हिंदी")
rows:=kqrunm(db,q)
!|rows|,rows[0]["select"]=="a\tb",rows[0]["from"]=="l1\nl2"
!kormupdate(db,"order",id,{"select":"x\ry"})
!kormfind(db,"order",id)["select"]=="x\ry",kormcount(db,"order")
