# v8.13: pure-KSHANA semver ksemver
&"../stdlib/ksemver.ksh"
!ksvparse("v1.2.3"),ksvvalid("1.0.0-alpha.1")
!ksvcmp("1.0.0-alpha","1.0.0"),ksvcmp("2.0.0","1.9.9")
!ksvsat("1.5.0","^1.2"),ksvsat("2.0.0","^1.2"),ksvsat("1.2.7","1.2.x")
