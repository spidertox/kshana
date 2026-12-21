# kqueue.ksh — deque/ring buffer in pure KSHANA (v8.27.0).
# Import:  &"stdlib/kqueue.ksh"       (path relative to your file)
# %KDeque string deque with head index (amortized O(1) ends,
# compaction when head passes half the backing array).
# API:
#   kqnew():KDeque
#   q.addback(x) q.addfront(x) q.popfront():s q.popback():s
#   q.peekfront():s q.peekback():s q.size():i q.items():as
#   pop/peek on empty throw (catchable)
# %KRing fixed-capacity ring (oldest overwritten):
#   krringnew(cap):KRing  r.add(x) r.items():as (oldest first)
#   r.size():i r.full():b
%KDeque{a:as,head:ai}
$kqnew():KDeque{^KDeque{[],[0]}}
$KDeque.size():i{^|self.a|-self.head[0]}
$KDeque.addback(x:s){self.a<<x}
$KDeque.addfront(x:s){
?self.head[0]>0{
self.head[0]-=1
self.a[self.head[0]]:=x
}:{
# rebuild with headroom
next:as:=[]
@k:0..7{next<<""}
next<<x
@k:self.head[0]..|self.a|-1{next<<self.a[k]}
~|self.a|>0{pop(self.a)}
@v:next{self.a<<v}
self.head[0]:=8
}
}
$KDeque.compact(){
?self.head[0]>16&&self.head[0]*2>=|self.a|{
next:as:=[]
@k:self.head[0]..|self.a|-1{next<<self.a[k]}
~|self.a|>0{pop(self.a)}
@v:next{self.a<<v}
self.head[0]:=0
}
}
$KDeque.popfront():s{
?self.size()==0{thr("kqueue: popfront on empty deque")}
v:=self.a[self.head[0]]
self.head[0]+=1
self.compact()
^v
}
$KDeque.popback():s{
?self.size()==0{thr("kqueue: popback on empty deque")}
^pop(self.a)
}
$KDeque.peekfront():s{
?self.size()==0{thr("kqueue: peekfront on empty deque")}
^self.a[self.head[0]]
}
$KDeque.peekback():s{
?self.size()==0{thr("kqueue: peekback on empty deque")}
^self.a[|self.a|-1]
}
$KDeque.items():as{
out:as:=[]
@k:self.head[0]..|self.a|-1{out<<self.a[k]}
^out
}
%KRing{cap:i,buf:as,pos:ai,count:ai}
$krringnew(cap:i):KRing{
?cap<1{cap:=1}
buf:as:=[]
@k:0..cap-1{buf<<""}
^KRing{cap,buf,[0],[0]}
}
$KRing.add(x:s){
self.buf[self.pos[0]]:=x
self.pos[0]:=(self.pos[0]+1)%self.cap
?self.count[0]<self.cap{self.count[0]+=1}
}
$KRing.size():i{^self.count[0]}
$KRing.full():b{^self.count[0]>=self.cap}
$KRing.items():as{
out:as:=[]
start:=0
?self.full(){start:=self.pos[0]}
@k:0..self.count[0]-1{
out<<self.buf[(start+k)%self.cap]
}
^out
}
