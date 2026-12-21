# v8.39: LSP URI percent-encoding (canonical form demo)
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
!enc839("/tmp/100%/x?y.ksh")
