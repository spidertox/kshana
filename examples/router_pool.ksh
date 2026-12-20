# v7.3: multi-threaded HTTP router (thread pool + chunked bodies).
# Run: kshana run examples/router_pool.ksh
# Then: curl localhost:8080/slow & curl localhost:8080/slow & wait
# (both finish in ~1s total, not 2s — handlers run concurrently)
# Chunked upload: curl -H "Transfer-Encoding: chunked" --data-binary @file localhost:8080/echo
&"../stdlib/kweb.ksh"
%Slow{tag:s}
$Slow.handle(req:ms):s{
slp(1000)
^krtext("slow done")
}
%Echo{tag:s}
$Echo.handle(req:ms):s{
^krchunked(200,"text/plain; charset=utf-8","echo: "+req["body"])
}
krget("/slow",Slow{"s"})
krpost("/echo",Echo{"e"})
!"listening on 8080, 4 workers (Ctrl-C to stop)"
!"served",krservepool(8080,-1,4)
