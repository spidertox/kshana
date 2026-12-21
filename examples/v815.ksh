# v815.ksh — v8.15 demo: kglob matching in pure KSHANA.
&"../stdlib/kglob.ksh"
files:as:=["main.ksh","src/util.ksh","README.md"]
!"ksh files:",kgfilter("**/*.ksh",files)
