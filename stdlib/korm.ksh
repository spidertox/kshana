# korm.ksh — query builder + ORM-lite over SQLite (v8.40.0).
# Import:  &"stdlib/korm.ksh"          (path relative to your file)
# Values are ALWAYS bound with ? parameters (sqlexecp/sqlqueryp) —
# never string-interpolated. Identifiers (table/column names) cannot
# be bound, so they are validated: [A-Za-z_][A-Za-z0-9_]* only,
# anything else throws. That pair is the injection story.
#
# Query builder:
#   q:=kqselect("users",["id","name"])   %KQ{sql:s,params:as}
#   q:=kqwhere(q,"age",">","18")         op whitelist = != < <= > >= LIKE
#   q:=kqorder(q,"name",false)           q:=kqlimit(q,10)
#   rows:=kqrun(db,q)                    as, tab-joined RAW rows
#   rows:=kqrunm(db,q)                   ams, exact values (v8.40)
# ORM-lite (all columns TEXT except id INTEGER PRIMARY KEY):
#   kormtable(db,"users",["name","age"]):b   CREATE TABLE IF NOT EXISTS
#   korminsert(db,"users",{"name":"kr","age":"20"}):i   new id, -1 err
#   kormfind(db,"users",1):ms            {} if absent; includes "id"
#   kormall(db,"users"):ams              kormwhere(db,t,col,val):ams
#   kormupdate(db,"users",1,{"age":"21"}):b
#   kormdelete(db,"users",1):b           kormcount(db,"users"):i
# Typed columns (v7.2):
#   kormtable2(db,"users",{"name":"text!","age":"int","score":"float",
#                          "admin":"bool","email":"text*"})
#     types int/float/text/bool/blob; suffix ! = NOT NULL, * = UNIQUE
#   kormtypes(db,table):ms     column -> declared type (lowercase)
#   insert/update validate values against declared int/float/bool
#   columns and throw on mismatch (TEXT columns unchecked, as before)
#   kormgeti(row,col):i kormgetf(row,col):f kormgetb(row,col):b
#   kqwherei(q,col,op,val:i) kqwheref(q,col,op,val:f) typed params
# Column lists come from PRAGMA table_info, so tables created outside
# korm work too. ORM reads hex-encode every value in SQL
# (case when c is null then 'N' else 'V'||hex(c) end) so tab,
# newline and other control bytes round-trip exactly through
# sqlquery's tab-joined rows (v7.6); NULL still reads back as ""
# (ms has no null). Raw kqrun rows stay tab-joined plain text, so
# tab/newline values corrupt there — use kqrunm for exact values:
# it rewrites the builder select list to the same hex encoding and
# returns one map per row (NULL -> "" as above). Identifiers are
# double-quoted in generated SQL (v8.40), so SQLite keywords work
# as table/column names ("order", "select", "from", ...). Typed
# int/float columns follow SQLite affinity: "007" reads back "7".

%KQ{sql:s,params:as}

$kqident(name:s):s{
?|name|==0{thr("korm: empty identifier")}
?!(alp(name[0])||name[0]=="_"){thr("korm: bad identifier '"+name+"'")}
@i:1..|name|-1{
?!(aln(name[i])||name[i]=="_"){thr("korm: bad identifier '"+name+"'")}
}
^name
}
# validated identifier, double-quoted for SQL (keyword-safe)
$kqq(name:s):s{^"\""+kqident(name)+"\""}
# pragma column name (table may be created outside korm): quote
# and escape embedded double quotes
$kqqraw(name:s):s{^"\""+rep(name,"\"","\"\"")+"\""}
$kqselect(table:s,cols:as):KQ{
?|cols|==0{thr("korm: kqselect needs at least one column")}
checked:as:=[]
@c:cols{checked<<kqq(c)}
empty:as:=[]
^KQ{"select "+jn(checked,",")+" from "+kqq(table),empty}
}
$kqwhere(q:KQ,col:s,op:s,val:s):KQ{
ok:=false
@o:["=","!=","<","<=",">",">=","LIKE"]{?op==o{ok:=true}}
?!ok{thr("korm: bad operator '"+op+"'")}
sep:=" where "
?has(q.sql," where "){sep:=" and "}
params:=q.params
params<<val
^KQ{q.sql+sep+kqq(col)+" "+op+" ?",params}
}
$kqorder(q:KQ,col:s,desc:b):KQ{
dir:=" asc"
?desc{dir:=" desc"}
^KQ{q.sql+" order by "+kqq(col)+dir,q.params}
}
$kqlimit(q:KQ,n:i):KQ{
?n<0{thr("korm: negative limit")}
^KQ{q.sql+" limit "+ts(n),q.params}
}
$kqoffset(q:KQ,n:i):KQ{
?n<0{thr("korm: negative offset")}
^KQ{q.sql+" offset "+ts(n),q.params}
}
$kqrun(db:i,q:KQ):as{^sqlqueryp(db,q.sql,q.params)}
# exact-value run: parse the builder select list ("c1","c2" — plain
# unquoted names also accepted), rewrite it to hex-encoded form,
# keep the rest of the SQL (from/where/order/limit) and params.
# Throws on non-builder SQL or non-identifier select items.
$kqrunm(db:i,q:KQ):ams{
?!pre(q.sql,"select "){thr("korm: kqrunm needs a kqselect query")}
at:=-1
@i:7..|q.sql|-6{?at<0&&q.sql[i:i+6]==" from "{at:=i}}
?at<0{thr("korm: kqrunm needs a kqselect query")}
cols:as:=[]
@c:sp(q.sql[7:at],","){
name:=tr(c)
?|name|>=2&&pre(name,"\"")&&suf(name,"\""){name:=name[1:|name|-1]}
cols<<kqident(name)
}
out:ams:=[]
@line:sqlqueryp(db,"select "+kormsel(cols)+q.sql[at:],q.params){
out<<kormrow(cols,line)
}
^out
}
# --- ORM-lite -------------------------------------------------------
$kormcols(db:i,table:s):as{
rows:=sqlquery(db,"pragma table_info("+kqq(table)+")")
cols:as:=[]
@r:rows{
parts:=sp(r,"\t")
?|parts|>=2{cols<<parts[1]}
}
^cols
}
$kormtable(db:i,table:s,cols:as):b{
defs:as:=["id integer primary key autoincrement"]
@c:cols{defs<<kqq(c)+" text"}
^sqlexec(db,"create table if not exists "+kqq(table)+" ("+jn(defs,",")+")")
}
$korminsert(db:i,table:s,row:ms):i{
kormcheck(db,table,row)
cols:as:=[]
marks:as:=[]
params:as:=[]
@k:row{
cols<<kqq(k)
marks<<"?"
params<<row[k]
}
?|cols|==0{thr("korm: insert of empty row")}
ok:=sqlexecp(db,"insert into "+kqq(table)+" ("+jn(cols,",")+") values ("+jn(marks,",")+")",params)
?!ok{^-1}
ids:=sqlquery(db,"select last_insert_rowid()")
?|ids|==0{^-1}
^ti(ids[0])
}
# select-list that hex-encodes values (see header): N = NULL,
# V<hex> = value bytes. Identifiers already validated by kormcols.
$kormsel(cols:as):s{
parts:as:=[]
@c:cols{parts<<"case when "+kqqraw(c)+" is null then 'N' else 'V'||hex(cast("+kqqraw(c)+" as blob)) end"}
^jn(parts,",")
}
$kormrow(cols:as,line:s):ms{
parts:=sp(line,"\t")
row:ms:={}
@i:0..|cols|-1{
v:=""
?i<|parts|{
raw:=parts[i]
?pre(raw,"V"){v:=unhex(raw[1:])}
}
row[cols[i]]:=v
}
^row
}
$kormfind(db:i,table:s,id:i):ms{
cols:=kormcols(db,table)
empty:ms:={}
?|cols|==0{^empty}
rows:=sqlqueryp(db,"select "+kormsel(cols)+" from "+kqq(table)+" where \"id\"=?",[ts(id)])
?|rows|==0{^empty}
^kormrow(cols,rows[0])
}
$kormall(db:i,table:s):ams{
cols:=kormcols(db,table)
out:ams:=[]
?|cols|==0{^out}
@line:sqlquery(db,"select "+kormsel(cols)+" from "+kqq(table)+" order by \"id\""){
out<<kormrow(cols,line)
}
^out
}
$kormwhere(db:i,table:s,col:s,val:s):ams{
cols:=kormcols(db,table)
out:ams:=[]
?|cols|==0{^out}
@line:sqlqueryp(db,"select "+kormsel(cols)+" from "+kqq(table)+" where "+kqq(col)+"=? order by \"id\"",[val]){
out<<kormrow(cols,line)
}
^out
}
$kormupdate(db:i,table:s,id:i,row:ms):b{
kormcheck(db,table,row)
sets:as:=[]
params:as:=[]
@k:row{
sets<<kqq(k)+"=?"
params<<row[k]
}
?|sets|==0{thr("korm: update of empty row")}
params<<ts(id)
^sqlexecp(db,"update "+kqq(table)+" set "+jn(sets,",")+" where \"id\"=?",params)
}
$kormdelete(db:i,table:s,id:i):b{
^sqlexecp(db,"delete from "+kqq(table)+" where \"id\"=?",[ts(id)])
}
$kormcount(db:i,table:s):i{
rows:=sqlquery(db,"select count(*) from "+kqq(table))
?|rows|==0{^-1}
^ti(rows[0])
}

# --- typed columns ----------------------------------------------------
$kormisint(v:s):b{
?|v|==0{^false}
i:=0
?v[0]=="-"||v[0]=="+"{i:=1}
?i>=|v|{^false}
~i<|v|{?!dig(v[i]){^false};i+=1}
^true
}
$kormisfloat(v:s):b{
?kormisint(v){^true}
?|v|==0{^false}
i:=0
?v[0]=="-"||v[0]=="+"{i:=1}
digits:=0
~i<|v|&&dig(v[i]){digits+=1;i+=1}
?i<|v|&&v[i]=="."{
i+=1
~i<|v|&&dig(v[i]){digits+=1;i+=1}
}
?digits==0{^false}
?i<|v|&&(v[i]=="e"||v[i]=="E"){
i+=1
?i<|v|&&(v[i]=="-"||v[i]=="+"){i+=1}
ed:=0
~i<|v|&&dig(v[i]){ed+=1;i+=1}
?ed==0{^false}
}
^i==|v|
}
$kormtypes(db:i,table:s):ms{
rows:=sqlquery(db,"pragma table_info("+kqq(table)+")")
out:ms:={}
@r:rows{
parts:=sp(r,"\t")
?|parts|>=3{out[parts[1]]:=lo(parts[2])}
}
^out
}
$kormtable2(db:i,table:s,spec:ms):b{
defs:as:=["id integer primary key autoincrement"]
@c:mkeys(spec){
t:=lo(spec[c])
notnull:=suf(t,"!")
unique:=suf(t,"*")
?notnull||unique{t:=t[:|t|-1]}
sqlt:=""
?=t{
"int"{sqlt:="integer"}
"float"{sqlt:="real"}
"text"{sqlt:="text"}
"bool"{sqlt:="integer"}
"blob"{sqlt:="blob"}
:{thr("korm: bad column type '"+spec[c]+"' for '"+c+"'")}
}
d:=kqq(c)+" "+sqlt
?notnull{d+=" not null"}
?unique{d+=" unique"}
defs<<d
}
?|defs|==1{thr("korm: kormtable2 needs at least one column")}
^sqlexec(db,"create table if not exists "+kqq(table)+" ("+jn(defs,",")+")")
}
# validate row values vs declared types; throws on mismatch.
# bool accepts 0/1/true/false (stored as given; affinity keeps ints).
$kormcheck(db:i,table:s,row:ms){
types:=kormtypes(db,table)
@k:row{
?mhas(types,k){
t:=types[k]
v:=row[k]
?t=="integer"&&k!="id"{
?!(kormisint(v)||v=="true"||v=="false"){
thr("korm: column '"+k+"' integer hai, '"+v+"' diya")
}
}
?t=="real"&&!kormisfloat(v){
thr("korm: column '"+k+"' real hai, '"+v+"' diya")
}
}
}
}
$kormgeti(row:ms,col:s):i{^ti(mget(row,col,"0"))}
$kormgetf(row:ms,col:s):f{^tf(mget(row,col,"0"))}
$kormgetb(row:ms,col:s):b{
v:=lo(mget(row,col,"0"))
^v=="1"||v=="true"
}
$kqwherei(q:KQ,col:s,op:s,val:i):KQ{^kqwhere(q,col,op,ts(val))}
$kqwheref(q:KQ,col:s,op:s,val:f):KQ{^kqwhere(q,col,op,ts(val))}
