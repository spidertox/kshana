# v812.ksh — v8.12 demo: kurl URL handling in pure KSHANA.
&"../stdlib/kurl.ksh"
m:=kuparse("https://example.com/search?q=kshana+lang")
!"host:",m["host"],"query:",kuquery(m["query"])["q"]
