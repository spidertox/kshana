# v8.7: pure-KSHANA stdlib kcli + klog
&"../stdlib/kcli.ksh"
&"../stdlib/klog.ksh"
kcparse(["--name","krishna","--fast","-abc","-o=out.txt","file1","--","-x"])
!kcget("name","?"),kchas("fast"),kchas("b"),kcget("o","?")
!kcpos(),kcknown(["name","fast","a","b","c","o"])
!kllabel(0),kllabel(1),kllabel(2),kllabel(3)
