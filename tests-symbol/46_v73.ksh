# v7.3: arena mark/reset/stats, thread-local slots, router chunked
&"../stdlib/kweb.ksh"
m:=memmark()
s:=""
@i:0..99{s+=rpt("x",1000)}
!|s|,memreset(m)>0,memreset(m),memreset(999)
st:=memstat()
!has(st,"allocs"),has(st,"live_bytes"),has(st,"peak_chunks"),jnum(st,"resets")>=1
!tlsset("user","krishna"),tlsget("user"),tlsget("missing")==""
tlsset("user","arya")
!tlsget("user")
!krdechunk("4\r\nWiki\r\n5\r\npedia\r\n0\r\nX-T: 1\r\n\r\nREST",1048576)
!krdechunk("zz\r\nabc\r\n",1048576)[0],krdechunk("4\r\nWi",1048576)[0]
!krdechunk("4\r\nWiki\r\n0\r\n\r\n",3)[0]
resp:=krchunked(200,"text/plain","hello")
!has(resp,"Transfer-Encoding: chunked"),has(resp,"5\r\nhello\r\n0\r\n\r\n")
!krhexnum(255),krhexnum(0),krhexval("ff"),krhexval("zz")
