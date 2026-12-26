#!/bin/sh
# Build the KSHANA compiler from release/kshana.c — no Python required.
# Usage: ./install.sh [--prefix DIR]   (default: build ./kshana-bin only)
# With --prefix, also installs stdlib/*.ksh to $PREFIX/share/kshana/stdlib
# so &"stdlib/..." imports work from any directory (v8.53 search path).
# A relative --prefix is resolved against the caller's directory, not
# the repository directory (v8.56 release audit).
set -eu

usage() {
  echo "Usage: ./install.sh [--prefix DIR]"
  echo "  Builds ./kshana-bin from release/kshana.c (no Python needed)."
  echo "  --prefix DIR  also install DIR/bin/kshana + DIR/share/kshana/stdlib"
  echo "  -h, --help    show this help and exit (does not build)"
}

PREFIX=""
while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help) usage; exit 0 ;;
    --prefix)
      [ $# -ge 2 ] || { echo "ERROR: --prefix needs a directory" >&2; usage >&2; exit 2; }
      [ -z "$PREFIX" ] || { echo "ERROR: --prefix given twice" >&2; exit 2; }
      PREFIX="$2"; shift 2 ;;
    --prefix=*)
      [ -z "$PREFIX" ] || { echo "ERROR: --prefix given twice" >&2; exit 2; }
      PREFIX="${1#--prefix=}"; shift ;;
    *) echo "ERROR: unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done
if [ -n "$PREFIX" ]; then
  case "$PREFIX" in
    /*) ;;
    *) PREFIX="$(pwd)/$PREFIX" ;;
  esac
  if [ -e "$PREFIX" ] && [ ! -d "$PREFIX" ]; then
    echo "ERROR: --prefix $PREFIX exists and is not a directory" >&2
    exit 2
  fi
fi

# Resolve the repository directory (this script's directory), however
# the script was invoked: ./install.sh, sh install.sh, /path/install.sh.
case "$0" in
  */*) SCRIPT_DIR="${0%/*}" ;;
  *) SCRIPT_DIR="." ;;
esac
cd "$SCRIPT_DIR"

CC_BIN="${CC:-}"
if [ -z "$CC_BIN" ]; then
  for c in cc gcc clang; do
    if command -v "$c" >/dev/null 2>&1; then CC_BIN="$c"; break; fi
  done
fi
[ -n "$CC_BIN" ] || { echo "ERROR: no C compiler (cc/gcc/clang) found — install one first (apt install gcc / pkg install clang / xcode-select --install), then re-run ./install.sh" >&2; exit 1; }
echo "Building kshana-bin with $CC_BIN (no Python; first build takes ~10s)..."
EXTRA_LIBS=""
case "$(uname -s 2>/dev/null)" in
  MINGW*|MSYS*|CYGWIN*) EXTRA_LIBS="-lws2_32" ;;  # Winsock2 (v7.5)
esac
"$CC_BIN" -O2 -std=c11 -w -fno-omit-frame-pointer release/kshana.c -o kshana-bin -lm -pthread $EXTRA_LIBS
SMOKE="$(mktemp "${TMPDIR:-/tmp}/kshana-smoke.XXXXXX.ksh")"
trap 'rm -f "$SMOKE"' EXIT INT TERM
printf '$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}!fib(20)\n' > "$SMOKE"
OUT="$(./kshana-bin run --json "$SMOKE")"
case "$OUT" in *6765*) echo "Smoke test ok: fib(20) = 6765";; *) echo "ERROR: smoke test failed: $OUT" >&2; exit 1;; esac
# v8.56: release audit -- argument parsing, relative --prefix, LICENSE.
# v8.55: agent error ergonomics (docs/AGENT-QUICKSTART.md).
# v8.54: the smoke run is a cold run -- it compiles single-TU fast and
# warms the cached runtime object in the background (KSHANA_NO_WARM=1
# opts out), so the first changed program is fast too.
echo "Runtime cache warming in the background (kshana doctor shows when warm)."
if [ -n "$PREFIX" ]; then
  mkdir -p "$PREFIX/bin" "$PREFIX/share/kshana/stdlib"
  cp kshana-bin "$PREFIX/bin/kshana"
  cp stdlib/*.ksh "$PREFIX/share/kshana/stdlib/"
  cp LICENSE "$PREFIX/share/kshana/LICENSE"
  echo "Installed: $PREFIX/bin/kshana (+ stdlib in $PREFIX/share/kshana/stdlib)"
  echo "Done. Verify: $PREFIX/bin/kshana doctor"
  echo "Try: $PREFIX/bin/kshana run examples/agent.ksh"
else
  echo "Done. Verify: ./kshana-bin doctor"
  echo "Try: ./kshana-bin run examples/agent.ksh"
  echo "Install: ./install.sh --prefix ~/.local   # then ~/.local/bin/kshana"
fi
