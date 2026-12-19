$sq(x){^x*x}$big(x){^x>2}$add(a,b){^a+b}$cat(a:s,b:s):s{^a+b}
!map([1,2,3],sq),flt([1,2,3,4],big),red([1,2,3,4],0,add)
!red(["a","b","c"],"",cat),idx([10,20,30],20),idx([10,20],99)
