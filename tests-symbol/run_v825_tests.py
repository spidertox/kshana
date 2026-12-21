#!/usr/bin/env python3
"""v8.25 tests: pure-KSHANA krand seeded PRNG determinism."""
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


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    outputs = {}
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            prog.write_text(
                f'&"{ROOT}/stdlib/krand.ksh"\n'
                "krseed(123)\n"
                "vals:ai:=[]\n@k:0..19{vals<<krint(0,1000000)}\n"
                "!vals\n"
                "krseed(9)\n"
                "!krshuffle([1,2,3,4,5,6,7,8,9,10])\n"
                # distribution sanity: mean of 1000 draws in range
                "krseed(1)\ns:=0\n@k:0..999{s+=krint(0,9)}\n!s\n")
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=180)
            outputs[label] = r.stdout
            lines = r.stdout.strip().split("\n")
            mean_ok = len(lines) == 3 and 4000 < int(lines[2]) < 5000
            shuffle = json.loads(lines[1]) if len(lines) == 3 else []
            check(f"{label} krand distribution+permutation",
                  mean_ok and sorted(shuffle) == list(range(1, 11)),
                  f"out={r.stdout!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v825.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v825 example", r.stdout.startswith("dice: "),
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.38.0",
              '"version":"8.38.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    if len(outputs) == 2:
        check("krand identical across compilers",
              outputs["py"] == outputs["self"],
              f"py={outputs['py']!r} self={outputs['self']!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
