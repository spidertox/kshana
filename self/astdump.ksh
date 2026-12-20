&"lexlib.ksh"
&"astlib.ksh"
src:=fr(args()[0])
root:=parseprog(src)
?pfailed{err(perrmsg+" @"+ts(perrline)+":"+ts(perrcol));^^1}
!dumpast(root)
