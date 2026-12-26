#!/usr/bin/env python3
"""v8.9 tests: pure-KSHANA kstats vs Python statistics oracle."""
import json
import os
import statistics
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
    data = [3.0, 1.0, 4.0, 1.0, 5.0, 9.0, 2.0, 6.0]
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            prog.write_text(
                f'&"{ROOT}/stdlib/kstats.ksh"\n'
                f"a:af:={data}\n"
                "!kstmean(a),kstmedian(a),kstvar(a),kstvars(a),"
                "kstmode(a)\n")
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            got = [float(v) for v in r.stdout.split()]
            exp = [statistics.mean(data), statistics.median(data),
                   statistics.pvariance(data),
                   statistics.variance(data), statistics.mode(data)]
            check(f"{label} kstats vs statistics module",
                  len(got) == 5 and all(abs(g - e) < 1e-9
                                        for g, e in zip(got, exp)),
                  f"got={got} exp={exp} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v89.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v89 example",
              "mean: 25 median: 25" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.65.0",
              '"version":"8.65.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
