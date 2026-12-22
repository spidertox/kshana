# v8.61 demo: kpop3 POP3 client (pure KSHANA).
# stdlib/kpop3.ksh speaks POP3 over the TCP/TLS builtins: +OK/-ERR
# status lines, multiline dot-unstuffing, CAPA discovery, APOP
# digest, USER/PASS, STAT/LIST/UIDL/RETR/TOP/DELE/RSET, STLS
# (STARTTLS) via tlsstart and implicit TLS. This demo is offline:
# it parses a canned greeting, unstuffs a multiline payload and
# reads a header. Live use:
#   c:=kpopconnecttls("pop.example.com",995,10000,true)
#   c=kpoplogin(c,"me@example.com","secret")
#   c=kpopstat(c)
#   c=kpopretr(c,1)
#   !c.ok,c.count,c.msgs[0].headers
&"stdlib/kpop3.ksh"
!"apop ts:",kpopts("+OK POP3 ready <1896.697170952@dbc.mtview.ca.us>")
!"unstuffed:",kpopdotunstuff("Subject: hi\r\n..dot line\r\nplain")
!"subject:",kpopheader("Subject: hello\r\nFrom: a@b.c\r\n\r\n","subject")
