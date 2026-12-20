#!/usr/bin/env python3
"""Diff KSHANA-written parser AST dump vs Python parser, every .ksh file."""
import importlib.util, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("kcompiler", ROOT / "bootstrap" / "compiler.py")
c = importlib.util.module_from_spec(spec); sys.modules["kcompiler"] = c; spec.loader.exec_module(c)

def esc(s):
    return s.replace("\\","\\\\").replace("|","\\|").replace("\n","\\n").replace("\t","\\t").replace("\r","\\r")
def lit(v,t):
    if t=="string": return esc(v)
    if t=="bool": return "true" if v else "false"
    if t=="float":
        r="%.15g" % v
        return r if any(ch in r for ch in ".eE") else r+".0"
    return str(v)
def dump(n):
    k = type(n).__name__
    if k=="Program": return "(Program"+(" "+" ".join(dump(x) for x in n.body) if n.body else "")+")"
    elif k=="FuncDef":
        head=f"(FuncDef {n.name}" + (f" :{n.return_annotation}" if n.return_annotation else "") + f" #{len(n.params)}"
        kids=[("Param",p,a) for p,a in n.params]+n.body
        return head+" "+" ".join(dump(x) if not isinstance(x,tuple) else f"(Param {x[1]}"+(f" :{x[2]}" if x[2] else "")+")" for x in kids)+")"
    elif k=="StructDef":
        return f"(StructDef {n.name} "+" ".join(f"(FieldDef {f} :{t})" for f,t in n.fields)+")"
    elif k=="Assign":
        head=f"(Assign {n.name} :{n.op}"+(f" #{n.annotation}" if n.annotation else "")
        return head+" "+dump(n.value)+")"
    elif k=="Print": return "(Print"+(" "+" ".join(dump(x) for x in n.values) if n.values else "")+")"
    elif k=="If":
        r=f"(If {dump(n.cond)} (Block "+" ".join(dump(x) for x in n.then_body)+")"
        if n.else_body: r+=" (Block "+" ".join(dump(x) for x in n.else_body)+")"
        return r+")"
    elif k=="While": return f"(While {dump(n.cond)} (Block "+" ".join(dump(x) for x in n.body)+"))"
    elif k=="ForRange":
        r=f"(ForRange {n.var}"+(" #1" if n.step is not None else "")+f" {dump(n.start)} {dump(n.end)}"
        if n.step is not None: r+=f" {dump(n.step)}"
        return r+" (Block "+" ".join(dump(x) for x in n.body)+"))"
    elif k=="ForEach": return f"(ForEach {n.var} {dump(n.iterable)} (Block "+" ".join(dump(x) for x in n.body)+"))"
    elif k in ("Return","Exit"): return f"({k}"+(f" {dump(n.value)}" if n.value is not None else "")+")"
    elif k in ("Break","Continue"): return f"({k})"
    elif k=="IndexAssign": return f"(IndexAssign :{n.op} {dump(n.base)} {dump(n.index)} {dump(n.value)})"
    elif k=="PushStmt": return f"(PushStmt {dump(n.base)} {dump(n.value)})"
    elif k=="ExprStmt": return f"(ExprStmt {dump(n.value)})"
    elif k=="Literal": return f"(Literal {lit(n.value,n.type_name)} :{n.type_name})"
    elif k=="Name": return f"(Name {n.id})"
    elif k=="BinOp": return f"(BinOp {n.op} {dump(n.left)} {dump(n.right)})"
    elif k=="UnaryOp": return f"(UnaryOp {n.op} {dump(n.operand)})"
    elif k=="Call": return f"(Call {n.func}"+(" "+" ".join(dump(x) for x in n.args) if n.args else "")+")"
    elif k=="ArrayLit": return "(ArrayLit"+(" "+" ".join(dump(x) for x in n.elements) if n.elements else "")+")"
    elif k=="MapLit":
        kids=[]
        for kk,vv in zip(n.keys,n.values): kids += [dump(kk),dump(vv)]
        return "(MapLit"+(" "+" ".join(kids) if kids else "")+")"
    elif k=="Try":
        r="(Try (Block "+" ".join(dump(x) for x in n.body)+")"
        if n.handler: r+=" (Block "+" ".join(dump(x) for x in n.handler)+")"
        return r+")"
    elif k=="Index": return f"(Index {dump(n.base)} {dump(n.index)})"
    elif k=="Slice":
        flags=f"{1 if n.lo is not None else 0} {1 if n.hi is not None else 0}"
        r=f"(Slice :{flags} {dump(n.base)}"
        if n.lo is not None: r+=" "+dump(n.lo)
        if n.hi is not None: r+=" "+dump(n.hi)
        return r+")"
    elif k=="Length": return f"(Length {dump(n.operand)})"
    elif k=="StructLit": return f"(StructLit {n.name}"+(" "+" ".join(dump(x) for x in n.values) if n.values else "")+")"
    elif k=="Field": return f"(Field {n.field_name} {dump(n.base)})"
    elif k=="FieldAssign": return f"(FieldAssign :{n.op} {dump(n.target)} {dump(n.value)})"
    elif k=="GlobalDecl": return "(GlobalDecl "+" ".join(f"(Name {x})" for x in n.names)+")"
    elif k=="Import": return f"(Import {n.path})"
    elif k=="Match":
        r=f"(Match {dump(n.subject)}"
        for pats,body in n.cases:
            r+=" (Case "+" ".join(dump(p) for p in pats)+" (Block "+" ".join(dump(x) for x in body)+"))"
        if n.default_body:
            r+=" (Case :default (Block "+" ".join(dump(x) for x in n.default_body)+"))"
        return r+")"
    raise AssertionError(k)

# build astdump once
subprocess.run([str(ROOT/"kshana"),"build",str(ROOT/"self/astdump.ksh"),"-o","/tmp/astdump"],check=True,capture_output=True,text=True)
files=sorted(p for p in ROOT.rglob("*.ksh"))
ok=fail=0
for f in files:
    src=f.read_text()
    try:
        prog=c.Parser(c.Lexer(src,str(f)).tokenize(),str(f)).parse_program()
        expected=dump(prog)
    except c.KshanaError as e:
        expected=f"ERROR {e.code} {e.line}:{e.col}"
    r=subprocess.run(["/tmp/astdump",str(f)],capture_output=True,text=True)
    got=r.stdout.strip()
    if expected.startswith("ERROR") and r.returncode!=0: ok+=1
    elif got==expected: ok+=1
    else:
        fail+=1; print("DIFF",f.relative_to(ROOT))
        # first difference
        for i,(a,b) in enumerate(zip(expected,got)):
            if a!=b:
                print(" at",i,"expected:",expected[max(0,i-60):i+80]); print(" got     :",got[max(0,i-60):i+80]); break
        else: print(" len",len(expected),len(got),r.stderr[:200])
print(f"{ok}/{ok+fail} AST-identical")
sys.exit(1 if fail else 0)
