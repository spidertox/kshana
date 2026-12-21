# v8.41: pure-KSHANA MessagePack (kmsgpack)
&"../stdlib/kmsgpack.ksh"
!kmhex(kmenc(kmint(256))),kmhex(kmenc(kmint(-33))),kmhex(kmenc(kmfloat(1.5))),kmhex(kmenc(kmfloat32(1.5)))
m:=kmmap({"name":kmstr("क्षण"),"a":kmarr([kmint(1),kmnil(),kmbool(true)]),"raw":kmbin([0,255])})
b:=kmenc(m)
d:=kmdec(b)
!kmhex(b)
!d.get("name").str,d.get("a.2").ival,kmhex(d.get("raw").bytes),kmhex(kmenc(d))==kmhex(b)
!kmdec(kmunhex("c1")).kind,kmdec(kmunhex("cd01")).str,kmdeclen(b)
