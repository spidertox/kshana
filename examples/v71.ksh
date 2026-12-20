# v7.1 stdlib demo: bigint div/mod, decimal/money, date/time,
# CSV/XML/TOML/YAML, query builder + ORM-lite. Router: router.ksh.
&"../stdlib/kdec.ksh"
&"../stdlib/kdate.ksh"
&"../stdlib/kcsv.ksh"
&"../stdlib/kxml.ksh"
&"../stdlib/kconf.ksh"
&"../stdlib/korm.ksh"
!"bigint:",kbdiv(kbpow("2",128),"10000000000000000000"),kbmod(kbpow("2",128),"97"),kbgcd("1071","462")
!"money:",kdmoney(kdmul("499.50","3"),"Rs "),kddiv("100","3",2)
e:=ktparse("2026-12-20T18:59:54+05:30")
!"date:",ktformat(e,330),ktfmt(e,330,"%a %d %b %Y"),ktdiffdays(ktparse("2027-01-01"),e,330)
!"csv:",kcsvmaps("name,city\nkr,Patna\nshiv,Delhi\n")
x:=kxparse("<shop><item price=\"499\">book</item><item price=\"299\">pen</item></shop>")
!"xml:",|kxfind(x,"item")|,kxattr(kxfind(x,"item")[0],"price"),kxtext(x)
!"toml:",ktoml("[server]\nport=8080\n")
!"yaml:",kyaml("server:\n  port: 8080\n")
db:=sqlopen(":memory:")
kormtable(db,"users",["name","age"])
id:=korminsert(db,"users",{"name":"kr","age":"20"})
!"orm:",id,kormfind(db,"users",id),kormcount(db,"users")
