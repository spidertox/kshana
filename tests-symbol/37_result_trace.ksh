# v6.2: Result type + always-on stack trace
$divr(a:i,b:i):ri{?b==0{^bad("zero se divide")};^ok(a/b)}
$dbl(n:i):i{^n*2}
$inc(n:i):ri{^ok(n+1)}
r:=divr(10,3)
!r,r.ok,r.val
!r.orelse(-1),r.map(dbl),r.then(inc),r.must()
e:=divr(1,0)
!e,e.ok,e.err,e.orelse(-1)
!e.map(dbl),e.then(inc)
!r==ok(3),e==bad("zero se divide")
results:ari:=[ok(1),bad("x"),ok(3)]
@x:results{!x,x.orelse(0)}
$nilres():ri{?false{^ok(0)}}
nilr:=nilres()
!nilr,nilr.ok,nilr.err,nilr.orelse(7)
??{!e.must()}:{!ex()}
$inner():i{^1/0}
$mid():i{^inner()}
$outer():i{^mid()}
??{!outer()}:{!ex()}
!trace()
