#!/usr/bin/env python3
"""v7.8 tests: WASI build of the real compiler. Builds
playground/kshana.wasm via scripts/build_wasm.py (skipped without
zig), runs it under node through playground/kshana-wasm.js shim:
--version, check ok, check structured error, fmt, emit-c (own
regex engine present), socket error-as-value program emit.
Python compiler aur (KSHANA_BIN set ho to) self binary LSP version."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = [sys.executable, str(ROOT / "bootstrap" / "compiler.py")]
BIN = os.environ.get("KSHANA_BIN", "")
passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    print(f"{'PASS' if cond else 'FAIL'} {name}"
          + (f" {detail}" if not cond else ""))
    passed, failed = passed + bool(cond), failed + (not cond)


NODE_PROG = r"""
const fs = require('fs');
const { runKshanaWasm } = require(process.argv[2]);
(async () => {
  const wasm = fs.readFileSync(process.argv[3]);
  const fib = '$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}!fib(20)\n';
  const out = {};
  out.version = await runKshanaWasm(wasm, ['--version'], {});
  out.checkOk = await runKshanaWasm(wasm, ['check', 'main.ksh'],
                                    { 'main.ksh': fib });
  out.checkBad = await runKshanaWasm(wasm, ['check', 'main.ksh'],
                                     { 'main.ksh': 'x:=1+ \n' });
  out.fmt = await runKshanaWasm(wasm, ['fmt', 'main.ksh'],
                                { 'main.ksh': fib });
  out.emitc = await runKshanaWasm(wasm, ['emit-c', 'main.ksh'],
    { 'main.ksh': '!rxf("foobar","foo|foobar")\n' });
  out.emitc.stdout = out.emitc.stdout.slice(0, 200) + '|' +
    out.emitc.stdout.includes('kshana_rx_search') + '|' +
    out.emitc.stdout.includes('sockets unavailable on WASI');
  console.log(JSON.stringify(out));
})();
"""


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.42.0",
              '"version":"8.42.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")

    with tempfile.TemporaryDirectory() as td:
        wasm = Path(td) / "kshana.wasm"
        r = subprocess.run([sys.executable,
                            str(ROOT / "scripts/build_wasm.py"),
                            "--out", str(wasm)],
                           capture_output=True, text=True, timeout=900)
        if r.returncode == 2:
            print("SKIP wasm build (zig not found)")
            print(f"\n{passed} passed, {failed} failed")
            return 1 if failed else 0
        check("wasm build via scripts/build_wasm.py",
              r.returncode == 0 and wasm.exists()
              and wasm.stat().st_size > 100000,
              f"rc={r.returncode} err={r.stderr[:300]}")
        prog = Path(td) / "t.js"
        prog.write_text(NODE_PROG)
        r = subprocess.run(["node", str(prog),
                            str(ROOT / "playground/kshana-wasm.js"),
                            str(wasm)],
                           capture_output=True, text=True, timeout=120)
        try:
            out = json.loads(r.stdout)
        except Exception:
            out = {}
        check("wasm --version", out.get("version", {}).get("stdout")
              == "Kshana 8.42.0\n", f"out={r.stdout[:300]} err={r.stderr[:200]}")
        check("wasm check ok",
              out.get("checkOk", {}).get("code") == 0
              and "OK" in out.get("checkOk", {}).get("stdout", ""))
        check("wasm check structured error",
              out.get("checkBad", {}).get("code") == 1
              and "error[E103]" in out.get("checkBad", {}).get("stderr", ""))
        check("wasm fmt",
              out.get("fmt", {}).get("stdout")
              == "$fib(n){?n<2{^n};^fib(n-1)+fib(n-2)}\n!fib(20)\n",
              f"fmt={out.get('fmt')}")
        check("wasm emit-c own regex + wasi socket stub",
              out.get("emitc", {}).get("code") == 0
              and out.get("emitc", {}).get("stdout", "")
              .endswith("|true|true"),
              f"emitc={str(out.get('emitc'))[:300]}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
