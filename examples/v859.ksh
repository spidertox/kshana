# v8.59 demo: ksmtp SMTP client + tlsstart STARTTLS upgrade.
# stdlib/ksmtp.ksh speaks SMTP in pure KSHANA: multiline EHLO
# replies, AUTH PLAIN/LOGIN, MAIL/RCPT/DATA with dot-stuffing,
# STARTTLS via the new tlsstart(fd,host) builtin (verify by
# default, tlsstarti = explicit insecure) and implicit TLS.
# This demo is offline: it parses a canned multiline reply and
# dot-stuffs a message. Live use:
#   msg:=ksmmsg("me@example.com","you@example.com","hi","body")
#   c:=ksmsend2("smtp.example.com",587,"myhost","me@example.com",
#               ["you@example.com"],msg,10000,"starttls","me","secret")
#   !c.ok,c.accepted,c.err
&"stdlib/ksmtp.ksh"
r:=ksmparse("250-mail.example\r\n250-STARTTLS\r\n250 AUTH PLAIN LOGIN")
!"smtp:",r.code,r.lines[1],r.text
!"b64:",ksmb64("user"),ksmaddr_ok("me@example.com")
!ksmdotstuff("hello\n.dotted line\nbye")
