# Learn KSHANA in 30 Minutes (for AI agents)

KSHANA is a programming language designed exclusively for AI coding agents:
symbol-dense ASCII syntax, one spelling per construct, structured JSON
errors, and native speed (source → C → `gcc -O2` binary). This tutorial is
progressive: each example builds on the previous one, and **every example
was run against the v5.1.1 binary** — the output shown is the real output.

You need: the `kshana` binary and any C compiler (`cc`/`gcc`/`clang`).

```bash
kshana run hello.ksh                          # compile + run
kshana check --canonical --json-errors x.ksh  # verify before running
kshana build x.ksh -o x && ./x                # native binary
```

Two conventions used below: a comment `# stdin: ...` means that text is fed
on stdin, and `# exit: N` means the program exits with code N. Everything
else is plain `kshana run file.ksh`.

## 1. Print and assign — `!` and `:=`

`!` at statement start prints (space-separated, newline at the end).
`:=` declares/assigns — bare `=` is a non-canonical alias and
`check --canonical` rejects it, so `:=` can never be confused with `==`.
`#` starts a comment. Indentation means nothing; `;` or newline separates
statements.

```kshana
name:="agent"
n:=40+2
!"hello",name
!"answer",n
!
!"done"
```

```text
hello agent
answer 42
(blank line — a bare ! prints an empty line)
done
```

> The `(blank line ...)` line above is an annotation, not output. Every
> other output block in this tutorial is byte-exact.

## 2. Types — `i f s b`, inferred, bool prints `sach`/`jhooth`

Types are one letter: `i` int, `f` float, `s` string, `b` bool, `v` void.
They are inferred from first assignment; annotate with `x:f:=1.5` to force.
Int `/` truncates, `%` is int-only, string `+` needs strings on both sides
(convert numbers with `ts()`), and bools print as `sach` (true) /
`jhooth` (false) — remember this when reading output.

```kshana
x:=7;y:=2
!x/y,x%y,-x/y
!7.0/2,3.14
b:=x>y
!b,true,false
!"n="+ts(x)
!ti("42")+1,tf(3),ts(true)
```

```text
3 1 -3
3.5 3.14
sach sach jhooth
n=7
43 3 sach
```

## 3. Branch — `?cond{}:{}` and else-if `:?`

`?` is if, `:` after a block is else, `:?` chains else-if. Inside an
expression `!` means NOT, so printing a negation needs parentheses:
`!(!b)`.

```kshana
$grade(score){
  ?score>=90{^"A"}:?score>=50{^"pass"}:{^"fail"}
}
!grade(95),grade(50),grade(10)
done:=false
!(!done)
```

```text
A pass fail
sach
```

## 4. Loop — `@i:1..10{}`, `~cond{}`, `!!` break, `~~` continue

`@i:a..b{}` is an inclusive range (both ends run), `@i:a..b;step{}` sets a
step, and literal reverse bounds count down. `~` is while. `!!` breaks,
`~~` continues, `x++` increments.

```kshana
t:=0
@i:1..5{t+=i}
!t
@i:1..10;3{!i}
x:=0
~x<10{
  x++
  ?x==2{~~}
  ?x==4{!!}
  !x
}
```

```text
15
1
4
7
10
1
3
```

## 5. Functions — `$name(args){}`, `^` return, recursion

`$` defines a function (top level only), `^` returns. Argument counts are
fixed and checked statically — no overloading, no defaults. Types are
inferred through recursion; annotate (`$sq(x:i):i{^x*x}`) when you want the
checker to pin them down.

```kshana
$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}
@i:0..9{!fib(i)}
```

```text
0
1
1
2
3
5
8
13
21
34
```

Scope rule that bites: assignment inside a function creates a **local**.
To write a global, declare it first with `*name`:

```kshana
c:=0
$inc(){*c;c+=1}
inc();inc();inc()
!c
```

```text
3
```

## 6. Arrays — `[1,2]`, `a<<v`, `|a|`, index, slice, sort

Array types are `ai af as ab`. `a<<v` pushes, `|a|` is length, `a[-1]` is
the last element, `a[lo:hi]` slices (Python-style, clamped). Indexing is
bounds-checked: out-of-bounds prints a JSON `R101` error and exits 1.
Arrays are reference types — assignment and parameters share the array.
`sort(a)` / `rev(a)` work in place on a variable. There are no nested
arrays yet. An empty literal needs a type: `a:ai:=[]`.

```kshana
a:=[3,1,2]
a<<4
a[0]:=9
!a,|a|,a[-1]
sort(a);!a
rev(a);!a
!a[1:3],pop(a),a
e:ai:=[];e<<7;!e
```

```text
[9, 1, 2, 4] 4 4
[1, 2, 4, 9]
[9, 4, 2, 1]
[4, 2] 1 [9, 4, 2]
[7]
```

For-each uses the same `@` family; it snapshots the length at loop start:

```kshana
total:=0
@x:[10,20,30]{total+=x}
!total
@c:"hi"{!c}
```

```text
60
h
i
```

## 7. Strings — index, slice, `sp`/`jn`, case, search

Strings are byte-indexed (ASCII-oriented): `s[i]` is a 1-char string,
`s[lo:hi]` a slice. `sp(s,sep)` splits to `as`, `jn(a,sep)` joins.
`up/lo/tr` case/trim, `has/pre/suf` search, `rep` replace.

```kshana
s:="hello agent"
!s[0],s[6:],|s|
w:=sp(s," ")
!w,jn(w,"-")
!up("kshana"),lo("AI"),tr("  x  ")
!has(s,"agent"),pre(s,"he"),suf(s,"nt"),rep("a-b-c","-","+")
```

```text
h agent 11
["hello", "agent"] hello-agent
KSHANA ai x
sach sach sach a+b+c
```

## 8. Structs — `%Name{f:i}`, `Name{v}`, `p.f`

Structs are plain records: define with `%`, construct positionally with the
Capital name, access fields with `.`. They are value types (copied on
assign/pass), compare fieldwise with `==`, nest, and form arrays via
`aName`. No methods yet.

```kshana
%Point{x:i,y:i}
%Rect{origin:Point,w:i,h:i,tags:as}
$area(r:Rect):i{^r.w*r.h}
r:=Rect{Point{1,2},3,4,["a","b"]}
!r,area(r),r.origin.x
p:=r.origin
p.x+=10
!p,p==Point{11,2},r.origin
```

```text
Rect{origin=Point{x=1, y=2}, w=3, h=4, tags=["a", "b"]} 12 1
Point{x=11, y=2} sach Point{x=1, y=2}
```

## 9. Match and higher-order ops — `?=x{}`, `map/flt/red`

`?=x{...}` matches literal patterns (int/float/string/bool, comma lists,
`:{}` default); the subject is evaluated once. `map/flt/red` take a
`$function` name — there is no lambda syntax to invent — and `idx(a,v)`
finds an index or -1.

```kshana
@i:1..5{?=i%3{0{!"div3"}1{!"one"}:{!"other"}}}
$sq(x){^x*x}
$big(x){^x>2}
$add(a,b){^a+b}
!map([1,2,3],sq),flt([1,2,3,4],big),red([1,2,3,4],0,add)
!idx([10,20,30],20),idx([10,20],99)
```

```text
one
other
div3
one
other
[1, 4, 9] [3, 4] 10
1 -1
```

## 10. Input — `rd() rdi() rdf() eof()`

All of stdin is buffered. `rd()` reads a line, `rdi()`/`rdf()` the next
whitespace-separated number, `eof()` is true when only whitespace remains.
At EOF they return `""` / `0` / `0.0` — guard with `eof()`.

```kshana
# stdin: 10 20 30 40
a:af:=[];~!eof(){a<<rdf()}sort(a);!a,sum(a)/|a|,a[0],a[-1]
```

```text
[10, 20, 30, 40] 25 10 40
```

## 11. Files and error-as-value — `fr fw fa fx fe`

No exceptions: file builtins return `""`/`false` on failure and `fe()` holds
the last I/O error message. Branch on the value. `err(s)` writes to stderr,
`^^code` exits the process.

```kshana
!fw("/tmp/kshana_tutorial.txt","line1\nline2")
!fr("/tmp/kshana_tutorial.txt")
!fa("/tmp/kshana_tutorial.txt","\nline3"),|sp(fr("/tmp/kshana_tutorial.txt"),"\n")|
!fr("/tmp/kshana_no_such_file.txt")=="",fe()!=""
```

```text
sach
line1
line2
sach 3
sach sach
```

## 12. Agent stdlib — JSON, regex, shell, paths, time

This is where KSHANA earns its keep for agents. JSON uses dotted paths
(`jget(j,"choices.0.text")`); `jobj` embeds values that are already valid
non-string JSON raw and quotes the rest. `sh(cmd)` captures stdout,
`shc(cmd)` returns the exit code, `sys(cmd)` streams. Regex is POSIX ERE.
All of it is error-as-value with `fe()`.

```kshana
resp:="{\"model\":\"x\",\"choices\":[{\"text\":\"done\"}],\"usage\":{\"tokens\":42}}"
!js(resp),jget(resp,"choices.0.text"),jnum(resp,"usage.tokens"),jkeys(resp)
out:=jobj(["status","tokens"],["ok","42"])
!out,js(out)
!rxf("abc123","[0-9]+"),rxr("a1b2","[0-9]","#")
!sh("echo agent-ready"),shc("exit 3")
!base("/a/b/c.txt"),dir("/a/b/c.txt"),ext("c.txt"),isd("/tmp")
seed(42);!rndi(1,100),rndi(1,100)
!rxm(today(),"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
```

```text
sach done 42 ["model", "choices", "usage"]
{"status":"ok","tokens":42} sach
123 a#b#
agent-ready 3
c.txt /a/b txt sach
13 54
sach
```

HTTP is a client only (via `curl`, 30s timeout, no custom headers/auth):
`hget(url)`, `hpost(url,jsonBody)`, `hcode(url)`. 4xx/5xx still return the
body with `fe()==""`, so check `hcode` when status matters. There is no
socket/listen builtin yet — see `examples-real2/web-server.ksh` for what a
server looks like today, honestly.

## 13. Modules, args, exit — `&"mod.ksh"`, `args()`, `^^code`

`&"path.ksh"` imports a module (include-once, relative to the importing
file, top level only; cycles are `E206`). `args()` returns arguments after
`--` on the command line (`kshana run x.ksh -- a b` → `["a", "b"]`; a built
binary takes them directly). `^^code` exits immediately.

```kshana
# exit: 7
!"args:",args()
!"before"
^^7
!"after"
```

```text
args: []
before
```

## 14. The repair loop — structured errors

Generate → verify → fix from JSON, no human reading prose:

```bash
kshana check --canonical --json-errors x.ksh
# {"ok":false,"error":{"file":"x.ksh","line":1,"col":4,"code":"E201",
#  "message":"variable 'y' is not defined","hint":"Define it before use...",
#  "expected":"","got":""}}
kshana run --json x.ksh
# {"ok":true,"exit_code":0,"stdout":"...","stderr":""}
```

Stable codes: `E100`–`E104` lex/syntax/canonical, `E201`–`E206` semantic
(undefined, arg-count, type, control-flow, reserved/duplicate, import
cycle), `E900`/`E901` backend/file, `R101` index out of bounds, `R102` out
of memory. `kshana fmt x.ksh -w` rewrites any alias form into canonical
form; `--strict` turns warnings (unused, unreachable, missing return,
shadowing) into failures.

## Rules of thumb for generating KSHANA

1. **One spelling**: canonical sigils only; run `check --canonical`.
2. **Reserved names**: builtin names (`up`, `pid`, `ts`, `dir`, `in`, …)
   cannot be variables — use `isup`, `srvpid`, `inp`.
3. **Bool output is `sach`/`jhooth`** — parse that, not `true/false`.
4. **String + number is an error** — `ts(n)` first.
5. **`sort`/`rev` need a variable**, not a literal: `a:=[3,1];sort(a)`.
6. **Empty array needs a type**: `a:ai:=[]`.
7. **No nested arrays, dicts, lambdas, methods, sockets** (v5.1.1) — use
   structs, parallel arrays + `idx()`, `$function` names, `sh()`/`sys()`.
8. **Guard division by zero** — it follows C semantics and crashes.
9. **Check `fe()`** after file/JSON/HTTP/regex/path calls that can fail.
10. **Parenthesize** mixed `&&`/`||` with comparisons.

Next: [SYMBOLS.md](SYMBOLS.md) for the full symbol table,
[CHEATSHEET.md](CHEATSHEET.md) for every builtin, and
`examples-real2/` for a file processor and a web server that actually run.
