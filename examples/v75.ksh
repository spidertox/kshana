# v75.ksh — v7.5 demo: property-based + snapshot testing, raw TLS bytes.
# Run: kshana run examples/v75.ksh
&"../stdlib/kprop.ksh"
&"../stdlib/ksnap.ksh"
%Sq{tag:s}
$Sq.check(n:i):b{^n*n>=0}
%Rev{tag:s}
$Rev.check(s:s):b{^|rvs(s)|==|s|}
kpseed(42)
!kprun("square-nonneg",Sq{"x"},500,-10000,10000)
!kp_last
!kpruns("reverse-length",Rev{"x"},200,30)
!kp_last
!ksnap("v75-greet","namaste\nkshana 7.5","/tmp/kshana-snaps")
!ks_last
# tlssendb/tlsrecvb on an invalid handle: error-as-value, no crash
!tlssendb(-1,[1,0,255]),|tlsrecvb(-1,16)|
# migrate/deprecation: legacy code still compiles, check warns W210,
# `kshana migrate --write old.ksh` rewrites it to canonical form.
