TERMUX_PKG_HOMEPAGE=https://github.com/spidertox/kshana
TERMUX_PKG_DESCRIPTION="KSHANA - symbol-based programming language designed exclusively for AI coding agents"
TERMUX_PKG_LICENSE="MIT"
TERMUX_PKG_MAINTAINER="@spidertox"
# NOTE: v8.45.0 (Phase O). Before submitting, create the v8.45.0 upstream
# tag and replace SHA256 with the checksum of that tag's tarball
# (see SUBMIT.md). The compiler itself is verified: release/kshana.c
# cross-compiles for aarch64-linux-musl with zig cc (not bionic;
# zig 0.17 ships no android libc), and install.sh
# was simulated with clang + a fake Termux PREFIX (run_v73_tests.py).
TERMUX_PKG_VERSION=8.45.0
TERMUX_PKG_SRCURL=https://github.com/spidertox/kshana/archive/refs/tags/v${TERMUX_PKG_VERSION}.tar.gz
TERMUX_PKG_SHA256=REPLACE_WITH_SHA256_OF_RELEASE_TARBALL
# Runtime deps: kshana compiles programs by invoking a C compiler on the
# device (generated C -> native binary), and the v5.1 HTTP builtins
# (hget/hpost/hcode) shell out to curl.
TERMUX_PKG_DEPENDS="clang, curl"
TERMUX_PKG_BUILD_IN_SRC=true

termux_step_make() {
	# release/kshana.c is the whole KSHANA compiler (written in KSHANA)
	# emitted as a single C11 file, so the package build is one cc call.
	# $CC/$CFLAGS/$LDFLAGS are set by the termux-packages build system
	# for the target architecture; do not hardcode the host compiler.
	$CC $CPPFLAGS $CFLAGS $LDFLAGS \
		-O2 -std=c11 -w -fno-omit-frame-pointer \
		release/kshana.c -o kshana -lm
}

termux_step_make_install() {
	install -Dm755 kshana "$TERMUX_PREFIX/bin/kshana"
	install -Dm644 SPEC.md "$TERMUX_PREFIX/share/doc/kshana/SPEC.md"
	for f in stdlib/*.ksh; do
		install -Dm644 "$f" "$TERMUX_PREFIX/share/kshana/stdlib/$(basename "$f")"
	done
	install -Dm644 docs/CHEATSHEET.md "$TERMUX_PREFIX/share/doc/kshana/CHEATSHEET.md"
	install -Dm644 docs/TUTORIAL.md "$TERMUX_PREFIX/share/doc/kshana/TUTORIAL.md"
	install -Dm644 README.md "$TERMUX_PREFIX/share/doc/kshana/README.md"
	# Upstream README references a LICENSE file; install it if present.
	if [ -f LICENSE ]; then
		install -Dm644 LICENSE "$TERMUX_PREFIX/share/doc/kshana/LICENSE"
	fi
}
