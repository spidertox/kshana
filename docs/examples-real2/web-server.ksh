# web-server.ksh -- static web server orchestrated from KSHANA (v6.0.0 verified)
#
# Usage:
#   kshana run web-server.ksh                  # http://127.0.0.1:8080/
#   kshana run web-server.ksh -- 18096         # custom port
#   kshana run web-server.ksh -- 18096 /tmp/mysite
#
# HONEST LIMITATION: KSHANA v6.0.0 has an HTTP *client* (hget/hpost/hcode
# via curl) but NO socket/listen/accept builtin, so a KSHANA program cannot
# accept TCP connections or run request handlers itself. What this program
# really does, end to end in KSHANA:
#   1. generates the site (index.html + status.json) with fw()/jobj()
#   2. starts `python3 -m http.server` as a detached child via sh()
#   3. self-tests it over real HTTP with hcode()/hget() before reporting
#   4. prints the URL and the exact kill command; the server keeps running
#      after this program exits (it is a separate process)
# Serving is therefore static-files-only, done by Python, not by KSHANA.
# Dynamic routing would need a socket builtin in the language (roadmap).

a:=args()
port:="8080"
site:="/tmp/kshana_site"
?|a|>=1{port:=a[0]}
?|a|>=2{site:=a[1]}
# port must be numeric (it is interpolated into a shell command)
?!rxm(port,"^[0-9]+$"){err("port must be a number: "+port);^^1}
?shc("command -v python3 >/dev/null 2>&1")!=0{err("python3 not found on PATH (needed to serve; KSHANA has no socket builtin yet)");^^1}
?!mkd(site){err("cannot create site dir "+site+": "+fe());^^1}

html:="<!doctype html>\n<html><head><meta charset=\"utf-8\"><title>KSHANA</title></head>\n<body><h1>Served by a KSHANA program</h1>\n<p>Generated "+today()+" by web-server.ksh. Static files only: KSHANA has no socket builtin yet, so python3 http.server does the TCP work.</p>\n<p><a href=\"status.json\">status.json</a></p></body></html>\n"
?!fw(site+"/index.html",html){err("cannot write index.html: "+fe());^^1}
status:=jobj(["status","date","port","server"],["ok",today(),port,"kshana+python3-http.server"])
?!fw(site+"/status.json",status+"\n"){err("cannot write status.json: "+fe());^^1}

srvpid:=sh("exec python3 -m http.server "+port+" --bind 127.0.0.1 --directory "+site+" >/dev/null 2>&1 & echo $!")
url:="http://127.0.0.1:"+port+"/"
isup:=false
@i:1..20{
  ?hcode(url)==200{isup:=true;!!}
  sh("sleep 0.25")
}
?!isup{
  err("server did not come up on "+url+" (port busy?) fe="+fe())
  sh("kill "+srvpid+" 2>/dev/null")
  ^^1
}
body:=hget(url)
!"server up:",url
!"pid:",srvpid," self-test: hcode=200, index contains KSHANA =",has(body,"KSHANA")
!"try:  curl "+url+"status.json"
!"stop: kill "+srvpid
