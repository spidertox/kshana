#!/usr/bin/env python3
"""KSHANA Phase-1 effects prototype (Phase-1 agent diagnostics tool (not yet a compiler pass)).

Annotation (comment-based, zero grammar change -- lexer already keeps
cmtline/cmttext in self/lexlib.ksh):

    #needs Net Fs          capabilities this $fn may use (transitively)
    #fails NetError        reserved: recorded in audit, not yet enforced
    #pure                  shorthand for "#needs" with the empty set
    $fetch(u:s):s{^hget(u)}

Rules:
  * Annotation lines must be in the contiguous comment block directly
    above the $fn definition. Other # comments may sit in the block.
  * Unannotated $fn  -> inferred + audited only (backward compatible).
  * Annotated $fn    -> inferred effects must be a subset of declared.
  * Top-level code   -> audited as <main>, never enforced in Phase 1.

Usage: effects_proto.py [--audit] file.ksh [file2.ksh ...]
Exit 1 iff any error-severity diagnostic. Always prints one JSON object.
"""
import json, re, sys
from collections import deque

CAPS = {"Fs","Net","Clock","Env","Random","Process","Tasks","Stdio",
        "Db","State","Unsafe","Fail"}

# builtin -> capabilities. Anything not listed and not prefix-matched = pure
# (math/string/json/regex/crypto-digest/utf8/zlib, ok/bad, sort, ...).
BUILTIN_CAPS = {}
def _add(cap, names):
    for n in names.split(): BUILTIN_CAPS.setdefault(n, set()).add(cap)
_add("Fs", "fr fw fa fx fe ls mkd rm cp mv isd fsz fmtm apth")
_add("Net", "hget hpost hcode hgeth hposth hhead hreq tcperr tlserr udperr h2last")
_add("Clock", "now today date clock slp")
_add("Env", "env args cwd home tmpd exe nproc")
_add("Random", "rnd rndi seed uuid")
_add("Process", "sh shc sys pid")
_add("Tasks", "join await awaitt futdone futall futrace awaits awaitts futsall futsrace")
_add("Stdio", "rd rdi rdf rln rdb eof out err tty")
_add("Db", "sqlexec sqlexecp sqlquery sqlqueryp sqlclose sqlerr")
_add("State", "tlsset tlsget")
_add("Unsafe", "hush memmark memreset memstat memcheck")
_add("Fail", "thr assert assertm ex trace")
BUILTIN_CAPS["sqlopen"] = {"Db", "Fs"}        # path may be a real file
BUILTIN_CAPS["tlslisten"] = {"Net", "Fs"}     # cert/key files (prefix adds Net)
BUILTIN_CAPS["tlslistenh2"] = {"Net", "Fs"}
# prefix families (order matters: tlsget/tlsset are thread-local, NOT TLS)
PREFIX_CAPS = [("csprng", "Random"), ("tcp", "Net"), ("tls", "Net"),
               ("udp", "Net"), ("h2", "Net"), ("sql", "Db"),
               ("ch", "Tasks"), ("fut", "Tasks"), ("lock", "Tasks"),
               ("lnew", "Tasks"), ("unlock", "Tasks"), ("ltry", "Tasks")]
KNOWN = set()  # fn names from pass 1 (forward refs)
HO_BUILTINS = {"map", "flt", "red", "sortcmp", "spn", "fut", "futs"}  # bare $fn arg
UNBOUNDED = {"sh", "shc", "sys"}              # Process subsumes every cap

PURE_EXCEPTIONS = {'chr'}  # chr() is pure; ch* prefix means channels
def builtin_caps(name):
    if name in PURE_EXCEPTIONS: return set()
    if name in BUILTIN_CAPS: return set(BUILTIN_CAPS[name])
    for p, c in PREFIX_CAPS:
        if name.startswith(p): return {c}
    return set()

FN_RE = re.compile(r'^\s*\$([A-Za-z_][\w]*(?:<[^>]*>)?(?:\.[A-Za-z_][\w]*(?:<[^>]*>)?)?)\s*\(')
CALL_RE = re.compile(r'(?<![\w.])([A-Za-z_][\w]*)\s*\(')
METHOD_RE = re.compile(r'\.([A-Za-z_][\w]*)\s*\(')
IMPORT_RE = re.compile(r'&\s*"([^"]+)"')

def blank_strings(line):
    out, i = list(line), 0
    while i < len(line):
        if line[i] in '"\'':
            q, j = line[i], i + 1
            while j < len(line) and line[j] != q:
                j += 2 if line[j] == '\\' else 1
            for k in range(i, min(j + 1, len(line))): out[k] = ' '
            i = j + 1
        elif line[i] == '#':
            for k in range(i, len(line)): out[k] = ' '
            break
        else:
            i += 1
    return ''.join(out)

class Fn:
    def __init__(s, name, file, line, col):
        s.name, s.file, s.line, s.col = name, file, line, col
        s.declared = None          # None = unannotated; set() = #pure
        s.fails = []
        s.direct = {}              # cap -> (line, col, via-description)
        s.edges = {}               # callee name -> (line, col)
        s.unresolved = []          # method/dynamic refs we could not resolve
        s.unbounded = False

def parse_file(path, fns, main, diags):
    src = open(path, encoding='utf-8').read().split('\n')
    code = [blank_strings(l) for l in src]
    i = 0
    while i < len(src):
        m = FN_RE.match(code[i])
        if not m:
            scan_line(code[i], i + 1, main, fns, path, top=True, orig=src[i])
            i += 1
            continue
        name = re.sub(r'<[^>]*>', '', m.group(1))
        fn = Fn(name, path, i + 1, m.start(1))
        # annotations: contiguous comment block directly above
        j = i - 1
        while j >= 0 and src[j].lstrip().startswith('#'):
            t = src[j].lstrip()[1:].strip()
            if t.startswith('needs ') or t == 'needs' or t == 'pure':
                caps = [] if t == 'pure' else t[5:].split()
                for c in caps:
                    if c not in CAPS:
                        diags.append(diag("KSH-EFFECT-002", "error", path, j + 1, 1,
                            f"unknown capability '{c}' in #needs for ${name}",
                            "valid: " + " ".join(sorted(CAPS))))
                if fn.declared is not None and t == 'pure' and fn.declared:
                    diags.append(diag("KSH-EFFECT-002", "error", path, j + 1, 1,
                        f"${name} declares both #pure and #needs", "keep one"))
                fn.declared = (fn.declared or set()) | {c for c in caps if c in CAPS}
            elif t.startswith('fails '):
                fn.fails += t[6:].split()
            j -= 1
        # body = brace-matched span starting at first '{' of the header
        depth, started, k = 0, False, i
        while k < len(src):
            for ch in code[k]:
                if ch == '{': depth += 1; started = True
                elif ch == '}': depth -= 1
            scan_line(code[k], k + 1, fn, fns, path, header=(k == i), orig=src[k])
            k += 1
            if started and depth <= 0: break
        fns[name] = fn
        i = k
    return

def scan_line(line, ln, fn, fns, path, top=False, header=False, orig=''):
    for m in IMPORT_RE.finditer(orig):
        fn.unresolved.append(f'import &"{m.group(1)}" at {ln} (not followed by prototype)')
    if re.search(r'(?:^|[;{}])\s*!(?![=!])', line):  # print, not != or !! break
        fn.direct.setdefault("Stdio", (ln, line.index('!') + 1, "'!' print"))
    if '^^' in line:
        fn.direct.setdefault("Process", (ln, line.index('^^') + 1, "'^^' exit"))
    if re.search(r'(?:^|[;{}])\s*\*[A-Za-z_]', line) and not header:
        fn.direct.setdefault("State", (ln, line.index('*') + 1, "global write *name"))
    for m in METHOD_RE.finditer(line):
        meth = m.group(1)
        if meth == 'must':
            fn.direct.setdefault("Fail", (ln, m.start() + 1, ".must() throws R108"))
        elif meth in ('map', 'then'):
            arg = re.match(r'\s*([A-Za-z_][\w]*)', line[m.end():])
            if arg: fn.edges.setdefault(arg.group(1), (ln, m.start() + 1))
        else:
            cands = [n for n in KNOWN if n.endswith('.' + meth)]
            if len(cands) == 1:
                fn.edges.setdefault(cands[0], (ln, m.start() + 1))
            elif meth not in ('ok', 'val', 'err', 'orelse'):
                fn.unresolved.append(f".{meth}() at {ln} ({len(cands)} candidates)")
    for m in CALL_RE.finditer(line):
        name = m.group(1)
        if header and m.start(1) <= line.find('('):
            continue                      # the $fn header itself
        caps = builtin_caps(name)
        for c in caps:
            fn.direct.setdefault(c, (ln, m.start(1) + 1, f"{name}()"))
        if name in UNBOUNDED: fn.unbounded = True
        if name in HO_BUILTINS:
            # bare $fn name among args (last arg for map/flt/red/sortcmp,
            # first for spn/fut/futs -- prototype takes any bare known name)
            args = line[m.end():]
            for cand in re.findall(r'(?<![\w."])([A-Za-z_][\w]*)(?!\s*\()', args):
                if cand in KNOWN: fn.edges.setdefault(cand, (ln, m.start(1) + 1))
            if name in ('spn', 'fut', 'futs'):
                fn.direct.setdefault("Tasks", (ln, m.start(1) + 1, f"{name}()"))
        elif name in fns or '.' not in name:
            # user-fn call candidate; resolved after all files parsed
            if not caps:
                fn.edges.setdefault(name, (ln, m.start(1) + 1))

def diag(code, sev, file, line, col, msg, fix):
    return {"code": code, "severity": sev, "file": file, "line": line,
            "col": col, "message": msg, "fix_hint": fix}

def main():
    paths = [a for a in sys.argv[1:] if not a.startswith('--')]
    fns, diags = {}, []
    top = Fn('<main>', paths[0] if paths else '', 1, 1)
    # two passes so forward references / HO bare names resolve
    for _ in range(2):
        KNOWN.update(fns)
        fns, diags = {}, []
        top = Fn('<main>', paths[0] if paths else '', 1, 1)
        for p in paths: parse_file(p, fns, top, diags)
    allf = dict(fns); allf['<main>'] = top
    # drop edges that are neither user fns nor resolvable (builtins/pure/unknown)
    for fn in allf.values():
        fn.edges = {c: v for c, v in fn.edges.items() if c in fns}
    # transitive closure (fixpoint; recursion-safe)
    inferred = {n: set(f.direct) for n, f in allf.items()}
    changed = True
    while changed:
        changed = False
        for n, f in allf.items():
            for c in f.edges:
                if not inferred[c] <= inferred[n]:
                    inferred[n] |= inferred[c]; changed = True
    def chain(start, cap):
        """shortest call path start -> ... -> fn that directly uses cap"""
        q, seen = deque([(start, [start])]), {start}
        while q:
            n, path = q.popleft()
            if cap in allf[n].direct: return path
            for c in allf[n].edges:
                if c not in seen: seen.add(c); q.append((c, path + [c]))
        return [start]
    audit = []
    for n in sorted(allf):
        f = allf[n]
        audit.append({
            "function": n, "file": f.file, "line": f.line,
            "declared": None if f.declared is None else sorted(f.declared),
            "fails": f.fails,
            "direct": sorted(f.direct), "inferred": sorted(inferred[n]),
            "calls": sorted(f.edges), "unbounded_process": f.unbounded,
            "unresolved": f.unresolved})
        if f.declared is None: continue
        for cap in sorted(inferred[n] - f.declared):
            path = chain(n, cap)
            leaf = allf[path[-1]]
            ln, col, via = leaf.direct[cap]
            if len(path) == 1:
                loc_f, loc_l, loc_c = f.file, ln, col
                msg = f"${n} uses {cap} via {via} but does not declare it"
            else:
                ln2, col2 = f.edges[path[1]]
                loc_f, loc_l, loc_c = f.file, ln2, col2
                msg = (f"${n} uses {cap} transitively via "
                       + " -> ".join('$' + x for x in path)
                       + f" ({via} at {leaf.file}:{ln}) but does not declare it")
            want = ' '.join(sorted(f.declared | {cap}))
            diags.append(diag("KSH-EFFECT-001", "error", loc_f, loc_l, loc_c, msg,
                f"add '#needs {want}' above ${n}, or remove the {cap} use"))
        for cap in sorted(f.declared - inferred[n]):
            diags.append(diag("KSH-EFFECT-003", "warning", f.file, f.line, f.col,
                f"${n} declares {cap} but never uses it (transitively)",
                f"drop {cap} from #needs above ${n}"))
    ok = not any(d["severity"] == "error" for d in diags)
    print(json.dumps({"ok": ok, "diagnostics": diags,
                      "audit": {"functions": audit}}, indent=2))
    return 0 if ok else 1

if __name__ == '__main__':
    sys.exit(main())
