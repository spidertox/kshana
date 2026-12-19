$prime(n){?n<2{^false}d:=2;~d*d<=n{?n%d==0{^false}d++}^true}c:=0;@i:2..100{?prime(i){c++}}!c
