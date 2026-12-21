# v8.43: HTTP/2 server helpers (stdlib/kweb.ksh) — pure parts:
# frame encoding, HPACK decode (RFC 7541 C.3 Huffman vector +
# dynamic-table indexed reference), response block building.
&"../stdlib/kweb.ksh"
$hexof(b:ai):s{
tab:="0123456789abcdef"
out:=""
@x:b{out+=tab[(x%256)/16]+tab[x%16]}
^out
}
!hexof(krh2frame(6,1,0,[1,2,3,4,5,6,7,8]))
# C.3 first request: :method GET, :scheme http, :path /,
# :authority www.example.com (literal inc. indexing, Huffman)
blk:ai:=[130,134,132,65,140,241,227,194,229,242,58,107,160,171,144,244,255]
dn:as:=[]
dv:as:=[]
dec:=krh2hpack(blk,dn,dv,0,4096)
!dec.ok,|dec.fields|,dec.fields[3][0],dec.fields[3][1],dec.dynsize
# C.3 second request reuses dynamic entry 62 for :authority
dec2:=krh2hpack([130,134,132,190],dec.dynnames,dec.dynvals,dec.dynsize,4096)
!dec2.ok,|dec2.fields|,dec2.fields[3][0],dec2.fields[3][1]
# bad Huffman (control-byte code / bad padding) is an error
bad:=krh2hpack([0,131,120,45,97,129,255],dn,dv,0,4096)
!bad.ok
# response block: 201 literal status + content-type + length
rr:=krh2resp("HTTP/1.1 201 Created\r\nContent-Type: application/json\r\nContent-Length: 2\r\nConnection: close\r\n\r\n{}","POST")
!rr.status,krh2str(rr.body),hexof(rr.block)
# HEAD strips body but keeps content-length
rh:=krh2resp(krtext("hello"),"HEAD")
!rh.status,|rh.body|,has(hexof(rh.block),"")
