# v87.ksh — v8.7 demo: kcli argument parsing + klog levels.
&"../stdlib/kcli.ksh"
&"../stdlib/klog.ksh"
kcparse(args())
!"name:",kcget("name","world"),"fast:",kchas("fast")
klinfo("demo started")
