#!/bin/sh
# Bootstrap fixpoint test: the KSHANA-written compiler compiles itself,
# the resulting binary compiles the same source again, and both emitted
# C files must be byte-identical. Also diffs against the Python compiler.
set -e
cd "$(dirname "$0")/.."
TMP="${TMPDIR:-/tmp}"
CC_BIN="${CC:-cc}"
./kshana build self/cli.ksh -o "$TMP/kshana-stage1"
./kshana emit-c self/cli.ksh > "$TMP/kshana-py.c"
"$TMP/kshana-stage1" emit-c self/cli.ksh > "$TMP/kshana-stage1.c"
"$CC_BIN" -O2 -std=c11 -w -fno-omit-frame-pointer "$TMP/kshana-stage1.c" -o "$TMP/kshana-stage2" -lm -pthread
"$TMP/kshana-stage2" emit-c self/cli.ksh > "$TMP/kshana-stage2.c"
diff "$TMP/kshana-py.c" "$TMP/kshana-stage1.c"
diff "$TMP/kshana-stage1.c" "$TMP/kshana-stage2.c"
echo "FIXPOINT OK: Python, stage1 and stage2 emit identical C ($(wc -l < "$TMP/kshana-stage1.c") lines)"
