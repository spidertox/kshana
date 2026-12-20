# kdate.ksh — complete date/time: parse/format/add/diff + tz offset
# (v7.1.0). Import:  &"stdlib/kdate.ksh"   (path relative to your file)
# Model: instants are epoch seconds (int, UTC). A timezone is a fixed
# offset in minutes east of UTC (India = 330). No tz database / DST —
# fixed offsets only, stated honestly. Civil-date math is the
# days-from-civil algorithm, exact for any year the int64 holds.
# API:
#   ktnow():i                       epoch seconds (builtin now())
#   ktepoch(y,mo,d,h,mi,s,off):i    civil time at offset -> epoch
#   ktparts(epoch,off):ai           [y,mo,d,h,mi,s,weekday] weekday 0=Sun
#   ktparse(s):i                    ISO 8601 -> epoch (throws if invalid)
#   ktvalid(s):b                    ISO 8601 parseable?
#   ktformat(epoch,off):s           "2026-12-20T18:59:54+05:30"
#   ktutc(epoch):s                  "...Z"      ktdate(epoch,off):s date only
#   kttime(epoch,off):s             "18:59:54"  ktfmt(epoch,off,pat):s
#   ktadd(epoch,secs):i  ktadddays(epoch,days):i
#   ktdiff(a,b):i                   a-b seconds
#   ktdiffdays(a,b,off):i           whole calendar days between dates at off
#   ktweekday(epoch,off):i 0=Sun    ktwdname(epoch,off):s  ktmoname(mo):s
#   ktleap(y):b  ktdim(y,mo):i days in month
#   kttoday(off):s                  today's date at offset
# ktfmt pattern: %Y %m %d %H %M %S %a (Sun) %b (Dec) %j (day of year) %%
# ktparse accepts: YYYY-MM-DD [T|space HH:MM[:SS]] [Z|+HH:MM|-HHMM|+HH]
# (no offset = UTC; date only = midnight UTC).

$ktfloordiv(a:i,b:i):i{
q:=a/b
?((a%b)!=0)&&((a<0)!=(b<0)){q-=1}
^q
}
$ktleap(y:i):b{
?y%400==0{^true}
?y%100==0{^false}
^y%4==0
}
$ktdim(y:i,mo:i):i{
dims:=[31,28,31,30,31,30,31,31,30,31,30,31]
?mo==2&&ktleap(y){^29}
^dims[mo-1]
}
# days since 1970-01-01 for a civil date (Hinnant days_from_civil)
$ktdays(y:i,mo:i,d:i):i{
yy:=y
?mo<=2{yy-=1}
era:=ktfloordiv(yy,400)
yoe:=yy-era*400
mp:=mo
?mo>2{mp:=mo-3}:{mp:=mo+9}
doy:=(153*mp+2)/5+d-1
doe:=yoe*365+yoe/4-yoe/100+doy
^era*146097+doe-719468
}
# inverse: days -> [y,mo,d]
$ktcivil(z:i):ai{
zz:=z+719468
era:=ktfloordiv(zz,146097)
doe:=zz-era*146097
yoe:=(doe-doe/1460+doe/36524-doe/146096)/365
y:=yoe+era*400
doy:=doe-(365*yoe+yoe/4-yoe/100)
mp:=(5*doy+2)/153
d:=doy-(153*mp+2)/5+1
mo:=mp
?mp<10{mo:=mp+3}:{mo:=mp-9}
?mo<=2{y+=1}
^[y,mo,d]
}
$ktepoch(y:i,mo:i,d:i,h:i,mi:i,s:i,off:i):i{
^ktdays(y,mo,d)*86400+h*3600+mi*60+s-off*60
}
$ktparts(epoch:i,off:i):ai{
t:=epoch+off*60
days:=ktfloordiv(t,86400)
rem:=t-days*86400
c:=ktcivil(days)
wd:=(days+4)%7
?wd<0{wd+=7}
^[c[0],c[1],c[2],rem/3600,(rem%3600)/60,rem%60,wd]
}
$ktnow():i{^now()}
$ktpad2(n:i):s{
? n<10{^"0"+ts(n)}
^ts(n)
}
$ktpad4(n:i):s{
s:=ts(n)
~|s|<4{s:="0"+s}
^s
}
$ktoffstr(off:i):s{
?off==0{^"Z"}
sign:="+"
a:=off
?off<0{sign:="-";a:=-off}
^sign+ktpad2(a/60)+":"+ktpad2(a%60)
}
$ktdate(epoch:i,off:i):s{
p:=ktparts(epoch,off)
^ktpad4(p[0])+"-"+ktpad2(p[1])+"-"+ktpad2(p[2])
}
$kttime(epoch:i,off:i):s{
p:=ktparts(epoch,off)
^ktpad2(p[3])+":"+ktpad2(p[4])+":"+ktpad2(p[5])
}
$ktformat(epoch:i,off:i):s{
^ktdate(epoch,off)+"T"+kttime(epoch,off)+ktoffstr(off)
}
$ktutc(epoch:i):s{^ktformat(epoch,0)}
$kttoday(off:i):s{^ktdate(now(),off)}
$ktadd(epoch:i,secs:i):i{^epoch+secs}
$ktadddays(epoch:i,days:i):i{^epoch+days*86400}
$ktdiff(a:i,b:i):i{^a-b}
$ktdiffdays(a:i,b:i,off:i):i{
pa:=ktparts(a,off)
pb:=ktparts(b,off)
^ktdays(pa[0],pa[1],pa[2])-ktdays(pb[0],pb[1],pb[2])
}
$ktweekday(epoch:i,off:i):i{^ktparts(epoch,off)[6]}
$ktwdname(epoch:i,off:i):s{
names:=["Sun","Mon","Tue","Wed","Thu","Fri","Sat"]
^names[ktweekday(epoch,off)]
}
$ktmoname(mo:i):s{
names:=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
^names[mo-1]
}
$ktfmt(epoch:i,off:i,pat:s):s{
p:=ktparts(epoch,off)
out:=""
i:=0
~i<|pat|{
?pat[i]=="%"&&i+1<|pat|{
c:=pat[i+1]
?=c{
"Y"{out+=ktpad4(p[0])}
"m"{out+=ktpad2(p[1])}
"d"{out+=ktpad2(p[2])}
"H"{out+=ktpad2(p[3])}
"M"{out+=ktpad2(p[4])}
"S"{out+=ktpad2(p[5])}
"a"{out+=ktwdname(epoch,off)}
"b"{out+=ktmoname(p[1])}
"j"{out+=ts(ktdays(p[0],p[1],p[2])-ktdays(p[0],1,1)+1)}
"%"{out+="%"}
:{out+="%"+c}
}
i+=2
}:{
out+=pat[i]
i+=1
}
}
^out
}
# --- ISO 8601 parse -------------------------------------------------
$ktnum(s:s,i:i,n:i):i{
?i+n>|s|{thr("kdate: bad ISO date '"+s+"'")}
v:=0
@k:0..n-1{
ch:=s[i+k]
?!dig(ch){thr("kdate: bad ISO date '"+s+"'")}
v:=v*10+ti(ch)
}
^v
}
$ktparse(s:s):i{
?|s|<10{thr("kdate: bad ISO date '"+s+"'")}
y:=ktnum(s,0,4)
?s[4]!="-"{thr("kdate: bad ISO date '"+s+"'")}
mo:=ktnum(s,5,2)
?s[7]!="-"{thr("kdate: bad ISO date '"+s+"'")}
d:=ktnum(s,8,2)
?mo<1||mo>12||d<1||d>ktdim(y,mo){thr("kdate: invalid date '"+s+"'")}
i:=10
h:=0
mi:=0
sec:=0
off:=0
?i<|s|&&(s[i]=="T"||s[i]==" "){
i+=1
h:=ktnum(s,i,2)
i+=2
?(i>=|s|)||s[i]!=":"{thr("kdate: bad ISO time '"+s+"'")}
i+=1
mi:=ktnum(s,i,2)
i+=2
?i<|s|&&s[i]==":"{
i+=1
sec:=ktnum(s,i,2)
i+=2
}
?h>23||mi>59||sec>60{thr("kdate: invalid time '"+s+"'")}
}
?i<|s|{
?s[i]=="Z"{
i+=1
}:?s[i]=="+"||s[i]=="-"{
sign:=1
?s[i]=="-"{sign:=-1}
i+=1
oh:=ktnum(s,i,2)
i+=2
om:=0
?i<|s|&&s[i]==":"{i+=1}
?i+1<|s|&&dig(s[i]){om:=ktnum(s,i,2);i+=2}
?oh>23||om>59{thr("kdate: bad offset '"+s+"'")}
off:=sign*(oh*60+om)
}:{
thr("kdate: trailing junk in '"+s+"'")
}
}
?i!=|s|{thr("kdate: trailing junk in '"+s+"'")}
^ktepoch(y,mo,d,h,mi,sec,off)
}
$ktvalid(s:s):b{
??{ktparse(s);^true}:{^false}
}
