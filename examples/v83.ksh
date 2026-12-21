# v83.ksh — v8.3 demo: memreset now also frees owned malloc
# buffers (array backing + string builders) made after the mark.
# Run: kshana run examples/v83.ksh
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
!"owned buffers after 30 reset rounds:",jnum(memstat(),"owned_buffers")
!"pre-mark array intact:",|keep|,keep[999]
!memstat()
