#!/bin/sh
# Build the KSHANA compiler from release/kshana.c — no Python required.
# Usage: ./install.sh [--prefix DIR]   (default: build ./kshana-bin only)
set -eu
cd "${0%/*}" 2>/dev/null || cd .
PREFIX=""
if [ "${1:-}" = "--prefix" ]; then PREFIX="${2:?--prefix needs a directory}"; fi
CC_BIN="${CC:-}"
if [ -z "$CC_BIN" ]; then
  for c in cc gcc clang; do
    if command -v "$c" >/dev/null 2>&1; then CC_BIN="$c"; break; fi
  done
fi
[ -n "$CC_BIN" ] || { echo "ERROR: no C compiler (cc/gcc/clang) found" >&2; exit 1; }
echo "Building kshana-bin with $CC_BIN (no Python)..."
EXTRA_LIBS=""
case "$(uname -s 2>/dev/null)" in
  MINGW*|MSYS*|CYGWIN*) EXTRA_LIBS="-lws2_32" ;;  # Winsock2 (v7.5)
esac
"$CC_BIN" -O2 -std=c11 -w -fno-omit-frame-pointer release/kshana.c -o kshana-bin -lm -pthread $EXTRA_LIBS
SMOKE="${TMPDIR:-/tmp}/kshana-smoke.ksh"
printf '$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}!fib(20)\n' > "$SMOKE"
OUT="$(./kshana-bin run --json "$SMOKE")"
echo "$OUT"
case "$OUT" in *6765*) ;; *) echo "ERROR: smoke test failed" >&2; exit 1;; esac
if [ -n "$PREFIX" ]; then
  mkdir -p "$PREFIX/bin"
  cp kshana-bin "$PREFIX/bin/kshana"
  echo "Installed: $PREFIX/bin/kshana"
fi
echo "Done. Try: ./kshana-bin run examples/data.ksh"
