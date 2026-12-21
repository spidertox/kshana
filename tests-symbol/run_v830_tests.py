#!/usr/bin/env python3
"""v8.30 tests: pure-KSHANA kgraph BFS/DFS/path/topo/dijkstra."""
import heapq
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
    # weighted graph oracle via heapq dijkstra
    edges = {("a", "b"): 2, ("a", "c"): 5, ("b", "c"): 1,
             ("b", "d"): 4, ("c", "d"): 1, ("d", "e"): 3,
             ("a", "e"): 20}
    dist = {"a": 0}
    pq = [(0, "a")]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist.get(u, 1 << 60):
            continue
        for (x, y), w in edges.items():
            if x == u and d + w < dist.get(y, 1 << 60):
                dist[y] = d + w
                heapq.heappush(pq, (dist[y], y))
    cmds = [("py", PY)]
    if BIN:
        cmds.append(("self", [BIN]))
    for label, cmd in cmds:
        with tempfile.TemporaryDirectory() as td:
            prog = Path(td) / "t.ksh"
            w = ",".join(f'"{a}>{b}":{wt}' for (a, b), wt in edges.items())
            prog.write_text(
                f'&"{ROOT}/stdlib/kgraph.ksh"\n'
                f"w:mi:={{{w}}}\n"
                '!kgdijkstra(w,"a","e"),kgdijkstra(w,"a","c")\n'
                'g:mas:={"a":["b","c"],"b":["d"],"c":["d","e"],"d":[],"e":[]}\n'
                '!kgbfs(g,"a"),kgpath(g,"a","e")\n')
            r = subprocess.run(cmd + ["run", str(prog)],
                               capture_output=True, text=True, timeout=120)
            exp = (f"[{dist['e']}] [{dist['c']}]\n"
                   '["a", "b", "c", "d", "e"] ["a", "c", "e"]\n')
            check(f"{label} kgraph dijkstra vs heapq oracle",
                  r.stdout == exp,
                  f"out={r.stdout!r} exp={exp!r} err={r.stderr[:200]}")
        r = subprocess.run(cmd + ["run", str(ROOT / "examples/v830.ksh")],
                           capture_output=True, text=True, timeout=120)
        check(f"{label} v830 example",
              'path: ["home", "gym"]' in r.stdout,
              f"out={r.stdout!r} err={r.stderr[:200]}")
        msg = json.dumps({"jsonrpc": "2.0", "id": 1,
                          "method": "initialize", "params": {}})
        inp = f"Content-Length: {len(msg)}\r\n\r\n{msg}"
        r = subprocess.run(cmd + ["lsp"], input=inp,
                           capture_output=True, text=True, timeout=60)
        check(f"{label} lsp initialize v8.41.0",
              '"version":"8.41.0"' in r.stdout.replace(" ", ""),
              f"out={r.stdout[:200]!r}")
    print(f"\n{passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
