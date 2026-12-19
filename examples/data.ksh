# Data analysis demo: stdin se numbers padho, sort karo, stats nikalo
a:af:=[];~!eof(){a<<rdf()}sort(a);!a;!"count",|a|;!"avg",sum(a)/|a|;!"min",a[0];!"max",a[-1];!"median",a[|a|/2]
