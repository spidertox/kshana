# v8.59: ksmtp pure helpers + tlsstart forms (offline).
&"stdlib/ksmtp.ksh"
!ksmb64("user"),ksmb64("a"),ksmb64("ab"),ksmb64("abc"),ksmparse("250-a\r\n250 AUTH PLAIN").code
!ksmaddr_ok("a@b.c"),ksmaddr_ok("a b@c"),ksmaddr_ok(""),ksmdotstuff("x\n.y")=="x\r\n..y\r\n"
!tlsstart(-1,"example.com"),tlserr(),tlsstarti(-1,"example.com")
v:="v8.59.0"
!v,|v|
