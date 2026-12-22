# v8.60: kimap pure helpers (offline).
&"stdlib/kimap.ksh"
!kimquote("plain"),kimparsecaps("* CAPABILITY IMAP4rev1 STARTTLS"),kimparsesearch("* SEARCH 3 7")
!kimseq_ok("1,3:5"),kimseq_ok(""),kimheader("From: a@b.c\r\nSubject: x\r\n\r\n","from")
v:="v8.60.0"
!v,|v|
