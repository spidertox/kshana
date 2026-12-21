# kmatrix.ksh — small dense matrices in pure KSHANA (v8.28.0).
# Import:  &"stdlib/kmatrix.ksh"      (path relative to your file)
# Matrix = aaf (rows of float arrays). Shape errors throw.
# API:
#   kmshape(m):ai    [rows, cols]
#   kmadd/kmSub(a,b):aaf   (kmadd, kmsub)
#   kmmul(a,b):aaf   matrix multiply
#   kmvec(m,v:af):af matrix x vector
#   kmtranspose(m):aaf
#   kmdet(m):f       determinant (Gaussian elimination, any n)
#   kminv(m):aaf     inverse (Gauss-Jordan; throws if singular)
#   kmeye(n):aaf     identity
$kmshape(m:aaf):ai{
?|m|==0{^[0,0]}
cols:=|m[0]|
@row:m{?|row|!=cols{thr("kmatrix: ragged matrix")}}
^[|m|,cols]
}
$kmadd(a:aaf,b:aaf):aaf{
sa:=kmshape(a)
sb:=kmshape(b)
?sa[0]!=sb[0]||sa[1]!=sb[1]{thr("kmatrix: shape mismatch in add")}
out:aaf:=[]
@i:0..sa[0]-1{
row:af:=[]
@j:0..sa[1]-1{row<<a[i][j]+b[i][j]}
out<<row
}
^out
}
$kmsub(a:aaf,b:aaf):aaf{
sa:=kmshape(a)
sb:=kmshape(b)
?sa[0]!=sb[0]||sa[1]!=sb[1]{thr("kmatrix: shape mismatch in sub")}
out:aaf:=[]
@i:0..sa[0]-1{
row:af:=[]
@j:0..sa[1]-1{row<<a[i][j]-b[i][j]}
out<<row
}
^out
}
$kmmul(a:aaf,b:aaf):aaf{
sa:=kmshape(a)
sb:=kmshape(b)
?sa[1]!=sb[0]{thr("kmatrix: shape mismatch in mul")}
out:aaf:=[]
@i:0..sa[0]-1{
row:af:=[]
@j:0..sb[1]-1{
s:=0.0
@k:0..sa[1]-1{s+=a[i][k]*b[k][j]}
row<<s
}
out<<row
}
^out
}
$kmvec(m:aaf,v:af):af{
s:=kmshape(m)
?s[1]!=|v|{thr("kmatrix: shape mismatch in vec")}
out:af:=[]
@i:0..s[0]-1{
sum:=0.0
@j:0..s[1]-1{sum+=m[i][j]*v[j]}
out<<sum
}
^out
}
$kmtranspose(m:aaf):aaf{
s:=kmshape(m)
out:aaf:=[]
@j:0..s[1]-1{
row:af:=[]
@i:0..s[0]-1{row<<m[i][j]}
out<<row
}
^out
}
$kmeye(n:i):aaf{
out:aaf:=[]
@i:0..n-1{
row:af:=[]
@j:0..n-1{
?i==j{row<<1.0}:{row<<0.0}
}
out<<row
}
^out
}
$kmcopy(m:aaf):aaf{
out:aaf:=[]
@row:m{
r:af:=[]
@v:row{r<<v}
out<<r
}
^out
}
$kmdet(m:aaf):f{
s:=kmshape(m)
?s[0]!=s[1]{thr("kmatrix: det needs square matrix")}
n:=s[0]
a:=kmcopy(m)
det:=1.0
@col:0..n-1{
# pivot: largest abs in column
piv:=col
@r:col+1..n-1{
?abs(a[r][col])>abs(a[piv][col]){piv:=r}
}
?abs(a[piv][col])<1e-12{^0.0}
?piv!=col{
tmp:=a[col]
a[col]:=a[piv]
a[piv]:=tmp
det:=-det
}
det*=a[col][col]
@r:col+1..n-1{
factor:=a[r][col]/a[col][col]
@c:col..n-1{a[r][c]-=factor*a[col][c]}
}
}
^det
}
$kminv(m:aaf):aaf{
s:=kmshape(m)
?s[0]!=s[1]{thr("kmatrix: inv needs square matrix")}
n:=s[0]
a:=kmcopy(m)
inv:=kmeye(n)
@col:0..n-1{
piv:=col
@r:col+1..n-1{
?abs(a[r][col])>abs(a[piv][col]){piv:=r}
}
?abs(a[piv][col])<1e-12{thr("kmatrix: singular matrix")}
?piv!=col{
tmp:=a[col]
a[col]:=a[piv]
a[piv]:=tmp
tmp2:=inv[col]
inv[col]:=inv[piv]
inv[piv]:=tmp2
}
d:=a[col][col]
@c:0..n-1{
a[col][c]/=d
inv[col][c]/=d
}
@r:0..n-1{
?r!=col{
factor:=a[r][col]
@c:0..n-1{
a[r][c]-=factor*a[col][c]
inv[r][c]-=factor*inv[col][c]
}
}
}
}
^inv
}
