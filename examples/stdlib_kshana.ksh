# Runtime-in-KSHANA stdlib demo (v6.5.0): JSON + string utils written in
# KSHANA itself, imported like any module. See docs/RUNTIME-KSHANA.md.
&"../stdlib/kjson.ksh"
&"../stdlib/kstr.ksh"
j:="{\"name\":\"krishna\",\"age\":21,\"tags\":[\"ai\",\"code\"],\"addr\":{\"city\":\"Patna\"}}"
n:=kjparse(j)
!n.get("name").str(),n.get("age").num(),n.get("addr.city").str(),n.get("tags.1").str()
!n.keys(),kjvalid(j),n.stringify()==j
n.obj["age"]:=kjint(22)
!n.stringify()
!kslev("kitten","sitting"),ksslug("Hello, KSHANA World!"),kswords("  ek  do   teen ")
!kswrap("kshana agent ke liye bani hai aur tez hai",16)
!kscenter("KSHANA",12),kstrunc("bahut lambi string hai",10)
