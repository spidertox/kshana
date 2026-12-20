# v7.1: bigint div/mod, decimal/money, date/time, CSV/XML/TOML/YAML,
# HTTP router dispatch, query builder + ORM-lite
&"../stdlib/kdec.ksh"
&"../stdlib/kdate.ksh"
&"../stdlib/kcsv.ksh"
&"../stdlib/kxml.ksh"
&"../stdlib/kconf.ksh"
&"../stdlib/kweb.ksh"
&"../stdlib/korm.ksh"
!kbdiv("-100","7"),kbmod("-100","7"),kbgcd("1071","462"),kbpowmod("4",13,"497")
!kdadd("0.1","0.2"),kdmul("19.99","3"),kddiv("1","3",6),kdmoney("1234567.8","Rs ")
e:=ktparse("2026-12-20T18:59:54+05:30")
!ktformat(e,330),ktutc(e),ktweekday(e,330)
!kcsvparse("a,\"b,c\"\n1,2\n"),kcsvrow(["x,y","z"])
x:=kxparse("<r a=\"1\"><i>hi</i><i>bye</i></r>")
!x.name,|kxfind(x,"i")|,kxtext(x),kxstringify(x)
!ktoml("[s]\nport=8080\n")["s.port"],kyaml("s:\n  port: 8080\n")["s.port"]
%Hi{tag:s}
$Hi.handle(req:ms):s{^krtext("hi "+req["name"])}
krget("/hi/:name",Hi{"h"})
resp:=krhandle("GET","/hi/kr","",{},"")
!sp(resp,"\r\n")[0],sp(resp,"\r\n\r\n")[1]
db:=sqlopen(":memory:")
kormtable(db,"users",["name"])
id:=korminsert(db,"users",{"name":"kr"})
!id,kormfind(db,"users",id)["name"],kormcount(db,"users")
