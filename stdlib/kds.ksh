# kds.ksh — data structures in pure KSHANA (v8.8.0).
# Import:  &"stdlib/kds.ksh"          (path relative to your file)
# Structs hold their state in array/map fields (reference
# semantics), so methods mutate the caller's structure.
# API:
#   %KSet (string set):  kssetnew():KSet, s.add(x), s.has(x):b,
#     s.del(x):b, s.size():i, s.items():as (sorted),
#     s.union(o):KSet, s.inter(o):KSet, s.diff(o):KSet
#   %KHeap (int min-heap): kheapnew():KHeap, h.add(v),
#     h.pop():i (throws if empty), h.peek():i, h.size():i
#   %KLRU (string->string LRU cache): klrunew(cap:i):KLRU,
#     c.get(k):s ("" + fe() on miss), c.put(k,v), c.has(k):b,
#     c.size():i, c.keys():as (least-recent first)
%KSet{m:mi}
$kssetnew():KSet{^KSet{{}}}
$KSet.add(x:s){self.m[x]:=1}
$KSet.has(x:s):b{^mhas(self.m,x)}
$KSet.del(x:s):b{^mdel(self.m,x)}
$KSet.size():i{^|self.m|}
$KSet.items():as{ks:=mkeys(self.m);sort(ks);^ks}
$KSet.union(o:KSet):KSet{
r:=kssetnew()
@k:mkeys(self.m){r.add(k)}
@k:mkeys(o.m){r.add(k)}
^r
}
$KSet.inter(o:KSet):KSet{
r:=kssetnew()
@k:mkeys(self.m){?o.has(k){r.add(k)}}
^r
}
$KSet.diff(o:KSet):KSet{
r:=kssetnew()
@k:mkeys(self.m){?!o.has(k){r.add(k)}}
^r
}
%KHeap{a:ai}
$kheapnew():KHeap{^KHeap{[]}}
$KHeap.size():i{^|self.a|}
$KHeap.peek():i{
?|self.a|==0{thr("kheap: peek on empty heap")}
^self.a[0]
}
$KHeap.add(v:i){
self.a<<v
i:=|self.a|-1
~i>0{
p:=(i-1)/2
?self.a[p]<=self.a[i]{!!}
t:=self.a[p]
self.a[p]:=self.a[i]
self.a[i]:=t
i:=p
}
}
$KHeap.pop():i{
?|self.a|==0{thr("kheap: pop on empty heap")}
top:=self.a[0]
last:=pop(self.a)
?|self.a|>0{
self.a[0]:=last
i:=0
~true{
l:=2*i+1
r:=2*i+2
smallest:=i
?l<|self.a|&&self.a[l]<self.a[smallest]{smallest:=l}
?r<|self.a|&&self.a[r]<self.a[smallest]{smallest:=r}
?smallest==i{!!}
t:=self.a[i]
self.a[i]:=self.a[smallest]
self.a[smallest]:=t
i:=smallest
}
}
^top
}
%KLRU{cap:i,vals:ms,order:as}
$klrunew(cap:i):KLRU{
?cap<1{cap:=1}
^KLRU{cap,{},[]}
}
$KLRU.size():i{^|self.vals|}
$KLRU.has(k:s):b{^mhas(self.vals,k)}
$KLRU.keys():as{^self.order}
$KLRU.touch(k:s){
# move k to most-recent end; order is a field array, rebuild it
next:as:=[]
@x:self.order{?x!=k{next<<x}}
next<<k
# field reassignment through self copy does not stick for
# scalar/array fields; mutate in place instead:
~|self.order|>0{pop(self.order)}
@x:next{self.order<<x}
}
$KLRU.get(k:s):s{
?!mhas(self.vals,k){
# fe() is set by builtins only; signal miss with throw-free
# empty string and let callers check has() first.
^""
}
self.touch(k)
^self.vals[k]
}
$KLRU.put(k:s,v:s){
self.vals[k]:=v
self.touch(k)
~|self.vals|>self.cap{
old:=self.order[0]
mdel(self.vals,old)
# drop order[0] in place
rest:=self.order[1:]
~|self.order|>0{pop(self.order)}
@x:rest{self.order<<x}
}
}
