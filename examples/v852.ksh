# v852.ksh — v8.52 demo: package + router security round 2.
# Router strictness (digits-only Content-Length, exact chunked
# Transfer-Encoding, token header names, 30s default read
# timeout) is exercised over real sockets in
# tests-symbol/run_v852_tests.py; here are the pure helpers.
&"../stdlib/kweb.ksh"
!"read timeout default ms:",kr_readtimeout
!"static ok:",krstaticpath("www","/css/site.css")
!"static traversal blocked:",krstaticpath("www","/../secret.txt")==""
!"static encoded traversal blocked:",krstaticpath("www","/%2e%2e/secret.txt")==""
!"static dotseg resolved:",krstaticpath("www","/a/../b.txt")
!"header clean:",krcleanhdr("text/html\r\nSet-Cookie: evil")
!"redirect clean:",has(krredirect("/x y\r\nSet-Cookie: evil"),"Set-Cookie: evil\r\n")==false
d:=krdechunk("5;ext=1\r\nhello\r\n0\r\nX-Trailer: ok\r\n\r\n",1024)
!"chunked ext+trailer:",d[0],d[1]
b:=krdechunk("5\r\nhello\r\n0\r\nBad Trailer\r\n\r\n",1024)
!"chunked bad trailer:",b[0]
!"method override not honored: see SECURITY.md"
