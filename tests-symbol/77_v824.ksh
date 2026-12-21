# v8.24: pure-KSHANA path helpers kpath
&"../stdlib/kpath.ksh"
!kpnorm("/a/b/../c//./d"),kpjoin("/a/b","c"),kprel("/a/b","/a/c/d")
!kpstem("/a/b.txt"),kpabs("/x")
