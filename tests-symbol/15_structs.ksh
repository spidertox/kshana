%Point{x:i,y:i}
%Rect{origin:Point,w:i,h:i,tags:as}
$area(r:Rect):i{^r.w*r.h}
$move(p:Point,dx:i):Point{p.x+=dx;^p}
r:=Rect{Point{1,2},3,4,["a","b"]};!r,area(r),r.origin.x
p:=move(r.origin,10);!p,p==Point{11,2},p!=r.origin
r.w++;!r.w
