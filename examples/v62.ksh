# KSHANA v6.2 demo: embedding, interfaces, Result, always-on stack trace
%Animal{name:s,legs:i}
$Animal.speak():s{^self.name+" bolta hai"}
%Dog{+Animal,breed:s}
$Dog.speak():s{^self.name+" bhau bhau"}
d:=Dog{"rex",4,"lab"}
!d,d.speak(),d.Animal
%%Shape{area():i,name():s}
%Rect:Shape{w:i,h:i}
$Rect.area():i{^self.w*self.h}
$Rect.name():s{^"rect"}
%Circle:Shape{r:i}
$Circle.area():i{^3*self.r*self.r}
$Circle.name():s{^"circle"}
shapes:aShape:=[Rect{3,4},Circle{2}]
@s:shapes{!s.name(),s.area()}
$divr(a:i,b:i):ri{?b==0{^bad("zero se divide")};^ok(a/b)}
$dbl(n:i):i{^n*2}
!divr(10,2),divr(1,0).orelse(-1),divr(3,1).map(dbl)
$inner():i{^1/0}
$outer():i{^inner()}
??{!outer()}:{!ex(),trace()}
