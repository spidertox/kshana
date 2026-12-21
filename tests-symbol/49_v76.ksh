# v7.6: zlib builtins, websocket subprotocol/deflate helpers, ORM hex
&"../stdlib/kws.ksh"
&"../stdlib/korm.ksh"
b:ai:=[]
@i:0..499{b<<65+i%26}
c:=zdef(b)
!|c|<60,|zinf(c)|
s:=zdefl(b,true)
stripped:=s[:|s|-4]
full:ai:=[]
@x:stripped{full<<x}
full<<0;full<<0;full<<255;full<<255
!|zinfl(full,true)|
bad:=zinf([9,9,9])
!|bad|,fe()!=""
kw_protocols:=["chat","super"]
!kw_pickproto("other, super")
!kw_pickproto("other")==""
msg:=kwbytes("namaste namaste namaste")
comp:=kw_deflate_msg(msg)
!kwstr(kw_inflate_msg(comp))
frame:=kwframex(1,comp,true)
p:=kwparsex(frame,false,true)
!p[0],p[2],p[5]
p2:=kwparse(frame,false)
!p2[0]
db:=sqlopen(":memory:")
!kormtable(db,"t",["name","note"])
id:=korminsert(db,"t",{"name":"a\tb","note":"l1\nl2"})
row:=kormfind(db,"t",id)
!row["name"]=="a\tb",row["note"]=="l1\nl2"
