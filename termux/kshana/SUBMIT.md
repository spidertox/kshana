# KSHANA ko Termux packages mein submit karna — guide

Status: **v8.37.0 ke liye taiyaar hai, submit NAHI kiya gaya.**
Phase L verification (2026-12-20): `release/kshana.c` zig cc se
`aarch64-linux-musl` target par cross-compile hua (static ELF;
zig 0.17 android/bionic libc nahi deta, isliye yeh Termux proof
nahi hai — Termux build device par clang se hoga), aur
`install.sh` clang + fake Termux PREFIX ke saath simulate karke
fib(20)=6765 verify hua (`tests-symbol/run_v73_tests.py`). Asli
device test abhi bhi baaki hai — cross-compile device test nahi hai. Yeh folder
(`build.sh`) termux-packages style mein hai; neeche ke steps user ko
khud karne hain, kyunki PR user ke GitHub account se jayega aur
maintainer bhi wahi hoga.

## Pehle upstream (spidertox/kshana) mein yeh pakka karo

1. **Release tag banao.** `build.sh` tarball
   `https://github.com/spidertox/kshana/archive/refs/tags/v<VERSION>.tar.gz`
   se leta hai, isliye repo mein usi version ka tag hona chahiye
   (abhi `TERMUX_PKG_VERSION=7.4.0` likha hai — jo tag banao, wahi
   version yahan rakho).
2. **SHA256 bharo.** Tag banne ke baad:
   ```bash
   curl -L https://github.com/spidertox/kshana/archive/refs/tags/v8.37.0.tar.gz -o kshana.tar.gz
   sha256sum kshana.tar.gz
   ```
   Yeh hash `build.sh` mein `REPLACE_WITH_SHA256_OF_RELEASE_TARBALL`
   ki jagah dalo. Bina iske build fail hoga — yeh jaan-bujh kar
   placeholder hai, galat hash se behtar hai.
3. **LICENSE file repo mein rakho.** README "MIT — see LICENSE" kehta
   hai; agar repo root mein `LICENSE` file nahi hai toh pehle woh add
   karo (Termux reviewers license file dekhte hain).
4. **Device par compiler-naam verify karo.** `kshana run` generated C
   ko compile karne ke liye device par C compiler bulata hai.
   Termux mein `clang` package `clang` (aur aam taur par `cc`) deta
   hai, `gcc` nahi. Ek asli Termux device/emulator par test karo ki
   kshana jo naam bulata hai woh `clang` install karne se milta hai
   ya nahi; agar woh `gcc` dhoondhta hai toh ya toh upstream mein
   `cc`/`$CC` fallback add karna hoga, ya package mein chhota
   wrapper/symlink sochna hoga. Yeh step skip mat karo — bina iske
   package install hoga lekin `kshana run` device par fail ho sakta hai.
5. `release/kshana.c` us tag mein maujood aur current ho (build wahi
   compile karta hai; Python ki zaroorat nahi).

## Local build test (submit se pehle)

termux-packages ka build Docker mein chalta hai:

```bash
git clone https://github.com/termux/termux-packages
cd termux-packages
mkdir -p packages/kshana
cp /path/to/tooling/termux/kshana/build.sh packages/kshana/
./scripts/run-docker.sh ./build-package.sh -I kshana
```

(`-I` dependencies bhi build/download karta hai. Exact flags repo ke
current docs se confirm kar lena — build system samay ke saath badalta
hai.) Build safal ho toh `.deb` banta hai; use asli device par
`pkg install ./kshana_*.deb` karke yeh chalao:

```bash
echo '$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}!fib(20)' > fib.ksh
kshana run fib.ksh   # expected: 6765
```

## PR submit karna

1. `termux/termux-packages` ko apne account par fork karo.
2. Branch banao, sirf `packages/kshana/build.sh` add karo
   (yeh `SUBMIT.md` PR mein NAHI jayega — yeh sirf tumhare liye hai).
3. Commit message style aam taur par: `new package: kshana` —
   repo ke recent commits/CONTRIBUTING se confirm kar lena.
4. PR kholo; description mein likho: KSHANA kya hai, source kahan hai,
   runtime deps (`clang` kyunki compiler generated C ko device par
   compile karta hai; `curl` HTTP builtins ke liye), aur device par
   test ka result (fib output).
5. Reviewer jo changes mange (version, description, deps) woh usi
   branch par push karte raho.

## Dhyaan rahe

- Package accept hona Termux maintainers ke review par hai; naya
  package kabhi-kabhi "upstream aur mature ho" keh kar roka bhi ja
  sakta hai. Tab tak apna khud ka repo (termux TUR ya GitHub release
  `.deb`) fallback hai.
- Har nayi KSHANA release par `TERMUX_PKG_VERSION` + `TERMUX_PKG_SHA256`
  update karke chhota PR bhejna hoga (ya auto-update config, agar
  reviewers suggest karein).
- Architectures: build.sh architecture-specific kuch nahi karta, isliye
  default sab (aarch64/arm/i686/x86_64) ke liye build hona chahiye —
  lekin asli device test aarch64 par hi sabse zaroori hai.
