# v839.ksh — v8.39 demo: LSP file-URI percent-encoding.
# Both language servers canonicalize file URIs (RFC 3986): every byte
# except unreserved, "/" and the Windows drive ":" becomes %XX, so
# space/#/%/+/Hindi paths match between client and server.
$enc839(p:s):s{
tab:="0123456789ABCDEF"
out:="file://"
@k:0..|p|-1{
c:=ord(p,k)
ch:=p[k]
?has("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789/._-~",ch){out+=ch}:{out+="%"+tab[c/16]+tab[c%16]}
}
^out
}
!enc839("/tmp/my proj #1/a+b.ksh")
!enc839("/tmp/हिंदी/फ़ाइल.ksh")
