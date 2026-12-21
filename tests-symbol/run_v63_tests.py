#!/usr/bin/env python3
"""v6.3 behaviour tests: LSP server (protocol), interactive debugger
(breakpoints/step/next/print), platform portability audit (Windows
guards, .exe naming simulation, clang build, cross-compile if a
toolchain is present) -- python compiler aur (KSHANA_BIN set ho to)
self-hosted binary dono par."""
import json, os, shutil, subprocess, sys, tempfile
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


def run(cmd, args, inp=None, env=None, cwd=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    return subprocess.run(cmd + args, input=inp, capture_output=True,
                          text=True, env=e, cwd=cwd, timeout=180)


class Lsp:
    def __init__(self, cmd):
        self.proc = subprocess.Popen(cmd + ["lsp"], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE)

    def send(self, obj):
        body = json.dumps(obj).encode()
        self.proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body)
                              + body)
        self.proc.stdin.flush()

    def read(self):
        headers = {}
        while True:
            line = self.proc.stdout.readline().decode().strip()
            if not line:
                break
            key, value = line.split(":", 1)
            headers[key.lower()] = value.strip()
        return json.loads(self.proc.stdout.read(
            int(headers["content-length"])))

    def request(self, msg_id, method, params):
        self.send({"jsonrpc": "2.0", "id": msg_id, "method": method,
                   "params": params})
        return self.read()

    def close(self):
        self.request(99, "shutdown", None)
        self.send({"jsonrpc": "2.0", "method": "exit"})
        return self.proc.wait(timeout=10)


DOC = ("$f(n:i):i{\n^jget(\"{}\",\"a\")\n}\n"
       "%Point{x:i,y:i}\np:=Point{1,2}\n!p.x\n")


def lsp_suite(label, cmd, td):
    uri = (td / "doc.ksh").as_uri()
    lsp = Lsp(cmd)
    try:
        init = lsp.request(1, "initialize", {})
        caps = init["result"]["capabilities"]
        check(f"{label}-lsp-initialize",
              caps["hoverProvider"] and caps["documentSymbolProvider"]
              and caps["documentFormattingProvider"]
              and caps["textDocumentSync"] == 2
              and init["result"]["serverInfo"]["version"] == "8.40.0",
              json.dumps(init)[:300])
        lsp.send({"jsonrpc": "2.0", "method": "initialized", "params": {}})
        lsp.send({"jsonrpc": "2.0", "method": "textDocument/didOpen",
                  "params": {"textDocument": {
                      "uri": uri, "languageId": "kshana", "version": 1,
                      "text": DOC}}})
        diag = lsp.read()
        diags = diag["params"]["diagnostics"]
        check(f"{label}-lsp-diagnostics-type-error",
              len(diags) == 1 and diags[0]["severity"] == 1
              and diags[0]["code"] == "E203"
              and diags[0]["range"]["start"]["line"] == 1,
              json.dumps(diag)[:300])
        bad = "x:=undefinedvar+1\n"
        lsp.send({"jsonrpc": "2.0", "method": "textDocument/didChange",
                  "params": {"textDocument": {"uri": uri, "version": 2},
                             "contentChanges": [{"text": bad}]}})
        diags = lsp.read()["params"]["diagnostics"]
        check(f"{label}-lsp-diagnostics-undefined",
              len(diags) == 1 and diags[0]["code"] == "E201"
              and "undefinedvar" in diags[0]["message"],
              json.dumps(diags)[:300])
        good = "$f(n:i):i{\n^n*2\n}\n!f(21)\n"
        lsp.send({"jsonrpc": "2.0", "method": "textDocument/didChange",
                  "params": {"textDocument": {"uri": uri, "version": 3},
                             "contentChanges": [{"text": good}]}})
        diags = lsp.read()["params"]["diagnostics"]
        check(f"{label}-lsp-diagnostics-clean", diags == [],
              json.dumps(diags)[:300])
        lsp.send({"jsonrpc": "2.0", "method": "textDocument/didChange",
                  "params": {"textDocument": {"uri": uri, "version": 4},
                             "contentChanges": [{"text": DOC}]}})
        lsp.read()
        hover = lsp.request(2, "textDocument/hover", {
            "textDocument": {"uri": uri},
            "position": {"line": 1, "character": 3}})
        value = hover["result"]["contents"]["value"]
        check(f"{label}-lsp-hover-builtin",
              "jget(json,path):s" in value, value)
        hover = lsp.request(3, "textDocument/hover", {
            "textDocument": {"uri": uri},
            "position": {"line": 3, "character": 2}})
        value = hover["result"]["contents"]["value"]
        check(f"{label}-lsp-hover-struct",
              "struct Point" in value and "x:i" in value, value)
        comp = lsp.request(4, "textDocument/completion", {
            "textDocument": {"uri": uri},
            "position": {"line": 5, "character": 1}})
        labels = [item["label"] for item in comp["result"]]
        check(f"{label}-lsp-completion",
              len(labels) >= 175 and "jget" in labels and "rdb" in labels
              and "$fn" in labels and "ai" in labels and "Point" in labels
              and "f" in labels, f"{len(labels)} items")
        syms = lsp.request(5, "textDocument/documentSymbol",
                           {"textDocument": {"uri": uri}})["result"]
        names = [(s["name"], s["kind"]) for s in syms]
        check(f"{label}-lsp-document-symbols",
              ("f", 12) in names and ("Point", 23) in names
              and ("p", 13) in names, json.dumps(names))
        fmt = lsp.request(6, "textDocument/formatting", {
            "textDocument": {"uri": uri},
            "options": {"tabSize": 4, "insertSpaces": True}})["result"]
        check(f"{label}-lsp-formatting",
              len(fmt) == 1
              and fmt[0]["newText"].startswith("$f(n:i):i{^jget("),
              json.dumps(fmt)[:300])
        unknown = lsp.request(7, "textDocument/codeAction",
                              {"textDocument": {"uri": uri},
                               "position": {"line": 0, "character": 0}})
        check(f"{label}-lsp-unknown-method",
              unknown.get("error", {}).get("code") == -32601,
              json.dumps(unknown)[:200])
        lsp.send({"jsonrpc": "2.0", "method": "textDocument/didClose",
                  "params": {"textDocument": {"uri": uri}}})
        cleared = lsp.read()
        check(f"{label}-lsp-didclose-clears",
              cleared["params"]["diagnostics"] == [],
              json.dumps(cleared)[:200])
    finally:
        code = lsp.close()
    check(f"{label}-lsp-shutdown-exit", code == 0, f"exit={code}")


DBG_SRC = ("$f(n:i):i{\n"      # 1
           "x:=n*2\n"          # 2
           "y:=x+1\n"          # 3
           "^y\n"              # 4
           "}\n"               # 5
           "total:=0\n"        # 6
           "@i:1..3{\n"        # 7
           "total+=f(i)\n"     # 8
           "}\n"               # 9
           "!total\n")         # 10


def debug_suite(label, cmd, td):
    f = td / "dbg.ksh"
    f.write_text(DBG_SRC)
    r = run(cmd, ["debug", str(f)],
            inp="b 3\nc\np n\np x\nn\np y\nbt\nvars\nc\n")
    check(f"{label}-debug-break-line-print-next",
          r.stdout == "15\n"
          and "kdbg: stopped at line 1 in main" in r.stderr
          and "kdbg: breakpoint set: 3" in r.stderr
          and "kdbg: stopped at line 3 in f" in r.stderr
          and "n:i = 1" in r.stderr and "x:i = 2" in r.stderr
          and "kdbg: stopped at line 4 in f" in r.stderr
          and "y:i = 3" in r.stderr
          and "#0 f line 4" in r.stderr and "#1 main line 8" in r.stderr,
          r.stdout + r.stderr)
    r = run(cmd, ["debug", str(f)],
            inp="b f\nc\np n\ns\np x\nclear f\ninfo\nc\n")
    check(f"{label}-debug-break-function-step-clear",
          r.stdout == "15\n"
          and "kdbg: stopped at line 1 in f" in r.stderr
          and "n:i = 1" in r.stderr
          and "kdbg: stopped at line 2 in f" in r.stderr
          and "x:i = 0" in r.stderr
          and "kdbg: no breakpoints" in r.stderr,
          r.stdout + r.stderr)
    r = run(cmd, ["run", "--break", "8", str(f)], inp="c\np total\nc\n")
    check(f"{label}-debug-run-break-flag",
          r.stdout == "15\n"
          and "kdbg: stopped at line 8 in main" in r.stderr
          and "total:i = 0" in r.stderr,
          r.stdout + r.stderr)
    r = run(cmd, ["run", "--break=3", "--break", "f", str(f)],
            inp="info\nq\n")
    check(f"{label}-debug-break-equals-and-quit",
          r.returncode == 0 and "15" not in r.stdout
          and "kdbg: breakpoint line 3" in r.stderr
          and "kdbg: breakpoint function f" in r.stderr
          and "kdbg: quit" in r.stderr,
          r.stdout + r.stderr)
    # next steps over a call: stop at line 8, next -> line 8 again
    # (loop) without stopping inside f
    r = run(cmd, ["run", "--break", "8", str(f)], inp="c\nn\np total\nc\n")
    check(f"{label}-debug-next-over-call",
          r.stdout == "15\n" and "total:i = 3" in r.stderr
          and "in f" not in r.stderr,
          r.stdout + r.stderr)
    # --debug alone still traces (no interactive stop), EOF-safe
    r = run(cmd, ["run", "--debug", str(f)], inp="")
    check(f"{label}-debug-trace-unchanged",
          r.stdout == "15\n" and "DBG enter f" in r.stderr
          and "kdbg:" not in r.stderr,
          r.stdout + r.stderr)
    # interactive + immediate EOF: debugger disables itself, program runs
    r = run(cmd, ["debug", str(f)], inp="")
    check(f"{label}-debug-eof-continues",
          r.stdout == "15\n" and "stdin EOF" in r.stderr,
          r.stdout + r.stderr)
    # rdb exact-byte read (LSP framing primitive)
    f2 = td / "rdb.ksh"
    f2.write_text("s:=rdb(5)\n!s,|s|,fe()\n")
    r = run(cmd, ["run", str(f2)], inp="hello world")
    check(f"{label}-rdb-exact-bytes", r.stdout == "hello 5 \n",
          r.stdout + r.stderr)


def platform_suite(label, cmd, td):
    f = td / "plat.ksh"
    f.write_text("!home()!=\"\",tmpd()!=\"\",nproc()>=1,apth(\".\")!=\"\"\n")
    r = run(cmd, ["emit-c", str(f)])
    c_code = r.stdout
    guards = ["#ifndef _WIN32", "kshana_mkdir1", "_fullpath", "USERPROFILE",
              "NUMBER_OF_PROCESSORS",
              "regex unavailable on Windows", "kshana_dbg_prompt"]
    check(f"{label}-platform-windows-guards",
          all(g in c_code for g in guards),
          "missing: " + ",".join(g for g in guards if g not in c_code))
    check(f"{label}-platform-no-posix-getline",
          "getline(" not in c_code, "getline still used")
    # .exe naming simulation (OS=Windows_NT on a POSIX host)
    out = td / "winprog"
    r = run(cmd, ["build", str(f), "-o", str(out)],
            env={"OS": "Windows_NT"})
    exe = td / "winprog.exe"
    check(f"{label}-platform-exe-naming",
          r.returncode == 0 and exe.is_file() and not out.exists(),
          r.stdout + r.stderr)
    if exe.is_file():
        r = subprocess.run([str(exe)], capture_output=True, text=True,
                           timeout=60)
        check(f"{label}-platform-exe-runs",
              r.stdout.strip() == "true true true true",
              r.stdout + r.stderr)
    # clang build (macOS compiler family; simulated, not a Mac)
    if shutil.which("clang"):
        r = run(cmd, ["run", "--cc", "clang", str(f)])
        check(f"{label}-platform-clang-build",
              r.returncode == 0
              and r.stdout.strip() == "true true true true",
              r.stdout + r.stderr)
    else:
        print(f"SKIP {label}-platform-clang-build (no clang)")
    # real cross-compile only when a mingw toolchain exists
    mingw = shutil.which("x86_64-w64-mingw32-gcc")
    if mingw:
        c_file = td / "plat.c"
        c_file.write_text(c_code)
        r = subprocess.run([mingw, "-O2", "-std=c11", "-w",
                            "-fno-omit-frame-pointer", str(c_file),
                            "-o", str(td / "plat-win.exe"),
                            "-lm", "-pthread"],
                           capture_output=True, text=True, timeout=180)
        check(f"{label}-platform-mingw-cross-compile",
              r.returncode == 0, r.stderr[:500])
    else:
        print(f"SKIP {label}-platform-mingw-cross-compile "
              "(no mingw toolchain; Windows untested)")


def main():
    with tempfile.TemporaryDirectory(prefix="kshana-v63-") as td:
        td = Path(td)
        for label, cmd in [("py", PY)] + ([("self", [BIN])] if BIN else []):
            sub = td / label
            sub.mkdir()
            lsp_suite(label, cmd, sub)
            debug_suite(label, cmd, sub)
            platform_suite(label, cmd, sub)
    print(f"\n{passed}/{passed + failed} v6.3 tests pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
