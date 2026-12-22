# v8.61: kpop3 pure helpers (offline).
&"stdlib/kpop3.ksh"
!kpopts("+OK ready <1.2@pop.example>"),kpopapopdigest("<1.2@pop.example>","pw")
!kpopdotunstuff("..a\r\nb"),kpopheader("From: a@b.c\r\nSubject: x\r\n\r\n","from")
v:="v8.61.0"
!v,|v|
