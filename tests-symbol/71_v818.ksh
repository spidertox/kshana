# v8.18: pure-KSHANA HTML escape + template ktmpl
&"../stdlib/ktmpl.ksh"
!ktesc("<b>&</b>"),ktunesc("&lt;b&gt;&amp;")
v:ms:={"name":"<Krishna>"}
!ktrender("Hello {{name}}!",v)
