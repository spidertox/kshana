# v855.ksh — v8.55 demo: AI-agent error ergonomics.
# The audit (116 agent-mistake programs, both compilers) fixed the
# errors that could not be repaired in one retry: E999 bare return,
# unknown field/method without a field/method list, other-language
# names (str/int/append/length/null) hinting "define it", call of a
# variable suggesting itself, import std: prefix, canonical
# violations as many JSON objects, --strict JSON without error/errors,
# cascade "unknown type" errors, and empty expected/got in the JSON.
# Now: kshana check --canonical --strict --json-errors file.ksh emits
# one JSON object, errors[] always present, expected/got filled,
# hint = canonical form. See docs/AGENT-QUICKSTART.md.
!"error-ergonomics: one JSON object, expected/got, canonical hint"
%Point{x:i,y:i}
$Point.dist2():i{^self.x*self.x+self.y*self.y}
p:=Point{3,4}
!"dist2:",p.dist2()
a:=[3,1,2]
a<<4
sort(a)
!a,|a|
!"n="+ts(42)
