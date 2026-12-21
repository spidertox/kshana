# v8.15: pure-KSHANA glob matching kglob
&"../stdlib/kglob.ksh"
!kgmatch("*.ksh","main.ksh"),kgmatch("*.ksh","src/main.ksh"),kgmatch("**/*.ksh","src/main.ksh")
!kgmatch("file?.txt","file1.txt"),kgmatch("[a-c]x","bx"),kgmatch("[!a-c]x","bx")
!kgfilter("*.md",["a.md","b.txt","c.md"])
