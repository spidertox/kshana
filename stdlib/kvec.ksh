# kvec.ksh — float vector math in pure KSHANA (v8.29.0).
# Import:  &"stdlib/kvec.ksh"         (path relative to your file)
# Vectors are af. Shape errors throw (catchable).
# API:
#   kvadd/kvsub(a,b):af   kvscale(a,k:f):af
#   kvdot(a,b):f          kvnorm(a):f      kvunit(a):af
#   kvdist(a,b):f         kvcos(a,b):f     cosine similarity
#   kvcross(a,b):af       3D cross product
#   kvlerp(a,b,t:f):af    linear interpolation
#   kvsoftmax(a):af       numerically stable softmax
$kvneed(a:af,b:af){
?|a|!=|b|{thr("kvec: length mismatch")}
}
$kvadd(a:af,b:af):af{
kvneed(a,b)
out:af:=[]
@i:0..|a|-1{out<<a[i]+b[i]}
^out
}
$kvsub(a:af,b:af):af{
kvneed(a,b)
out:af:=[]
@i:0..|a|-1{out<<a[i]-b[i]}
^out
}
$kvscale(a:af,k:f):af{
out:af:=[]
@v:a{out<<v*k}
^out
}
$kvdot(a:af,b:af):f{
kvneed(a,b)
s:=0.0
@i:0..|a|-1{s+=a[i]*b[i]}
^s
}
$kvnorm(a:af):f{^sqrt(kvdot(a,a))}
$kvunit(a:af):af{
n:=kvnorm(a)
?n==0.0{thr("kvec: unit of zero vector")}
^kvscale(a,1.0/n)
}
$kvdist(a:af,b:af):f{^kvnorm(kvsub(a,b))}
$kvcos(a:af,b:af):f{
na:=kvnorm(a)
nb:=kvnorm(b)
?na==0.0||nb==0.0{thr("kvec: cosine of zero vector")}
^kvdot(a,b)/(na*nb)
}
$kvcross(a:af,b:af):af{
?|a|!=3|||b|!=3{thr("kvec: cross needs 3D vectors")}
^[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
}
$kvlerp(a:af,b:af,t:f):af{
kvneed(a,b)
out:af:=[]
@i:0..|a|-1{out<<a[i]+(b[i]-a[i])*t}
^out
}
$kvsoftmax(a:af):af{
?|a|==0{^[]}
mx:=a[0]
@v:a{?v>mx{mx:=v}}
out:af:=[]
s:=0.0
@v:a{
e:=exp(v-mx)
out<<e
s+=e
}
@i:0..|out|-1{out[i]/=s}
^out
}
