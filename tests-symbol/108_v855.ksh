# v8.55: agent error ergonomics -- canonical forms the new hints
# teach (ts() conversion, a<<v push, |a| length, method list).
# Error snapshots are pinned in run_v855_tests.py.
!"errors",40+2
%Point{x:i,y:i}
$Point.dist2():i{^self.x*self.x+self.y*self.y}
p:=Point{3,4}
!p.dist2()
a:=[3,1,2];a<<4;sort(a);!a,|a|
!"n="+ts(42)
