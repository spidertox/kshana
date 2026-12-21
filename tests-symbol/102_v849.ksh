# v8.49: CSPRNG builtin csprng/csprnghex/csprngb64 (OS secure
# random, error-as-value, no weak fallback) + stdlib helpers.
# Deterministic slice: shapes and errors only, never values.
# Full coverage is in run_v849_tests.py.
&"../stdlib/kpass.ksh"
&"../stdlib/kotp.ksh"
&"../stdlib/kjwt.ksh"
!|csprng(16)|,|csprnghex(16)|,|csprngb64(16)|,fe()==""
!|csprng(1)|,|csprng(1048576)|
!csprng(0),fe()
!csprng(1048577),fe()
hush(true)
saltx:ai:=csprng(16)
e:=fe()
hush(false)
!|saltx|,e
!|kpassnewsalt()|,|kotpnewsecret()|,|kjwtnewsecret()|
enc:=kpasshashnew("pw",100)
!kpassverify("pw",enc),kpassverify("no",enc)
sec:=kotpnewsecret()
!kotpverify(sec,kotptotp(sec,1700000000),1700000000)
