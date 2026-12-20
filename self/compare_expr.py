#!/usr/bin/env python3
"""Compare self/expr.ksh S-expressions against compiler.py Parser ASTs."""
import subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import compiler as C

CASES = [
 "1+2*3", "(1+2)*3", "a&&b||c", "a==b!=c", "a<b<=c>d>=e", "-x+!y",
 "f()", "f(1,g(2,3))", "a[0]+b[i+1]", "a[1:2]+b[:2]+c[1:]+d[:]",
 "|a|+|s|", "[1,2,3][0]", "[]", "Point{3,4}.x", "p.x.y", "true&&false",
 '"hi"+"x"', "3.14*2", "a%b/c", "x[0].y[1]", "sort(a)", "- -1",
 "a||b&&c==d", "f([1,2],{1})" ,
]
CASES = CASES[:-1]  # last is invalid in both; kept out of valid set

def esc(s):
    return (s.replace("\\", "\\\\").replace("|", "\\|")
             .replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r"))

def sexpr(n):
    if isinstance(n, C.Literal):
        if n.type_name == "string": return f"(str {esc(n.value)})"
        if n.type_name == "bool": return f"(bool {'true' if n.value else 'false'})"
        if n.type_name == "float": return f"(num {format(n.value, '.15g')})"
        return f"(num {n.value})"
    if isinstance(n, C.Name): return f"(name {n.id})"
    if isinstance(n, C.BinOp): return f"(bin {n.op} {sexpr(n.left)} {sexpr(n.right)})"
    if isinstance(n, C.UnaryOp): return f"(un {n.op} {sexpr(n.operand)})"
    if isinstance(n, C.Call):
        args = "".join(" " + sexpr(a) for a in n.args)
        return f"(call {n.func}{args})"
    if isinstance(n, C.ArrayLit):
        return "(arr" + "".join(" " + sexpr(e) for e in n.elements) + ")"
    if isinstance(n, C.Index): return f"(idx {sexpr(n.base)} {sexpr(n.index)})"
    if isinstance(n, C.Slice):
        lo = sexpr(n.lo) if n.lo is not None else "_"
        hi = sexpr(n.hi) if n.hi is not None else "_"
        return f"(slice {sexpr(n.base)} {lo} {hi})"
    if isinstance(n, C.Length): return f"(len {sexpr(n.operand)})"
    if isinstance(n, C.Field): return f"(field {sexpr(n.base)} {n.field_name})"
    if isinstance(n, C.StructLit):
        return f"(struct {n.name}" + "".join(" " + sexpr(v) for v in n.values) + ")"
    raise AssertionError(n)

def py_parse(src):
    toks = C.Lexer(src, "<expr>").tokenize()
    p = C.Parser(toks, "<expr>")
    node = p.parse_expr()
    return sexpr(node)

def main():
    with tempfile.TemporaryDirectory() as td:
        binary = Path(td) / "kexpr"
        build = subprocess.run([sys.executable, str(ROOT / "bootstrap" / "compiler.py"), "build",
                                str(ROOT / "self" / "expr.ksh"), "-o", str(binary)],
                               capture_output=True, text=True)
        if build.returncode != 0:
            print("FAIL build\n", build.stderr); return 1
        passed = failed = 0
        for src in CASES:
            expected = py_parse(src)
            run = subprocess.run([str(binary), src], capture_output=True, text=True)
            got = run.stdout.strip()
            if run.returncode == 0 and got == expected:
                print(f"PASS {src}")
                passed += 1
            else:
                failed += 1
                print(f"FAIL {src}\n  python={expected}\n  kshana={got} {run.stderr.strip()}")
        print(f"\n{passed}/{passed+failed} expression cases pass")
        return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
