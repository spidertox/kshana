# Async HTTP (v6.8): fetch many URLs in parallel with string futures.
# Run: kshana run examples/async_http.ksh -- https://example.com https://example.org
# No args: fetches example.com + example.org (needs network + curl).
$fetch(u:s):s{^hget(u)}
urls:as:=args()
?|urls|==0{urls:=["https://example.com","https://example.org"]}
fs:aus:=[]
@u:urls{fs<<futs(fetch,u)}
bodies:=futsall(fs)
k:=0
~k<|urls|{
?bodies[k]==""{!urls[k],"FAILED (network/curl?)"}:{!urls[k],|bodies[k]|,"bytes"}
k+=1
}
