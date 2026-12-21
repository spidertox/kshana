# v77.ksh — v7.7 demo: regex works on Windows too (own Thompson-NFA
# engine where POSIX regex.h is absent), arena chunk cache.
# Run: kshana run examples/v77.ksh
!"match:",rxm("order 2026-12-20 shipped","[0-9]{4}-[0-9]{2}-[0-9]{2}")
!"find:",rxf("abc123def","[0-9]+")
!"replace:",rxr("hello world hello","hello","[&]")
!"longest:",rxf("foobar","foo|foobar")
!"word:",rxm("a word b","\\bword\\b")
# mark/reset loop: freed 1 MiB chunks are cached and reused (v7.7)
base:=memstat()
@i:0..29{
m:=memmark()
s:=""
@j:0..199{s+="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"}
memreset(m)
}
!"resets:",jnum(memstat(),"resets"),"live growth <64KiB:",jnum(memstat(),"live_bytes")-jnum(base,"live_bytes")<65536
