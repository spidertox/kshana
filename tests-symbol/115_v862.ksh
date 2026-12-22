# v8.62: kftp pure helpers (offline).
&"stdlib/kftp.ksh"
!kftpparsepasv("227 Entering Passive Mode (10,0,0,1,4,1)."),kftpparseepsv("229 Entering Extended Passive Mode (|||1025|)")
e:=kftpparselist("drwxr-xr-x 2 a b 4096 Feb 02 2021 sub dir")
!e.name,e.size,e.dir
m:=kftpparsemlsd("type=file;size=99;modify=20200101120000; a b.txt")
!m.name,m.size,m.dir
v:="v8.62.0"
!v,|v|
