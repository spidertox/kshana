# v820.ksh — v8.20 demo: kcrc checksums in pure KSHANA.
&"../stdlib/kcrc.ksh"
!"crc32:",kcrc32hex("kshana"),"adler32:",kadler32("kshana")
