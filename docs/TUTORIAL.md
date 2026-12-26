# Learn KSHANA in 30 Minutes (for AI agents)

KSHANA is a programming language designed exclusively for AI coding agents:
symbol-dense ASCII syntax, one spelling per construct, structured JSON
errors, and native speed (source → C → `gcc -O2` binary). This tutorial is
progressive: each example builds on the previous one, and **every example
was run against the v6.2.0 binary** (first-run path re-verified
in the v8.53 audit) — the output shown is the real output.

You need: the `kshana` binary and any C compiler (`cc`/`gcc`/`clang`).
`kshana doctor` checks your whole installation (compiler, curl, git,
cache, stdlib) in one command; `kshana --help` lists every command.

```bash
kshana doctor                                 # is this installation healthy?
kshana run hello.ksh                          # compile + run
kshana check --canonical --json-errors x.ksh  # verify before running
kshana build x.ksh -o x && ./x                # native binary
kshana repl                                   # interactive session (:q quit)
kshana run --debug x.ksh                      # line/function trace to stderr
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

## 2. Types — `i f s b`, inferred, bool prints `true`/`false`

Types are one letter: `i` int, `f` float, `s` string, `b` bool, `v` void.
They are inferred from first assignment; annotate with `x:f:=1.5` to force.
Int `/` truncates, `%` is int-only, string `+` needs strings on both sides
(convert numbers with `ts()`), and bools print as `true`/`false` (legacy input `true`/`false` still works).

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
true true false
n=7
43 3 true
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
true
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
`sort(a)` / `rev(a)` work in place on a variable (`sort` is primitive
arrays only). An empty literal needs a type: `a:ai:=[]`. Nested arrays
(section 15) use recursive types: `aai`, `aas`, `aaPoint`.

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
true true true a+b+c
```

## 8. Structs — `%Name{f:i}`, `Name{v}`, `p.f`

Structs are plain records: define with `%`, construct positionally with the
Capital name, access fields with `.`. They are value types (copied on
assign/pass), compare fieldwise with `==`, nest, and form arrays via
`aName`. Methods (section 15) attach with `$Point.name(...)`.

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
Point{x=11, y=2} true Point{x=1, y=2}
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

File builtins return `""`/`false` on failure and `fe()` holds
the last I/O error message. Branch on the value. `err(s)` writes to stderr,
`^^code` exits the process.

```kshana
!fw("/tmp/kshana_tutorial.txt","line1\nline2")
!fr("/tmp/kshana_tutorial.txt")
!fa("/tmp/kshana_tutorial.txt","\nline3"),|sp(fr("/tmp/kshana_tutorial.txt"),"\n")|
!fr("/tmp/kshana_no_such_file.txt")=="",fe()!=""
```

```text
true
line1
line2
true 3
true true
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
outj:=jobj(["status","tokens"],["ok","42"])
!outj,js(outj)
!rxf("abc123","[0-9]+"),rxr("a1b2","[0-9]","#")
!sh("echo agent-ready"),shc("exit 3")
!base("/a/b/c.txt"),dir("/a/b/c.txt"),ext("c.txt"),isd("/tmp")
seed(42);!rndi(1,100),rndi(1,100)
!rxm(today(),"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
```

```text
true done 42 ["model", "choices", "usage"]
{"status":"ok","tokens":42} true
123 a#b#
agent-ready 3
c.txt /a/b txt true
13 54
true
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
of memory, `R103` division by zero, `R104` map key not found, `R105`
invalid lock/channel handle, `R106` lock misuse (recursive/foreign unlock),
`R107` channel closed, `R199` `thr()`. Runtime errors are catchable with
`??{ }:{ }` (section 15). `kshana fmt x.ksh -w` rewrites any alias form into canonical
form; `--strict` turns warnings (unused, unreachable, missing return,
shadowing) into failures.

## 15. v6/v6.1 — methods, try/catch, nested arrays, maps, threads

**Methods.** `$Struct.name(...)` defines a method with implicit `self`;
call it as `p.name(...)`. No inheritance — composition is the pattern.

```kshana
%Point{x:i,y:i}
$Point.dist2():i{^self.x*self.x+self.y*self.y}
$Point.scale(k:i):Point{^Point{self.x*k,self.y*k}}
p:=Point{3,4}
!p.dist2(),p.scale(2),2**10
```

```text
25 Point{x=6, y=8} 1024
```

**Try/catch.** `??{ body }:{ handler }` catches `thr("msg")` and runtime
errors (R101 index, R103 division by zero, R104 missing map key, R106/R107
lock/channel misuse); `ex()` is the message. The handler is optional.

```kshana
??{thr("boom")}:{!ex()}
x:=10;??{x/=0}:{!ex()};!x
a:=[1];??{!a[5]}:{!ex()}
```

```text
boom
division by zero
10
index 5 out of bounds (length 1)
```

**Nested arrays.** Type spelling is recursive: `aai` is array of `ai`,
`aas`, `aaPoint`, `ami` (array of maps) all work. Literal, index, assign,
push, length, iterate, print, equality, slice and bounds errors behave
exactly like flat arrays, one level down. `a[0]<<v` and `a[0][1]:=v` write
through the chain.

```kshana
a:=[[1,2],[3,4]]
a[0][1]:=9
a<<[5]
a[1]<<6
!a,|a|,a[0]
s:=0
@row:a{@v:row{s+=v}}
!s,a==[[1,9],[3,4,6],[5]]
```

```text
[[1, 9], [3, 4, 6], [5]] 3 [1, 9]
28 true
```

**Maps.** String keys, recursive value type: `mi`, `ms`, `mai`, `mPoint`,
`mmi`. Literal `{"k":1}`, index/assign `m["k"]`, `|m|` length, `@k:m{}`
iterates keys in insertion order, `+` merges (right wins), `==` compares
by key (order-insensitive). A missing key is catchable `R104`;
`mget(m,k,default)` returns the default instead. Empty map needs a type:
`m:mi:={}`.

```kshana
m:={"x":1,"y":2}
m["z"]:=3
m["x"]+=10
!m,|m|,mhas(m,"z"),mget(m,"no",42)
!mdel(m,"y"),mkeys(m)
@k:m{!k,m[k]}
h:={"a":[1,2]}
h["a"]<<9
!h,m=={"z":3,"x":11}
```

```text
{"x": 11, "y": 2, "z": 3} 3 true 42
true ["x", "z"]
x 11
z 3
{"a": [1, 2, 9]} true
```

**Threads, locks, channels.** `spn(f,arg)` runs `$f(i):i` on a real
pthread, `join(h)` waits. Shared state needs a lock: `lk:=lnew()`,
`lock(lk)`/`unlock(lk)`, `ltry(lk):b` non-blocking. Locks are
error-checking: recursive lock or unlocking a lock you do not hold is
catchable `R106`, not a silent deadlock (lock-ordering deadlock between
two locks can still block — always take locks in the same order).
Channels carry ints: `ch:=chnew(cap)` (cap 0 = rendezvous),
`chsend(ch,v)`, `chrecv(ch)`, timed `chsendt(ch,v,ms):b` /
`chrecvt(ch,ms):ai` (`[1,value]` or `[0,0]` + `fe()`), `chclose(ch)`
wakes everyone — senders get `R107`, receivers drain then get `R107`.

```kshana
total:=0
lk:=lnew()
$worker(n:i):i{
*total,lk
@k:1..2000{lock(lk);total+=1;unlock(lk)}
^n
}
a:=spn(worker,1);b:=spn(worker,2)
!join(a),join(b),total
ch:=chnew(2)
$prod(n:i):i{@k:1..100{chsend(ch,k)};chclose(ch);^n}
p:=spn(prod,0)
s:=0
??{~true{s+=chrecv(ch)}}:{!ex()}
!s,join(p)
```

```text
1 2 4000
receive on closed channel
5050 0
```

**Embedding and interfaces (v6.2).** `%Dog{+Animal,breed:s}` embeds
Animal: fields flatten in order, fields/methods are promoted (Dog's own
method wins; ambiguous promotion is a compile error), and a Dog converts
to Animal wherever Animal is expected; `d.Animal` reads/writes the
embedded part. `%%Shape{area():i,name():s}` declares an interface and
`%Rect:Shape{w:i,h:i}` implements it — the method set is verified at
compile time with exact signature types. Concrete values box into
interface values (`shapes:aShape:=[Rect{3,4},Circle{2}]`), interfaces can
embed interfaces (`%%Sized{+Shape,perimeter():i}`), and calling a method
on an empty interface value is catchable `R109`.

**Result type (v6.2).** `ri`/`rs`/`rPoint` (recursive `r<elem>`) with
`ok(v)` / `bad("msg")` constructors — `bad` needs an expected-type
context like a return type or annotation. Read `.ok/.val/.err`
(nil-safe), unwrap with `.orelse(d)`, transform with `.map(f)` /
`.then(f)`, or `.must()` to throw catchable `R108`. Prefer Result for
expected failures, `??{ }:{ }` for the unexpected.

**LSP + interactive debugger (v6.3).** `kshana lsp` is a stdio JSON-RPC language server (diagnostics/hover/completion/symbols/formatting); the VS Code extension in `vscode-kshana/` connects to it. `kshana debug file.ksh` (or `--break <line|fn>`) stops at breakpoints with `b/c/s/n/p <var>/vars/bt/q` commands.

**Packages, REPL, debugger.** `kshana install user/repo@^1.2.0` resolves
the highest satisfying semver tag into `~/.kshana/packages/`;
`&"pkg:name"` imports it. `kshana.json` declares dependencies (installed
transitively by bare `kshana install`), `kshana.lock` pins exact
ref+commit (`install --locked` reproduces it), bare names resolve
through a `kshana-index.json` registry index, and `list`/`update`/
`remove` manage installed packages. `kshana repl` is a stateful session
— bare expressions print, errors do not kill it, `:q` quits, `:reset`
clears (each entry reruns the session, so earlier side effects repeat).
Stack traces are always on: runtime-error JSON carries `"stack"` and
`trace()` returns the last error's stack (`main:1 > outer:3 > inner:1`,
definition lines). `kshana run --debug x.ksh` additionally traces every
line and function entry to stderr; there are no breakpoints — it is a
trace.

## Rules of thumb for generating KSHANA

1. **One spelling**: canonical sigils only; run `check --canonical`.
2. **Reserved names**: builtin names (`up`, `pid`, `ts`, `dir`, `in`, …)
   cannot be variables — use `isup`, `srvpid`, `inp`.
3. **Bool output is `true`/`false`** (v6.9; older output was `true`/`false`).
4. **String + number is an error** — `ts(n)` first.
5. **`sort`/`rev` need a variable**, not a literal: `a:=[3,1];sort(a)`.
6. **Empty array/map needs a type**: `a:ai:=[]`, `m:mi:={}`.
7. **No lambdas, classes, sockets** — use `$function` names, struct
   embedding (`%Dog{+Animal}`) + interfaces (`%%Shape`), `sh()`/`sys()`.
8. **Division by zero is `R103`** — catch it with `??{ }:{ }` or guard.
9. **Check `fe()`** after file/JSON/HTTP/regex/path calls that can fail.
10. **Parenthesize** mixed `&&`/`||` with comparisons.

Next: [SYMBOLS.md](SYMBOLS.md) for the full symbol table,
[CHEATSHEET.md](CHEATSHEET.md) for every builtin, and
`examples-real2/` for a file processor and a web server that actually run.


## v7.3: bounded memory + threaded server

Long-running programs (agent loops, servers) should not grow the
arena forever. Mark a scope, do the work, reset:

```kshana
@round:0..99{
m:=memmark()
big:=""
@i:0..999{big+=rpt("data",250)}
!"round",round,"freed",memreset(m)
}
!"stats",memstat()
```

Rules: after `memreset(m)`, never use a string/array/struct that was
allocated after the mark, and do not reset while other threads are
allocating. `KSHANA_MEM_REPORT=1 kshana run prog.ksh` prints a JSON
leak report to stderr at exit. Per-thread state:
`tlsset("user","kr")` / `tlsget("user")` (each `spn` thread has its
own slots).

The HTTP router can now serve concurrently and speak chunked
transfer encoding:

```kshana
&"stdlib/kweb.ksh"
%Slow{tag:s}
$Slow.handle(req:ms):s{slp(1000);^krtext("done")}
krget("/slow",Slow{"s"})
!"served",krservepool(8080,-1,4)   # port, max connections, workers
```

Chunked request bodies are decoded automatically (curl
`-H "Transfer-Encoding: chunked"`), and `krchunked(200,"text/plain",
body)` sends a chunked response. Handlers run on worker threads, so
shared handler state needs `lnew`/`lock`. Full example:
`examples/router_pool.ksh`; memory demo: `examples/v73.ksh`.

## v7.4: websocket + todo API + arena debug

Websocket echo server (RFC 6455, `stdlib/kws.ksh`):

```kshana
&"stdlib/kws.ksh"
%Echo{tag:s}
$Echo.onmsg(msg:s):s{^"echo: "+msg}
!"served",kwserve(9001,-1,Echo{"e"})
```

Browser: `new WebSocket("ws://localhost:9001")`, send text, get
`echo: ...` back. Ping/pong, fragmented messages and close are
handled; unmasked client frames are rejected (close 1002). Client
side: `fd:=kwconnect("127.0.0.1",9001,"/chat")`, `kwcsend(fd,"hi")`,
`kwcrecv(fd)`. Full example: `examples/websocket_echo.ksh`.

A complete REST app lives in `examples/todo_api.ksh` (router +
SQLite + bearer-token auth): `TODO_TOKEN=secret kshana run
examples/todo_api.ksh -- 8080`, then curl `/health`, `POST /todos`
with the token, `POST /todos/1/done`, `DELETE /todos/1`.

Debug arena misuse in tests: `KSHANA_MEM_DEBUG=1 kshana run
prog.ksh` turns on allocation canaries and poisons memory freed by
`memreset`; `!memcheck()` prints a JSON report (`violations`
should be 0). Formatter style per project: `.kshana-fmt.json` with
`{"expand":true,"indent":2}` (or `kshana fmt --fmt-expand`).

## v7.5: wss, websocket pool, migrate, property/snapshot tests

Wss echo server (TLS websocket, `stdlib/kws.ksh`):

```kshana
&"stdlib/kws.ksh"
%Echo{tag:s}
$Echo.onmsg(msg:s):s{^"echo: "+msg}
!"served",kwservetls(9443,"cert.pem","key.pem",-1,Echo{"e"})
```

Generate a dev cert with `openssl req -x509 -newkey rsa:2048
-keyout key.pem -out cert.pem -days 1 -nodes -subj /CN=localhost`.
Client: `fd:=kwconnects("localhost",9443,"/chat")` verifies the
certificate; `kwconnectsi(...)` is the explicit insecure variant for
self-signed dev servers. Then `kwcsends(fd,"hi")` / `kwcrecvs(fd)`.
For concurrent clients use the pool: `kwservepool(9001,-1,4,Echo{"e"})`
or `kwservetlspool(9443,"cert.pem","key.pem",-1,4,Echo{"e"})`
(workers 1..64; handler state must be thread-safe). Examples:
`examples/websocket_wss.ksh`, `examples/websocket_pool.ksh`.

Old code? `kshana check old.ksh` warns `W210` on every deprecated
spelling (`kaam`, `agar`, `sach`, ...), and the migration tool
rewrites the file to canonical form (verified first, `.bak` backup):

```sh
kshana migrate --check old.ksh   # report only, exit 1 if changes needed
kshana migrate --write old.ksh   # rewrite + old.ksh.bak
```

Property-based testing (`stdlib/kprop.ksh`): state an invariant,
the runner feeds edge cases + seeded random inputs and shrinks any
failure to a minimal counterexample:

```kshana
&"stdlib/kprop.ksh"
%Sq{tag:s}
$Sq.check(n:i):b{^n*n>=0}
kpseed(42)
!kprun("square-nonneg",Sq{"x"},500,-10000,10000)
!kp_last
```

Snapshot testing (`stdlib/ksnap.ksh`): `ksnap("greet",output,"snaps")`
creates `snaps/greet.snap` on first run and diffs against it after;
`KSHANA_SNAP_UPDATE=1` rewrites snapshots deliberately. Demo:
`examples/v75.ksh`. Windows: sockets are real Winsock2 now (TLS and
SQLite load their DLLs at runtime); cross-compiled with zig and
compile-verified, real-Windows run still pending.

## v7.6: compression, websocket negotiation, ORM round-trip

```kshana
b:ai:=[]
@i:0..999{b<<65+i%26}
c:=zdef(b)              # raw DEFLATE, dlopen libz, []+fe() on error
!|c|,|zinf(c)|          # small, 1000
```

Websocket servers can now accept subprotocols and
permessage-deflate; clients offer both:

```kshana
&"stdlib/kws.ksh"
kw_protocols:=["chat","super"]   # server allow-list
kw_deflate:=true                 # accept permessage-deflate
# ... kwservefd(srv,1,handler) in a thread ...
fd:=kwconnectp("127.0.0.1",port,"/","super, chat",true)
!kw_negproto(),kw_negdeflate()   # super true
```

ORM values containing tab/newline round-trip exactly now
(hex-encoded in SQL); NULL still reads back as `""`.
Demo: `examples/v76.ksh`.

## v7.7: regex on Windows, arena chunk reuse

`rxm/rxf/rxr` work on Windows now — the runtime embeds its own
regex engine where POSIX `regex.h` is absent, with the same
leftmost-longest results:

```kshana
!rxf("foobar","foo|foobar")        # foobar (longest, like POSIX)
!rxm("a word b","\\bword\\b")      # true
!rxr("a1b22c333","[0-9]+","#")     # a#b#c#
```

No backreferences in the own engine. `memreset` caches freed
1 MiB arena chunks for reuse, so mark/reset loops in long-running
programs stop churning malloc/free. Demo: `examples/v77.ksh`.

## v7.8: real compiler in the browser (WASM)

The playground's Check / Fmt / Emit C buttons now run the real
compiler compiled to WebAssembly (`wasm32-wasi`), so errors,
canonical checks and C output are exact — not the JS subset
interpreter behind the Run button. Build it with
`python3 scripts/build_wasm.py` (needs zig) and serve the
`playground/` folder over http. WASI limits: no subprocesses
(no native run/build), sockets, dlopen or try/catch catching.
Demo: `examples/v78.ksh`.

## v7.9: streaming, binary responses, read timeout

```kshana
&"stdlib/kweb.ksh"
%Events{n:ai}
$Events.next():s{self.n[0]+=1;?self.n[0]>3{^""}^krsse("tick "+ts(self.n[0]))}
%StreamH{d:i}
$StreamH.handle(req:ms):s{^krssestream(Events{[0]})}
krget("/events",StreamH{0})
kr_readtimeout:=5000
```

Chunk-source state lives in an array field (method `self` is a
copy). `krbytesresp(code,ctype,bytes:ai)` sends NUL-safe binary;
`tcprecvt(fd,max,ms)` / `tlsrecvt(h,max,ms)` receive with a
timeout (`""` + err `"timeout"`). Demo: `examples/v79.ksh`.

## v8.0: bigint at scale

`kbig.ksh` division is now Knuth Algorithm D over base-1e9
limbs and multiplication is Karatsuba above 32 limbs — same
API, far faster: 27,000-digit division in ~60 ms. Demo:
`examples/v80.ksh`.

## v8.1: lexer multi-error

Every bad line is reported in one pass (cap 20), text and
`--json-errors` alike. Demo: `examples/v81.ksh`.

## v8.2: parse multi-error

Bad statements are reported together (one per statement, cap
20), top level and inside blocks. Demo: `examples/v82.ksh`.

## v8.3: memreset frees owned buffers

Array/string-builder buffers made after a `memmark()` are
freed by `memreset()`; pre-mark buffers survive. `memstat()`
shows `owned_buffers`/`owned_bytes`. Demo: `examples/v83.ksh`.

## v8.4: LSP multi-diagnostics

The language server publishes every lex/parse/analyzer error
at once. Demo: `examples/v84.ksh`.

## v8.5: playground crypto/unicode/assert

Browser Run now includes sha1/sha256/md5, unicode builtins,
assert and JSON handles. Demo: `examples/v85.ksh`.

## v8.6: Montgomery kbpowmod

`kbpowmod` uses Montgomery reduction when gcd(m,1e9)=1.
Demo: `examples/v86.ksh`.

## v8.7: kcli + klog

`&"stdlib/kcli.ksh"` parses CLI args; `&"stdlib/klog.ksh"`
logs with levels to stderr. Demo: `examples/v87.ksh`
(run with `-- --name krishna --fast`).

## v8.8: kds data structures

`&"stdlib/kds.ksh"` gives KSet, KHeap (min-heap) and KLRU
cache. Demo: `examples/v88.ksh`.

## v8.9: kstats statistics

`&"stdlib/kstats.ksh"` gives mean/median/variance/sd/
percentile/correlation/linear regression. Demo:
`examples/v89.ksh`.

## v8.10: kenv .env config

`&"stdlib/kenv.ksh"` parses .env files with typed getters.
Demo: `examples/v810.ksh`.

## v8.11: ktime durations

`&"stdlib/ktime.ksh"` parses/formats durations and gives
retry backoff. Demo: `examples/v811.ksh`.

## v8.12: kurl URL handling

`&"stdlib/kurl.ksh"` parses/builds URLs and encodes query
params. Demo: `examples/v812.ksh`.

## v8.13: ksemver

`&"stdlib/ksemver.ksh"` parses/compares versions and
checks ranges like `^1.2`. Demo: `examples/v813.ksh`.

## v8.14: kdiff line diff

`&"stdlib/kdiff.ksh"` diffs line arrays/text. Demo:
`examples/v814.ksh`.

## v8.15: kglob matching

`&"stdlib/kglob.ksh"` matches `*`, `**`, `?`, `[a-z]`
patterns. Demo: `examples/v815.ksh`.

## v8.16: ktable tables

`&"stdlib/ktable.ksh"` renders ASCII/Markdown tables.
Demo: `examples/v816.ksh`.

## v8.17: kfmt number formatting

`&"stdlib/kfmt.ksh"` formats bytes/commas/percent.
Demo: `examples/v817.ksh`.

## v8.18: ktmpl HTML template

`&"stdlib/ktmpl.ksh"` renders `{{name}}` escaped,
`{{{name}}}` raw. Demo: `examples/v818.ksh`.

## v8.19: kbase codecs

`&"stdlib/kbase.ksh"` gives base32/base58 encode/decode.
Demo: `examples/v819.ksh`.

## v8.20: kcrc checksums

`&"stdlib/kcrc.ksh"` gives CRC32/Adler32. Demo:
`examples/v820.ksh`.

## v8.21: kvalid validators

`&"stdlib/kvalid.ksh"` validates email/url/ipv4/uuid/
Indian mobile/slug. Demo: `examples/v821.ksh`.

## v8.22: kcolor ANSI colors

`&"stdlib/kcolor.ksh"` colors terminal output, honoring
NO_COLOR. Demo: `examples/v822.ksh`.

## v8.23: kprog progress

`&"stdlib/kprog.ksh"` renders progress bars/ETA/sparkline.
Demo: `examples/v823.ksh`.

## v8.24: kpath helpers

`&"stdlib/kpath.ksh"` normalizes/joins paths lexically.
Demo: `examples/v824.ksh`.

## v8.25: krand seeded PRNG

`&"stdlib/krand.ksh"` gives reproducible random numbers.
Demo: `examples/v825.ksh`.

## v8.26: kcase conversion

`&"stdlib/kcase.ksh"` converts snake/camel/Pascal/etc.
Demo: `examples/v826.ksh`.

## v8.27: kqueue deque/ring

`&"stdlib/kqueue.ksh"` gives deque + ring buffer.
Demo: `examples/v827.ksh`.

## v8.28: kmatrix matrices

`&"stdlib/kmatrix.ksh"` gives matrix add/mul/det/inv.
Demo: `examples/v828.ksh`.

## v8.29: kvec vector math

`&"stdlib/kvec.ksh"` gives dot/cosine/softmax etc.
Demo: `examples/v829.ksh`.

## v8.30: kgraph algorithms

`&"stdlib/kgraph.ksh"` gives BFS/DFS/path/topo/dijkstra.
Demo: `examples/v830.ksh`.

## v8.31: kexpr evaluator

`&"stdlib/kexpr.ksh"` evaluates arithmetic safely.
Demo: `examples/v831.ksh`.

## v8.32: ktrie autocomplete

`&"stdlib/ktrie.ksh"` gives prefix completion.
Demo: `examples/v832.ksh`.

## v8.33: klru LRU cache

`&"stdlib/klru.ksh"` gives a capacity-bounded LRU cache.
Demo: `examples/v833.ksh`.

## v8.34: kbloom Bloom filter

`&"stdlib/kbloom.ksh"` — probabilistic set, no false negatives, double hashing over a bit array (add/has/count/fill).
Demo: `examples/v834.ksh`.

## v8.35: kheap priority queue

`&"stdlib/kheap.ksh"` — min-heap with int priority and string payload (add/pop/peek/size/empty).
Demo: `examples/v835.ksh`.

## v8.36: kuf union-find

`&"stdlib/kuf.ksh"` — disjoint set with path compression and union by size (union/find/connected/components/size).
Demo: `examples/v836.ksh`.

## v8.37: krate token bucket

`&"stdlib/krate.ksh"` — rate limiter with caller-supplied time (allow/allowcost/tokens), deterministic and testable.
Demo: `examples/v837.ksh`.

## v8.38: kret retry + circuit breaker

`&"stdlib/kret.ksh"` — retry policy + circuit breaker in pure KSHANA: exponential backoff with deterministic seeded jitter and a closed/open/half-open breaker, caller-supplied time (delayfor/recordfail/shouldretry/nextdelay, allowcall/mode/waituntil).
Demo: `examples/v838.ksh`.

## v8.39: LSP URI canonicalization

Both language servers canonicalize file URIs RFC 3986-style, so
paths with spaces, `#`, `%`, `+` or Hindi names, `file://localhost`
URIs and Windows drive URIs (`file:///C:/...`) resolve to the same
document for definition/references/rename.
Demo: `examples/v839.ksh`.

## v8.40: ORM exact round-trip (kqrunm + keyword identifiers)

`kormfind/kormall` already round-tripped tab/newline values. Now
the query builder does too: `kqrunm(db,q)` returns one map per row
with exact values (raw `kqrun` rows stay tab-joined), and keyword
table/column names like `"order"`/`"select"`/`"from"` work because
generated SQL double-quotes identifiers.
Demo: `examples/v840.ksh`.

## v8.41: kmsgpack MessagePack

`&"stdlib/kmsgpack.ksh"` — MessagePack binary serialization in pure
KSHANA. Build a `KMsg` tree (`kmmap({"n":kmint(256)})`), `kmenc`
gives a byte array (`ai` — strings cannot hold NUL bytes), `kmdec`
parses back with error-as-value (`kind==-1`) on invalid input.
`kmget(node,"a.b.0")`, `kmkeys`, `kmhex/kmunhex`, `kmdeclen` for
streaming. Demo: `examples/v841.ksh`.

## v8.42: HTTP/2 client (h2get/h2post/h2req/h2ver/h2last)

`h2ver(url)` probes the negotiated HTTP version (`"2"`, `"1.1"` or
`"1.0"`). `h2get(url)` / `h2post(url,body)` /
`h2req(method,url,body,headers)` return the body only when HTTP/2
was actually negotiated; if the server falls back to HTTP/1.1 they
return `""` and `fe()` names the real version — then use
`hget`/`hpost`/`hreq` explicitly for the fallback. `h2last()` is the
version of the last `h2*` request on this thread. https uses ALPN,
http uses h2c Upgrade; needs curl built with HTTP/2 (nghttp2).
Demo: `examples/v842.ksh` (set `KSHANA_H2_URL`).

## v8.43: HTTP/2 server (h2c prior-knowledge)

`&"stdlib/kweb.ksh"` — the same router now serves HTTP/2 cleartext:
`krserveh2(port,maxconn)` (maxconn counts connections; streams
multiplex inside one), `krserveh2pool(port,maxconn,workers)` for a
thread pool. Try it:

```
kshana run examples/v843.ksh -- 8080
curl --http2-prior-knowledge http://127.0.0.1:8080/echo?x=hi
```

HPACK (incl. Huffman), flow control, trailers and 100-continue are
handled; handlers see the same `req` map as HTTP/1.1. Demo:
`examples/v843.ksh`.

## v8.44: HTTPS HTTP/2 server (TLS ALPN)

One TLS port for both protocols: `krservetlsh2(port,cert,key,
maxconn)` negotiates ALPN — h2 clients get HTTP/2, http/1.1 or
no-ALPN clients get the HTTP/1.1 router, same handlers.
`kralpn()` inside a handler returns "h2"/"http/1.1"/"". Try it:

```
openssl req -x509 -newkey rsa:2048 -nodes -days 1 \
  -keyout key.pem -out cert.pem -subj /CN=localhost
kshana run examples/v844.ksh -- 8443 cert.pem key.pem
curl -k --http2   https://127.0.0.1:8443/echo?x=hi
curl -k --http1.1 https://127.0.0.1:8443/echo?x=hi
```

Runtime side is opt-in: `tlslistenh2` (server, h2 preferred),
`tlsconnecth2` (client offer, cert verify by default),
`tlsconnecth2i` (explicit insecure), `tlsalpn(h)` (negotiated
protocol). Plain `tlslisten`/`tlsconnect` offer no ALPN, so
`krservetls` and wss never negotiate a protocol they cannot
speak. Demo: `examples/v844.ksh`.

## v8.45: kcron cron expressions

`&"stdlib/kcron.ksh"` parses cron expressions and computes
next fire times. Time is caller-supplied (epoch seconds + fixed
offset minutes east of UTC, 330 = IST), so it is deterministic:

```kshana
&"stdlib/kcron.ksh"
!"next weekday 9am IST:",kcronnext("0 9 * * MON-FRI",now(),330)
!"desc:",kcrondesc("*/15 9-17 * * MON-FRI")
!"valid:",kcronvalid("@daily"),kcronvalid("61 * * * *")
```

5 fields (`min hour dom month dow`) or 6 (leading seconds);
`*`, lists, ranges, steps (`*/15`, `9-17/2`, `5/20`),
`JAN`-`DEC`/`SUN`-`SAT` names, dow 7 = Sunday, `?` in dom/dow,
and `@yearly`/`@monthly`/`@weekly`/`@daily`/`@midnight`/
`@hourly` shortcuts. When both dom and dow are restricted a
day matches if either matches (standard cron OR); with a star
field both must match. `kcronnextn` lists the next n fires,
`kcronmatch` tests an instant, invalid expressions throw
`kcron: ...`. Demo: `examples/v845.ksh`.

## v8.46: kjwt JWT HS256 sign/verify

`&"stdlib/kjwt.ksh"` signs and verifies JSON Web Tokens with
HS256. SHA-256 and HMAC are implemented in pure KSHANA over
byte arrays: the `sha256()` builtin cannot do HMAC, because
KSHANA strings truncate at NUL and HMAC feeds raw pad/digest
bytes (which routinely contain 0x00) back into the hash.
Time is caller-supplied (`now` = epoch seconds), so
verification is deterministic; pass `now()` in real code and
keep the secret long, random, and out of source (`env()`).

```kshana
&"stdlib/kjwt.ksh"
secret:=env("JWT_SECRET")
tok:=kjwtsign("{\"sub\":\"krishna\",\"exp\":"+ts(now()+3600)+"}",secret)
r:=kjwtverify(tok,secret,now())
?r.ok{!"claims:",r.payload}:{!"rejected:",r.err}
```

`kjwtverify` never throws: failure is `Kjwt{ok:false,err:...}`
and the payload is handed out only when `ok` is true. The
`alg` header is pinned to exactly `HS256` — `none`, `RS256`,
lowercase or missing alg are rejected before any signature
work — `typ`/`crit` are checked, the signature compare is
constant-time, and `exp`/`nbf`/`iat` must be JSON numbers
checked against `now` (`kjwtverifyl` adds a leeway in
seconds). Base64url is strict (no padding). `kjwtsignkid`
adds a `kid` header; `kjwtpeek(token)` decodes WITHOUT
verification (for reading `kid` before choosing a key) and
must never drive an authorization decision. HS256 only: no
RS256/ES256, no JWK/JWKS. Demo: `examples/v846.ksh`.

## v8.47: kotp HOTP/TOTP one-time passwords

`&"stdlib/kotp.ksh"` adds authenticator-app two-factor codes:
HOTP (RFC 4226) and TOTP (RFC 6238) with SHA-1, SHA-256 or
SHA-512, all implemented in pure KSHANA over byte arrays
(SHA-512 as hi/lo 32-bit word pairs; SHA-256 is reused from
kjwt). Secrets are base32 text, normalized the way
authenticator apps accept them (lowercase, spaces, hyphens
and missing padding are fine). Time is caller-supplied
(`now` = epoch seconds); pass `now()` in real code.

```kshana
&"stdlib/kotp.ksh"
secret:=env("TOTP_SECRET")
!"enroll:",kotpurl("MyApp","krishna",secret,6,30,"SHA1")
?kotpverify(secret,typed_code,now()){!"welcome"}:{!"bad code"}
```

`kotpverify` accepts the previous/next step too (window 1,
for clock skew) and never throws — bad input is just
`false`. `kotpmatchtotp` returns the matched step so you can
store it and reject replays; `kotpmatchhotp` returns the
matched counter for HOTP resync. Digits are 6 or 8, the
period is configurable (`kotptotpx`/`kotpverifyx`), and
`kotpurl`/`kotpurlhotp` build the `otpauth://` provisioning
URL behind the enrollment QR code. Secrets should be 16+
random bytes: `kotpnewsecret()` generates a fresh 20-byte
secret with the `csprng` builtin (v8.49), or encode caller
bytes with `kotpb32enc`. Demo:
`examples/v847.ksh`.

## v8.48: kpass password hashing (PBKDF2-HMAC-SHA256)

`&"stdlib/kpass.ksh"` hashes passwords with PBKDF2-HMAC-SHA256
(RFC 8018) in pure KSHANA, reusing kjwt's byte-array
SHA-256/HMAC machinery (the `sha256()` builtin cannot do
HMAC — strings truncate at NUL). Records are PHC-style:
`$pbkdf2-sha256$i=<iters>$<salt-b64>$<hash-b64>`.

```kshana
&"stdlib/kpass.ksh"
# fresh 16-byte salt from the OS CSPRNG (csprng builtin);
# iters calibrated to the device
enc:=kpasshashnew(password,kpassmeasure(250))
?kpassverify(password,enc){!"welcome"}:{!"bad password"}
?kpassneedsrehash(enc,10000){!"rehash at next login"}
```

`kpassverify` compares in constant time and never throws —
malformed records, tampered salt/hash/iteration counts and
wrong passwords are all just `false`, and the iteration
count is capped at 5,000,000 so a crafted record cannot
demand unbounded work. `kpassparse` inspects a record as a
value (`Kpass{ok,iters,salt,hash,err}`), `kpassderive` is
the raw PBKDF2 primitive, and `kpasscalibrate(sample,
elapsedms,targetms)` extrapolates an iteration count from
a caller-timed sample. Honest limit: pure-KSHANA SHA-256
runs ~0.12 ms/iteration on the dev machine, so OWASP's
600,000-iteration native guidance would take about a
minute — calibrate to ~250–500 ms on the target device,
and prefer a native argon2id/bcrypt/PBKDF2 for high-value
password storage when the platform offers one. Demo:
`examples/v848.ksh`.

## v8.49: CSPRNG builtin (secure random)

`csprng(n):ai` returns n bytes from the operating system's
secure random source, `csprnghex(n):s` and `csprngb64(n):s`
the same bytes as text. Use these for salts, secrets and
tokens — never `rnd()`/`rndi()`/`seed()`, which are a seeded
xorshift for simulations and games.

```kshana
salt:=csprng(16)          # ai of 16 bytes 0-255
token:=csprnghex(32)      # 64 hex chars
?token==""{!fe()}         # error-as-value on failure
```

n must be 1..1048576. Sources per platform: `getrandom(2)`
on Linux/Android (`/dev/urandom` if the syscall is
unavailable), `getentropy` on macOS/BSD, `/dev/urandom` on
other POSIX, `BCryptGenRandom` on Windows, WASI
`random_get` in the WASM build. If no secure source is
available the result is `[]`/`""` with `fe()` set — KSHANA
never substitutes a weak generator. Under `hush(true)`
(dry-run / REPL replay) the builtins are suppressed the
same way. Stdlib helpers built on it: `kpassnewsalt()` /
`kpasshashnew(password,iters)`, `kotpnewsecret()` /
`kotpnewsecretx(n)`, `kjwtnewsecret()`. Demo:
`examples/v849.ksh`.

## v8.50: khkdf HKDF key derivation (RFC 5869)

`&"stdlib/khkdf.ksh"` derives independent subkeys from one
strong input keying material. Distinct `info` strings give
independent keys (domain separation) from the same secret:

```kshana
&"stdlib/khkdf.ksh"
shared:=csprng(32)        # or an ECDH shared secret
empty:ai:=[]
enc:=khkdf(shared,empty,kjw_bytes("myapp enc v1"),32)
mac:=khkdf(shared,empty,kjw_bytes("myapp mac v1"),32)
```

`khkdf` is HMAC-SHA-256; `khkdf512` / `khkdfx(algo,...)`
select SHA-512. `khkdfextract` + `khkdfexpand` expose the
PRK so many info strings can share one extract. Empty salt
means HashLen zero bytes and empty info is allowed (the
RFC 5869 defaults); `len` is 1..8160 (SHA-256) or 1..16320
(SHA-512). Text wrappers: `khkdfhex(ikm,salt,info,n)`.
HKDF adds no entropy and has no work factor — never feed it
a password directly, use kpass for passwords. Demo:
`examples/v850.ksh`.

## v8.51: building big strings and parsing big files

The accumulator pattern is linear — no need for parts+join
tricks in your own code:

```kshana
$report(n:i):s{
out:=""
@i:0..n-1{out+="row"+ts(i)+"\n"}
^out
}
r:=report(20000)   # ~3ms; the result is sealed, aliases safe
y:=r
r+="tail"          # y does not change
```

`kcsvparse`/`kcsvwrite` and `kxparse`/`kxstringify` handle
megabyte inputs in linear time (20k CSV rows, 10k XML items:
tens of ms). Finding the right example: `examples/README.md`
indexes start-here programs, real apps, and every per-version
demo. Demo: `examples/v851.ksh`.

## v8.52: package and router security defaults

Installing a package that contains a symlink pointing outside the
package now fails instead of copying the target's content, and
publishing refuses a registry whose `index.json` is a symlink.
Plaintext `http://` package sources print a warning. The router
parses requests strictly (digits-only `Content-Length`, exact
`Transfer-Encoding: chunked`, token header names) and drops
slowloris clients after `kr_readtimeout` (default 30000 ms per
read). Serve files safely with `krstaticfile("www", req["path"])`
-- traversal and symlink escapes return 404. See
`docs/REGISTRY.md` for a worked publish->install example and
`docs/SECURITY.md` for the full v8.52 audit disposition.

## v8.55: agent error ergonomics

Agents should start at [AGENT-QUICKSTART.md](AGENT-QUICKSTART.md)
(one page: what to load, canonical rules, traps) and repair with
`kshana check --canonical --strict --json-errors file.ksh`: one JSON
object, `errors[]` with line/col/code/message/hint/expected/got/
context per error. Hints state the canonical form — `str(x)` hints
`ts(x)`, an unknown field lists the struct's fields, a bad import
lists nearby `.ksh` files — so most mistakes fix in one retry.
Demo: `examples/v855.ksh`.

## v8.54: cold-start speed

The first run on a cold cache used to take ~3.65s while the C
compiler optimised the whole runtime to build a cached runtime
object. Now the first run compiles in ~0.33s (single translation
unit, unused runtime dead-stripped) and that runtime object is
warmed in a background process, so your next changed program is
fast too (~0.15s). Warm cache hits are ~17ms. `kshana doctor`
tells you whether the runtime cache is warm; `KSHANA_NO_WARM=1`
disables background warming and `KSHANA_WARM_SYNC=1` restores the
old synchronous build. Demo: `examples/v854.ksh`.

## v8.53: first-run experience

`kshana doctor [--json]` verifies the installation (version, C
compiler, curl, git, cache dir, packages, stdlib). `--help` lists
all commands with a first-run path, `kshana help <command>`
explains one, `kshana version` prints the version, and unknown
commands suggest the intended one. Stdlib imports
(`&"stdlib/kjson.ksh"`) now resolve through a search path —
relative to your file, then `$KSHANA_STDLIB`, exe-relative
`stdlib/` and `../share/kshana/stdlib` (where
`./install.sh --prefix ~/.local` installs them),
`~/.kshana/stdlib`, `~/.local/share/kshana/stdlib`, `./stdlib` —
so tutorial examples work from any directory, not just the repo
root. Demo: `examples/v853.ksh`.

## v8.56: release readiness

The release workflow (`ci/release.yml`) is audited locally before
its first GitHub run: `scripts/release_audit.py` simulates version
validation (dispatch input and tag path), the build flags, the
version/fib/stdlib smoke, zip packaging, a fresh extract and
checksum verification. Release zips carry `stdlib/` and `LICENSE`
beside the binary, so `&"stdlib/..."` imports work from an extracted
release with no repository checkout. The workflow refuses a version
that does not match the compiler `VERSION` or lacks
`docs/releases/<version>.md`. Demo: `examples/v856.ksh`.

## v8.57: UDP sockets and a DNS client in KSHANA

UDP datagrams are builtins now: `udpconnect(host,port)` for a
connected client socket, `udpbind(port)` for a server socket,
`udpsendb`/`udpsendto` to send one datagram, `udprecvb(fd,max,ms)`
to receive one with a timeout, `udpclose`/`udperr` to finish.
`stdlib/kdns.ksh` builds a DNS client on top in pure KSHANA:

```kshana
&"stdlib/kdns.ksh"
r:=kdresolve("1.1.1.1","example.com",kdtype("A"))
!r.ok,r.first()          # true 93.184.216.34 (with network)
r=kdquery("1.1.1.1",53,"example.com",kdtype("MX"),2000,2)
@a:r.answers{!a.value,a.pref}
```

Timeout and retry count are the caller's (`kdquery` arguments);
NXDOMAIN and malformed packets come back as `r.ok=false` with
`r.err` set, never as a thrown error. Demo: `examples/v857.ksh`
(offline packet parse).

## v8.58: EDNS0 and TCP fallback in kdns

`kdquery` now advertises EDNS0 (1232 bytes), so large TXT/SPF
answers fit over UDP; if the answer still comes back truncated
(TC bit), kdns retries over TCP automatically. `r.via_tcp` tells
you which transport answered and `r.edns_size` is the server's
advertised UDP size. Use `kdquery2(...,edns_size,tcp_fallback)`
for control, or `kdquerytcp` to skip UDP entirely:

```
&"stdlib/kdns.ksh"
r:=kdresolve("1.1.1.1","example.com",kdtype("TXT"))
!r.ok,r.first(),r.via_tcp,r.edns_size
```

## v8.65: faster strings, JSON and sort

No new syntax. `|sp(s,",")|`, `|jkeys(j)|` and friends now run
the call once (they ran twice before v8.65), JSON lookups skip
decoding keys that have no escapes, and `sort(a)` on int
arrays is a radix sort — extreme values near the int64 limits
also sort correctly now (the old comparator overflowed).
Demo: `examples/v865.ksh`.

## v8.64: MQTT with kmqtt, Redis pub/sub and cluster

`stdlib/kmqtt.ksh` is an MQTT 3.1.1 client in pure KSHANA.
Sessions are values, so rebind each step and check
`c.ok`/`c.err`:

```
&"stdlib/kmqtt.ksh"
c:=kmqttconnecttls("broker.example.com",8883,10000,"my-client",true)
c=kmqttsubscribe(c,"sensors/#",1)
c=kmqttnext(c,5000)
!c.ok,c.topic,c.payload
c=kmqttpublishqos(c,"alerts","done",1,false)
c=kmqttdisconnect(c)
```

`c.bytes:ai` is the exact payload (NUL-safe); `c.payload` is
a text view. QoS 1 publishes wait for PUBACK, QoS 1 incoming
messages are PUBACKed automatically, and a `kmqttnext`
timeout (`c.kind=="timeout"`) keeps the session usable for
the next poll. No QoS 2, no last-will, no MQTT 5; send
`kmqttping(c)` yourself within the keepalive window.

kredis pub/sub and cluster mode:

```
&"stdlib/kredis.ksh"
c:=kredisconnectcluster("127.0.0.1",7000,10000)
c=kredisauth(c,"secret")
c=kredisget(c,"key")        # MOVED/ASK retried once
s:=kredisconnect("127.0.0.1",6379,10000)
s=kredissubscribe(s,["news"])
s=kredisnext(s,5000)
!s.ok,s.kind,s.items,s.reply
```

Enable cluster mode before `kredisauth` so a redirect retry
can re-authenticate. Demo: `examples/v864.ksh` (offline
packet codec + redirect parse).

## v8.63: caching with kredis

`stdlib/kredis.ksh` is a Redis client in pure KSHANA.
Sessions are values, so rebind each step and check
`c.ok`/`c.err`:

```
&"stdlib/kredis.ksh"
c:=kredisconnecttls("redis.example.com",6380,10000,true)
c=kredisauth(c,"secret")
c=kredisset(c,"greeting","namaste")
c=kredisget(c,"greeting")
!c.ok,c.reply
c=kredispipeline(c,[["INCR","hits"],["GET","greeting"]])
!c.ok,c.items
c=kredisquit(c)
```

`c.bytes:ai` is the exact GET payload (NUL-safe); `c.reply`
is a text view and `c.isnull` marks a missing key. Hash and
list replies land in `c.items` (HGETALL flattened as
field/value pairs). Demo: `examples/v863.ksh` (offline RESP
encode/parse + `tlsrecvbt`).

## v8.62: transferring files with kftp

`stdlib/kftp.ksh` is an FTP client in pure KSHANA. Sessions
are values, so rebind each step and check `c.ok`/`c.err`:

```
&"stdlib/kftp.ksh"
c:=kftpconnecttls("ftp.example.com",990,10000,true)
c=kftplogin(c,"me@example.com","secret")
c=kftptypei(c)
c=kftpmlsd(c,"")
c=kftpretr(c,"hello.txt")
!c.ok,|c.entries|,|c.bytes|
c=kftpquit(c)
```

For explicit FTPS on port 21 use `kftpconnect` then
`kftpauthtls(c,true)` before login (AUTH TLS must be
advertised in FEAT; PBSZ/PROT P make the data channel TLS
too). Downloads land in `c.bytes:ai` exactly as sent;
`c.data` is a text view (NUL bytes cannot live in a string).
Uploads: `kftpstor(c,path,text)` or `kftpstorb(c,path,bytes)`.
Demo: `examples/v862.ksh` (offline PASV/EPSV + LIST/MLSD
parse).

## v8.61: reading mail with kpop3

`stdlib/kpop3.ksh` is a POP3 client in pure KSHANA. Sessions
are values, so rebind each step and check `c.ok`/`c.err`:

```
&"stdlib/kpop3.ksh"
c:=kpopconnecttls("pop.example.com",995,10000,true)
c=kpoplogin(c,"me@example.com","secret")
c=kpopstat(c)
c=kpopretr(c,1)
!c.ok,c.count,kpopheader(c.msgs[0].headers,"subject")
c=kpopquit(c)
```

For STARTTLS on port 110 use `kpopconnect` then
`kpopstarttls(c,true)` before login (the STLS capability must
be advertised). `kpopapop` authenticates with an md5 digest of
the greeting timestamp, so the password is never sent;
`kpopdele` marks a message and `kpopquit` commits the marks
(`kpopdisconnect` rolls them back). Demo: `examples/v861.ksh`
(offline greeting/dot-unstuff parse).

## v8.60: reading mail with kimap

`stdlib/kimap.ksh` is an IMAP client in pure KSHANA. Sessions
are values, so rebind each step and check `c.ok`/`c.err`:

```
&"stdlib/kimap.ksh"
c:=kimconnecttls("imap.example.com",993,10000,true)
c=kimlogin(c,"me@example.com","secret")
c=kimselect(c,"INBOX")
c=kimsearch(c,"UNSEEN")
c=kimfetch(c,"1","(UID FLAGS BODY[HEADER] BODY[TEXT])")
!c.ok,c.exists,c.ids,kimheader(c.msgs[0].headers,"subject")
c=kimlogout(c)
```

For STARTTLS on port 143 use `kimconnect` then
`kimstarttls(c,true)` before LOGIN. `kimstore` sets flags,
`kimexpunge` removes `\Deleted` messages, `kimappend` adds a
message. Demo: `examples/v860.ksh` (offline capability/search
parse).

## v8.59: sending mail with ksmtp

`stdlib/ksmtp.ksh` is an SMTP client in pure KSHANA. The
one-shot form covers plain, STARTTLS and implicit-TLS servers;
`ksmmsg` builds the message and header values are checked for
CR/LF injection:

```
&"stdlib/ksmtp.ksh"
msg:=ksmmsg("me@example.com","you@example.com","hi","hello there")
c:=ksmsend2("smtp.example.com",587,"myhost","me@example.com",
            ["you@example.com"],msg,10000,"starttls","me","secret")
!c.ok,c.accepted,c.rejected,c.err
```

Modes are `"plain"`, `"starttls"`, `"starttls-i"`, `"tls"` and
`"tls-i"` (`-i` skips certificate verification — dev servers
only). For step-by-step control use `ksmconnect`,
`ksmstarttls`, `ksmauthplain`/`ksmauthlogin`, `ksmmail`,
`ksmrcpt`, `ksmdata`, `ksmquit`; sessions are values, so rebind
each time (`c:=ksmmail(c,from)`) and check `c.ok`/`c.err`/
`c.code`. STARTTLS itself is the `tlsstart(fd,host)` builtin,
which upgrades a connected TCP socket to TLS. Demo:
`examples/v859.ksh` (offline reply parse + dot-stuffing).
