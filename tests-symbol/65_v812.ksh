# v8.12: pure-KSHANA URL handling kurl
&"../stdlib/kurl.ksh"
!kuenc("a b&c"),kudec("a+b%26c")
m:=kuparse("https://example.com:8080/a/b?q=1#frag")
!m["scheme"],m["host"],m["port"],m["path"],m["fragment"]
p:ms:={"b":"two words","a":"1"}
!kubuild("https","example.com","","/search",p)
