# v8.65 demo: string/JSON/sort performance round (Phases 1-3).
# |expr| and len(expr) now evaluate expr exactly once (before,
# |sp(s,",")| ran split twice); int sort is a radix sort, float/
# string/bool sort is an inline introsort, and the old int
# comparator overflowed on extreme values (sort was wrong).
# JSON string decode has a no-escape fast path and key lookup
# compares the raw key slice instead of decoding every key.
calls:=0
$mk():ai{*calls;calls+=1;^[3,1,2]}
!"len evaluates once:",|mk()|,calls
a:ai:=[5,-1,9223372036854775807,-9223372036854775807,0]
sort(a)
!"sorted extremes:",a
w:as:=["pear","apple","fig"]
sort(w)
!"sorted words:",w
js:="{\"name\":\"krishna\",\"age\":21,\"addr\":{\"city\":\"Patna\"}}"
!"json:",jget(js,"name"),jget(js,"age"),jget(js,"addr.city"),jkeys(js)
st:=jn(["item-0","item-1","item-2"],",")
!"string:",st,|sp(st,",")|,cnt(st,"item-")
!"divmod:",17/5,17%5,-17%5
