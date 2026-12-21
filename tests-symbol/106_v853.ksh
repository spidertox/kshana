# v8.53: first-run experience -- stdlib search path import
# (&"stdlib/..." resolves via $KSHANA_STDLIB / exe-relative /
# share/kshana/stdlib / ~/.kshana/stdlib / ./stdlib when the
# relative path does not exist). Doctor/help/did-you-mean are
# covered in run_v853_tests.py.
&"stdlib/kstr.ksh"
!"hello",40+2
!ksslug("First Run Experience!")
!kslev("rn","run"),kslev("doctor","doctor")
!kswords("kshana doctor --json")
