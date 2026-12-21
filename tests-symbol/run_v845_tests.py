#!/usr/bin/env python3
"""v8.45 tests: pure-KSHANA kcron (cron parser + next-run).

Oracle: an independent manual Python implementation on datetime
(croniter is not installed; no network installs). The oracle
brute-force steps minute-by-minute (second-by-second for
6-field expressions over short horizons), so it shares no
jump logic with the KSHANA implementation. Semantics checked:
5/6 fields, *, lists, ranges, steps (*/n, a-b/n, a/n), month /
dow names, dow 7 = Sunday, ? in dom/dow, @shortcuts, Vixie
dom/dow rule (both restricted = OR, one star = AND), leap
years, month lengths, fixed offsets, strictly-after, invalid
expressions throwing "kcron: ..." errors.
"""
import datetime as dt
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

MON = {n: i + 1 for i, n in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN",
     "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
DOW = {n: i for i, n in enumerate(
    ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"])}
SHORT = {"@yearly": "0 0 1 1 *", "@annually": "0 0 1 1 *",
         "@monthly": "0 0 1 * *", "@weekly": "0 0 * * 0",
         "@daily": "0 0 * * *", "@midnight": "0 0 * * *",
         "@hourly": "0 * * * *"}


def check(name, cond, detail=""):
    global passed, failed
    print(f"{'PASS' if cond else 'FAIL'} {name}"
          + (f" {detail}" if not cond else ""))
    passed, failed = passed + bool(cond), failed + (not cond)


def ofield(f, lo, hi, names=None):
    out = set()
    for item in f.split(","):
        body, _, step = item.partition("/")
        step = int(step) if step else 1
        if body in ("*", "?"):
            a, b = lo, hi
        elif "-" in body:
            x, y = body.split("-", 1)
            a = names[x.upper()] if names and x.upper() in names else int(x)
            b = names[y.upper()] if names and y.upper() in names else int(y)
        else:
            a = names[body.upper()] if names and body.upper() in names \
                else int(body)
            b = hi if step and "/" in item else a
        out.update(range(a, b + 1, step))
    return out


def oparse(expr):
    expr = SHORT.get(expr.strip().lower(), expr)
    f = expr.split()
    hassec = len(f) == 6
    o = 1 if hassec else 0
    return {
        "sec": ofield(f[0], 0, 59) if hassec else {0},
        "min": ofield(f[o], 0, 59), "hour": ofield(f[o + 1], 0, 23),
        "dom": ofield(f[o + 2], 1, 31), "mon": ofield(f[o + 3], 1, 12, MON),
        "dow": {0 if v == 7 else v for v in ofield(f[o + 4], 0, 7, DOW)},
        "domstar": f[o + 2][0] in "*?", "dowstar": f[o + 4][0] in "*?",
        "hassec": hassec,
    }


def omatch(p, t):
    # t: naive datetime in local (offset) time; weekday Mon=0
    wd = (t.weekday() + 1) % 7
    if t.second not in p["sec"] or t.minute not in p["min"] \
            or t.hour not in p["hour"] or t.month not in p["mon"]:
        return False
    domok, dowok = t.day in p["dom"], wd in p["dow"]
    return domok and dowok if (p["domstar"] or p["dowstar"]) \
        else domok or dowok


def onext(expr, epoch, off):
    p = oparse(expr)
    step = dt.timedelta(seconds=1 if p["hassec"] else 60)
    t = dt.datetime.fromtimestamp(epoch + off * 60, dt.timezone.utc) \
        .replace(tzinfo=None)
    t = t.replace(microsecond=0) + step
    if not p["hassec"]:
        t = t.replace(second=0)
    for _ in range(3_000_000):
        if omatch(p, t):
            return int(t.replace(tzinfo=dt.timezone.utc).timestamp()) \
                - off * 60
        t += step
    raise AssertionError(f"oracle horizon: {expr}")


def E(y, mo, d, h=0, mi=0, s=0):
    return int(dt.datetime(y, mo, d, h, mi, s,
                           tzinfo=dt.timezone.utc).timestamp())


BASE = E(2026, 1, 1)          # Thursday 00:00 UTC
NEXT_CASES = [
    ("* * * * *", BASE, 0), ("*/15 * * * *", BASE + 60, 0),
    ("0 9 * * MON-FRI", BASE, 0), ("0 9 * * MON-FRI", E(2026, 1, 2, 9), 0),
    ("30 8 1 * *", BASE, 0), ("0 0 29 2 *", E(2025, 3, 1), 0),
    ("0 0 31 * *", E(2026, 1, 31), 0), ("0 0 31 * *", E(2026, 4, 1), 0),
    ("0 0 13 * 5", BASE, 0),            # dom/dow OR: Fri Jan 2
    ("0 0 */2 * 1", BASE, 0),           # star AND: odd Monday
    ("0 0 * * 7", BASE, 0), ("0 0 * * SUN", BASE, 0),
    ("0 0 ? * SAT", BASE, 0), ("0 12 15 JAN,JUN *", BASE, 0),
    ("0 0 1 jan *", E(2026, 6, 1), 0), ("15,45 10-12/2 * * *", BASE, 0),
    ("5/20 * * * *", BASE, 0), ("0 0 1-7 * 1", BASE, 0),
    ("@daily", BASE, 0), ("@midnight", BASE - 1, 0),
    ("@hourly", BASE, 330), ("@weekly", BASE, 0),
    ("@monthly", BASE, 0), ("@yearly", BASE, 0),
    ("@annually", E(2026, 12, 31, 23, 59), 0),
    ("0 30 9 * * *", BASE, 0),          # 6-field seconds
    ("*/20 * * * * *", BASE + 7, 0), ("30 * * * * *", BASE + 30, 0),
    ("0 9 * * *", BASE, 330), ("0 9 * * *", BASE, -300),
    ("0 0 * * *", BASE, 330), ("59 23 31 12 *", BASE, 0),
    ("0 0 1 1 *", E(2026, 12, 31, 23, 59, 30), 0),
    ("  0   9  *  *  mon-fri  ", BASE, 0),
]
INVALID = ["", "* * * *", "* * * * * * *", "61 * * * *", "* 24 * * *",
           "0 0 0 * *", "0 0 32 * *", "0 0 * 13 *", "0 0 * * 8",
           "*/0 * * * *", "*/x * * * *", "5-2 * * * *",
           "0 0 * * FRI-MON", "0 0 * FOO *", "0 0 L * *",
           "0 0 * * 5#3", "@reboot", "@bogus", "1,,2 * * * *",
           "? * * * *", "-5 * * * *", "5- * * * *", "0 0 * * * extra"]


def run_prog(cmd, src, td):
    prog = Path(td) / "t.ksh"
    prog.write_text(src)
    return subprocess.run(cmd + ["run", str(prog)], capture_output=True,
                          text=True, timeout=180)


def main():
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    expected = [str(onext(e, ep, off)) for e, ep, off in NEXT_CASES]
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            lines = [f'&"{ROOT}/stdlib/kcron.ksh"']
            for e, ep, off in NEXT_CASES:
                lines.append(f'!kcronnext("{e}",{ep},{off})')
            r = run_prog(cmd, "\n".join(lines) + "\n", td)
            got = r.stdout.split()
            check(f"{label} kcronnext {len(NEXT_CASES)} oracle cases",
                  got == expected,
                  f"got={got} want={expected} err={r.stderr[:200]}")
            # validity + error messages
            lines = [f'&"{ROOT}/stdlib/kcron.ksh"']
            for e in INVALID:
                lines.append(f'!kcronvalid("{e}")')
            lines.append('??{kcronparse("61 * * * *")}:{!ex()}')
            lines.append('??{kcronnext("0 0 30 2 *",%d,0)}:{!ex()}' % BASE)
            lines.append('??{kcronparse("@reboot")}:{!ex()}' )
            r = run_prog(cmd, "\n".join(lines) + "\n", td)
            out = r.stdout.strip().split("\n")
            check(f"{label} invalid {len(INVALID)} rejected",
                  out[:len(INVALID)] == ["false"] * len(INVALID),
                  f"out={out[:len(INVALID)]} err={r.stderr[:200]}")
            check(f"{label} error messages name kcron + cause",
                  len(out) == len(INVALID) + 3
                  and "kcron:" in out[-3] and "minute" in out[-3]
                  and "no fire time" in out[-2]
                  and "@reboot" in out[-1],
                  f"out={out[-3:]}")
            # match / nextn / desc / parse fields / century leap
            src = f'''&"{ROOT}/stdlib/kcron.ksh"
!kcronmatch("0 9 * * MON-FRI",{E(2026, 1, 1, 9)},0),kcronmatch("0 9 * * MON-FRI",{E(2026, 1, 3, 9)},0),kcronmatch("0 9 * * *",{E(2026, 1, 1, 9, 0, 30)},0)
!kcronmatch("30 0 9 * * *",{E(2026, 1, 1, 9, 0, 30)},0),kcronmatch("0 0 13 * 5",{E(2026, 1, 13)},0),kcronmatch("0 0 13 * 5",{E(2026, 1, 14)},0)
!kcronnextn("@daily",{BASE},0,3),kcronnextn("@daily",{BASE},0,0)
!kcrondesc("*/15 9-17 * * MON-FRI")
!kcrondesc("@weekly"),kcrondesc("30 8 1 JAN *")
p:=kcronparse("0 0 */2 * 1")
!p.doms,p.dows,p.domstar,p.dowstar,p.hassec
q:=kcronparse("*/20 * * * * *")
!q.secs,q.hassec
!kcronnext("0 0 29 2 *",{E(2096, 3, 1)},0)=={E(2104, 2, 29)}
'''
            r = run_prog(cmd, src, td)
            want = [
                "true false false",
                "true true false",
                f"[{E(2026, 1, 2)}, {E(2026, 1, 3)}, {E(2026, 1, 4)}] []",
                "sec=0 min=0,15,30,45 hour=9-17 dom=* month=* dow=1-5",
                "sec=0 min=0 hour=0 dom=* month=* dow=0 sec=0 min=30 "
                "hour=8 dom=1 month=1 dow=*",
            ]
            got = r.stdout.strip().split("\n")
            check(f"{label} match/nextn/desc",
                  got[:5] == want, f"got={got} err={r.stderr[:200]}")
            check(f"{label} parse fields + 2104 leap (century rule)",
                  len(got) == 8 and got[5].endswith("true false false")
                  and got[6].endswith("true") and got[7] == "true",
                  f"got={got[5:]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v845.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v845 example",
              "next weekday 09:00 IST: 2026-01-01T09:00:00+05:30"
              in r.stdout and "valid @daily: true" in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.48.0",
              '"version":"8.48.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
