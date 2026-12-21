#!/usr/bin/env python3
"""v8.38 tests: pure-KSHANA kret retry + circuit breaker."""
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


def fmt(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def oracle():
    # KRetry(4, 0.5, 2.0, 3.0, seed=1)
    maxatt, base, mult, capv, seed, att = 4, 0.5, 2.0, 3.0, 1, 0

    def delayfor(n):
        if n < 1:
            return 0.0
        d = base
        for _ in range(1, n):
            d *= mult
        h = (seed * 31 + n * 17) % 8
        d *= 1.0 + h / 16.0
        if capv > 0 and d > capv:
            d = capv
        return d

    out = []
    for n in range(0, 7):
        out.append(str(int(delayfor(n) * 10000)))
    for _ in range(5):
        att += 1
        out.append(fmt(att < maxatt))
        nd = delayfor(att) if 1 <= att and att < maxatt else 0.0
        out.append(str(int(nd * 10000)))
    att = 0  # recordok
    out.append(fmt(att < maxatt))
    out.append(str(att))
    # KBreaker(thr=2, cool=10.0); events: (action, now)
    thr, cool, fails, opened, mode, probe = 2, 10.0, 0, 0.0, 0, 0
    events = [("allow", 0.0), ("fail", 1.0), ("allow", 1.0),
              ("fail", 2.0), ("allow", 5.0), ("mode", 5.0),
              ("wait", 5.0), ("allow", 11.9), ("allow", 12.0),
              ("mode", 12.0), ("allow", 12.0), ("fail", 13.0),
              ("mode", 13.0), ("allow", 22.9), ("allow", 23.0),
              ("ok", 23.0), ("mode", 23.0), ("allow", 23.0),
              ("fail", 24.0), ("ok", 24.0), ("mode", 24.0)]
    for act, now in events:
        if act == "allow":
            if mode == 0:
                out.append("true")
            elif mode == 1:
                if now - opened >= cool:
                    mode, probe = 2, 1
                    out.append("true")
                else:
                    out.append("false")
            elif probe == 1:
                out.append("false")
            else:
                probe = 1
                out.append("true")
        elif act == "fail":
            fails += 1
            probe = 0
            if mode == 2 or fails >= thr:
                mode, opened = 1, now
            out.append(str(fails))
        elif act == "ok":
            fails, mode, probe = 0, 0, 0
            out.append(str(fails))
        elif act == "mode":
            if mode == 0:
                out.append("closed")
            elif mode == 2 or now - opened >= cool:
                out.append("half-open")
            else:
                out.append("open")
        elif act == "wait":
            w = opened + cool - now if mode == 1 else 0.0
            out.append(str(int(max(w, 0.0) * 10000)))
    return "\n".join(out) + "\n"


PROG_BODY = """r:=krtnew(4,0.5,2.0,3.0,1)
@i:0..6{!ti(r.delayfor(i)*10000.0)}
@i:0..4{!r.recordfail();!ti(r.nextdelay()*10000.0)}
r.recordok()
!r.shouldretry()
!r.attempts()
b:=kbrnew(2,10.0)
!b.allowcall(0.0)
b.recordfail(1.0);!b.failcount()
!b.allowcall(1.0)
b.recordfail(2.0);!b.failcount()
!b.allowcall(5.0)
!b.mode(5.0)
!ti(b.waituntil(5.0)*10000.0)
!b.allowcall(11.9)
!b.allowcall(12.0)
!b.mode(12.0)
!b.allowcall(12.0)
b.recordfail(13.0);!b.failcount()
!b.mode(13.0)
!b.allowcall(22.9)
!b.allowcall(23.0)
b.recordok();!b.failcount()
!b.mode(23.0)
!b.allowcall(23.0)
b.recordfail(24.0);!b.failcount()
b.recordok();!b.failcount()
!b.mode(24.0)
"""


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            prog.write_text(f'&"{ROOT}/stdlib/kret.ksh"\n' + PROG_BODY)
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            check(f"{label} kret vs python retry/breaker oracle",
                  r.stdout == oracle(),
                  f"out={r.stdout!r} exp={oracle()!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v838.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v838 example",
              "breaker: open allow: false probe at 11: true" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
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
