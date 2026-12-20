j:="{\"name\":\"krishna\",\"age\":21,\"score\":9.5,\"tags\":[\"ai\",\"code\"],\"addr\":{\"city\":\"Patna\"},\"ok\":true}"
!js(j),js("{\"x\":}"),js("[1,2,3]"),js("")
!jget(j,"name"),jget(j,"age"),jnum(j,"score"),jget(j,"addr.city"),jget(j,"tags.1")
!jarr(j,"tags"),jkeys(j),jkeys(j,"addr")
!jget(j,"missing")=="",fe()!="",jnum(j,"missing"),jarr(j,"name")
!jesc("a\"b\nc"),jobj(["name","age","ok","note"],["krishna","21","true","hi there"])
!jget("{\"s\":\"a\\u0041\\n\"}","s")=="aA\n",jget(j,""),jget("[10,20]","1")
