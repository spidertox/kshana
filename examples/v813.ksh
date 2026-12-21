# v813.ksh — v8.13 demo: ksemver in pure KSHANA.
&"../stdlib/ksemver.ksh"
!"1.5.0 in ^1.2:",ksvsat("1.5.0","^1.2")
!"cmp:",ksvcmp("1.0.0-alpha","1.0.0")
