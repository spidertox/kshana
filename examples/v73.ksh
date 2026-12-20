# v7.3 demo: arena scoped reset + stats, thread-local slots.
# Long-running agent loop pattern: mark, work, reset — memory stays
# bounded instead of growing for the whole process lifetime.
@round:0..4{
m:=memmark()
big:=""
@i:0..999{big+=rpt("data",250)}
!"round",round,"built",|big|,"bytes, freed",memreset(m)
}
!"stats",memstat()
# leak report at exit: KSHANA_MEM_REPORT=1 kshana run examples/v73.ksh

# thread-local slots: each spn thread sees its own value
tlsset("who","main")
$worker(id:i):i{
tlsset("who","worker-"+ts(id))
slp(10)
?tlsget("who")=="worker-"+ts(id){^1}
^0
}
h1:=spn(worker,1)
h2:=spn(worker,2)
!"workers ok",join(h1)+join(h2),"main still",tlsget("who")
