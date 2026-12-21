# v8.3: owned-buffer registry — memreset frees array/string
# buffers registered after the mark; pre-mark buffers survive
keep:ai:=[]
@i:0..999{keep<<i}
@round:0..29{
m:=memmark()
a:ai:=[]
@i:0..4999{a<<i}
s:=""
@j:0..199{s+="0123456789abcdef0123456789abcdef"}
memreset(m)
}
!jnum(memstat(),"owned_buffers"),|keep|,keep[999],sum(keep)
!jnum(memstat(),"resets")>=30,jnum(memstat(),"owned_bytes")==0
