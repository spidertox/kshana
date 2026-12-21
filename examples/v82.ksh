# v82.ksh — v8.2 demo: parse errors recover per statement.
# A file with two bad statements reports both in one pass:
#   x:=1+
#   y:=2+
# (lexer + analyzer multi-error already existed; parse joins.)
!"parse multi-error: see run_v82_tests.py"
