# v841.ksh — v8.41 demo: MessagePack in pure KSHANA (kmsgpack).
# Encoded form is a byte array (ai), not a string: KSHANA strings
# cannot hold NUL bytes, MessagePack payloads contain them often.
&"../stdlib/kmsgpack.ksh"
msg:=kmmap({"name":kmstr("क्षण"),"n":kmint(256),"pi":kmfloat(3.5),"tags":kmarr([kmstr("ai"),kmbool(true),kmnil()]),"raw":kmbin([0,255,0])})
bytes:=kmenc(msg)
!"hex: "+kmhex(bytes)
back:=kmdec(bytes)
!"round-trip: "+ts(kmhex(kmenc(back))==kmhex(bytes))
!"name: "+back.get("name").str
!"n: "+ts(back.get("n").ival)+" pi: "+ts(back.get("pi").fval)
!"raw bytes: "+kmhex(back.get("raw").bytes)
!"bad input kind: "+ts(kmdec(kmunhex("c1")).kind)+" ("+kmdec(kmunhex("c1")).str+")"
