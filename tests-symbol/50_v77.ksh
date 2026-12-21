# v7.7: regex engine semantics (own engine on Windows, POSIX elsewhere),
# arena chunk cache reset loop, kbpow negative exponent throws
&"../stdlib/kbig.ksh"
!rxm("hello","h.llo"),rxf("abc123def","[0-9]+"),rxr("hello world hello","hello","[&]")
!rxf("foobar","foo|foobar"),rxm("a word b","\\bword\\b")
!rxm("aaa","a{2,3}"),rxr("a1b22c333","[0-9]+","#")
!rxm("hi_1","\\w+"),rxm("x","[[:alpha:]]"),rxm("5","[[:digit:]]")
!rxm("abc","("),fe()!=""
!rxm("abc","*a"),fe()!=""
base:=memstat()
@i:0..29{
m:=memmark()
s:=""
@j:0..199{s+="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"}
memreset(m)
}
!jnum(memstat(),"resets")>=30,jnum(memstat(),"live_bytes")-jnum(base,"live_bytes")<65536
!kbpow("2",64)
??{!kbpow("2",-1)}:{!"caught",ex()}
