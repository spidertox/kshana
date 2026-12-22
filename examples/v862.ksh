# v8.62 demo: kftp FTP client (pure KSHANA).
# stdlib/kftp.ksh speaks FTP over the TCP/TLS builtins: multiline
# replies, FEAT discovery, EPSV/PASV data channels, LIST/MLSD
# parsing, RETR/STOR binary transfers, explicit AUTH TLS
# (PBSZ/PROT P) and implicit FTPS. This demo is offline: it
# parses canned PASV/EPSV replies and LIST/MLSD lines. Live use:
#   c:=kftpconnecttls("ftp.example.com",990,10000,true)
#   c=kftplogin(c,"me@example.com","secret")
#   c=kftptypei(c)
#   c=kftpmlsd(c,"")
#   c=kftpretr(c,"hello.txt")
#   !c.ok,|c.entries|,|c.bytes|
&"stdlib/kftp.ksh"
!"pasv port:",kftpparsepasv("227 Entering Passive Mode (127,0,0,1,195,80).")
!"epsv port:",kftpparseepsv("229 Entering Extended Passive Mode (|||49152|)")
e:=kftpparselist("-rw-r--r-- 1 alice staff 1234 Jan 01 2020 hello world.txt")
!"list:",e.name,e.size,e.dir
m:=kftpparsemlsd("type=dir;modify=20200101120000; sub dir")
!"mlsd:",m.name,m.dir,m.mtime
