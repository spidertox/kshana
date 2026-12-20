j:="{\"name\":\"krishna\",\"age\":21,\"score\":9.5,\"tags\":[\"ai\",\"code\"],\"addr\":{\"city\":\"Patna\"},\"ok\":true}"
t:=0
@k:0..19999{t+=ti(jget(j,"age"));t+=|jget(j,"addr.city")|;t+=|jkeys(j)|}
!t
