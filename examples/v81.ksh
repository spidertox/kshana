# v81.ksh — v8.1 demo: lexer reports every bad line in one pass.
# Try: kshana check on a file with two bad lines, e.g.
#   y:=2 `
#   z:="unterminated
# Both errors (E100 + E102) come back together, text and
# --json-errors alike, from both compilers.
!"lexer multi-error: see run_v81_tests.py"
