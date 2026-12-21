# v8.45: kcron cron parser + next-run (pure KSHANA stdlib).
# Full oracle coverage (datetime brute force, both compilers)
# is in run_v845_tests.py; this is the offline canonical slice.
&"../stdlib/kcron.ksh"
!kcrondesc("*/15 9-17 * * MON-FRI")
!kcronvalid("@daily"),kcronvalid("61 * * * *"),kcronvalid("@reboot")
!kcronnext("0 9 * * MON-FRI",1767225600,0)
!kcronnext("0 0 13 * 5",1767225600,0)
!kcronnext("0 0 */2 * 1",1767225600,0)
!kcronnextn("@hourly",1767225600,330,3)
!kcronmatch("0 0 * * *",1767225600,0),kcronmatch("0 0 * * *",1767225601,0)
!kcronnext("0 0 29 2 *",3981398400,0)==4233686400
