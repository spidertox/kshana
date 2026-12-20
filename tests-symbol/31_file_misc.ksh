fw("/tmp/kshana-v6-test.txt","hello")
!fsz("/tmp/kshana-v6-test.txt"),fmtm("/tmp/kshana-v6-test.txt")>0
!fsz("/tmp/kshana-no-such-file-xyz"),fe()!=""
!suf(apth("/tmp/kshana-v6-test.txt"),"kshana-v6-test.txt")
!tmpd()!="",home()!="",exe()!=""
!rvs("abc"),cap("kshana")
rm("/tmp/kshana-v6-test.txt")
