!sh("echo hello"),shc("exit 3"),shc("true"),sh("printf 'x\\ny\\n'")
!sh("exit 2")=="",fe()!=""
!fw("/tmp/kshana_http_test.json","{\"a\":1}")
# v6.4 security: hget/hcode sirf http/https -- file:// blocked hai
!hget("file:///tmp/kshana_http_test.json")=="",hcode("file:///tmp/kshana_http_test.json")
!hget("file:///tmp/kshana_no_such_zzz")=="",fe()!=""
!hpost("zzz://invalid","{}")=="",fe()!=""
