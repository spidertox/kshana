# ktrie.ksh — prefix trie in pure KSHANA (v8.32.0).
# Import:  &"stdlib/ktrie.ksh"        (path relative to your file)
# Node pool representation: parallel arrays (children map per
# node keyed by char -> node index, terminal flag array).
# API:
#   ktrnew():KTrie
#   t.add(word)  t.has(word):b  t.hasprefix(p):b
#   t.complete(p):as   all words with prefix p, sorted
#   t.size():i         distinct words
%KTrie{kids:ami,end:ai,count:ai}
$ktrnew():KTrie{
kids:ami:=[{}]
^KTrie{kids,[0],[0]}
}
$KTrie.add(word:s){
node:=0
@i:0..|word|-1{
c:=word[i]
?mhas(self.kids[node],c){
node:=self.kids[node][c]
}:{
self.kids<<{}
self.end<<0
self.kids[node][c]:=|self.kids|-1
node:=|self.kids|-1
}
}
?self.end[node]==0{
self.end[node]:=1
self.count[0]+=1
}
}
$KTrie.find(word:s):i{
node:=0
@i:0..|word|-1{
?mhas(self.kids[node],word[i]){
node:=self.kids[node][word[i]]
}:{
^-1
}
}
^node
}
$KTrie.has(word:s):b{
node:=self.find(word)
?node<0{^false}
^self.end[node]==1
}
$KTrie.hasprefix(p:s):b{^self.find(p)>=0}
$KTrie.size():i{^self.count[0]}
$KTrie.complete(p:s):as{
node:=self.find(p)
?node<0{^[]}
out:as:=[]
# iterative DFS with explicit stack of [node, prefix] pairs
stackn:ai:=[node]
stackp:as:=[p]
~|stackn|>0{
n:=pop(stackn)
pre:=pop(stackp)
?self.end[n]==1{out<<pre}
chars:=mkeys(self.kids[n])
sort(chars)
i:=|chars|-1
~i>=0{
stackn<<self.kids[n][chars[i]]
stackp<<pre+chars[i]
i-=1
}
}
sort(out)
^out
}
