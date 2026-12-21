# v8.5: playground subset gains crypto/unicode/assert/jparse
!sha256("abc"),sha1("abc"),md5("abc")
!ulen("नमस्ते"),uat("नमस्ते",0),ucode("नमस्ते",0)
assert(1<2)
h:=jparse("{\"a\":42}")
!jgeth(h,"a"),jfree(h)
