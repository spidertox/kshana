# v7.2 demo: hash maps, YAML anchors/flow/block scalars, TOML
# [[tables]]/inline tables, XML namespaces, ORM typed columns.
# Router keep-alive/TLS: examples/router.ksh + stdlib/kweb.ksh header.
# Registry publish/graph: docs/REGISTRY.md.
&"../stdlib/kconf.ksh"
&"../stdlib/kxml.ksh"
&"../stdlib/korm.ksh"
m:mi:={}
@i:0..9999{m["k"+ts(i)]=i}
!m["k9999"],|mkeys(m)|
!kyaml("def: &d\n  x: 1\none:\n  <<: *d\n  y: 2\nflow: {a: [1, 2]}\n")
!ktoml("[[users]]\nname=\"a\"\n[[users]]\nname=\"b\"\npoint={x=1,y=2}\n")
x:=kxparse("<r xmlns:p=\"urn:p\"><p:item>a</p:item><item>b</item></r>")
!|kxfindallns(x,"urn:p","item")|,kxfindlocal(x,"item")[1].text
db:=sqlopen(":memory:")
kormtable2(db,"users",{"name":"text!","age":"int","score":"float"})
id:=korminsert(db,"users",{"name":"kr","age":"20","score":"9.5"})
row:=kormfind(db,"users",id)
!row,kormgeti(row,"age")+1
