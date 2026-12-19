&"mod/store.ksh"
$pending(t:Task):b{^!t.done}
$mins(t:Task):i{^t.mins}
$add(a,b){^a+b}
tasks:=[Task{"design",true,30},Task{"code",false,90},Task{"test",false,45}]
@i:0..|tasks|-1{!label(tasks[i])}
open:=flt(tasks,pending);!|open|,"open tasks"
total:=red(map(tasks,mins),0,add);!total,"minutes total"
?=total{165{!"plan ready"}:{!"plan changed"}}
!fw("/tmp/kshana_app_plan.txt","total="+ts(total)+"\n"),fr("/tmp/kshana_app_plan.txt")
