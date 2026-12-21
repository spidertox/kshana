# Data analysis demo: stdin se numbers padho, sort karo, stats nikalo
# Run: printf '3\n1\n2\n' | kshana run examples/data.ksh
a:af:=[];~!eof(){a<<rdf()}
?|a|==0{!"no numbers on stdin -- try: printf '3\\n1\\n2\\n' | kshana run examples/data.ksh";^^2}
sort(a);!a;!"count",|a|;!"avg",sum(a)/|a|;!"min",a[0];!"max",a[-1];!"median",a[|a|/2]
