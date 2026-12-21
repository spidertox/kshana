# kprog.ksh — progress bars + spinner in pure KSHANA (v8.23.0).
# Import:  &"stdlib/kprog.ksh"        (path relative to your file)
# API:
#   kpbar(done,total,width):s  "[####------] 40%" (width = cells)
#   kpeta(done,total,elapsed_ms):s  "eta 1m30s" / "eta --"
#   kpspin(frame):s            spinner char for frame counter
#   kpspark(vals:ai):s        unicode sparkline ▁▂▃▄▅▆▇█
$kpbar(done:i,total:i,width:i):s{
?width<1{width:=10}
?total<=0{total:=1}
?done<0{done:=0}
?done>total{done:=total}
filled:=done*width/total
pct:=done*100/total
^"["+rpt("#",filled)+rpt("-",width-filled)+"] "+ts(pct)+"%"
}
$kpeta(done:i,total:i,elapsed_ms:i):s{
?done<=0||total<=0{^"eta --"}
?done>=total{^"eta 0s"}
remain_ms:=elapsed_ms*(total-done)/done
secs:=remain_ms/1000
?secs<60{^"eta "+ts(secs)+"s"}
^"eta "+ts(secs/60)+"m"+ts(secs%60)+"s"
}
$kpspin(frame:i):s{
frames:as:=["|","/","-","\\"]
f:=frame%4
?f<0{f:=-f}
^frames[f]
}
$kpspark(vals:ai):s{
?|vals|==0{^""}
blocks:as:=["▁","▂","▃","▄","▅","▆","▇","█"]
lo:=vals[0]
hi:=vals[0]
@v:vals{
?v<lo{lo:=v}
?v>hi{hi:=v}
}
out:=""
@v:vals{
?hi==lo{
out+=blocks[3]
}:{
idx:=(v-lo)*7/(hi-lo)
out+=blocks[idx]
}
}
^out
}
