#!/usr/bin/env python3
"""v8.54 tests: cold-start / first-run speed (maturity performance).

Profile (v8.53, this machine class): cold first run 3.65s, warm
cache hit 18ms, changed program with cached runtime object 146ms,
--no-cache 310ms, emit-c 3ms. Breakdown: ~3.4s of the cold run was
cc -O2 optimising the whole de-static'd runtime translation unit
(376 functions, most unused by the program) to build the cached
rt.o synchronously; the same program compiled as one TU with the
static runtime (dead-stripped by cc) takes ~0.31s. Runtime slicing
was measured and rejected (hello still needs 56/423 functions,
59KB, ~0.46s to compile -- worse than single-TU).

Fix, both compilers: a cold cache compiles single-TU like
--no-cache and warms rt.o in a detached, nice'd, lock-guarded
background process (sleep 2 first so an immediate edit-rerun does
not fight it for CPU; atomic rename; identical v8.50 cache keys:
generated C + cc name/version fingerprint + flags + platform +
version + mode). KSHANA_NO_WARM=1 opts out, KSHANA_WARM_SYNC=1
forces the old synchronous split build, KSHANA_WARM_BG=1 forces
background warming on single-core machines (skipped there and on
Windows by default). doctor reports runtime-cache state.

Correctness/stale-cache regressions covered here: source/module
change never serves stale, --fast is a separate entry, cc --version
change is a separate entry, empty bin/rt entries are rebuilt, a
fresh warm-lock blocks duplicate warming, a stale lock is stolen,
NO_WARM leaves no rt.o/lock, WARM_SYNC builds rt.o immediately.
Offline."""
import json
import os
import subprocess
import sys
import tempfile
import time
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


def run(cmd, args, cwd, env, timeout=180):
    t = time.perf_counter()
    r = subprocess.run(cmd + args, capture_output=True, text=True,
                       cwd=cwd, env=env, timeout=timeout)
    return r, (time.perf_counter() - t) * 1000


def wait_warm(cache, timeout=40):
    """Wait until rt.o exists and no warm lock/src remains."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        rts = [p for p in cache.glob("rt-*.o") if p.stat().st_size > 0]
        locks = list(cache.glob("*.lock"))
        if rts and not locks:
            return rts
        time.sleep(0.25)
    return []


def suite(label, cmd, td):
    td = Path(td)
    td.mkdir(parents=True)
    home = td / "home"; home.mkdir()
    cache = td / "cache"
    env = {**os.environ, "HOME": str(home),
           "KSHANA_CACHE_DIR": str(cache), "KSHANA_WARM_BG": "1"}
    env.pop("KSHANA_NO_WARM", None)
    env.pop("KSHANA_WARM_SYNC", None)
    hello = td / "hello.ksh"
    hello.write_text('!"namaste",40+2\n')

    # doctor on a cold cache: runtime cache reported cold
    r, _ = run(cmd, ["doctor", "--json"], td, env)
    try:
        doc = json.loads(r.stdout)
        cold_doc = (doc["runtime_cache_warm"] is False
                    and doc["runtime_cache_objects"] == 0
                    and doc["version"] == "8.64.0")
    except Exception as e:  # noqa: BLE001
        cold_doc, doc = False, str(e)
    check(f"{label} doctor runtime-cache cold + version", cold_doc,
          r.stdout + r.stderr + str(doc))

    # cold first run: single-TU fast path, correct output, bin cached
    r, cold_ms = run(cmd, ["run", str(hello)], td, env)
    bins = list(cache.glob("bin-*")) if cache.exists() else []
    print(f"  [{label}] cold {cold_ms:.0f}ms")
    check(f"{label} cold run fast + correct + bin cached",
          r.returncode == 0 and r.stdout.strip() == "namaste 42"
          and len(bins) == 1 and cold_ms < 2500,
          f"rc={r.returncode} out={r.stdout!r} err={r.stderr[:200]} "
          f"cold={cold_ms:.0f}ms bins={len(bins)}")

    # warm hit: same program, no recompile
    r, warm_ms = run(cmd, ["run", str(hello)], td, env)
    print(f"  [{label}] warm {warm_ms:.0f}ms")
    check(f"{label} warm hit correct",
          r.returncode == 0 and r.stdout.strip() == "namaste 42"
          and len(list(cache.glob("bin-*"))) == 1,
          r.stdout + r.stderr)

    # background warm completes: rt.o present, lock/src cleaned up
    rts = wait_warm(cache)
    leftovers = (list(cache.glob("*.lock"))
                 + list(cache.glob("rt-*.o.c")))
    r, _ = run(cmd, ["doctor", "--json"], td, env)
    try:
        doc = json.loads(r.stdout)
        warm_doc = (doc["runtime_cache_warm"] is True
                    and doc["runtime_cache_objects"] >= 1)
    except Exception as e:  # noqa: BLE001
        warm_doc, doc = False, str(e)
    check(f"{label} bg warm rt.o + cleanup + doctor warm",
          len(rts) >= 1 and not leftovers and warm_doc,
          f"rts={rts} leftovers={leftovers} doc={doc}")

    # changed program after warm: incremental path, never stale
    mod = td / "mod.ksh"; mod.write_text("$v():i{^1}\n")
    prog = td / "p.ksh"; prog.write_text('&"mod.ksh"\n!v()\n')
    r1, _ = run(cmd, ["run", str(prog)], td, env)
    mod.write_text("$v():i{^2}\n")
    r2, changed_ms = run(cmd, ["run", str(prog)], td, env)
    print(f"  [{label}] changed-after-warm {changed_ms:.0f}ms")
    check(f"{label} module change not stale (rt warm)",
          r1.stdout.strip() == "1" and r2.stdout.strip() == "2",
          r1.stdout + r2.stdout + r2.stderr)

    # --fast is a separate cache entry (bin and rt), correct output
    before_bins = len(list(cache.glob("bin-*")))
    r, _ = run(cmd, ["run", "--fast", str(prog)], td, env)
    check(f"{label} --fast separate entry",
          r.returncode == 0 and r.stdout.strip() == "2"
          and len(list(cache.glob("bin-*"))) == before_bins + 1,
          r.stdout + r.stderr)
    wait_warm(cache)  # let the --fast rt.o warm finish

    # empty bin entry rebuilt; empty rt.o treated as cold, rebuilt
    for b in cache.glob("bin-*"):
        b.write_bytes(b"")
    r, _ = run(cmd, ["run", str(prog)], td, env)
    empty_bin_ok = r.returncode == 0 and r.stdout.strip() == "2"
    for o in cache.glob("rt-*.o"):
        o.write_bytes(b"")
    r, _ = run(cmd, ["run", str(hello)], td,
               {**env, "KSHANA_NO_WARM": "1"})
    empty_rt_ok = r.returncode == 0 and r.stdout.strip() == "namaste 42"
    # a fresh program (bin-cache hit would short-circuit before rt)
    syncprog = td / "syncprog.ksh"; syncprog.write_text('!"sync",9\n')
    r, _ = run(cmd, ["run", str(syncprog)], td,
               {**env, "KSHANA_WARM_SYNC": "1"})
    rt_rebuilt = any(p.stat().st_size > 0 for p in cache.glob("rt-*.o"))
    check(f"{label} empty bin/rt entries rebuilt",
          empty_bin_ok and empty_rt_ok and rt_rebuilt
          and r.returncode == 0,
          r.stdout + r.stderr)

    # cc --version change -> separate entry (v8.50 key, unbroken)
    wrap = td / "ccwrap"
    wrap.write_text("#!/bin/sh\n"
                    "if [ \"$1\" = \"--version\" ]; then "
                    "echo fakecc-1; exit 0; fi\n"
                    "exec cc \"$@\"\n")
    wrap.chmod(0o755)
    before = len(list(cache.glob("bin-*")))
    run(cmd, ["build", "--cc", str(wrap), str(prog), "-o",
              str(td / "out")], td, {**env, "KSHANA_NO_WARM": "1"})
    mid = len(list(cache.glob("bin-*")))
    wrap.write_text("#!/bin/sh\n"
                    "if [ \"$1\" = \"--version\" ]; then "
                    "echo fakecc-2; exit 0; fi\n"
                    "exec cc \"$@\"\n")
    wrap.chmod(0o755)
    run(cmd, ["build", "--cc", str(wrap), str(prog), "-o",
              str(td / "out")], td, {**env, "KSHANA_NO_WARM": "1"})
    check(f"{label} cc-version fingerprint separate entry",
          mid == before + 1
          and len(list(cache.glob("bin-*"))) == mid + 1,
          f"bins {before}->{mid}->{len(list(cache.glob('bin-*')))}")

    # NO_WARM: cold run leaves no rt.o, no lock, no src
    cache2 = td / "cache-nowarm"
    env2 = {**env, "KSHANA_CACHE_DIR": str(cache2),
            "KSHANA_NO_WARM": "1"}
    r, ms = run(cmd, ["run", str(hello)], td, env2)
    time.sleep(0.5)
    check(f"{label} KSHANA_NO_WARM leaves cache rt-free",
          r.returncode == 0 and r.stdout.strip() == "namaste 42"
          and not list(cache2.glob("rt-*")),
          f"out={r.stdout!r} files={list(cache2.iterdir())}")

    # WARM_SYNC: rt.o exists immediately when the command returns
    cache3 = td / "cache-sync"
    env3 = {**env, "KSHANA_CACHE_DIR": str(cache3),
            "KSHANA_WARM_SYNC": "1"}
    r, ms = run(cmd, ["run", str(hello)], td, env3)
    print(f"  [{label}] cold WARM_SYNC {ms:.0f}ms")
    check(f"{label} KSHANA_WARM_SYNC builds rt.o synchronously",
          r.returncode == 0 and r.stdout.strip() == "namaste 42"
          and any(p.stat().st_size > 0 for p in cache3.glob("rt-*.o"))
          and not list(cache3.glob("*.lock")),
          r.stdout + r.stderr)

    # fresh warm-lock blocks duplicate warming; stale lock is stolen
    cache4 = td / "cache-lock"
    cache4.mkdir()
    # lock name depends on the rt hash: discover it via a sync build
    # in a scratch cache, then plant locks with that exact name.
    rt_name = next(p.name for p in cache3.glob("rt-*.o"))
    lock = cache4 / (rt_name + ".lock")
    lock.mkdir()
    env4 = {**env, "KSHANA_CACHE_DIR": str(cache4)}
    r, _ = run(cmd, ["run", str(hello)], td, env4)
    time.sleep(0.5)
    blocked = (r.returncode == 0
               and not list(cache4.glob("rt-*.o"))
               and lock.is_dir())
    old = time.time() - 1000
    os.utime(lock, (old, old))
    hello2 = td / "hello2.ksh"; hello2.write_text('!"phir",7\n')
    r, _ = run(cmd, ["run", str(hello2)], td, env4)
    rts = wait_warm(cache4)
    check(f"{label} warm lock: fresh blocks, stale stolen",
          blocked and r.returncode == 0
          and r.stdout.strip() == "phir 7" and len(rts) >= 1,
          f"blocked={blocked} out={r.stdout!r} rts={rts}")

    # example + canonical
    r, _ = run(cmd, ["run", str(ROOT / "examples" / "v854.ksh")],
               td, env)
    r2, _ = run(cmd, ["run", str(ROOT / "tests-symbol"
                                 / "107_v854.ksh")], td, env)
    check(f"{label} v854 example + canonical",
          r.returncode == 0 and "cold-start" in r.stdout
          and r2.returncode == 0
          and r2.stdout == (ROOT / "tests-symbol"
                            / "107_v854.expected").read_text(),
          r.stdout + r.stderr + r2.stdout + r2.stderr)


def install_suite(td):
    """install.sh smoke run is the cold run: fast now, warms rt.o."""
    td = Path(td)
    home = td / "home"; home.mkdir()
    cache = td / "cache"
    env = {**os.environ, "HOME": str(home),
           "KSHANA_CACHE_DIR": str(cache), "KSHANA_WARM_BG": "1"}
    t = time.perf_counter()
    r = subprocess.run(["sh", "./install.sh"], capture_output=True,
                       text=True, cwd=ROOT, env=env, timeout=300)
    ms = (time.perf_counter() - t) * 1000
    print(f"  [install] {ms:.0f}ms")
    rts = wait_warm(cache) if cache.exists() else []
    check("install.sh smoke ok + bg runtime warm",
          r.returncode == 0 and "Smoke test ok" in r.stdout
          and len(rts) >= 1,
          r.stdout + r.stderr + f" rts={rts}")


def main():
    with tempfile.TemporaryDirectory() as td:
        suite("py", PY, Path(td) / "py")
    if BIN:
        with tempfile.TemporaryDirectory() as td:
            suite("self", [BIN], Path(td) / "self")
    else:
        print("SKIP self (KSHANA_BIN not set)")
    with tempfile.TemporaryDirectory() as td:
        install_suite(td)
    print(f"v854: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
