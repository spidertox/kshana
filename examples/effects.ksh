# KSHANA effects (Phase 1): declare capabilities with #needs / #pure.
#pure
$parse(s:s):i{^|s|}
#needs Net
#fails NetError
$fetch(u:s):s{^hget(u)}
#needs Net Stdio
$show(u:s){!parse(fetch(u))}
!"effects example ok"
