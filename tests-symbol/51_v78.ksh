# v7.8: WASI guards (own regex, socket/dlopen error-as-value there);
# native behaviour unchanged: regex, try/catch, memstat
!rxf("foobar","foo|foobar"),rxm("a word b","\\bword\\b")
??{thr("boom")}:{!ex()}
x:=10
??{x/=0}:{!ex()}
!x,jnum(memstat(),"chunks")>=0
