# v833.ksh — v8.33 demo: klru LRU cache in pure KSHANA.
&"../stdlib/klru.ksh"
c:=klrunew(2)
c.put("user:1","Krishna")
c.put("user:2","Shiv")
!"get user:1:",c.get("user:1")
c.put("user:3","Arya")
!"keys LRU->MRU:",c.keys(),"user:2 cached:",c.has("user:2")
