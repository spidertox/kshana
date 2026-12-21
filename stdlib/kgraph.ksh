# kgraph.ksh — graph algorithms in pure KSHANA (v8.30.0).
# Import:  &"stdlib/kgraph.ksh"       (path relative to your file)
# Graph = map node -> array of neighbor names (mas).
# Weighted graph = map "a>b" -> int weight (mi), see kgdijkstra.
# API:
#   kgbfs(g,start):as       BFS order (reachable only)
#   kgdfs(g,start):as       DFS preorder
#   kgpath(g,from,to):as    shortest unweighted path, [] if none
#   kgtopo(g):as            topological order, [] if cycle
#   kgdijkstra(w,from,to):ai  [distance] or [] if unreachable;
#                             w keys "a>b", weights >= 0
#   kgreach(g,start):as     sorted reachable set incl start
$kgneighbors(g:mas,node:s):as{
?mhas(g,node){^g[node]}
^[]
}
$kgbfs(g:mas,start:s):as{
seen:mi:={start:1}
order:as:=[]
queue:as:=[start]
head:=0
~head<|queue|{
node:=queue[head]
head+=1
order<<node
@nb:kgneighbors(g,node){
?!mhas(seen,nb){
seen[nb]:=1
queue<<nb
}
}
}
^order
}
$kgdfs(g:mas,start:s):as{
seen:mi:={}
order:as:=[]
stack:as:=[start]
~|stack|>0{
node:=pop(stack)
?mhas(seen,node){~~}
seen[node]:=1
order<<node
nbs:=kgneighbors(g,node)
i:=|nbs|-1
~i>=0{
stack<<nbs[i]
i-=1
}
}
^order
}
$kgpath(g:mas,from:s,to:s):as{
?from==to{^[from]}
prev:ms:={}
seen:mi:={from:1}
queue:as:=[from]
head:=0
~head<|queue|{
node:=queue[head]
head+=1
@nb:kgneighbors(g,node){
?!mhas(seen,nb){
seen[nb]:=1
prev[nb]:=node
?nb==to{
path:as:=[to]
cur:=to
~cur!=from{
cur:=prev[cur]
path:=[cur]+path
}
^path
}
queue<<nb
}
}
}
^[]
}
$kgtopo(g:mas):as{
# Kahn; nodes = keys + neighbors
indeg:mi:={}
@node:mkeys(g){
?!mhas(indeg,node){indeg[node]:=0}
@nb:g[node]{
?mhas(indeg,nb){indeg[nb]+=1}:{indeg[nb]:=1}
}
}
queue:as:=[]
@node:mkeys(indeg){?indeg[node]==0{queue<<node}}
sort(queue)
order:as:=[]
head:=0
~head<|queue|{
node:=queue[head]
head+=1
order<<node
@nb:kgneighbors(g,node){
indeg[nb]-=1
?indeg[nb]==0{queue<<nb}
}
}
?|order|!=|indeg|{^[]}
^order
}
$kgdijkstra(w:mi,from:s,to:s):ai{
?from==to{^[0]}
dist:mi:={from:0}
done:mi:={}
~true{
# pick undone node with min dist (small graphs: O(n^2))
best:=""
bestd:=0
@node:mkeys(dist){
?!mhas(done,node)&& (best==""||dist[node]<bestd){
best:=node
bestd:=dist[node]
}
}
?best==""{^[]}
?best==to{^[bestd]}
done[best]:=1
@edge:mkeys(w){
parts:=sp(edge,">")
?|parts|==2&&parts[0]==best{
nd:=bestd+w[edge]
?!mhas(dist,parts[1])||nd<dist[parts[1]]{
dist[parts[1]]:=nd
}
}
}
}
^[]
}
$kgreach(g:mas,start:s):as{
out:=kgbfs(g,start)
sort(out)
^out
}
