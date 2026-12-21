# kuf.ksh — union-find (disjoint set) in pure KSHANA (v8.36.0).
# Import:  &"stdlib/kuf.ksh"         (path relative to your file)
# Path compression + union by size over elements 0..n-1.
# API:
#   kufnew(n):KUF
#   u.union(a,b):b  true if merged, false if already same set
#   u.find(a):i     root representative
#   u.connected(a,b):b
#   u.components():i  u.size(a):i  set size of a's component
%KUF{parent:ai,sz:ai,ncomp:ai}
$kufnew(n:i):KUF{
?n<0{n:=0}
parent:ai:=[]
sz:ai:=[]
@i:0..n-1{parent<<i;sz<<1}
^KUF{parent,sz,[n]}
}
$KUF.find(a:i):i{
root:=a
~self.parent[root]!=root{root:=self.parent[root]}
~self.parent[a]!=root{
nxt:=self.parent[a]
self.parent[a]:=root
a:=nxt
}
^root
}
$KUF.union(a:i,b:i):b{
ra:=self.find(a)
rb:=self.find(b)
?ra==rb{^false}
?self.sz[ra]<self.sz[rb]{t:=ra;ra:=rb;rb:=t}
self.parent[rb]:=ra
self.sz[ra]+=self.sz[rb]
self.ncomp[0]-=1
^true
}
$KUF.connected(a:i,b:i):b{^self.find(a)==self.find(b)}
$KUF.components():i{^self.ncomp[0]}
$KUF.size(a:i):i{^self.sz[self.find(a)]}
