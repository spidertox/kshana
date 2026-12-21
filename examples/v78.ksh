# v78.ksh — v7.8 demo: the compiler also builds for WASI/browser
# (playground Check/Fmt/Emit C run the real compiler as WASM).
# This program itself is plain native KSHANA.
# Run: kshana run examples/v78.ksh
!"regex longest:",rxf("foobar","foo|foobar")
??{thr("boom")}:{!"caught:",ex()}
!"version check via check/fmt/emit-c in the playground WASM build"
