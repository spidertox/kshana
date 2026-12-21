#!/bin/sh
# Build the KSHANA compiler from release/kshana.c — no Python required.
# Usage: ./install.sh [--prefix DIR]   (default: build ./kshana-bin only)
# With --prefix, also installs stdlib/*.ksh to $PREFIX/share/kshana/stdlib
# so &"stdlib/..." imports work from any directory (v8.53 search path).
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
[ -n "$CC_BIN" ] || { echo "ERROR: no C compiler (cc/gcc/clang) found — install one first (apt install gcc / pkg install clang / xcode-select --install), then re-run ./install.sh" >&2; exit 1; }
echo "Building kshana-bin with $CC_BIN (no Python; first build takes ~15s)..."
EXTRA_LIBS=""
case "$(uname -s 2>/dev/null)" in
  MINGW*|MSYS*|CYGWIN*) EXTRA_LIBS="-lws2_32" ;;  # Winsock2 (v7.5)
esac
"$CC_BIN" -O2 -std=c11 -w -fno-omit-frame-pointer release/kshana.c -o kshana-bin -lm -pthread $EXTRA_LIBS
SMOKE="${TMPDIR:-/tmp}/kshana-smoke.ksh"
printf '$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}!fib(20)\n' > "$SMOKE"
OUT="$(./kshana-bin run --json "$SMOKE")"
case "$OUT" in *6765*) echo "Smoke test ok: fib(20) = 6765";; *) echo "ERROR: smoke test failed: $OUT" >&2; exit 1;; esac
if [ -n "$PREFIX" ]; then
  mkdir -p "$PREFIX/bin" "$PREFIX/share/kshana/stdlib"
  cp kshana-bin "$PREFIX/bin/kshana"
  cp stdlib/*.ksh "$PREFIX/share/kshana/stdlib/"
  echo "Installed: $PREFIX/bin/kshana (+ stdlib in $PREFIX/share/kshana/stdlib)"
  echo "Done. Verify: $PREFIX/bin/kshana doctor"
  echo "Try: $PREFIX/bin/kshana run examples/agent.ksh"
else
  echo "Done. Verify: ./kshana-bin doctor"
  echo "Try: ./kshana-bin run examples/agent.ksh"
  echo "Install: ./install.sh --prefix ~/.local   # then ~/.local/bin/kshana"
fi
