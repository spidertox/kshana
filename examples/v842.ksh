# v842.ksh — v8.42 demo: HTTP/2 client (h2get/h2ver/h2last).
# Strict contract: h2get returns the body ONLY if HTTP/2 was actually
# negotiated; on HTTP/1.1 fallback it returns "" and fe() names the
# real version (use hget for the fallback). Set KSHANA_H2_URL to an
# h2 endpoint (https ALPN or http h2c-upgrade) to try it live.
url:=env("KSHANA_H2_URL")
?url==""{
!"set KSHANA_H2_URL=https://example.com/ (or an h2c http:// URL) and re-run"
!"h2last before any request: ["+h2last()+"]"
}:{
!"negotiated: "+h2ver(url)
body:=h2get(url)
?body==""{!"h2get failed/fell back: "+fe()}:{!body[0:120]}
!"h2last: "+h2last()
}
