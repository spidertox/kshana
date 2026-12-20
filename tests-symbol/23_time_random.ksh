seed(7);a:=rndi(1,1000000);seed(7);b:=rndi(1,1000000);!a==b,a>=1&&a<=1000000
seed(42);okv:=true;@i:1..100{v:=rndi(5,9);?(v<5)||(v>9){okv:=false}};!okv,rndi(3,3)
seed(1);r:=rnd();!r>=0.0&&r<1.0
!now()>1700000000,|today()|==10,rxm(today(),"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"),date("%Y")>="2026",clock()>0.0
t0:=clock();x:=0;@i:1..100000{x+=i};!clock()>=t0,x>0
