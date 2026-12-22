#!/usr/bin/env python3
"""v8.55 tests: AI-agent error ergonomics (maturity).

Audit: 116 agent-mistake programs (wrong sigil, = vs :=, missing
return, type mismatch, unknown builtin/field/method, wrong arity,
import path, reserved name, string/int mix, array index type,
other-language names, multi-error) run through both compilers'
`check --json-errors`. Before v8.55 the weak spots were: bare-^
return and void-result classified E999 with a generic hint; unknown
field/method gave no did-you-mean and no field/method list;
str/int/append/length/null hinted "define it"; calling a variable
suggested itself ("Did you mean 'x'?"); `&"std:json"` hinted
"relative path"; index/condition/string+ errors did not name the
got type; expected/got were empty for almost every semantic error;
single errors had no errors[] from the self compiler; canonical
violations printed one JSON object per violation; --strict JSON had
no error/errors fields and warnings had empty hints; the self
compiler added cascade "unknown type" errors; several hints were
misclassified by generic substring rules (arg-type -> string hint,
index-non-array E203 vs E999, missing-paren E203 vs E103).

Fixes (both compilers, identical parsed JSON): specific-before-
generic classify table, per-character unknown-char hints,
expected/got derivation from the message, alias hints for
other-language names, field/method lists with prefix suggestions,
call-of-variable hint, import canonical-form + nearby-.ksh hints,
got types in messages, errors[] always, canonical violations as
one multi-error JSON, --strict error/errors + warning hints,
cascade suppression. This suite is the error-snapshot oracle:
every case pins code/hint/expected/got/error-count and requires
both compilers to emit identical parsed JSON. Offline."""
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


# name, source, extra-args, code, hint-substring, expected, got, nerrors
CASES = [
    ("wrong-sigil-import", '&f(x){^x}\n!f(1)\n', [], "E100",
     'Import is &"path.ksh"', "", "", 1),
    ("template-string", 'x:=1\n!`{x}`\n', [], "E100",
     "No template strings", "", "", 1),
    ("missing-dollar", 'f(x){^x}\n!f(1)\n', [], "E103",
     "Missing sigil? $f(){...}", "", "", 1),
    ("eq-canonical", 'x = 5\n!x\n', ["--canonical"], "E104",
     "Use := for declare/assign", ":=", "=", 1),
    ("int-type-canonical", 'x:int:=5\n!x\n', ["--canonical"], "E104",
     "Replace 'int' with 'i'", "i", "int", 1),
    ("canonical-multi-one-json", 'x:int = 5\n!x\n', ["--canonical"],
     "E104", "Replace 'int' with 'i'", "i", "int", 2),
    ("bare-return", '$f():i{^}\n!f()\n', [], "E203",
     "Return a value on every path", "int value", "bare ^ (no value)", 1),
    ("return-type", '$f():i{^"hi"}\n!f()\n', [], "E203",
     "declared return type", "int", "string", 1),
    ("assign-type", 'x:i:="hi"\n!x\n', [], "E203",
     "declared/inferred type", "int", "string", 1),
    ("arg-type", '$f(x:i):i{^x}\n!f("hi")\n', [], "E203",
     "parameter's type", "int", "string", 1),
    ("arity-fn", '$add(a,b){^a+b}\n!add(1)\n', [], "E202",
     "exactly the declared number", "2 arguments", "1 arguments", 1),
    ("arity-builtin", '!abs(1,2)\n', [], "E202",
     "built-in name and argument count", "1 arguments", "2 arguments", 1),
    ("struct-arity", '%Point{x:i,y:i}\np:=Point{1}\n!p\n', [], "E202",
     "positional in definition order", "2 arguments", "1 arguments", 1),
    ("struct-field-type", '%Point{x:i,y:i}\np:=Point{"a",2}\n!p\n', [],
     "E203", "field's declared type", "int", "string", 1),
    ("unknown-builtin-typo", '!absx(-1)\n', [], "E201",
     "Did you mean 'abs'?", "defined function", "absx", 1),
    ("unknown-prnt", '!prnt(1)\n', [], "E201",
     "Print is !expr", "defined function", "prnt", 1),
    ("unknown-str", '!str(1)\n', [], "E201",
     "Convert to string with ts(x).", "defined function", "str", 1),
    ("unknown-int", '!int("3")\n', [], "E201",
     "ti(x)", "defined function", "int", 1),
    ("unknown-var-typo", 'count:=1\n!cuont\n', [], "E201",
     "Did you mean 'count'?", "defined variable", "cuont", 1),
    ("null", 'x:=null\n!x\n', [], "E201",
     "There is no null", "defined variable", "null", 1),
    ("True", 'x:=True\n!x\n', [], "E201",
     "true/false (lowercase)", "defined variable", "True", 1),
    ("unknown-field", '%Point{x:i,y:i}\np:=Point{1,2}\n!p.z\n', [],
     "E203", "Fields of Point: x, y.", "field of Point", "z", 1),
    ("unknown-field-typo", '%Point{x:i,y:i}\np:=Point{1,2}\n!p.xx\n',
     [], "E203", "Did you mean 'x'? Fields of Point: x, y.",
     "field of Point", "xx", 1),
    ("unknown-method-none", '%Point{x:i,y:i}\np:=Point{1,2}\n!p.dist()\n',
     [], "E201", "Point has no methods yet; define $Point.dist(...)",
     "method of Point", "dist", 1),
    ("unknown-method-typo",
     '%Point{x:i}\n$Point.dist2():i{^self.x}\np:=Point{3}\n!p.dist()\n',
     [], "E201", "Did you mean 'dist2'? Methods of Point: dist2.",
     "method of Point", "dist", 1),
    ("append-method", 'a:=[1]\na.append(2)\n!a\n', [], "E201",
     "Push is a<<v", "method of ai", "append", 1),
    ("length-field", 'a:=[1]\n!a.length\n', [], "E203",
     "Length is |a|", "", "", 1),
    ("call-variable", 'x:=1\n!x(2)\n', [], "E201",
     "'x' is a int variable, not a function", "defined function", "x", 1),
    ("import-missing", '&"nope.ksh"\n!1\n', [], "E901",
     "Nearby .ksh files:", "existing .ksh file", "nope.ksh", 1),
    ("import-std-prefix", '&"std:kjson"\n!1\n', [], "E901",
     'Stdlib imports look like &"stdlib/kjson.ksh"',
     "existing .ksh file", "std:kjson", 1),
    ("import-noquotes", '&nope.ksh\n!1\n', [], "E100",
     'Import is &"path.ksh"', "", "", 1),
    ("reserved-fn", '$sort(a){^a}\n!sort(1)\n', [], "E205",
     "cannot be redefined as functions/structs",
     "non-reserved name", "sort", 1),
    ("string-int-add", '!"a"+1\n', [], "E203",
     '"a"+ts(1)', "string", "int", 1),
    ("index-string", 'a:=[1,2]\n!a["0"]\n', [], "E203",
     "Convert with ti(x)", "int", "string", 1),
    ("index-float", 'a:=[1,2]\n!a[1.5]\n', [], "E203",
     "a[0], s[1:3]", "int", "float", 1),
    ("map-key-wrong", 'm:={"a":1}\n!m[0]\n', [], "E203",
     "int-key maps are n<val>", "string", "int", 1),
    ("index-non-array", 'x:=1\n!x[0]\n', [], "E203",
     "Only arrays", "", "", 1),
    ("cond-string", '?"hi"{!1}\n', [], "E203",
     "explicit comparison", "bool or int", "string", 1),
    ("missing-paren", '!abs(-1\n', [], "E103",
     "comma-separated f(a,b)", "arguments ke baad ')'", "nayi line", 1),
    ("missing-comma", '$add(a,b){^a+b}\n!add(1 2)\n', [], "E103",
     "comma-separated", "arguments ke baad ')'", "'2'", 1),
    ("void-result", '$f():v{!1}\nx:=f()\n!x\n', [], "E203",
     "void (:v) means no value", "", "", 1),
    ("multi-analyzer", 'x:i:="a"\ny:i:="b"\n!cuont\n!alsono\n', [],
     "E203", "", "int", "string", 4),
    ("multi-lex", '!1 ` 2\n!3 ` 4\n', [], "E100",
     "No template strings", "", "", 2),
    ("cascade-suppressed", 'a:=[1,"x"]\n!a\n', [], "E203",
     "homogeneous", "", "", 1),
    ("empty-block", '?true{}\n', [], "E103",
     "at least one statement: ?cond{!0}", "", "", 1),
    ("match-type", 'x:=1\n?=x{"a"{!1}}\n', [], "E203",
     "literals of the subject type", "int", "string", 1),
]


def run_case(cmd, td, name, src, extra):
    case_dir = Path(td) / name
    case_dir.mkdir(parents=True, exist_ok=True)
    p = case_dir / (name + ".ksh")
    p.write_text(src)
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    r = subprocess.run(cmd + ["check", "--json-errors"] + extra + [str(p)],
                       capture_output=True, text=True, cwd=case_dir,
                       env=env, timeout=120)
    out = (r.stdout + r.stderr).strip()
    try:
        j = json.loads(out[out.index("{"):])
    except Exception:
        return r.returncode, None, out
    def norm(o):
        if isinstance(o, dict):
            return {k: (Path(v).name if k == "file" and isinstance(v, str)
                        else norm(v)) for k, v in o.items()}
        if isinstance(o, list):
            return [norm(x) for x in o]
        return o
    return r.returncode, norm(j), out


def suite(label, cmd, td):
    for name, src, extra, code, hint, exp, got, nerr in CASES:
        rc, j, out = run_case(cmd, td, name, src, extra)
        ok = (rc == 1 and j is not None and j.get("ok") is False
              and isinstance(j.get("errors"), list)
              and len(j["errors"]) == nerr
              and j["error"] == j["errors"][0]
              and j["error"]["code"] == code
              and hint in j["error"]["hint"]
              and j["error"]["expected"] == exp
              and j["error"]["got"] == got
              and j["error"]["line"] >= 1 and j["error"]["col"] >= 1
              and "context" in j["error"])
        check(f"{label} {name}", ok, out[:400])

    # --strict: W203 missing return is a JSON error with a hint
    rc, j, out = run_case(cmd, td, "strict-w203",
                          '$f():i{!1}\n!f()\n', ["--strict"])
    check(f"{label} strict W203 json error/errors + hint",
          rc == 1 and j is not None and j["error"]["code"] == "W203"
          and "Add ^value on every path" in j["error"]["hint"]
          and j["errors"][0] == j["error"] and "warnings" in j,
          out[:400])

    # text mode carries expected/got + hint lines
    case_dir = Path(td) / "text-mode"; case_dir.mkdir(exist_ok=True)
    p = case_dir / "t.ksh"; p.write_text('a:=[1,2]\n!a["0"]\n')
    r = subprocess.run(cmd + ["check", str(p)], capture_output=True,
                       text=True, cwd=case_dir, timeout=120)
    check(f"{label} text mode expected/got + hint",
          r.returncode == 1 and "error[E203]" in r.stderr
          and "expected: int, got: string" in r.stderr
          and "hint: Index/slice bounds" in r.stderr,
          r.stdout + r.stderr)

    # example + canonical + version
    env = {**os.environ, "KSHANA_STDLIB": str(ROOT / "stdlib")}
    r = subprocess.run(cmd + ["run", str(ROOT / "examples" / "v855.ksh")],
                       capture_output=True, text=True, cwd=td, env=env,
                       timeout=180)
    r2 = subprocess.run(cmd + ["run", str(ROOT / "tests-symbol"
                                          / "108_v855.ksh")],
                        capture_output=True, text=True, cwd=td, env=env,
                        timeout=180)
    r3 = subprocess.run(cmd + ["doctor", "--json"], capture_output=True,
                        text=True, cwd=td, env=env, timeout=120)
    try:
        version_ok = json.loads(r3.stdout)["version"] == "8.64.0"
    except Exception:
        version_ok = False
    check(f"{label} v855 example + canonical + version",
          r.returncode == 0 and "error-ergonomics" in r.stdout
          and "dist2: 25" in r.stdout
          and r2.returncode == 0
          and r2.stdout == (ROOT / "tests-symbol"
                            / "108_v855.expected").read_text()
          and version_ok,
          r.stdout + r.stderr + r2.stdout + r2.stderr + r3.stdout)


def cross_suite(td):
    """Both compilers emit identical parsed JSON for every case."""
    if not BIN:
        print("SKIP cross (KSHANA_BIN not set)")
        return
    diffs = []
    for name, src, extra, *_ in CASES:
        rc1, j1, _ = run_case(PY, Path(td) / "py", name, src, extra)
        rc2, j2, _ = run_case([BIN], Path(td) / "bin", name, src, extra)
        if rc1 != rc2 or j1 != j2:
            diffs.append(name)
    check("cross-compiler identical error JSON (oracle corpus)",
          not diffs, f"diffs={diffs}")


def main():
    with tempfile.TemporaryDirectory() as td:
        suite("py", PY, Path(td) / "py")
    if BIN:
        with tempfile.TemporaryDirectory() as td:
            suite("self", [BIN], Path(td) / "self")
    else:
        print("SKIP self (KSHANA_BIN not set)")
    with tempfile.TemporaryDirectory() as td:
        cross_suite(td)
    # agent quickstart exists and is linked from cheatsheet/readme
    qs = ROOT / "docs" / "AGENT-QUICKSTART.md"
    check("agent quickstart doc + links",
          qs.is_file() and "error repair loop" in qs.read_text().lower()
          and "AGENT-QUICKSTART" in (ROOT / "docs" / "CHEATSHEET.md").read_text()
          and "AGENT-QUICKSTART" in (ROOT / "README.md").read_text())
    print(f"v855: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
