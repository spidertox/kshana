# v816.ksh — v8.16 demo: ktable ASCII table in pure KSHANA.
&"../stdlib/ktable.ksh"
h:as:=["lang","speed"]
rows:aas:=[["kshana","fast"],["python","slow"]]
!ktrender(h,rows)
