# kcrc.ksh — CRC32 + Adler32 checksums in pure KSHANA (v8.20.0).
# Import:  &"stdlib/kcrc.ksh"         (path relative to your file)
# KSHANA has no bitwise operators; XOR is emulated arithmetically
# bit by bit. CRC32 uses the standard reflected polynomial
# 0xEDB88320 with a table built once at import.
# API:
#   kcrc32(s):i     unsigned CRC32 as int (0..4294967295)
#   kcrc32hex(s):s  8-char lowercase hex
#   kadler32(s):i   Adler-32
#   kxor(a,b):i     32-bit XOR helper (also useful standalone)
$kbit(a:i,b:i):i{
# a,b in {0,1}
?a==b{^0}
^1
}
$kxor(a:i,b:i):i{
out:=0
bit:=1
@k:0..31{
out+=kbit((a/bit)%2,(b/bit)%2)*bit
bit*=2
}
^out
}
kcrc_table:ai:=[]
# build table at import
@i:0..255{
c:=i
@k:0..7{
?c%2==1{
c:=kxor(c/2,3988292384)
}:{
c:=c/2
}
}
kcrc_table<<c
}
$kcrc32(s:s):i{
crc:=4294967295
@i:0..|s|-1{
idx:=kxor(crc%256,ord(s[i]))%256
crc:=kxor(crc/256,kcrc_table[idx])
}
^kxor(crc,4294967295)
}
$kcrc32hex(s:s):s{
h:=hex(chr(kcrc32(s)/16777216)+chr((kcrc32(s)/65536)%256)+chr((kcrc32(s)/256)%256)+chr(kcrc32(s)%256))
~|h|<8{h="0"+h}
^h
}
$kadler32(s:s):i{
a:=1
b:=0
@i:0..|s|-1{
a:=(a+ord(s[i]))%65521
b:=(b+a)%65521
}
^b*65536+a
}
