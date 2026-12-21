# kheap.ksh — priority queue (min-heap) in pure KSHANA (v8.35.0).
# Import:  &"stdlib/kheap.ksh"       (path relative to your file)
# Int priority + string payload; smallest priority pops first.
# Equal priorities pop in unspecified order.
# API:
#   khpnew():KHeap
#   h.add(prio,val)  h.pop():s "" when empty  h.peek():s
#   h.peekprio():i    -1 when empty
#   h.size():i  h.empty():b
%KHeap{prios:ai,vals:as}
$khpnew():KHeap{^KHeap{[],[]}}
$KHeap.swap(i:i,j:i){
tp:=self.prios[i];self.prios[i]:=self.prios[j];self.prios[j]:=tp
tv:=self.vals[i];self.vals[i]:=self.vals[j];self.vals[j]:=tv
}
$KHeap.add(prio:i,val:s){
self.prios<<prio
self.vals<<val
i:=|self.prios|-1
~i>0{
p:=(i-1)/2
?self.prios[p]<=self.prios[i]{^}
self.swap(i,p)
i:=p
}
}
$KHeap.pop():s{
?|self.prios|==0{^""}
top:=self.vals[0]
last:=|self.prios|-1
self.prios[0]:=self.prios[last]
self.vals[0]:=self.vals[last]
pop(self.prios)
pop(self.vals)
i:=0
~true{
l:=2*i+1
r:=l+1
m:=i
?l<|self.prios|&&self.prios[l]<self.prios[m]{m:=l}
?r<|self.prios|&&self.prios[r]<self.prios[m]{m:=r}
?m==i{^top}
self.swap(i,m)
i:=m
}
^top
}
$KHeap.peek():s{?|self.vals|==0{^""}^self.vals[0]}
$KHeap.peekprio():i{?|self.prios|==0{^-1}^self.prios[0]}
$KHeap.size():i{^|self.prios|}
$KHeap.empty():b{^|self.prios|==0}
