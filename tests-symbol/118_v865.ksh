# v8.65: single-eval length, radix/introsort, JSON fast paths.
calls:=0
$mk():ai{*calls;calls+=1;^[3,1,2]}
!|mk()|,len(mk()),calls
a:ai:=[5,-1,0,5,9223372036854775807,-9223372036854775807,3,-1]
sort(a);!a
d:af:=[3.5,-1.25,0.0,2.75,-1.25]
sort(d);!d
w:as:=["pear","apple","fig","apple",""]
sort(w);!w
e:ab:=[true,false,true,false]
sort(e);!e
js:="{\"a\\u0062c\":1,\"abc\":2,\"plain\":\"hello\"}"
!jget(js,"abc"),jget(js,"plain"),jkeys(js)
!|sp("a,b,c",",")|,cnt("aaaa","aa"),17/5,17%5,-17%5
v:="v8.65.0"
!v,|v|
