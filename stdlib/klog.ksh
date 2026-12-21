# klog.ksh — leveled logging in pure KSHANA (v8.7.0).
# Import:  &"stdlib/klog.ksh"         (path relative to your file)
# Lines go to stderr via err() (stdout stays clean for data),
# optionally mirrored to a file. Format:
#   2026-12-20 21:00:00 [INFO] message
# Levels: 0=debug 1=info 2=warn 3=error. Default min level info;
# KSHANA_LOG env (debug/info/warn/error) overrides at import.
# API:
#   kllevel(n:i)        set minimum level
#   klfile(path:s)      also append to file ("" disables)
#   kldebug/klinfo/klwarn/klerror(msg:s)
#   klfmt(level:i,msg:s):s   formatted line (no newline)
kl_min:i:=1
kl_path:s:=""
$kllevel(n:i){
*kl_min
kl_min:=n
}
$klfile(path:s){
*kl_path
kl_path:=path
}
$kllabel(level:i):s{
?level<=0{^"DEBUG"}
?level==1{^"INFO"}
?level==2{^"WARN"}
^"ERROR"
}
$klfmt(level:i,msg:s):s{
^date("%Y-%m-%d %H:%M:%S")+" ["+kllabel(level)+"] "+msg
}
$klwrite(level:i,msg:s){
?level<kl_min{^}
line:=klfmt(level,msg)
err(line)
?kl_path!=""{fa(kl_path,line+"\n")}
}
$kldebug(msg:s){klwrite(0,msg)}
$klinfo(msg:s){klwrite(1,msg)}
$klwarn(msg:s){klwrite(2,msg)}
$klerror(msg:s){klwrite(3,msg)}
# env override at import time
kl_env:=env("KSHANA_LOG")
?kl_env=="debug"{kl_min:=0}
?kl_env=="info"{kl_min:=1}
?kl_env=="warn"{kl_min:=2}
?kl_env=="error"{kl_min:=3}
