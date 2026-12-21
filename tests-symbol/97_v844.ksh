# v8.44: TLS ALPN builtins (tlslistenh2/tlsconnecth2(i)/tlsalpn)
# + kweb kralpn() — offline parts only (no sockets): invalid
# handle, hush no-ops, default kralpn. Live ALPN negotiation
# (curl --http2 https, http/1.1 fallback, raw oracle) is in
# run_v844_tests.py.
&"../stdlib/kweb.ksh"
!tlsalpn(999)=="",tlserr()
!kralpn()==""
hush(true)
lh:=tlslistenh2(0,"cert.pem","key.pem")
le:=tlserr()
ch:=tlsconnecth2("127.0.0.1",443)
ce:=tlserr()
ci:=tlsconnecth2i("127.0.0.1",443)
hush(false)
!lh,le
!ch,ce
!ci
!tlsalpn(-1)=="",tlserr()
