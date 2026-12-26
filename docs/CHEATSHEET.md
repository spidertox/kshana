# KSHANA Cheatsheet (one page)

Canonical syntax, v8.65.0 — for AI agents generating KSHANA. Start: [AGENT-QUICKSTART.md](AGENT-QUICKSTART.md).
Symbols in depth: [SYMBOLS.md](SYMBOLS.md) · Learn it: [TUTORIAL.md](TUTORIAL.md) ·
Full spec: `SPEC.md` in the repo (github.com/spidertox/kshana).

```kshana
$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}t:=0;@i:1..10{t+=fib(i)}!t
```

## CLI

```bash
kshana doctor [--json]               # check cc/curl/git/cache/stdlib install
kshana --help / help <command>       # all commands / one command
kshana version                       # Kshana 8.58.0
kshana run file.ksh [-- args...]     # compile + run (args() sees args after --)
kshana build file.ksh [-o name]      # native binary (needs cc/gcc/clang)
kshana check --canonical file.ksh    # static verifier, one spelling enforced
kshana check --json-errors file.ksh  # machine-readable error {code,line,col,hint,...}
kshana run --json file.ksh           # {"ok":true,"exit_code":0,"stdout":...}
kshana fmt file.ksh [-w]             # rewrite any alias form to canonical
kshana check --strict file.ksh       # warnings W201-W209 become errors
kshana fmt --fmt-expand f.ksh        # + .kshana-fmt.json {indent,expand,max_line,final_newline}
kshana check --strict-canonical f.ksh # + 'str', ++/--, ->, 1_000 rejected
kshana repl                          # stateful session, :q quit, :reset clear
kshana install user/repo@^1.2.0      # semver package -> ~/.kshana/packages/repo
kshana install                       # manifest deps + kshana.lock (--locked reproduces)
kshana list / update / remove repo   # versions shown; &"pkg:repo" imports it
kshana run --debug file.ksh          # line/function trace + error stack
kshana debug file.ksh                # interactive debugger: b/c/s/n/p/vars/bt/q
kshana run --break 12 --break fib f.ksh  # debugger with line/function breakpoints
kshana lsp                           # language server (stdio JSON-RPC)
kshana --fast run file.ksh           # inline/tail-call; trace approximate, fib35 73->24ms
kshana test [file|dir] [--json]      # *_test.ksh/test_*.ksh, $test_*() + assert
kshana prof file.ksh [--coverage]    # per-function calls+ms (stderr); coverage lines
kshana run --check-overflow f.ksh    # int overflow = catchable R113 (default wraps)
kshana run --release f.ksh           # --fast + unchecked indexing (OOB = UB)
```

## Types & literals

`i` int · `f` float · `s` string · `b` bool · `v` void ·
`ai af as ab` arrays · `aName` array of struct. Composite spelling is
recursive: `aai`/`aas`/`aaPoint` nested arrays, `mi`/`ms`/`mai`/`mPoint`
string-key maps, `ni`/`ns`/`nai`/`nPoint` int-key maps (`{1:"a"}` infers
`ns`; `@k:m` yields keys, `mkeys(m)` is `as`/`ai`), `ri`/`rs`/`rPoint`
Result, `aShape` array of interface, `ui` future-of-int
(`aui` = array of futures). Generic functions: `$id<T>(x:T):T{^x}`
(monomorphized per call-site type; type args inferred syntactically
from literals/annotated vars — annotate the argument if inference fails). Inference is automatic; annotate when needed: `x:f:=1.5`,
`a:ai:=[]`, `m:mi:={}` (empty array/map needs annotation or a later push). `true/false` print as `true/false`. Floats print `%.15g`.
Strings: `"..."`, escapes `\n \t \r \\ \" \' \0`, byte-indexed (ASCII ops).

## Control

```kshana
?cond{a}:{b}            # if/else        :?cond{} = else-if
~cond{}                 # while          !! break   ~~ continue
@i:1..10{}              # range inclusive, @i:1..10;2{} step, @i:10..1{} reverse
@x:arr{}                # for-each (array/map keys/string, snapshot at start)
?=x{1{!"one"}2,3{!"two-three"}:{!"other"}}   # match, literal patterns only
^expr                   # return         ^^code exit process
```

Conditions may be bool or numeric (0 = false). Loop variable keeps its last
value after the loop.

## Functions & scope

```kshana
$add(a,b){^a+b}                 # types inferred, recursion OK
$area(r:Rect):i{^r.w*r.h}       # annotated
c:=0;$inc(){*c;c+=1}            # *name = writable global (else assignment = local)
```

Fixed arity everywhere (incl. builtins, `E202`). Functions/structs/imports
are top-level only. No lambdas/closures — `map/flt/red` take a `$function`
name. Builtin names are reserved (`E205`): no variables named `up`, `pid`,
`ts`, `dir`, `in`, …

## Arrays & strings

```kshana
a:=[3,1,2];a<<4;a[0]:=9;!a,|a|,a[-1],pop(a)   # push/index/len/pop
b:=[10,20]+[30];!b[1:],b[:2],b==[10,20,30]     # concat/slice/equality
sort(a);rev(a)                                  # in-place, variable only
s:="hello";!s[0],s[1:3],sp("a,b",","),jn(["x","y"],"-")
```

Arrays are reference types (shared on assign/pass); index is bounds-checked
(negative = from end; out-of-bounds → JSON `R101` on stderr, exit 1);
slices clamp. `sort` = primitive arrays only.

## Nested arrays & maps

```kshana
a:=[[1,2],[3,4]];a[0][1]:=9;a<<[5];a[1]<<6;!a,|a|,a[0]   # aai, write-through chains
m:={"x":1};m["z"]:=3;m["x"]+=10;!m,|m|,m["x"]            # mi, insertion-order print
!mhas(m,"z"),mget(m,"no",42),mdel(m,"x"),mkeys(m)        # missing key m["no"] = R104
@k:m{!k,m[k]}                                            # keys, insertion order
h:={"a":[1,2]};h["a"]<<9;!h                             # mai; ami/mmi/aas/aaPoint too
!m+{"w":1},m=={"z":3}                                    # merge (right wins), == by key
```

Maps: string keys (`m<val>`) or int keys (`n<val>`: `n:={1:"a"}` infers
`ns`, `n[2]:="b"`, `mkeys(n):ai`), no slice, equality order-insensitive,
reference type like arrays. Empty map: `m:mi:={}` / `m:ni:={}`.

## Structs, modules, match

```kshana
%Point{x:i,y:i}                 # define (Capital, top level)
%Rect{origin:Point,tags:as}     # nested struct / array fields OK
p:=Point{3,4};!p,p.x           # Point{x=3, y=4}; value type, == fieldwise
p.x+=1;p.x++                    # field assignment
$Point.dist2():i{^self.x*self.x+self.y*self.y}  # method, implicit self
!p.dist2()                      # method call
%Dog{+Animal,breed:s}           # embedding: fields/methods promoted, Dog->Animal converts
%%Shape{area():i,name():s}      # interface = method set (%%Sized{+Shape,...} embeds)
%Rect:Shape{w:i,h:i}            # implements: verified at compile time, exact sig types
shapes:aShape:=[Rect{3,4}]      # concrete boxes into interface; nil call = R109
tasks:aTask:=[Task{"a",true}]   # array of structs
&"mod/util.ksh"                 # import, include-once, relative to file
```

## Builtins (all fixed-arity, names reserved)

| Group | Builtins |
|---|---|
| Math | `abs(x)` `min(a,b)` `max(a,b)` `sqrt(f)` `pow(f,f)` `floor(f)` `ceil(f)` · constants `pi tau eu` |
| Convert | `ti(x):i` `tf(x):f` `ts(x):s` |
| Array | `sort(a)` `rev(a)` in-place · `sum(a)` `pop(a)` `idx(a,v):i` (-1 if absent) |
| Higher-order | `map(a,f)` `flt(a,f)` `red(a,init,f)` — `f` is a `$function` name |
| String | `sp(s,sep):as` `jn(a,sep):s` `up lo tr` `has(s,sub):b` `pre suf` `rep(s,old,new)` |
| Input | `rd():s` line · `rdi():i` `rdf():f` next number · `eof():b` (stdin buffered whole) |
| File | `fr(path):s` `fw(path,s):b` `fa(path,s):b` `fx(path):b` `fe():s` last I/O error |
| Process | `args():as` `err(s)` stderr · `sys(cmd):i` stream · `sh(cmd):s` capture stdout · `shc(cmd):i` exit code · `pid():i` `cwd():s` `env(name):s` |
| Char | `ord(s[,i]):i` `chr(c):s` `alp dig aln spc (s):b` |
| JSON | `js(s):b` valid? · `jget(j,path):s` `jnum(j,path):f` `jarr(j,path):as` `jkeys(j[,path]):as` dotted path `"a.b.0.c"` · `jesc(s):s` `jobj(keys,vals):s` |
| HTTP | `hget(url):s` `hpost(url,body):s` JSON POST · `hcode(url):i` — via `curl`, 30s (headers/auth: `hgeth/hposth/hreq` below) |
| Time/rand | `now():i` `today():s` `date(fmt):s` strftime · `clock():f` monotonic · `seed(n)` `rnd():f` [0,1) `rndi(lo,hi):i` inclusive |
| Regex | `rxm(s,pat):b` `rxf(s,pat):s` first match · `rxr(s,pat,repl):s` `&` = whole match (POSIX ERE, no `\1`) |
| Paths | `ls(dir):as` `mkd(path):b` mkdir -p · `rm(path):b` file/empty dir · `cp mv (src,dst):b` `isd(path):b` `base dir ext (path):s` |
| Map | `mhas(m,k):b` `mdel(m,k):b` `mkeys(m):as/ai` `mget(m,k,default)` — k string for `m<val>`, int for `n<val>` |
| Threads | `spn(f,arg):i` `join(h):i` `nproc():i` `slp(ms)` — `$f(i):i` on pthreads |
| Locks | `lnew():i` `lock(h)` `unlock(h)` `ltry(h):b` — errorcheck mutex, misuse = R106 |
| Channels | int: `chnew(cap):i` (0=rendezvous) `chsend/chrecv/chsendt/chrecvt` (`[1,v]`/`[0,0]`) · string: `chnews/chsends/chrecvs/chsendts/chrecvts` (`["1",v]`/`["0",""]`) · `chclose(ch)` — closed = R107, wrong kind = R111 |
| Try/catch | `??{ }:{ }` statement · `thr(msg)` throw · `ex():s` caught message |
| Result | `ok(v)` `bad("msg")` (needs expected type) · `r.ok/.val/.err` · `r.orelse(d)` `r.map(f)` `r.then(f)` `r.must()` (R108) |
| Trace | `trace():s` last error stack `"main:1 > outer:3 > inner:1"` — always on, also in error JSON |
| Sockets | `tcplisten(port):i` (0=ephemeral) `tcpport(fd):i` `tcpaccept(srv):i` `tcpacceptt(srv,ms):i` `tcpconnect(host,port):i` `tcpsend(fd,s):i` `tcprecv(fd,max):s` `tcprecvt(fd,max,ms):s` `tlsrecvt(h,max,ms):s` (timeout: `""`+err=`"timeout"`) `tcprecvbt(fd,max,ms):ai`/`tlsrecvbt(h,max,ms):ai` (v8.58/v8.63 raw bytes + timeout: `[]`+err=`"timeout"`) `tcpclose(fd):b` `tcperr():s` — fd or -1, error-as-value; example `examples/webserver.ksh`. UDP (v8.57): `udpconnect(host,port):i` `udpbind(port):i` `udpsendb(fd,bytes:ai):i` `udpsendto(fd,host,port,bytes:ai):i` `udprecvb(fd,max,ms):ai` (timeout `[]`+`udperr()="timeout"`) `udpclose(fd):b` `udperr():s`; DNS client `stdlib/kdns.ksh` (`kdquery`/`kdresolve`, EDNS0 1232 + TCP fallback on TC, `kdquery2`/`kdquerytcp`); Redis client `stdlib/kredis.ksh` (v8.63: `kredisconnect`/`kredisconnecttls`/`kredisauth`/`kredisping`/`kredisset`/`kredisget`/`kredishset`/`kredishgetall`/`kredislpush`/`kredislrange`/`kredispipeline`/`krediscmd`, RESP codec `kredisencode`/`kredisparse`, sessions are values; v8.64 pub/sub `kredispublish`/`kredissubscribe`/`kredispsubscribe`/`kredisunsubscribe`/`kredisnext` soft timeout + cluster `kredisconnectcluster` MOVED/ASK one retry); MQTT client `stdlib/kmqtt.ksh` (v8.64: `kmqttconnect`/`kmqttconnecttls`/`kmqttconnectauth`/`kmqttpublish`/`kmqttpublishqos` QoS 0/1/`kmqttsubscribe`/`kmqttunsubscribe`/`kmqttnext` soft timeout/`kmqttping`/`kmqttdisconnect`, packet codec `kmqttbuildconnect`/`kmqttbuildpublish`/`kmqttparse`, sessions are values, no QoS 2); FTP client `stdlib/kftp.ksh` (v8.62: `kftpconnect`/`kftpauthtls`/`kftplogin`/`kftplist`/`kftpmlsd`/`kftpretr`/`kftpstor`/`kftpsize`/`kftpmdtm`, FEAT discovery, EPSV/PASV passive data, AUTH TLS + PBSZ/PROT P, implicit FTPS, sessions are values); POP3 client `stdlib/kpop3.ksh` (v8.61: `kpopconnect`/`kpopstarttls`/`kpoplogin`/`kpopapop`/`kpopstat`/`kpoplist`/`kpopuidl`/`kpopretr`/`kpoptop`/`kpopdele`, CAPA discovery, multiline dot-unstuffing, sessions are values); IMAP client `stdlib/kimap.ksh` (v8.60: `kimconnect`/`kimstarttls`/`kimlogin`/`kimselect`/`kimsearch`/`kimfetch`/`kimstore`/`kimexpunge`, tagged responses, literal parsing, sessions are values); SMTP client `stdlib/ksmtp.ksh` (v8.59: `ksmconnect`/`ksmstarttls`/`ksmauthplain`/`ksmauthlogin`/`ksmmail`/`ksmrcpt`/`ksmdata`/`ksmsend2`, sessions are values, dot-stuffing, accepted/rejected) |
| Futures | `fut(f,arg):ui` `await(f):i` (consumes) `awaitt(f,ms):ai` `[1,v]`/`[0,0]` `futdone(f):b` `futall(fs:aui):ai` `futrace(fs:aui):i` — over `spn` threads |
| String futures | `futs(f,arg):us` `awaits(f):s` (consumes) `awaitts(f,ms):as` `["1",v]`/`["0",""]` `futdone(f):b` (ui/us) `futsall(fs:aus):as` `futsrace(fs:aus):s` — parallel HTTP: `examples/async_http.ksh` |
| HTTP | `hget(url):s` `hpost(url,body):s` `hgeth/hposth(url[,body],headers:as):s` `hhead(url):s` `hreq(method,url,body,headers:as):s` — curl, `""`+`fe()` on error |
| HTTP/2 | `h2get(url):s` `h2post(url,body):s` JSON `h2req(method,url,body,headers:as):s` — curl `--http2`, STRICT: body only if HTTP/2 negotiated, else `""`+`fe()` naming real version · `h2ver(url):s` probe `"2"`/`"1.1"`/`"1.0"` · `h2last():s` last h2* version (thread-local) |
| TLS | `tlslisten(port,cert,key):i` `tlsaccept/tlsacceptt(srv[,ms]):i` `tlsconnect(host,port):i` (CA+hostname verify, default since v7) `tlsconnectv` alias `tlsconnecti(host,port):i` (explicit insecure) v8.44 ALPN: `tlslistenh2(port,cert,key):i` (h2>http/1.1) `tlsconnecth2(host,port):i` (verify) `tlsconnecth2i` (insecure) `tlsalpn(h):s` `tlsstart(fd,host):i`/`tlsstarti` (v8.59 STARTTLS upgrade of a connected TCP fd; verify/insecure, fd closed on failure) `tlssend(h,s):i` `tlsrecv(h,max):s` `tlsclose(h):b` `tlsport(h):i` `tlserr():s` — libssl via dlopen, -1+`tlserr()`; `examples/tls_echo.ksh` |
| SQLite | `sqlopen(path):i` (`":memory:"` ok) `sqlexec(db,sql):b` `sqlquery(db,sql):as` rows tab-joined `sqlexecp(db,sql,params:as):b` `sqlqueryp(db,sql,params:as):as` `?` param binding (injection-safe) `sqlclose(db):b` `sqlerr():s` — libsqlite3 via dlopen; pure-KSHANA KV: `stdlib/kkv.ksh` |
| Assert/test | `assert(cond):b` `assertm(cond,msg):b` — catchable R112; `kshana test` discovery |
| Generics | `$id<T>(x:T):T` return-context inference (`xs:as:=empty()`); method `$Point.pick<T>(v:T):T`; struct `%Box<T>{v:T}` + `$Box<T>.get():T`, `Box{42}`/`Box<s>`/`aBox<i>` |
| Sort/JSON handle | `sorted(a)` copy (ai/af/as/ab) `sortcmp(a,cmp)` in-place stable merge sort `$cmp(x,y):i` returns a; `jparse(json):i` handle `jgeth(h,path):s` `jfree(h):b` |
| UTF-8 | `ulen(s):i` codepoints (not bytes) `uat(s,i):s` `ucode(s,i):i` (-1 OOB) `uchr(cp):s` `uslice(s,lo,hi):s` `uvalid(s):b` — Hindi text counts correctly |
| Dry-run | `hush(b):b` suppress `!`/`out`/`err` + side-effect builtins no-op; returns previous (REPL replay uses it) |
| Crypto | `sha1(s):s` hex digest (legacy, websocket accept) · `sha256/md5` |
| CSPRNG | `csprng(n):ai` OS secure random bytes · `csprnghex(n):s` · `csprngb64(n):s` — n 1..1048576, getrandom/getentropy/`/dev/urandom`/BCryptGenRandom/WASI random_get, `[]`/`""`+`fe()` on failure, NO weak fallback; `hush(true)` suppresses. Secrets: `kpassnewsalt()` `kotpnewsecret()` `kjwtnewsecret()` |
| Raw bytes | `tcpsendb(fd,bytes:ai):i` `tcprecvb(fd,max):ai` `tcprecvbt(fd,max,ms):ai` (timeout `[]`+`tcperr()="timeout"`) `tlssendb/tlsrecvb` — 0-255 byte arrays, NUL-safe (websocket frames) |
| Compress | `zdef(bytes:ai):ai` `zinf(bytes:ai):ai` raw DEFLATE (dlopen libz, `[]`+`fe()` on error) · `zdefl(bytes,sync:b)` sync-flush · `zinfl(bytes,partial:b)` partial inflate (websocket permessage-deflate) |
| Memory | `memmark():i` arena mark · `memreset(mark):i` free chunks after mark, freed bytes/-1 (no live pointers from after the mark, no concurrent allocators) · `memstat():s` JSON stats; `KSHANA_MEM_REPORT=1` prints leak report JSON to stderr at exit · `memcheck():s` arena debug JSON; `KSHANA_MEM_DEBUG=1` = header magic + tail canary + registry, `memreset` poisons freed bytes 0xDD |
| Thread-local | `tlsset(key,value):b` `tlsget(key):s` — 32 string slots per thread, `""` if unset |

**Error-as-value:** file/JSON/HTTP/regex/path builtins never throw — failure
returns `""`/`0`/`false`/`[]` and `fe()` holds the message. Branch on it:
`?fr(p)==""&&fe()!=""{err(fe());^^1}`. HTTP 4xx/5xx still return the body
with `fe()==""` — check `hcode()` if status matters (second request).

## Stdlib modules in KSHANA (importable; kjson/kstr/kkv/kdate/kdec/kbig/kcsv/kxml/kconf/kweb/kws/korm/kprop/ksnap)

```kshana
&"stdlib/kjson.ksh"   # path relative to your file
&"stdlib/kstr.ksh"
n:=kjparse("{\"addr\":{\"city\":\"Patna\"}}")
!n.get("addr.city").str(),n.keys(),n.stringify(),kjvalid("{}")
!kslev("kitten","sitting"),ksslug("Hello World!"),kswords("ek do"),kswrap("lambi line hai",6)
```

`kjson`: mutable `KJson` tree (`kjparse/kjget/kjstr/kjnum/kjkeys/
kjstringify/kjesc`, constructors `kjint/kjstrv/kjarrv/kjobjv/…`,
methods `.get/.str/.num/.keys/.stringify/.isok`); kind -1 = error.
~13x slower than the C JSON builtins, numbers normalized (`2.50`→`2.5`).
`kstr`: `kslev ksslug kswords kswrap kscenter kstrunc ksrevwords`.
`kbig` (`stdlib/kbig.ksh`): bigint as decimal string —
`kbadd/kbsub/kbmul/kbneg/kbabs/kbcmp/kbpow(a,n)/kbfact(n)/kbvalid`
plus v7.1 `kbdiv/kbmod/kbdivmod` (truncated, C-style), `kbgcd`,
`kbpowmod`. v7.1 stdlib modules (all pure KSHANA):
`kdec` exact decimal/money (`kdadd/kdsub/kdmul/kddiv(a,b,scale)/
kdround/kdcmp/kdfmt/kdmoney(a,cur)` Indian grouping, half-up);
`kdate` date/time (`ktparse/ktformat(epoch,off)/ktparts/ktadd/
ktdiff/ktdiffdays/ktfmt`, fixed tz offset minutes, no DST);
`kcsv` (`kcsvparse/kcsvwrite/kcsvmaps`), `kxml` (`kxparse` -> `KXml`
tree, `kxfind/kxattr/kxtext/kxstringify`, v7.2 namespaces
`kxprefix/kxlname/kxns/kxfindlocal/kxfindallns`), `kconf`
(`ktoml/kyaml` subset -> flat dotted-key `ms`; v7.2 YAML
anchors/aliases/`<<` merge/flow/block scalars, TOML
`[[array-of-tables]]`/inline tables/multiline strings); `kweb` HTTP
router (`krget/krpost/krroute(pattern,handler)`, `:param`/`*`
patterns, `KHandler`/`KBefore`/`KAfter` interface middleware,
`krserve(port,maxreq)` keep-alive, `krservetls(port,cert,key,
maxreq)`, v7.3 thread pool `krservepool(port,maxconn,workers)`
(+`krservepoolfd/krservetlspool/krservetlspoolfd`; maxconn counts
connections, handlers run concurrently — thread-safe state is
yours), chunked request bodies decoded + `krchunked(code,ctype,
body)` chunked response, `Expect: 100-continue` answered,
`krhandle(...)` pure dispatch, `krtext/krjson/krresp`; v8.43 HTTP/2 server (h2c prior-knowledge) `krserveh2(port,maxconn)`/`krserveh2fd`/`krserveh2conn(cli,budget)`/`krserveh2pool(port,maxconn,workers)` on the same router — HPACK+Huffman decode, multiplexed streams, flow control, trailers, 100-continue; cleartext h2c); v8.44 HTTPS HTTP/2 `krservetlsh2(port,cert,key,maxconn)`/`krservetlsh2fd`/`krservetlsh2conn(cli,budget)`/`krservetlsh2pool(port,cert,key,maxconn,workers)` — ALPN dispatch h2 vs HTTP/1.1 on one TLS port, `kralpn()` in handlers; no push/Upgrade);
`kcron` cron expressions (`kcronparse` -> `Kcron`,
`kcronvalid`, `kcronnext(expr,epoch,off)` strictly-after at a
fixed offset, `kcronnextp/kcronnextn/kcronmatch/kcrondesc`;
5/6 fields, lists/ranges/steps, JAN-DEC/SUN-SAT, dow 7=Sunday,
@daily/@hourly/@weekly/@monthly/@yearly/@midnight, Vixie
dom/dow OR-vs-star-AND, leap/month-length exact, invalid =
`kcron: ...` throw, no @reboot/L/W/#);
`kjwt` JWT HS256 (`kjwtsign(payloadjson,secret)` /
`kjwtsignkid(payload,secret,kid)`, `kjwtverify(token,secret,now)`
/ `kjwtverifyl(...,leeway)` -> `Kjwt{ok,payload,header,err}`
error-as-value, payload handed out only when ok; pure-KSHANA
SHA-256+HMAC over byte arrays — builtin `sha256()` cannot do
HMAC, strings truncate at NUL; alg pinned to HS256
(none/RS256/lowercase/missing rejected), typ/crit checked,
constant-time signature compare, exp/nbf/iat must be numbers
and are checked against caller-supplied `now`; strict
base64url no padding; `kjwtpeek(token)` = UNVERIFIED decode
for kid routing only; HS256 only, no JWK/RS256);
`kotp` HOTP/TOTP (`kotphotp(secret,counter)` /
`kotphotpx(secret,counter,digits,algo)`, `kotptotp(secret,now)`
/ `kotptotpx(secret,now,period,digits,algo)`, digits 6/8, algo
SHA1/SHA256/SHA512; `kotpverify(secret,code,now)` window 1 /
`kotpverifyx(...,period,digits,algo,window)` never throws,
`kotpmatchtotp`/`kotpmatchhotp` return matched step/counter
or -1 for replay protection/resync; base32 secrets normalized
(lowercase/spaces/hyphens/optional padding),
`kotpb32dec/enc/valid`, `kotpurl`/`kotpurlhotp` otpauth://
provisioning URLs; pure-KSHANA SHA-1/SHA-512 + kjwt SHA-256
over byte arrays, caller-supplied `now`;
`kotpnewsecret()`/`kotpnewsecretx(n)` generate secrets via
the csprng builtin);
`kpass` password hashing (`kpasshash(password,saltbytes,iters)`
/ `kpasshashx(...,dklen)` -> PHC-style
`$pbkdf2-sha256$i=<iters>$<salt-b64>$<hash-b64>` standard
base64 no padding, canonical, iters cap 5000000 DoS guard;
`kpassverify(password,encoded)` constant-time, never throws;
`kpassparse` -> `Kpass{ok,iters,salt,hash,err}`,
`kpassneedsrehash(encoded,miniters)`, `kpassderive` raw
PBKDF2-HMAC-SHA256 (RFC 8018, kjwt SHA-256/HMAC byte
machinery + midstate/byte-XOR fast path ~0.12ms/iter);
`kpasscalibrate(sample,elapsedms,targetms)` caller-timed /
`kpassmeasure(targetms)` floor 1000;
`kpassnewsalt()`/`kpasshashnew(pw,iters)` fresh salt via
csprng builtin; OWASP 600k iters is
~a minute at pure-KSHANA speed, calibrate instead);
v8.51 perf: `out+=...; ^out` accumulators are linear builders
v8.65 string/JSON/sort performance: |expr|/len(expr) single evaluation (call operands ran twice before); JSON raw-key compare + no-escape decode fast path; sort(ai) radix, sort(af/as/ab) inline introsort, comparators never subtract (extreme ints correct); literal divisors emit C / % directly. v8.64 MQTT + Redis pub/sub/cluster: stdlib/kmqtt.ksh pure-KSHANA MQTT 3.1.1 client (CONNECT/CONNACK, PUBLISH QoS 0/1 + PUBACK, SUBSCRIBE/SUBACK, UNSUBSCRIBE, PINGREQ, DISCONNECT, TLS; no QoS 2/last-will/MQTT 5) + kredis pub/sub (kredispublish/kredissubscribe/kredisnext) and cluster MOVED/ASK one-retry (kredisconnectcluster). v8.63 Redis + tlsrecvbt: stdlib/kredis.ksh pure-KSHANA Redis client (RESP2 codec, AUTH/PING/SET/GET/DEL/EXPIRE/TTL/INCR/HSET/HGETALL/LPUSH/LRANGE, pipeline, TLS; no pub/sub/cluster — closed in v8.64) + tlsrecvbt(handle,max,ms):ai builtin both compilers (kftp data reads time out). v8.62 FTP: stdlib/kftp.ksh pure-KSHANA FTP client (multiline replies, FEAT, USER/PASS, EPSV/PASV, LIST/MLSD/NLST, binary RETR/STOR, DELE/RMD/MKD, SIZE/MDTM, AUTH TLS + PBSZ/PROT P via tlsstart, implicit FTPS; passive only, no REST/APPE). v8.61 POP3: stdlib/kpop3.ksh pure-KSHANA POP3 client (CAPA discovery, USER/PASS + APOP md5 digest, STAT/LIST/UIDL, RETR/TOP dot-unstuffing, DELE/RSET, STLS via tlsstart, implicit TLS; no AUTH/PIPELINING). v8.60 IMAP: stdlib/kimap.ksh pure-KSHANA IMAP client (tagged responses, literal FETCH headers/body, LOGIN/SELECT/SEARCH/STORE/EXPUNGE/APPEND, STARTTLS via tlsstart, implicit TLS; no IDLE/AUTHENTICATE). v8.59 SMTP: stdlib/ksmtp.ksh pure-KSHANA SMTP client (multiline EHLO, AUTH PLAIN/LOGIN, dot-stuffing, ksmsend2 plain/starttls/tls modes) + tlsstart(fd,host)/tlsstarti STARTTLS-upgrade builtins both compilers. v8.58 DNS EDNS0+TCP: kdns advertises EDNS0 1232 (kdbuild2/kdquery2/kdquerytcp, FORMERR retry without EDNS0, TC retries over TCP length-prefixed, r.via_tcp/r.edns_size, extended rcode) + tcprecvbt(fd,max,ms):ai builtin both compilers. v8.57 UDP + DNS: udpconnect/udpbind/udpsendb/udpsendto/udprecvb/udpclose/udperr builtins (both compilers, hush-aware) + stdlib/kdns.ksh pure-KSHANA DNS client (A/AAAA/CNAME/MX/TXT, compression pointers backwards-only, caller timeout/retry; no EDNS0/TCP fallback). v8.56 release readiness: release zip carries stdlib/ + LICENSE beside the binary (stdlib imports work extracted, no repo); workflow validates vX.Y.Z == compiler VERSION + notes file, version via env, least-privilege, --verify-tag/--target; scripts/release_audit.py simulates the workflow locally; install.sh --help/unknown-flag/relative---prefix fixed. v8.55 error ergonomics: one JSON object from --json-errors (errors[] always, expected/got filled, hint = canonical form incl. other-language aliases + field/method lists + import nearby files, cascade suppression, --strict error/errors); docs/AGENT-QUICKSTART.md one-page agent entry. v8.54 cold-start: first run ~0.33s (was ~3.65s) -- cold cache compiles single-TU and warms the runtime object in the background (`KSHANA_NO_WARM=1` opt-out, `KSHANA_WARM_SYNC=1` old synchronous build; doctor shows runtime-cache warm/cold); v8.53 first-run: `kshana doctor [--json]`, full `--help`/`help <command>`/`version`, unknown-command did-you-mean, stdlib search path (`&"stdlib/..."`: relative, `$KSHANA_STDLIB`, exe `stdlib/`+`../share/kshana/stdlib`, `~/.kshana/stdlib`, `~/.local/share/kshana/stdlib`, `./stdlib`); v8.52 security: package installs reject escaping symlinks (meta/index symlink writes blocked), manifest name/version/entry validated, strict semver, plaintext http/git sources warn, remote index cannot use local paths; router strict parsing (digits-only CL, exact chunked TE, token headers, 30s default kr_readtimeout), krstaticpath/krstaticfile contained static files.
(sealed on return, alias-safe) — write them naturally;
kcsv/kxml parse MB inputs linearly;
`khkdf` HKDF key derivation RFC 5869
(`khkdf(ikm,salt,info,n)` SHA-256 / `khkdfx(algo,...)` /
`khkdf512(...)` byte arrays, `khkdfextract(x)` PRK +
`khkdfexpand(x)` for info domain separation,
`khkdfstr`/`khkdfhex`/`khkdfhex512` text wrappers,
`khkdfhashlen`/`khkdfmaxlen`/`khkdfvalidalgo`; empty salt =
HashLen zeros, empty info ok, len 1..8160/16320, SHA1 not
offered, throws `khkdf: ...`; no entropy/work factor — ikm
must be strong, passwords via kpass);
`kmsgpack` MessagePack (`kmenc/kmdec` over byte arrays `ai` — strings cannot hold NUL; `KMsg` tree, kmnil/kmbool/kmint/kmfloat/kmfloat32/kmstr/kmbin/kmarr/kmmap/kmext, `kmget/kmkeys/kmhex/kmunhex/kmdeclen`; uint64 > int64 max and non-string map keys are error-as-value);
`korm` query builder + ORM-lite (`kqselect/kqwhere/kqorder/kqlimit/
kqrun` raw tab-joined rows, v8.40 `kqrunm` exact-value maps,
`kormtable/korminsert/kormfind/kormall/kormupdate/
kormdelete/kormcount`, v7.2 typed `kormtable2/kormtypes/kormgeti/
kormgetf/kormgetb`; values `?`-bound, identifiers validated +
double-quoted so keyword names work; tab/newline/CR/Hindi/empty
values round-trip exactly, NULL reads as `""`).
Packages: `kshana publish` + `kshana graph [--dot|--json]`, hosted
git registry (`docs/REGISTRY.md`).
Demo: `examples/v73.ksh`, servers: `examples/router.ksh`,
`examples/router_pool.ksh` (pool + chunked).
Details: `docs/RUNTIME-KSHANA.md`.

## Errors (stable codes, `--json-errors` for repair loops)

`E100` lex · `E101` indent · `E102` string · `E103` syntax · `E104`
non-canonical (hint = canonical spelling) · `E201` undefined (did-you-mean) ·
`E202` arg count · `E203` type · `E204` control flow · `E205` duplicate/
reserved · `E206` import cycle · `E900` backend · `E901` file ·
`R101` index out of bounds · `R102` out of memory · `R103` division by
zero · `R104` map key not found · `R105` invalid lock/channel handle ·
`R106` lock misuse · `R107` channel closed · `R108` Result `must()` ·
`R110` stack overflow (guard, no segfault) · `R111` channel kind mismatch ·
`R109` nil interface method call · `R199` `thr()`. Runtime errors are
catchable with `??{ }:{ }` and always carry a `"stack"` in JSON.
Warnings: `W201` unused var · `W202` unused function · `W203` missing return ·
`W204` unreachable · `W205` shadows global · `W206` duplicate match case ·
`W207` constant condition · `W208` self-assignment · `W209` no-op `+=0`/`*=1` · `W210` deprecated spelling (legacy Hinglish/`sach`/`jhooth`; `kshana migrate --write` auto-fix).

## Honest limitations (v8.65.0)

No classes/class inheritance (embedding + interfaces instead) or
lambdas. Sockets are TCP (POSIX + Winsock2 on Windows since v7.5,
compile-verified via zig, not yet run on real Windows), bool prints `true`/`false` (`sach`/`jhooth` input still accepted);
variables may shadow builtin names (call position stays builtin);
string `+=` is O(N) only for provably non-aliasing vars (others copy);
integer overflow wraps unless `--check-overflow`; `--release`
indexing is unchecked (OOB undefined). Futures carry int (`ui`) or
string (`us`) results, single-await;
generics infer type arguments syntactically + expected-type context
(annotate to help), uninstantiated templates are not type-checked,
bare `Box` without `<...>` is not a complete type. TLS/SQLite load
libssl/libsqlite3 at runtime via dlopen/LoadLibraryA (missing lib =
error-as-value; Windows needs the OpenSSL/SQLite DLLs present); `tlsconnect` verifies certs by default
(`tlsconnecti` is the explicit insecure opt-out); SQLite param
binding binds TEXT only (`?` placeholders), query rows are tab-joined
text. Multi-error reporting caps at 20 errors; parse/collect-phase
errors are still single, and the two compilers may report different
counts (first error identical). v7.1 stdlib limits: date/time is
fixed-offset only (no tz database/DST); TOML/YAML are subsets (no
YAML tags/complex keys/multi-doc, see `stdlib/kconf.ksh` header);
XML has no DTD validation (declared entities are not expanded) and
its parser is not reentrant; the router pool runs handlers
concurrently (shared handler state needs your locks), keep-alive
capped at 100 requests/connection; HTTP/2 server is h2c
h2c prior-knowledge since v8.43 (`krserveh2`) + https via ALPN
since v8.44 (`krservetlsh2`, opt-in `tlslistenh2`/`tlsconnecth2`;
plain TLS stays ALPN-free), no server push or h2c Upgrade,
`krstream` collected
before sending, no read timeout; HTTP/2 client `h2*` since v8.42
via curl `--http2`, needs curl built with nghttp2,
strict-negotiation errors otherwise); websocket (`stdlib/kws.ksh`, RFC 6455) is ws+wss with a thread pool
(v7.5; one pool per process, handler state thread-safety is yours),
subprotocol + permessage-deflate negotiation since v7.6
(needs libz at runtime), handler payloads are strings (binary
NUL truncates at handler); ORM tab/newline round-trip via hex
encoding (NULL reads as ""). Coverage is
statement-line, not branch; profiling is inclusive time (recursion
accumulates, `exit()` may omit main total). Interface signature match
is exact types; no conversion between different interfaces. Maps have
string or int keys (no other key types); channels carry ints or strings
(no struct channels — serialize); lock/channel handles are plain ints
(max 256 each),
and multi-lock ordering deadlock can still block (`ltry`/timed channel ops
are the escape hatch). Arena memory is freed at exit, or scoped
with `memmark`/`memreset` (whole chunks after the mark; array
backing buffers are malloc/realloc and are NOT reclaimed by reset;
reset with live pointers from after the mark is use-after-free —
the contract is yours, there is no GC). Core string ops are byte/ASCII;
`ulen/uat/ucode/uchr/uslice/uvalid` are the UTF-8 codepoint layer.
Integer overflow wraps; division by zero is structured `R103`.
`jget` re-validates the whole document per call; keys with a literal `.`
are unaddressable. PRNG is deterministic xorshift64*, not cryptographic.
Package manager has semver/lockfile/local registry index but no hosted
registry; the REPL replays the session under `hush(true)` per entry
(output/side-effect builtins suppressed, `seed(12345)` for deterministic
`rnd`), but reads (`fr`/`hget`), `now()` and a user `hush(false)` inside
the session can still diverge from a truly persistent process. Stack
trace lines are function definition lines; default builds do not
optimize tail calls (exact traces) — deep recursion ends in `R110`,
while `--fast` tail-calls in constant stack with approximate traces.
LSP positions are byte offsets; incremental sync, definition,
references and rename are workspace-wide (imports are not followed;
rename skips strings/comments and rejects builtin/keyword names).
File URIs are canonicalized RFC 3986-style in both servers
(percent-encoding, localhost authority, Windows drive colon);
remote/UNC authorities are unsupported. Debugger
commands share stdin with the program; `p` shows scalars fully,
arrays/maps as `<ai len=N>`, structs/interfaces/Results as `<Type>`.
macOS/Windows are untested (audit + guards only; see README matrix);
Windows regex runs KSHANA's own NFA engine (no backreferences;
POSIX regcomp elsewhere), MSVC unsupported. Nesting depth is capped
at 1000 (E105); int literals max 9223372036854775807, float literals
must be finite (E105); source must be UTF-8 without NUL (E100). HTTP
builtins speak http/https only. No sandbox: `sh`/`fr`/`fw` are
deliberate capabilities (docs/SECURITY.md).
