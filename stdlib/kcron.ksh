# kcron.ksh — cron expression parser + next-run calculator in
# pure KSHANA (v8.45.0).
# Import:  &"stdlib/kcron.ksh"       (path relative to your file)
# The caller supplies time as epoch seconds plus a fixed offset
# in minutes east of UTC (India = 330, same model as kdate) —
# deterministic and testable; no tz database / DST. Use now()
# at the call site for wall-clock behaviour. Sleeping and
# actually running the job are the caller's job.
# Expressions (standard Vixie cron):
#   min hour dom month dow          5 fields, fires at second 0
#   sec min hour dom month dow      6 fields, explicit seconds
#   *  any value        a,b,c  list        a-b  range
#   */n  a-b/n  a/n     steps (a/n = a-max/n)
#   JAN-DEC / SUN-SAT   names, case-insensitive, also in ranges
#                       and lists (MON-FRI, JAN,JUN)
#   dow 0-7, both 0 and 7 are Sunday; ? = * in dom/dow only
#   @yearly @annually @monthly @weekly @daily @midnight @hourly
# dom/dow rule (standard cron): when BOTH dom and dow are
# restricted (neither starts with * or ?), a day matches when
# EITHER matches (OR). When one is a star field, BOTH must
# match (AND) — so "0 0 */2 * 1" fires on Mondays that are
# also odd days of the month, exactly like Vixie cron.
# Not supported (clear error, never a silent guess): @reboot,
# L / W / # extensions, wrapped ranges (FRI-MON), named
# timezones. Invalid input throws "kcron: ...".
# API:
#   kcronparse(expr):Kcron   parsed schedule (throws if invalid)
#     fields: secs mins hours doms mons dows (sorted ai sets),
#             domstar dowstar hassec (b)
#   kcronvalid(expr):b
#   kcronnext(expr,epoch,off):i    first fire strictly after
#                                  epoch (throws if invalid or
#                                  no fire within 10 years,
#                                  e.g. "0 0 30 2 *")
#   kcronnextp(p,epoch,off):i      same, pre-parsed Kcron
#   kcronnextn(expr,epoch,off,n):ai next n fires (n<1 -> [])
#   kcronmatch(expr,epoch,off):b   does epoch itself fire?
#                                  (5-field: second must be 0)
#   kcronmatchp(p,epoch,off):b
#   kcrondesc(expr):s   expanded form, e.g.
#     "sec=0 min=0,30 hour=9 dom=* month=* dow=1-5"
%Kcron{secs:ai,mins:ai,hours:ai,doms:ai,mons:ai,dows:ai,domstar:b,dowstar:b,hassec:b}
$kcrfloordiv(a:i,b:i):i{
q:=a/b
?((a%b)!=0)&&((a<0)!=(b<0)){q-=1}
^q
}
$kcrleap(y:i):b{
?y%400==0{^true}
?y%100==0{^false}
^y%4==0
}
$kcrdim(y:i,mo:i):i{
dims:=[31,28,31,30,31,30,31,31,30,31,30,31]
?mo==2&&kcrleap(y){^29}
^dims[mo-1]
}
# days since 1970-01-01 for a civil date (Hinnant days_from_civil)
$kcrdays(y:i,mo:i,d:i):i{
yy:=y
?mo<=2{yy-=1}
era:=kcrfloordiv(yy,400)
yoe:=yy-era*400
mp:=mo
?mo>2{mp:=mo-3}:{mp:=mo+9}
doy:=(153*mp+2)/5+d-1
doe:=yoe*365+yoe/4-yoe/100+doy
^era*146097+doe-719468
}
# inverse: days -> [y,mo,d]
$krcivil(z:i):ai{
zz:=z+719468
era:=kcrfloordiv(zz,146097)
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
# split on runs of space/tab
$kcrfields(s:s):as{
out:as:=[]
cur:=""
@i:0..|s|-1{
c:=s[i]
?c==" "||c=="\t"{
?|cur|>0{out<<cur;cur:=""}
}:{
cur+=c
}
}
?|cur|>0{out<<cur}
^out
}
# one value token: number, or name when names given (base offset)
$kcrvalue(tok:s,lo:i,hi:i,names:as,base:i,fname:s):i{
?|tok|==0{thr("kcron: empty value in "+fname+" field")}
v:=-1
?dig(tok[0]){
@i:0..|tok|-1{
?!dig(tok[i]){thr("kcron: bad value '"+tok+"' in "+fname+" field")}
}
v:=ti(tok)
}:{
up3:=up(tok)
@i:0..|names|-1{
?up3==names[i]{v:=base+i}
}
?v<0{thr("kcron: unknown name '"+tok+"' in "+fname+" field")}
}
?v<lo||v>hi{
thr("kcron: value "+ts(v)+" out of range "+ts(lo)+"-"+ts(hi)+" in "+fname+" field")
}
^v
}
# parse one field into a sorted unique set; dow7 folds to 0
$kcrfield(f:s,lo:i,hi:i,names:as,base:i,fname:s,dow:b):ai{
?|f|==0{thr("kcron: empty "+fname+" field")}
seen:ai:=[]
@i:0..hi{seen<<0}
items:=sp(f,",")
@it:items{
?|it|==0{thr("kcron: empty list item in "+fname+" field '"+f+"'")}
# step suffix
body:=it
step:=1
slash:=-1
@i:0..|it|-1{?it[i]=="/"&&slash<0{slash:=i}}
?slash>=0{
body:=it[:slash]
stok:=it[slash+1:]
?|stok|==0{thr("kcron: missing step in "+fname+" field '"+f+"'")}
@i:0..|stok|-1{
?!dig(stok[i]){thr("kcron: bad step '"+stok+"' in "+fname+" field")}
}
step:=ti(stok)
?step<1{thr("kcron: step must be >= 1 in "+fname+" field '"+f+"'")}
?|body|==0{thr("kcron: missing range before / in "+fname+" field '"+f+"'")}
}
a:=lo
b:=hi
?body=="*"||body=="?"{
?body=="?"&&!(fname=="dom"||fname=="dow"){
thr("kcron: ? is only allowed in dom/dow, not "+fname)
}
}:{
dash:=-1
@i:0..|body|-1{?body[i]=="-"&&dash<0{dash:=i}}
?dash>=0{
a:=kcrvalue(body[:dash],lo,hi,names,base,fname)
b:=kcrvalue(body[dash+1:],lo,hi,names,base,fname)
?a>b{
thr("kcron: reversed range '"+body+"' in "+fname+" field (wrapping not supported)")
}
}:{
a:=kcrvalue(body,lo,hi,names,base,fname)
?slash>=0{b:=hi}:{b:=a}
}
}
v:=a
~v<=b{
seen[v]:=1
v+=step
}
}
out:ai:=[]
@v:lo..hi{
?seen[v]==1{
x:=v
?dow&&x==7{x:=0}
?idx(out,x)<0{out<<x}
}
}
sort(out)
^out
}
$kcrstar(f:s):b{
^|f|>0&&(f[0]=="*"||f[0]=="?")
}
$kcronexpand(expr:s):s{
t:=lo(tr(expr))
?=t{
"@yearly"{^"0 0 1 1 *"}
"@annually"{^"0 0 1 1 *"}
"@monthly"{^"0 0 1 * *"}
"@weekly"{^"0 0 * * 0"}
"@daily"{^"0 0 * * *"}
"@midnight"{^"0 0 * * *"}
"@hourly"{^"0 * * * *"}
"@reboot"{thr("kcron: @reboot has no fire time (run it at startup yourself)")}
}
?|t|>0&&t[0]=="@"{thr("kcron: unknown shortcut '"+t+"'")}
^expr
}
$kcronparse(expr:s):Kcron{
f:=kcrfields(kcronexpand(expr))
?|f|!=5&&|f|!=6{
thr("kcron: expected 5 or 6 fields, got "+ts(|f|)+" in '"+expr+"'")
}
hassec:=|f|==6
o:=0
secs:ai:=[0]
?hassec{
secs:=kcrfield(f[0],0,59,[],0,"second",false)
o:=1
}
mons:=["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"]
dows:=["SUN","MON","TUE","WED","THU","FRI","SAT"]
mins:=kcrfield(f[o],0,59,[],0,"minute",false)
hours:=kcrfield(f[o+1],0,23,[],0,"hour",false)
doms:=kcrfield(f[o+2],1,31,[],0,"dom",false)
monset:=kcrfield(f[o+3],1,12,mons,1,"month",false)
dowset:=kcrfield(f[o+4],0,7,dows,0,"dow",true)
^Kcron{secs,mins,hours,doms,monset,dowset,kcrstar(f[o+2]),kcrstar(f[o+4]),hassec}
}
$kcronvalid(expr:s):b{
??{kcronparse(expr);^true}:{^false}
}
$kcrdayok(p:Kcron,d:i,wd:i):b{
domok:=idx(p.doms,d)>=0
dowok:=idx(p.dows,wd)>=0
?p.domstar||p.dowstar{^domok&&dowok}
^domok||dowok
}
$kcronmatchp(p:Kcron,epoch:i,off:i):b{
t:=epoch+off*60
days:=kcrfloordiv(t,86400)
rem:=t-days*86400
c:=krcivil(days)
wd:=(days+4)%7
?wd<0{wd+=7}
?idx(p.secs,rem%60)<0{^false}
?idx(p.mins,(rem%3600)/60)<0{^false}
?idx(p.hours,rem/3600)<0{^false}
?idx(p.mons,c[1])<0{^false}
^kcrdayok(p,c[2],wd)
}
$kcronmatch(expr:s,epoch:i,off:i):b{
^kcronmatchp(kcronparse(expr),epoch,off)
}
$kcronnextp(p:Kcron,epoch:i,off:i):i{
start:=epoch+off*60
c:=start+1
?!p.hassec{
r:=((c%60)+60)%60
?r!=0{c+=60-r}
}
limit:=start+10*366*86400
~c<=limit{
days:=kcrfloordiv(c,86400)
rem:=c-days*86400
cv:=krcivil(days)
y:=cv[0]
mo:=cv[1]
d:=cv[2]
h:=rem/3600
mi:=(rem%3600)/60
sec:=rem%60
?idx(p.mons,mo)<0{
c:=kcrdays(y,mo,1)*86400+kcrdim(y,mo)*86400
~~
}
wd:=(days+4)%7
?wd<0{wd+=7}
?!kcrdayok(p,d,wd){
c:=(days+1)*86400
~~
}
?idx(p.hours,h)<0{
c:=days*86400+(h+1)*3600
~~
}
?idx(p.mins,mi)<0{
c:=days*86400+h*3600+(mi+1)*60
~~
}
?idx(p.secs,sec)<0{
c+=1
~~
}
^c-off*60
}
thr("kcron: no fire time within 10 years (impossible date?)")
^0
}
$kcronnext(expr:s,epoch:i,off:i):i{
^kcronnextp(kcronparse(expr),epoch,off)
}
$kcronnextn(expr:s,epoch:i,off:i,n:i):ai{
out:ai:=[]
?n<1{^out}
p:=kcronparse(expr)
t:=epoch
@i:0..n-1{
t:=kcronnextp(p,t,off)
out<<t
}
^out
}
$kcrsetstr(set:ai,lo:i,hi:i):s{
?|set|==hi-lo+1{^"*"}
out:=""
i:=0
~i<|set|{
j:=i
~j+1<|set|&&set[j+1]==set[j]+1{j+=1}
?|out|>0{out+=","}
?j-i>=2{
out+=ts(set[i])+"-"+ts(set[j])
}:{
@k:i..j{
?k>i{out+=","}
out+=ts(set[k])
}
}
i:=j+1
}
^out
}
$kcrondesc(expr:s):s{
p:=kcronparse(expr)
^"sec="+kcrsetstr(p.secs,0,59)+" min="+kcrsetstr(p.mins,0,59)+" hour="+kcrsetstr(p.hours,0,23)+" dom="+kcrsetstr(p.doms,1,31)+" month="+kcrsetstr(p.mons,1,12)+" dow="+kcrsetstr(p.dows,0,6)
}
