# kfmt.ksh — number formatting in pure KSHANA (v8.17.0).
# Import:  &"stdlib/kfmt.ksh"         (path relative to your file)
# API:
#   kfbytes(n:i):s     1536 -> "1.5 KiB", 500 -> "500 B",
#                      1048576 -> "1.0 MiB" (binary units)
#   kfparsebytes(s):i  "1.5 KiB"/"2MB"/"500" -> bytes, -1 bad
#                      (KB/MB = decimal, KiB/MiB = binary)
#   kfcommas(n:i):s    1234567 -> "1,234,567", -1234 -> "-1,234"
#   kfpct(part,whole):s  1,4 -> "25.0%", whole 0 -> "0.0%"
#   kffixed(x:f,dec:i):s  fixed decimals, round half away
$kfround1(x:f):s{
# one decimal, trailing .0 kept
neg:=x<0.0
?neg{x:=-x}
scaled:=ti(x*10.0+0.5)
out:=ts(scaled/10)+"."+ts(scaled%10)
?neg{^"-"+out}
^out
}
$kfbytes(n:i):s{
?n<0{^"-"+kfbytes(-n)}
?n<1024{^ts(n)+" B"}
units:as:=["KiB","MiB","GiB","TiB","PiB"]
v:=n*1.0
u:=-1
~v>=1024.0&&u<4{
v:=v/1024.0
u+=1
}
^kfround1(v)+" "+units[u]
}
$kfparsebytes(s:s):i{
t:=tr(s)
?|t|==0{^-1}
i:=0
~i<|t|&&(dig(t[i])||t[i]=="."){i+=1}
?i==0{^-1}
num:=tf(t[:i])
unit:=up(tr(t[i:]))
mult:=1.0
?unit==""||unit=="B"{mult:=1.0}
:?unit=="KB"{mult:=1000.0}
:?unit=="MB"{mult:=1000000.0}
:?unit=="GB"{mult:=1000000000.0}
:?unit=="TB"{mult:=1000000000000.0}
:?unit=="KIB"||unit=="K"{mult:=1024.0}
:?unit=="MIB"||unit=="M"{mult:=1048576.0}
:?unit=="GIB"||unit=="G"{mult:=1073741824.0}
:?unit=="TIB"||unit=="T"{mult:=1099511627776.0}
:{^-1}
^ti(num*mult+0.5)
}
$kfcommas(n:i):s{
neg:=n<0
?neg{n:=-n}
s:=ts(n)
out:=""
cnt:=0
i:=|s|-1
~i>=0{
?cnt==3{
out=","+out
cnt:=0
}
out=s[i]+out
cnt+=1
i-=1
}
?neg{^"-"+out}
^out
}
$kfpct(part:i,whole:i):s{
?whole==0{^"0.0%"}
^kfround1(part*100.0/whole)+"%"
}
$kffixed(x:f,dec:i):s{
?dec<0{dec:=0}
neg:=x<0.0
?neg{x:=-x}
scale:=1.0
@k:0..dec-1{scale*=10.0}
scaled:=ti(x*scale+0.5)
intpart:=scaled/ti(scale)
?dec==0{
out:=ts(intpart)
?neg{^"-"+out}
^out
}
frac:=ts(scaled%ti(scale))
~|frac|<dec{frac="0"+frac}
out:=ts(intpart)+"."+frac
?neg{^"-"+out}
^out
}
