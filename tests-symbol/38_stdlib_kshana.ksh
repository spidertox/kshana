# v6.5: runtime-in-KSHANA stdlib (stdlib/kjson.ksh + kstr.ksh), compared
# against the C runtime builtins js/jget/jnum/jkeys/jesc in-program.
&"../stdlib/kjson.ksh"
&"../stdlib/kstr.ksh"
j:="{\"name\":\"krishna\",\"age\":21,\"score\":9.5,\"tags\":[\"ai\",\"code\"],\"addr\":{\"city\":\"Patna\"},\"ok\":true,\"nil\":null}"
n:=kjparse(j)
!n.isok(),kjvalid(j)==js(j),kjvalid("{\"x\":}")==js("{\"x\":}"),kjvalid("[1,]")==js("[1,]")
!kjvalid("01")==js("01"),kjvalid("+1")==js("+1"),kjvalid("")==js(""),kjvalid("123")==js("123")
!n.get("name").str()==jget(j,"name"),n.get("age").str()==jget(j,"age")
!n.get("score").num()==jnum(j,"score"),n.get("addr.city").str()==jget(j,"addr.city")
!n.get("tags.1").str()==jget(j,"tags.1"),n.keys()==jkeys(j),n.get("addr").keys()==jkeys(j,"addr")
!n.get("ok").str()==jget(j,"ok"),n.get("nil").str()==jget(j,"nil"),n.get("missing").isok()
!n.stringify()==j,js(n.stringify())
!kjparse("\"a\\u0041\\n\"").str()==jget("{\"s\":\"a\\u0041\\n\"}","s")
!|kjparse("\"\\ud83d\\ude00\"").str()|,kjesc("a\"b\nc")==jesc("a\"b\nc")
m:=kjobjv({"a":kjint(1)});m.obj["b"]:=kjarrv([kjstrv("x"),kjbool(true),kjnull()])
!m.stringify(),kjparse(m.stringify()).get("b.0").str()
!kjparse("[1,2.5,\"x\",false]").stringify(),kjparse("  { } ").stringify()
!kslev("kitten","sitting"),kslev("","abc"),kslev("same","same")
!ksslug("Hello, KSHANA World!"),ksslug(""),kswords("  ek  do   teen "),kswords("")
!kswrap("kshana agent ke liye bani hai",12)
!kscenter("KSHANA",12),kstrunc("bahut lambi string",10),kstrunc("chhota",10),ksrevwords("ek do teen")
