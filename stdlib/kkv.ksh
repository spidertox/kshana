# kkv.ksh — embedded file-backed KV store in KSHANA itself (v6.8.0).
# Import:  &"stdlib/kkv.ksh"          (path relative to your file)
# For real SQL use the sqlopen/sqlexec/sqlquery builtins (SQLite via
# dlopen); this KV store needs no library at all. Format: one
# "key<TAB>value" per line, keys/values must not contain TAB or newline.
# API:
#   kvload(path):ms          load file into a string map ({} if missing)
#   kvsave(path,m:ms):b      write map to file (sorted keys)
#   kvget(m,k,default):s     value or default
#   kvset(m,k,v):ms          set + return map
#   kvdel(m,k):b             delete key
$kvload(path:s):ms{
m:ms:={}
?fx(path){
@line:sp(fr(path),"\n"){
?line!=""{
parts:=sp(line,"\t")
?|parts|>=2{m[parts[0]]:=jn(parts[1:],"\t")}
}
}
}
^m
}
$kvsave(path:s,m:ms):b{
keys:=mkeys(m);sort(keys)
lines:as:=[]
@k:keys{lines<<k+"\t"+m[k]}
^fw(path,jn(lines,"\n")+"\n")
}
$kvget(m:ms,k:s,dflt:s):s{^mget(m,k,dflt)}
$kvset(m:ms,k:s,v:s):ms{m[k]:=v;^m}
$kvdel(m:ms,k:s):b{^mdel(m,k)}
