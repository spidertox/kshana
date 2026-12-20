# v7.2: hash-index maps, YAML anchors/flow/block, TOML [[tables]]/
# inline/multiline, XML namespaces, ORM typed columns
&"../stdlib/kconf.ksh"
&"../stdlib/kxml.ksh"
&"../stdlib/korm.ksh"
m:mi:={}
@i:0..999{m["k"+ts(i)]=i}
!m["k999"],mdel(m,"k0"),|mkeys(m)|
!kyaml("d: &d\n  x: 1\none:\n  <<: *d\n  y: 2\nf: {a: [1, 2]}\n")
!rep(kyaml("lit: |\n  a\n  b\n")["lit"],"\n","|")
!ktoml("[[u]]\nname=\"a\"\n[[u]]\nname=\"b\"\np={x=1}\n")
x:=kxparse("<r xmlns:p=\"urn:p\"><p:i>a</p:i><i>b</i></r>")
!|kxfindallns(x,"urn:p","i")|,kxfindlocal(x,"i")[1].text
db:=sqlopen(":memory:")
kormtable2(db,"users",{"name":"text!","age":"int"})
id:=korminsert(db,"users",{"name":"kr","age":"20"})
!kormgeti(kormfind(db,"users",id),"age")+1,kormtypes(db,"users")["age"]
