# v8.60 demo: kimap IMAP client (pure KSHANA).
# stdlib/kimap.ksh speaks IMAP over the TCP/TLS builtins: tagged
# responses, untagged data, literal ({n}) parsing, capability
# discovery, LOGIN/SELECT/SEARCH/FETCH/STORE/EXPUNGE, STARTTLS
# via tlsstart and implicit TLS. This demo is offline: it parses
# canned capability/search lines and a header block. Live use:
#   c:=kimconnecttls("imap.example.com",993,10000,true)
#   c=kimlogin(c,"me@example.com","secret")
#   c=kimselect(c,"INBOX")
#   c=kimsearch(c,"UNSEEN")
#   c=kimfetch(c,"1","(UID FLAGS BODY[HEADER] BODY[TEXT])")
#   !c.ok,c.exists,c.ids,c.msgs[0].headers
&"stdlib/kimap.ksh"
!"imap caps:",kimparsecaps("* OK [CAPABILITY IMAP4rev1 STARTTLS AUTH=PLAIN] ready")
!"search:",kimparsesearch("* SEARCH 2 5 9"),kimseq_ok("1:*")
!"subject:",kimheader("Subject: hello\r\nFrom: a@b.c\r\n\r\n","subject")
