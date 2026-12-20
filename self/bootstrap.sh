#!/bin/sh
# Bootstrap fixpoint test: the KSHANA-written compiler compiles itself,
# the resulting binary compiles the same source again, and both emitted
# C files must be byte-identical. Also diffs against the Python compiler.
set -e
cd "$(dirname "$0")/.."
./kshana build self/cli.ksh -o /tmp/kshana-stage1
./kshana emit-c self/cli.ksh > /tmp/kshana-py.c
/tmp/kshana-stage1 emit-c self/cli.ksh > /tmp/kshana-stage1.c
gcc -O2 -std=c11 -w /tmp/kshana-stage1.c -o /tmp/kshana-stage2 -lm
/tmp/kshana-stage2 emit-c self/cli.ksh > /tmp/kshana-stage2.c
diff /tmp/kshana-py.c /tmp/kshana-stage1.c
diff /tmp/kshana-stage1.c /tmp/kshana-stage2.c
echo "FIXPOINT OK: Python, stage1 and stage2 emit identical C ($(wc -l < /tmp/kshana-stage1.c) lines)"
