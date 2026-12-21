# v8.9: pure-KSHANA statistics kstats
&"../stdlib/kstats.ksh"
a:af:=[1.0,2.0,3.0,4.0]
!kstmean(a),kstmedian(a),kstvar(a),kstmin(a),kstmax(a)
!kstpct(a,25.0),kstmode([1.0,2.0,2.0,3.0])
x:af:=[1.0,2.0,3.0]
y:af:=[2.0,4.0,6.0]
!kstcorr(x,y),kstlinreg(x,y)
