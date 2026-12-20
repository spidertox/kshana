# file-processor.ksh -- real file processing in KSHANA (v6.0.0 verified)
#
# Usage:
#   kshana run file-processor.ksh                      # demo: writes a sample log, processes it
#   kshana run file-processor.ksh -- input.log report.txt
#
# What it does: reads a log/text file, counts lines, words, characters and
# ERROR/WARN/INFO lines, finds the most frequent word (parallel arrays +
# idx(), since KSHANA has no map/dict type yet), writes a report file and
# prints it. All file errors are values: a missing input is reported and
# exits 1 via ^^1 instead of crashing.

$clean(w:s):s{
  # strip surrounding punctuation, lowercase (ASCII)
  w:=lo(tr(w))
  ~|w|>0&&(w[0]=="."||w[0]==","||w[0]==":"||w[0]=="["||w[0]=="]"){w:=w[1:]}
  ~|w|>0&&(w[-1]=="."||w[-1]==","||w[-1]==":"||w[-1]=="["||w[-1]=="]"){w:=w[:|w|-1]}
  ^w
}

a:=args()
inp:="/tmp/kshana_demo.log"
outp:="/tmp/kshana_report.txt"
?|a|>=1{inp:=a[0]}
?|a|>=2{outp:=a[1]}
?|a|==0{
  sample:="INFO server started\nINFO user login ok\nWARN disk usage high\nERROR db connection failed\nINFO request ok\nERROR db connection timeout\nWARN retry scheduled\nINFO request ok\n"
  ?!fw(inp,sample){err("cannot write sample: "+fe());^^1}
  !"no input given, wrote sample log to",inp
}
?!fx(inp){err("input not found: "+inp);^^1}
text:=fr(inp)
?text==""&&fe()!=""{err("read failed: "+fe());^^1}

lines:=sp(text,"\n")
nlines:=0;words:=0;errors:=0;warns:=0;infos:=0
freq_w:as:=[];freq_n:ai:=[]
@line:lines{
  ?tr(line)!=""{
    nlines+=1
    ?has(line,"ERROR"){errors+=1}
    ?has(line,"WARN"){warns+=1}
    ?has(line,"INFO"){infos+=1}
    @raw:sp(line," "){
      w:=clean(raw)
      ?|w|>0{
        words+=1
        k:=idx(freq_w,w)
        ?k>=0{freq_n[k]+=1}:{freq_w<<w;freq_n<<1}
      }
    }
  }
}
top:="";topn:=0
@i:0..|freq_w|-1{?freq_n[i]>topn{topn:=freq_n[i];top:=freq_w[i]}}

report:="file: "+inp+"\nlines: "+ts(nlines)+"\nwords: "+ts(words)+"\nchars: "+ts(|text|)+"\nERROR: "+ts(errors)+"\nWARN: "+ts(warns)+"\nINFO: "+ts(infos)+"\nunique words: "+ts(|freq_w|)+"\ntop word: "+top+" ("+ts(topn)+"x)\n"
?!fw(outp,report){err("cannot write report: "+fe());^^1}
!report
!"report written to",outp
