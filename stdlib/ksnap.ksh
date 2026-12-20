# ksnap.ksh — snapshot testing (v7.5.0).
# Import:  &"stdlib/ksnap.ksh"
#   ksnap(name,actual,dir):b   compare actual with dir/name.snap;
#                              missing snapshot is created (pass),
#                              KSHANA_SNAP_UPDATE=1 rewrites it.
#   ksnapcheck(name,actual,dir):b  compare only, never writes
#                              (missing snapshot = fail).
#   ksdiff(expected,actual):s  positional line diff (- expected,
#                              + actual), "" when identical.
#   ks_last:s                  last report ("ok ...", "created ...",
#                              "updated ...", "FAIL ...\n<diff>").
# Snapshot names are file names: "/" and ".." are rejected.
# Review created/updated .snap files before committing them — a
# snapshot only proves output did not change, not that it is right.

ks_last:s:=""

$ksdiff(expected:s,actual:s):s{
?expected==actual{^""}
el:=sp(expected,"\n")
al:=sp(actual,"\n")
out:=""
n:=|el|
?|al|>n{n:=|al|}
@i:0..n-1{
e:="<missing>"
a:="<missing>"
?i<|el|{e:=el[i]}
?i<|al|{a:=al[i]}
?e!=a{out+="- "+e+"\n+ "+a+"\n"}
}
^out
}
$ksvalidname(name:s):b{
?|name|==0||has(name,"/")||has(name,"..")||has(name,"\\"){^false}
^true
}
$ksnapcheck(name:s,actual:s,dir:s):b{
*ks_last
?!ksvalidname(name){ks_last:="FAIL "+name+": invalid snapshot name";^false}
path:=dir+"/"+name+".snap"
?!fx(path){ks_last:="FAIL "+name+": snapshot missing ("+path+")";^false}
expected:=fr(path)
?expected==actual{ks_last:="ok "+name;^true}
ks_last:="FAIL "+name+"\n"+ksdiff(expected,actual)
^false
}
$ksnap(name:s,actual:s,dir:s):b{
*ks_last
?!ksvalidname(name){ks_last:="FAIL "+name+": invalid snapshot name";^false}
path:=dir+"/"+name+".snap"
update:=env("KSHANA_SNAP_UPDATE")=="1"
existed:=fx(path)
?!existed||update{
mkd(dir)
?!fw(path,actual){ks_last:="FAIL "+name+": snapshot likh nahi paya ("+path+")";^false}
?existed{ks_last:="updated "+name}:{ks_last:="created "+name}
^true
}
^ksnapcheck(name,actual,dir)
}
