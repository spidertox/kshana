# klru.ksh — LRU cache in pure KSHANA (v8.33.0).
# Import:  &"stdlib/klru.ksh"        (path relative to your file)
# String -> string cache, capacity-bounded; get/put promote to
# most-recently-used, put evicts least-recently-used when full.
# API:
#   klrunew(cap):KLRU       cap<1 treated as 1
#   c.put(k,v)  c.get(k):s  "" on miss (promotes on hit)
#   c.has(k):b              no promotion
#   c.del(k):b  c.keys():as LRU -> MRU order
#   c.size():i  c.cap():i  c.clear()
%KLRU{keys:as,vals:as,capv:ai}
$klrunew(cap:i):KLRU{
?cap<1{cap:=1}
^KLRU{[],[],[cap]}
}
$KLRU.find(k:s):i{
@i:0..|self.keys|-1{?self.keys[i]==k{^i}}
^-1
}
$KLRU.touch(i:i){
k:=self.keys[i]
v:=self.vals[i]
j:=i
~j<|self.keys|-1{
self.keys[j]:=self.keys[j+1]
self.vals[j]:=self.vals[j+1]
j+=1
}
self.keys[|self.keys|-1]:=k
self.vals[|self.vals|-1]:=v
}
$KLRU.drop(i:i){
j:=i
~j<|self.keys|-1{
self.keys[j]:=self.keys[j+1]
self.vals[j]:=self.vals[j+1]
j+=1
}
pop(self.keys)
pop(self.vals)
}
$KLRU.put(k:s,v:s){
i:=self.find(k)
?i>=0{self.vals[i]:=v;self.touch(i);^}
?|self.keys|>=self.capv[0]{self.drop(0)}
self.keys<<k
self.vals<<v
}
$KLRU.get(k:s):s{
i:=self.find(k)
?i<0{^""}
v:=self.vals[i]
self.touch(i)
^v
}
$KLRU.has(k:s):b{^self.find(k)>=0}
$KLRU.del(k:s):b{
i:=self.find(k)
?i<0{^false}
self.drop(i)
^true
}
$KLRU.keys():as{^self.keys}
$KLRU.size():i{^|self.keys|}
$KLRU.cap():i{^self.capv[0]}
$KLRU.clear(){@i:0..|self.keys|-1{pop(self.keys);pop(self.vals)}}
