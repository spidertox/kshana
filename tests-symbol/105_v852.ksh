# v8.52: package + router security round 2 -- strict router
# parsing, krstaticpath containment, header cleaning. Full
# coverage (sockets, symlink packages, publish) is in
# run_v852_tests.py.
&"../stdlib/kweb.ksh"
!kr_readtimeout
!krstaticpath("www","/css/site.css")
!krstaticpath("www","/../secret.txt")==""
!krstaticpath("www","/%2e%2e%2fsecret.txt")==""
!krstaticpath("www","/a/b/../../c.txt")
!krstaticpath("www","/a/../../c.txt")==""
!krcleanhdr("a\r\nb")
!krtoken("content-length"),krtoken("bad name"),krtoken("")
d:=krdechunk("5;ext=1\r\nhello\r\n0\r\nX-T: ok\r\n\r\nrest",1024)
!d[0],d[1],d[2]
!krdechunk("5\r\nhello\r\n0\r\nBad Trailer\r\n\r\n",1024)[0]
!krdechunk("zz\r\nhello\r\n",1024)[0]
