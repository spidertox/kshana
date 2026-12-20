#!/usr/bin/env python3
"""Loop sum 1..100,000,000: Kshana (native, gcc -O2) vs Python (same loop)."""
import subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def timed(cmd, runs):
    times, out = [], ""
    for _ in range(runs):
        start = time.perf_counter()
        r = subprocess.run(cmd, capture_output=True, text=True)
        times.append(time.perf_counter() - start)
        out = r.stdout.strip()
        assert r.returncode == 0, r.stderr
    return min(times), times, out

with tempfile.TemporaryDirectory() as td:
    binary = Path(td) / "sum"
    start = time.perf_counter()
    subprocess.run([sys.executable, str(ROOT / "bootstrap" / "compiler.py"), "build",
                    str(ROOT / "bench/sum.ksh"), "-o", str(binary)],
                   check=True, capture_output=True, text=True)
    compile_time = time.perf_counter() - start
    kshana_best, kshana_times, kshana_out = timed([str(binary)], runs=5)

py_best, py_times, py_out = timed([sys.executable, str(ROOT / "bench/sum.py")], runs=1)

print(f"Output Kshana  : {kshana_out}")
print(f"Output Python: {py_out}")
print(f"Kshana compile time (ek baar): {compile_time*1000:.0f} ms")
print(f"Kshana native run: best {kshana_best*1000:.2f} ms  (runs: "
      + ", ".join(f"{t*1000:.2f}" for t in kshana_times) + " ms)")
print(f"Python run     : {py_best:.2f} s")
print(f"Speedup        : {py_best/kshana_best:,.0f}x")
print("Note: gcc -O2 is loop ko optimize kar sakta hai (closed-form/vectorization),")
print("isliye Kshana number machine-code optimization samet hai. Python number")
print("plain for-loop ka hai, sum(range(...)) builtin ka nahi.")

# Dusra benchmark: recursion, jise compiler closed-form mein nahi badal sakta.
with tempfile.TemporaryDirectory() as td:
    binary = Path(td) / "fib"
    subprocess.run([sys.executable, str(ROOT / "bootstrap" / "compiler.py"), "build",
                    str(ROOT / "bench/fib.ksh"), "-o", str(binary)],
                   check=True, capture_output=True, text=True)
    kshana_best, _, kshana_out = timed([str(binary)], runs=3)
py_best, _, py_out = timed([sys.executable, str(ROOT / "bench/fib.py")], runs=1)
print()
print(f"fib(35) output Kshana={kshana_out} Python={py_out}")
print(f"fib(35) Kshana native: {kshana_best*1000:.1f} ms | Python: {py_best:.2f} s "
      f"| speedup {py_best/kshana_best:,.0f}x")
