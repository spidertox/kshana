# v8.42: HTTP/2 client builtins — offline checks only (no network):
# h2last starts empty, invalid method/header and non-http(s) URLs are
# error-as-value, hush makes h2post/h2req no-ops.
!"last0=["+h2last()+"]"
nohdr:as:=[]
b:=h2req("BAD METHOD","http://127.0.0.1/","",nohdr)
!b,fe(),h2last()
b=h2req("GET","http://127.0.0.1/","",["X-Bad: a\rb"])
!b,fe(),h2last()
b=h2get("file:///etc/passwd")
!b,fe()!="",h2last()
!"ver-file: ["+h2ver("file:///etc/passwd")+"] fe-set="+ts(fe()!="")+" last=["+h2last()+"]"
hush(true)
b=h2post("http://127.0.0.1/","nope")
h1:="["+b+"]["+fe()+"]["+h2last()+"]"
b=h2req("POST","http://127.0.0.1/","nope",nohdr)
h2:="["+b+"]["+fe()+"]["+h2last()+"]"
hush(false)
!h1
!h2
