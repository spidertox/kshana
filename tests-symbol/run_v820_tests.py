#!/usr/bin/env python3
"""v8.20 tests: pure-KSHANA kcrc vs zlib oracle."""
import json
import os
import subprocess
import sys
import tempfile
import zlib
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


def main():
    samples = ["", "a", "123456789", "hello world", "KSHANA" * 50]
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            lines = "\n".join(
                f'!kcrc32({json.dumps(s)}),kadler32({json.dumps(s)})'
                for s in samples)
            prog.write_text(f'&"{ROOT}/stdlib/kcrc.ksh"\n{lines}\n')
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=180)
            exp = "\n".join(
                f"{zlib.crc32(s.encode())} {zlib.adler32(s.encode())}"
                for s in samples) + "\n"
            check(f"{label} kcrc vs zlib {len(samples)} samples",
                  r.stdout == exp,
                  f"out={r.stdout!r} exp={exp!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v820.ksh")],
                           capture_output=True, text=True, timeout=120)
        exp = (f"crc32: {zlib.crc32(b'kshana'):08x} "
               f"adler32: {zlib.adler32(b'kshana')}")
        check(f"{label} v820 example", exp in r.stdout,
              f"out={r.stdout!r} exp={exp!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.53.0",
              '"version":"8.53.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
