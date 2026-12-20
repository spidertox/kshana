# KSHANA self-hosting Stage 4: C code generator, written in KSHANA.
# Mirrors compiler.py CodeGen (generate/runtime/structs/helpers/
# gen_function/gen_main/gen_stmt/gen_expr/gen_builtin) line for line,
# so the emitted C is byte-identical to the Python compiler's output
# for the same analyzed AST (fixpoint requirement).
# Spliced after lexlib.ksh + astlib.ksh + analyze.ksh. Uses:
#   node pool nk/nv/naux/naux2/nl/nc + kidat/nkids (astlib)
#   typeof/vartype/fparamtype/structfields/structfieldtypes,
#   fnames/fnode/fret/gname/gtype/sname (analyze)
# Entry: gencode(root:i):s  -- poora C source, trailing newline ke saath.
# Runtime C template neeche verbatim embedded hai (header + includes +
# concat + _emit_runtime), sys/pid/cwd/env helpers samet.
cglines:as:=[]
cgscope:s:=""
cgtemp:i:=0
cglocals:as:=[]
cghelpk:as:=[]
cghelparr:as:=[]
cghelpfn:as:=[]
cghelpacc:as:=[]
cghelpname:as:=[]
cgorder:as:=[]
cgseen:as:=[]
cgtry:i:=0
cgloop:ai:=[]
cgfntry:b:=false
cgdebug:b:=false
cgfast:b:=false
cgprof:b:=false
cgcov:b:=false
cgchkof:b:=false
cgrel:b:=false
cgcovlines:ai:=[]
cgtrack:b:=false
cgret:s:="void"
cgcomp:as:=[]

$c_e(t:s){*cglines;cglines<<t}
$c_ei(t:s,ind:i){
pad:="";k:=0;~k<ind{pad+="    ";k+=1}
c_e(pad+t)
}
$c_hasin(arr:as,v:s):b{@x:arr{?x==v{^true}}^false}
$c_idxof(arr:as,v:s):i{
k:=0;~k<|arr|{?arr[k]==v{^k};k+=1}
^-1
}
$c_isstruct(t:s):b{^c_idxof(sname,t)>=0}
$c_isiface(t:s):b{^c_idxof(iname,t)>=0}
$c_validcomp(t:s):b{
?(|t|<2)||has(" a m n r u "," "+t[0]+" ")==false{^false}
rest:=t[1:]
?has(" i f s b "," "+rest+" "){^true}
?(c_isstruct(rest))||(c_isiface(rest)){^true}
^c_validcomp(rest)
}
$c_isarr(t:s):b{^(|t|>=1)&&(t[0]=="a")&&c_validcomp(t)}
$c_ismap(t:s):b{^(|t|>=1)&&has(" m n "," "+t[0]+" ")&&c_validcomp(t)}
$c_isimap(t:s):b{^(|t|>=1)&&(t[0]=="n")&&c_validcomp(t)}
$c_isresult(t:s):b{^(|t|>=1)&&(t[0]=="r")&&c_validcomp(t)}
$c_isfuture(t:s):b{^(t=="ui")||(t=="us")}
$c_iscomp(t:s):b{^(c_isarr(t))||(c_ismap(t))}
$c_elem(t:s):s{
?has(" ai mi ni ri ui "," "+t+" "){^"int"}?has(" af mf nf rf "," "+t+" "){^"float"}
?has(" as ms ns rs us "," "+t+" "){^"string"}?has(" ab mb nb rb "," "+t+" "){^"bool"}
?(c_iscomp(t))||(c_isresult(t))||(c_isfuture(t)){^t[1:]}
^"unknown"
}
$c_iface_impls(inamev:s):as{
outv:as:=[]
@n:sname{?a_satisfies(n,inamev){outv<<n}}
^outv
}
$c_arrcode(t:s):s{?t[0]=="n"{^"n_"+t[1:]}^t[1:]}
$c_ctype(t:s):s{
?c_isstruct(t){^"ks_"+t}
?c_isiface(t){^"ks_iface_"+t}
?c_isarr(t){^"kshana_arr_"+c_arrcode(t)+" *"}
?c_ismap(t){^"kshana_map_"+c_arrcode(t)+" *"}
?c_isresult(t){^"ks_res_"+c_arrcode(t)+" *"}
?t=="float"{^"double"}
?t=="string"{^"const char *"}
?t=="bool"{^"int"}
?t=="void"{^"void"}
^"long long"
}
$c_cdef(t:s):s{
?(c_isstruct(t))||(c_isiface(t)){^"{0}"}
?(c_iscomp(t))||(c_isresult(t)){^"NULL"}
?t=="float"{^"0.0"}
?t=="string"{^"\"\""}
?(t=="ui")||(t=="us"){^"-1"}
^"0"
}
$c_typecode(t:s):s{
?t=="int"{^"i"}?t=="float"{^"f"}?t=="string"{^"s"}?t=="bool"{^"b"}
?t=="void"{^"v"}
^t
}
$c_defaultexpr(t:s):s{
?c_isstruct(t){^"(ks_"+t+"){0}"}
?c_isiface(t){^"(ks_iface_"+t+"){0}"}
^c_cdef(t)
}
$c_printfn(t:s):s{
?c_isstruct(t){^"kshana_print_"+t}
?c_isiface(t){^"kshana_print_iface_"+t}
?c_isresult(t){^"kshana_print_res_"+c_arrcode(t)}
?c_ismap(t){^"kshana_print_map_"+c_arrcode(t)}
?has(" ai af as ab "," "+t+" "){^"kshana_print_"+c_arrcode(t)}
^"kshana_print_arr_"+c_arrcode(t)
}
$c_eqfn(t:s):s{
?c_isstruct(t){^"kshana_eq_"+t}
?c_isiface(t){^"kshana_eq_iface_"+t}
?c_isresult(t){^"kshana_eq_res_"+c_arrcode(t)}
?c_ismap(t){^"kshana_eq_map_"+c_arrcode(t)}
?has(" ai af as ab "," "+t+" "){^"kshana_eq_"+c_arrcode(t)}
^"kshana_eq_arr_"+c_arrcode(t)
}
$c_eqexpr(t:s,a:s,b:s):s{
?t=="string"{^"strcmp("+a+", "+b+") == 0"}
?(c_isstruct(t))||(c_isiface(t))||(c_iscomp(t))||(c_isresult(t)){^c_eqfn(t)+"("+a+", "+b+")"}
^a+" == "+b
}
$c_cast(t:s,code:s):s{
?(c_isstruct(t))||(c_isiface(t)){^code}
^"("+c_ctype(t)+")("+code+")"
}
$c_arrtype(elem:s):s{
?has(" int float string bool "," "+elem+" "){^"a"+c_typecode(elem)}
?(c_isstruct(elem))||(c_isiface(elem))||(c_iscomp(elem))||(c_isresult(elem))||(c_isfuture(elem)){^"a"+elem}
^""
}
$c_addcomp(t:s){
*cgcomp
?((c_iscomp(t))||(c_isresult(t)))&&(!c_hasin(cgcomp,t)){cgcomp<<t}
}
$c_walktypes(node:i,scope:s){
?(nk[node]=="Assign")&&(naux2[node]!=""){c_addcomp(naux2[node])}
c_addcomp(typeof(node,scope))
k:=0;~k<nkids(node){c_walktypes(kidat(node,k),scope);k+=1}
}
$c_collecttypes(root:i){
*cgcomp
cgcomp:=[]
k:=0;~k<|gtype|{c_addcomp(c_normt(gtype[k]));k+=1}
k:=0
~k<|fnames|{
c_addcomp(c_normret(fret[k],fnode[k]))
pc:=ti(naux2[fnode[k]])
j:=0;~j<pc{c_addcomp(c_normt(fparamtype(fnames[k],j)));j+=1}
k+=1
}
@n:sname{@ft:structfieldtypes(n){c_addcomp(ft)}}
ii:=0
~ii<|iname|{
k:=0
~k<a_imcount[ii]{
c_addcomp(a_imret[a_imstart[ii]+k])
pts:=a_imptypes[a_imstart[ii]+k]
?pts!=""{@x:sp(pts,","){c_addcomp(x)}}
k+=1
}
ii+=1
}
k:=0
~k<nkids(root){
stmt:=kidat(root,k);sc:="";?nk[stmt]=="FuncDef"{sc:=nv[stmt]}
c_walktypes(stmt,sc)
k+=1
}
changed:=true
~changed{
changed:=false
k:=0
~k<|cgcomp|{
e:=c_elem(cgcomp[k])
?((c_iscomp(e))||(c_isresult(e)))&&(!c_hasin(cgcomp,e)){cgcomp<<e;changed:=true}
k+=1
}
}
k:=1
~k<|cgcomp|{
cur:=cgcomp[k];j:=k-1
~j>=0&&((|cgcomp[j]|>|cur|)||((|cgcomp[j]|==|cur|)&&(cgcomp[j]>cur))){
cgcomp[j+1]:=cgcomp[j];j-=1
}
cgcomp[j+1]:=cur;k+=1
}
}
$c_normt(t:s):s{?(t=="")||(t=="unknown"){^"int"}^t}
$c_hex2(code:i):s{
hexd:="0123456789abcdef"
^hexd[code/16]+hexd[code%16]
}
$c_cesc(t:s):s{
r:=""
k:=0
~k<|t|{
ch:=t[k];code:=ord(t,k)
?ch=="\""{r+="\\\""}:?ch=="\\"{r+="\\\\"}:?ch=="\n"{r+="\\n"}:?ch=="\t"{r+="\\t"}:?ch=="\r"{r+="\\r"}:?code==0{r+="\\0"}:?code<32{r+="\\x"+c_hex2(code)}:{r+=ch}
k+=1
}
^r
}
$c_floatlit(v:s):s{
?has(v,".")||has(v,"e")||has(v,"E"){^v}
^v+".0"
}
$c_basetype(name:s):s{
t:=vartype(cgscope,name)
?(t=="")||(t=="unknown"){^"ai"}
^t
}
$c_hasvalret(node:i):b{
?(nk[node]=="Return")&&(nkids(node)>0){^true}
k:=0
~k<nkids(node){?c_hasvalret(kidat(node,k)){^true};k+=1}
^false
}
$c_normret(t:s,fnnode:i):s{
?(t=="")||(t=="unknown"){?c_hasvalret(fnnode){^"int"}^"void"}
^t
}
$c_isbuiltin(name:s):b{
^has(" abs min max sqrt pow floor ceil sort rev sum pop sp jn rd rdi rdf eof ti tf ts len push fr fw fa fx fe up lo tr has pre suf rep map flt red idx args err ord chr alp dig aln spc sys pid cwd env js jget jnum jarr jkeys jesc jobj hget hpost hcode now today date clock rnd rndi seed rxm rxf rxr sh shc ls mkd rm cp mv isd base dir ext sin cos tan asin acos atan atan2 log log10 exp sinh cosh tanh hypot sgn clamp padl padr rpt rvs cap ttl cnt fsz fmtm apth home tmpd exe slp hgeth hposth hhead sha256 md5 b64e b64d hex unhex uuid thr ex spn join nproc rln tty out mhas mdel mkeys mget lnew lock unlock ltry chnew chsend chrecv chsendt chrecvt chclose ok bad trace rdb chnews chsends chrecvs chsendts chrecvts hush tcplisten tcpaccept tcpacceptt tcpconnect tcpsend tcprecv tcpclose tcpport tcperr ulen uat ucode uchr uslice uvalid fut await awaitt futdone futall futrace futs awaits awaitts futsall futsrace assert assertm hreq tlslisten tlsaccept tlsacceptt tlsconnect tlsconnectv tlssend tlsrecv tlsclose tlsport tlserr sqlopen sqlexec sqlquery sqlclose sqlerr sorted sortcmp jparse jgeth jfree tlsconnecti sqlexecp sqlqueryp memmark memreset memstat tlsset tlsget sha1 memcheck tcpsendb tcprecvb tlssendb tlsrecvb "," "+name+" ")
}

# ---- runtime C template (verbatim, compiler.py generate+_emit_runtime) --
$c_runtime(){
c_e("/* Generated by Kshana compiler v7.5.0 - do not edit */")
c_e("#ifndef _WIN32")
c_e("#define _POSIX_C_SOURCE 200809L")
c_e("#define _XOPEN_SOURCE 700")
c_e("#define _DEFAULT_SOURCE 1")
c_e("#endif")
c_e("#ifdef __APPLE__")
c_e("#define _DARWIN_C_SOURCE 1")
c_e("#endif")
?cgfast{
c_e("#define KS_NOINLINE")
}:{
c_e("#if defined(__GNUC__) || defined(__clang__)")
c_e("#define KS_NOINLINE __attribute__((noinline))")
c_e("#else")
c_e("#define KS_NOINLINE")
c_e("#endif")
}
c_e("#include <stdio.h>")
c_e("#include <stdlib.h>")
c_e("#include <string.h>")
c_e("#include <math.h>")
c_e("#include <stdarg.h>")
c_e("#include <unistd.h>")
c_e("#ifndef _WIN32")
c_e("#include <sys/wait.h>")
c_e("#endif")
c_e("#include <time.h>")
c_e("#ifndef _WIN32")
c_e("#include <regex.h>")
c_e("#endif")
c_e("#include <dirent.h>")
c_e("#include <sys/stat.h>")
c_e("#include <errno.h>")
c_e("#include <limits.h>")
c_e("#include <setjmp.h>")
c_e("#include <pthread.h>")
c_e("#include <signal.h>")
c_e("#ifdef _WIN32")
c_e("#ifndef WIN32_LEAN_AND_MEAN")
c_e("#define WIN32_LEAN_AND_MEAN")
c_e("#endif")
c_e("#include <winsock2.h>")
c_e("#include <ws2tcpip.h>")
c_e("#include <windows.h>")
c_e("#pragma comment(lib, \"ws2_32.lib\")")
c_e("#else")
c_e("#include <sys/socket.h>")
c_e("#include <netinet/in.h>")
c_e("#include <arpa/inet.h>")
c_e("#include <netdb.h>")
c_e("#include <poll.h>")
c_e("#include <dlfcn.h>")
c_e("#endif")
c_e("")
c_e("static void kshana_rt_begin(void) { }")
c_e("static void *kshana_alloc(size_t n);")
c_e("static void *kshana_alloc_raw(size_t n);")
c_e("static void *kshana_realloc(void *old, size_t n);")
c_e("static int kshana_hush_flag = 0;")
c_e("static int kshana_sethush(long long on) { int prev = kshana_hush_flag; kshana_hush_flag = on ? 1 : 0; return prev; }")
c_e("static int kshana_printf(const char *fmt, ...) {")
c_e("    if (kshana_hush_flag) return 0;")
c_e("    va_list ap; va_start(ap, fmt);")
c_e("    int r = vprintf(fmt, ap); va_end(ap); return r;")
c_e("}")
c_e("#define printf kshana_printf")
c_e("static const char *kshana_concat(const char *a, const char *b) {")
c_e("    size_t la = strlen(a), lb = strlen(b);")
c_e("    char *r = (char *)kshana_alloc_raw(la + lb + 1);")
c_e("    memcpy(r, a, la); memcpy(r + la, b, lb + 1);")
c_e("    return r;")
c_e("}")
c_e("")
c_e("static char *kshana_rt_chunk = NULL; static size_t kshana_rt_chunk_left = 0;")
c_e("static void **kshana_rt_chunks = NULL; static size_t kshana_rt_nchunks = 0; static size_t kshana_rt_chunks_cap = 0;")
c_e("static pthread_mutex_t kshana_rt_alloc_mu = PTHREAD_MUTEX_INITIALIZER;")
c_e("static long long kshana_rt_allocs = 0;")
c_e("static long long kshana_rt_live_bytes = 0;")
c_e("static long long kshana_rt_peak_chunks = 0;")
c_e("static long long kshana_rt_resets = 0;")
c_e("static long long kshana_rt_freed_bytes = 0;")
c_e("static size_t *kshana_rt_chunk_sizes = NULL;")
c_e("/* Arena debug (v7.4): KSHANA_MEM_DEBUG=1 enables per-allocation")
c_e("   header magic + tail canary + registry, and memreset() poisons")
c_e("   freed arena bytes with 0xDD so use-after-reset reads garbage")
c_e("   instead of stale data. memcheck() verifies live canaries.")
c_e("   Off by default: zero registry/canary cost in production. */")
c_e("static int kshana_mem_debug = -1;")
c_e("static long long kshana_mem_poisoned_bytes = 0;")
c_e("static long long kshana_mem_poisoned_allocs = 0;")
c_e("typedef struct { char *ptr; size_t n; } kshana_memreg;")
c_e("static kshana_memreg *kshana_memregs = NULL;")
c_e("static size_t kshana_memregs_n = 0; static size_t kshana_memregs_cap = 0;")
c_e("static int kshana_memdbg(void) {")
c_ei("if (kshana_mem_debug < 0) { const char *v = getenv(\"KSHANA_MEM_DEBUG\"); kshana_mem_debug = (v && v[0] && v[0] != '0') ? 1 : 0; }",1)
c_ei("return kshana_mem_debug;",1)
c_e("}")
c_e("static void kshana_oom(void) {")
c_e("    fprintf(stderr, \"{\\\"ok\\\":false,\\\"error\\\":{\\\"code\\\":\\\"R102\\\",\\\"message\\\":\\\"out of memory\\\"}}\\n\");")
c_e("    exit(1);")
c_e("}")
c_e("static void *kshana_alloc2(size_t n, int zero) {")
c_e("    if (n > (size_t)-1 / 2) kshana_oom();")
c_e("    pthread_mutex_lock(&kshana_rt_alloc_mu);")
c_e("    size_t need = ((n ? n : 1) + 31) & ~(size_t)15; if (kshana_memdbg()) need += 16;")
c_e("    kshana_rt_allocs++; kshana_rt_live_bytes += (long long)need;")
c_e("    if (need > kshana_rt_chunk_left) {")
c_e("        size_t cs = need > 1048576 ? need : 1048576;")
c_e("        kshana_rt_chunk = (char *)malloc(cs); if (!kshana_rt_chunk) kshana_oom();")
c_e("        if (kshana_rt_nchunks == kshana_rt_chunks_cap) { kshana_rt_chunks_cap = kshana_rt_chunks_cap ? kshana_rt_chunks_cap * 2 : 64; kshana_rt_chunks = (void **)realloc(kshana_rt_chunks, sizeof(void *) * kshana_rt_chunks_cap); if (!kshana_rt_chunks) kshana_oom(); }")
c_e("        kshana_rt_chunks[kshana_rt_nchunks] = kshana_rt_chunk; kshana_rt_chunk_sizes = (size_t *)realloc(kshana_rt_chunk_sizes, sizeof(size_t) * kshana_rt_chunks_cap); if (!kshana_rt_chunk_sizes) kshana_oom(); kshana_rt_chunk_sizes[kshana_rt_nchunks++] = cs; kshana_rt_chunk_left = cs;")
c_e("        if ((long long)kshana_rt_nchunks > kshana_rt_peak_chunks) kshana_rt_peak_chunks = (long long)kshana_rt_nchunks;")
c_e("    }")
c_e("    char *raw = kshana_rt_chunk; kshana_rt_chunk += need; kshana_rt_chunk_left -= need;")
c_ei("*(size_t *)raw = n; if (zero) memset(raw + 16, 0, n);",1)
c_ei("if (kshana_mem_debug == 1) {",1)
c_ei("unsigned long long magic = 0x4B5348414E414D47ULL;",2)
c_ei("memcpy(raw + 8, &magic, 8);",2)
c_ei("unsigned long long canary = magic ^ (unsigned long long)n;",2)
c_ei("memcpy(raw + 16 + n, &canary, 8);",2)
c_ei("if (kshana_memregs_n == kshana_memregs_cap) { kshana_memregs_cap = kshana_memregs_cap ? kshana_memregs_cap * 2 : 1024; kshana_memregs = (kshana_memreg *)realloc(kshana_memregs, sizeof(kshana_memreg) * kshana_memregs_cap); if (!kshana_memregs) kshana_oom(); }",2)
c_ei("kshana_memregs[kshana_memregs_n].ptr = raw + 16; kshana_memregs[kshana_memregs_n].n = n; kshana_memregs_n++;",2)
c_ei("}",1)
c_e("    pthread_mutex_unlock(&kshana_rt_alloc_mu); return raw + 16;")
c_e("}")
c_e("static void *kshana_realloc(void *old, size_t n) {")
c_e("    if (!old) return kshana_alloc(n);")
c_e("    size_t oldn = *(size_t *)((char *)old - 16);")
c_e("    void *ptr = kshana_alloc_raw(n);")
c_e("    memcpy(ptr, old, oldn < n ? oldn : n); return ptr;")
c_e("}")
c_e("/* Array backing buffers: first growth mallocs, later growths realloc")
c_e("   (freeing the old buffer) instead of leaking arena copies (v6.9). */")
c_e("static void *kshana_grow(void *data, int *owned, size_t elem, long long len, long long cap) {")
c_e("    if (*owned) {")
c_e("        void *nd = realloc(data, elem * (size_t)cap);")
c_e("        if (!nd) kshana_oom();")
c_e("        return nd;")
c_e("    }")
c_e("    void *nd = malloc(elem * (size_t)cap);")
c_e("    if (!nd) kshana_oom();")
c_e("    if (data && len > 0) memcpy(nd, data, elem * (size_t)len);")
c_e("    *owned = 1;")
c_e("    return nd;")
c_e("}")
c_e("static void *kshana_alloc(size_t n) { return kshana_alloc2(n, 1); }")
c_e("static void *kshana_alloc_raw(size_t n) { return kshana_alloc2(n, 0); }")
c_e("static void kshana_arena_free(void) {")
c_e("    for (size_t k = 0; k < kshana_rt_nchunks; k++) free(kshana_rt_chunks[k]);")
c_e("    free(kshana_rt_chunks); kshana_rt_chunks = NULL; kshana_rt_nchunks = 0; kshana_rt_chunk = NULL; kshana_rt_chunk_left = 0;")
c_e("}")
c_e("/* Arena scoped reset + stats (v7.3): memmark()/memreset() roll the")
c_e("   arena back to a mark, freeing whole chunks allocated after it.")
c_e("   Caller contract: no live arena pointer from after the mark may be")
c_e("   used after reset, and no other thread may allocate or hold arena")
c_e("   pointers across the reset. Array backing buffers (malloc/realloc)")
c_e("   are not arena memory and are not reclaimed by reset. */")
c_e("typedef struct { int used; long long seq; size_t nchunks; char *chunk; size_t left; long long live; } kshana_mark;")
c_e("static kshana_mark kshana_marks[64];")
c_e("static long long kshana_mark_seq = 0;")
c_e("static long long kshana_memmark(void) {")
c_e("    pthread_mutex_lock(&kshana_rt_alloc_mu);")
c_e("    long long h = -1;")
c_e("    for (int k = 0; k < 64; k++) if (!kshana_marks[k].used) {")
c_e("        kshana_marks[k].used = 1; kshana_marks[k].seq = ++kshana_mark_seq;")
c_e("        kshana_marks[k].nchunks = kshana_rt_nchunks;")
c_e("        kshana_marks[k].chunk = kshana_rt_chunk;")
c_e("        kshana_marks[k].left = kshana_rt_chunk_left;")
c_e("        kshana_marks[k].live = kshana_rt_live_bytes;")
c_e("        h = k + 1; break;")
c_e("    }")
c_e("    pthread_mutex_unlock(&kshana_rt_alloc_mu);")
c_e("    return h;")
c_e("}")
c_e("static long long kshana_memreset(long long h) {")
c_e("    if (kshana_hush_flag) return 0;")
c_e("    if (h < 1 || h > 64) return -1;")
c_e("    pthread_mutex_lock(&kshana_rt_alloc_mu);")
c_e("    kshana_mark *m = &kshana_marks[h - 1];")
c_e("    if (!m->used) { pthread_mutex_unlock(&kshana_rt_alloc_mu); return -1; }")
c_e("    long long freed = kshana_rt_live_bytes - m->live;")
c_e("    if (freed < 0) freed = 0;")
c_e("    if (kshana_mem_debug == 1) {")
c_e("        /* poison [mark, chunk-end) of the mark chunk + whole later chunks */")
c_e("        if (m->chunk) { memset(m->chunk, 0xDD, m->left); kshana_mem_poisoned_bytes += (long long)m->left; }")
c_e("        for (size_t k = m->nchunks; k < kshana_rt_nchunks; k++) {")
c_e("            /* the mark chunk itself is chunks[m->nchunks-1] when nchunks>0 and")
c_e("               m->chunk points inside it; later chunks start at m->nchunks,")
c_e("               except when the mark was taken before any chunk existed. */")
c_e("            memset(kshana_rt_chunks[k], 0xDD, kshana_rt_chunk_sizes[k]);")
c_e("            kshana_mem_poisoned_bytes += (long long)kshana_rt_chunk_sizes[k];")
c_e("        }")
c_e("        for (size_t k = 0; k < kshana_memregs_n; k++) {")
c_e("            char *p = kshana_memregs[k].ptr;")
c_e("            if (!p) continue;")
c_e("            int dead = 0;")
c_e("            if (m->chunk && p - 16 >= m->chunk && p - 16 < m->chunk + (long long)m->left) dead = 1;")
c_e("            for (size_t c = m->nchunks; c < kshana_rt_nchunks && !dead; c++)")
c_e("                if (p - 16 >= (char *)kshana_rt_chunks[c] && p - 16 < (char *)kshana_rt_chunks[c] + (long long)kshana_rt_chunk_sizes[c]) dead = 1;")
c_e("            if (dead) { kshana_memregs[k].ptr = NULL; kshana_mem_poisoned_allocs++; }")
c_e("        }")
c_e("    }")
c_e("    for (size_t k = m->nchunks; k < kshana_rt_nchunks; k++) free(kshana_rt_chunks[k]);")
c_e("    kshana_rt_nchunks = m->nchunks;")
c_e("    kshana_rt_chunk = m->chunk;")
c_e("    kshana_rt_chunk_left = m->left;")
c_e("    kshana_rt_live_bytes = m->live;")
c_e("    kshana_rt_resets++;")
c_e("    kshana_rt_freed_bytes += freed;")
c_e("    for (int k = 0; k < 64; k++)")
c_e("        if (kshana_marks[k].used && kshana_marks[k].seq >= m->seq) kshana_marks[k].used = 0;")
c_e("    pthread_mutex_unlock(&kshana_rt_alloc_mu);")
c_e("    return freed;")
c_e("}")
c_e("static const char *kshana_memstat(void) {")
c_e("    pthread_mutex_lock(&kshana_rt_alloc_mu);")
c_e("    long long allocs = kshana_rt_allocs, live = kshana_rt_live_bytes;")
c_e("    long long chunks = (long long)kshana_rt_nchunks, peak = kshana_rt_peak_chunks;")
c_e("    long long resets = kshana_rt_resets, freed = kshana_rt_freed_bytes;")
c_e("    pthread_mutex_unlock(&kshana_rt_alloc_mu);")
c_e("    char *r = (char *)kshana_alloc_raw(256);")
c_e("    snprintf(r, 256, \"{\\\"allocs\\\":%lld,\\\"live_bytes\\\":%lld,\\\"chunks\\\":%lld,\\\"peak_chunks\\\":%lld,\\\"resets\\\":%lld,\\\"freed_bytes\\\":%lld}\", allocs, live, chunks, peak, resets, freed);")
c_e("    return r;")
c_e("}")
c_e("static const char *kshana_memcheck(void) {")
c_e("    long long checked = 0, violations = 0, registered = 0;")
c_e("    int dbg = kshana_memdbg();")
c_e("    pthread_mutex_lock(&kshana_rt_alloc_mu);")
c_e("    registered = (long long)kshana_memregs_n;")
c_e("    if (dbg) {")
c_e("        for (size_t k = 0; k < kshana_memregs_n; k++) {")
c_e("            char *p = kshana_memregs[k].ptr;")
c_e("            if (!p) continue;")
c_e("            checked++;")
c_e("            unsigned long long magic = 0, canary = 0;")
c_e("            memcpy(&magic, p - 8, 8);")
c_e("            memcpy(&canary, p + kshana_memregs[k].n, 8);")
c_e("            if (magic != 0x4B5348414E414D47ULL) violations++;")
c_e("            else if (canary != (magic ^ (unsigned long long)kshana_memregs[k].n)) violations++;")
c_e("            else if (*(size_t *)(p - 16) != kshana_memregs[k].n) violations++;")
c_e("        }")
c_e("    }")
c_e("    long long pb = kshana_mem_poisoned_bytes, pa = kshana_mem_poisoned_allocs;")
c_e("    pthread_mutex_unlock(&kshana_rt_alloc_mu);")
c_e("    char *r = (char *)kshana_alloc_raw(256);")
c_e("    snprintf(r, 256, \"{\\\"debug\\\":%d,\\\"checked\\\":%lld,\\\"violations\\\":%lld,\\\"poisoned_bytes\\\":%lld,\\\"poisoned_allocs\\\":%lld,\\\"registered\\\":%lld}\", dbg, checked, violations, pb, pa, registered);")
c_e("    return r;")
c_e("}")
c_e("static void kshana_mem_report(void) {")
c_e("    fprintf(stderr, \"{\\\"kshana_mem\\\":%s}\\n\", kshana_memstat());")
c_e("}")
c_e("/* Thread-local string slots (v7.3): tlsset/tlsget, 32 keys per thread.")
c_e("   Values are stored by pointer (arena strings live until reset/exit). */")
c_e("static _Thread_local const char *kshana_tls_keys[32];")
c_e("static _Thread_local const char *kshana_tls_vals[32];")
c_e("static int kshana_tlsset(const char *key, const char *val) {")
c_e("    int slot = -1;")
c_e("    for (int k = 0; k < 32; k++) {")
c_e("        if (kshana_tls_keys[k] && strcmp(kshana_tls_keys[k], key) == 0) { slot = k; break; }")
c_e("        if (!kshana_tls_keys[k] && slot < 0) slot = k;")
c_e("    }")
c_e("    if (slot < 0) return 0;")
c_e("    kshana_tls_keys[slot] = key; kshana_tls_vals[slot] = val;")
c_e("    return 1;")
c_e("}")
c_e("static const char *kshana_tlsget(const char *key) {")
c_e("    for (int k = 0; k < 32; k++)")
c_e("        if (kshana_tls_keys[k] && strcmp(kshana_tls_keys[k], key) == 0)")
c_e("            return kshana_tls_vals[k] ? kshana_tls_vals[k] : \"\";")
c_e("    return \"\";")
c_e("}")
c_e("static void kshana_rt_error(const char *code, const char *msg, int line);")
c_e("static void kshana_oob(long long idx, long long len, int line) {")
c_ei("static char buf[160];",1)
c_ei("snprintf(buf, sizeof(buf), \"index %lld out of bounds (length %lld)\", idx, len);",1)
c_ei("kshana_rt_error(\"R101\", buf, line);",1)
c_e("}")
c_e("static int kshana_rt_unchecked = 0;")
c_e("static inline long long kshana_norm(long long idx, long long len, int line) {")
c_e("    long long j = idx < 0 ? idx + len : idx;")
c_e("    if (!kshana_rt_unchecked && (unsigned long long)j >= (unsigned long long)len) kshana_oob(idx, len, line);")
c_e("    return j;")
c_e("}")
c_e("static void kshana_slice_bounds(long long len, long long lo, int has_lo, long long hi, int has_hi, long long *out_lo, long long *out_hi) {")
c_e("    long long a = has_lo ? (lo < 0 ? lo + len : lo) : 0;")
c_e("    long long b = has_hi ? (hi < 0 ? hi + len : hi) : len;")
c_e("    if (a < 0) a = 0; if (a > len) a = len;")
c_e("    if (b < a) b = a; if (b > len) b = len;")
c_e("    *out_lo = a; *out_hi = b;")
c_e("}")
c_e("")
c_e("typedef struct kshana_arr_i { long long len; long long cap; int owned; long long *data; } kshana_arr_i;")
c_e("static kshana_arr_i *kshana_arr_i_new(void) {")
c_e("    kshana_arr_i *a = (kshana_arr_i *)kshana_alloc(sizeof(kshana_arr_i));")
c_e("    a->len = 0; a->cap = 0; a->data = NULL; return a;")
c_e("}")
c_e("static kshana_arr_i *kshana_push_i(kshana_arr_i *a, long long v) {")
c_e("    if (!a) a = kshana_arr_i_new();")
c_e("    if (a->len == a->cap) { a->cap = a->cap ? a->cap * 2 : 8;")
c_e("        a->data = (long long *)kshana_grow(a->data, &a->owned, sizeof(long long), a->len, a->cap); }")
c_e("    a->data[a->len++] = v; return a;")
c_e("}")
c_e("static kshana_arr_i *kshana_arr_i_of(int n, ...) {")
c_e("    kshana_arr_i *a = kshana_arr_i_new(); va_list ap; va_start(ap, n);")
c_e("    for (int k = 0; k < n; k++) kshana_push_i(a, va_arg(ap, long long));")
c_e("    va_end(ap); return a;")
c_e("}")
c_e("static long long kshana_get_i(kshana_arr_i *a, long long idx, int line) {")
c_e("    long long len = a ? a->len : 0;")
c_e("    return a->data[kshana_norm(idx, len, line)];")
c_e("}")
c_e("static void kshana_set_i(kshana_arr_i *a, long long idx, long long v, int line) {")
c_e("    long long len = a ? a->len : 0;")
c_e("    a->data[kshana_norm(idx, len, line)] = v;")
c_e("}")
c_e("static long long kshana_pop_i(kshana_arr_i *a, int line) {")
c_e("    if (!a || a->len == 0) kshana_oob(-1, 0, line);")
c_e("    return a->data[--a->len];")
c_e("}")
c_e("static kshana_arr_i *kshana_slice_i(kshana_arr_i *a, long long lo, int has_lo, long long hi, int has_hi) {")
c_e("    kshana_arr_i *r = kshana_arr_i_new(); long long len = a ? a->len : 0;")
c_e("    long long x, y; kshana_slice_bounds(len, lo, has_lo, hi, has_hi, &x, &y);")
c_e("    for (long long k = x; k < y; k++) kshana_push_i(r, a->data[k]);")
c_e("    return r;")
c_e("}")
c_e("static kshana_arr_i *kshana_cat_i(kshana_arr_i *a, kshana_arr_i *b) {")
c_e("    kshana_arr_i *r = kshana_arr_i_new();")
c_e("    if (a) for (long long k = 0; k < a->len; k++) kshana_push_i(r, a->data[k]);")
c_e("    if (b) for (long long k = 0; k < b->len; k++) kshana_push_i(r, b->data[k]);")
c_e("    return r;")
c_e("}")
c_e("static int kshana_eq_i(kshana_arr_i *a, kshana_arr_i *b) {")
c_e("    long long la = a ? a->len : 0, lb = b ? b->len : 0;")
c_e("    if (la != lb) return 0;")
c_e("    for (long long k = 0; k < la; k++) if (a->data[k] != b->data[k]) return 0;")
c_e("    return 1;")
c_e("}")
c_e("static int kshana_cmp_i(const void *x, const void *y) { long long d = *(const long long *)x - *(const long long *)y; return (d > 0) - (d < 0); }")
c_e("static void kshana_sort_i(kshana_arr_i *a) {")
c_e("    if (a && a->len > 1) qsort(a->data, (size_t)a->len, sizeof(long long), kshana_cmp_i);")
c_e("}")
c_e("static void kshana_rev_i(kshana_arr_i *a) {")
c_e("    if (!a) return;")
c_e("    for (long long k = 0; k < a->len / 2; k++) { long long t = a->data[k];")
c_e("        a->data[k] = a->data[a->len - 1 - k]; a->data[a->len - 1 - k] = t; }")
c_e("}")
c_e("static void kshana_print_i(kshana_arr_i *a) {")
c_e("    printf(\"[\");")
c_e("    if (a) for (long long k = 0; k < a->len; k++) {")
c_e("        printf(\"%s%lld\", k ? \", \" : \"\", a->data[k]);")
c_e("    }")
c_e("    printf(\"]\");")
c_e("}")
c_e("static long long kshana_sum_i(kshana_arr_i *a) {")
c_e("    long long t = 0;")
c_e("    if (a) for (long long k = 0; k < a->len; k++) t += a->data[k];")
c_e("    return t;")
c_e("}")
c_e("")
c_e("typedef struct kshana_arr_f { long long len; long long cap; int owned; double *data; } kshana_arr_f;")
c_e("static kshana_arr_f *kshana_arr_f_new(void) {")
c_e("    kshana_arr_f *a = (kshana_arr_f *)kshana_alloc(sizeof(kshana_arr_f));")
c_e("    a->len = 0; a->cap = 0; a->data = NULL; return a;")
c_e("}")
c_e("static kshana_arr_f *kshana_push_f(kshana_arr_f *a, double v) {")
c_e("    if (!a) a = kshana_arr_f_new();")
c_e("    if (a->len == a->cap) { a->cap = a->cap ? a->cap * 2 : 8;")
c_e("        a->data = (double *)kshana_grow(a->data, &a->owned, sizeof(double), a->len, a->cap); }")
c_e("    a->data[a->len++] = v; return a;")
c_e("}")
c_e("static kshana_arr_f *kshana_arr_f_of(int n, ...) {")
c_e("    kshana_arr_f *a = kshana_arr_f_new(); va_list ap; va_start(ap, n);")
c_e("    for (int k = 0; k < n; k++) kshana_push_f(a, va_arg(ap, double));")
c_e("    va_end(ap); return a;")
c_e("}")
c_e("static double kshana_get_f(kshana_arr_f *a, long long idx, int line) {")
c_e("    long long len = a ? a->len : 0;")
c_e("    return a->data[kshana_norm(idx, len, line)];")
c_e("}")
c_e("static void kshana_set_f(kshana_arr_f *a, long long idx, double v, int line) {")
c_e("    long long len = a ? a->len : 0;")
c_e("    a->data[kshana_norm(idx, len, line)] = v;")
c_e("}")
c_e("static double kshana_pop_f(kshana_arr_f *a, int line) {")
c_e("    if (!a || a->len == 0) kshana_oob(-1, 0, line);")
c_e("    return a->data[--a->len];")
c_e("}")
c_e("static kshana_arr_f *kshana_slice_f(kshana_arr_f *a, long long lo, int has_lo, long long hi, int has_hi) {")
c_e("    kshana_arr_f *r = kshana_arr_f_new(); long long len = a ? a->len : 0;")
c_e("    long long x, y; kshana_slice_bounds(len, lo, has_lo, hi, has_hi, &x, &y);")
c_e("    for (long long k = x; k < y; k++) kshana_push_f(r, a->data[k]);")
c_e("    return r;")
c_e("}")
c_e("static kshana_arr_f *kshana_cat_f(kshana_arr_f *a, kshana_arr_f *b) {")
c_e("    kshana_arr_f *r = kshana_arr_f_new();")
c_e("    if (a) for (long long k = 0; k < a->len; k++) kshana_push_f(r, a->data[k]);")
c_e("    if (b) for (long long k = 0; k < b->len; k++) kshana_push_f(r, b->data[k]);")
c_e("    return r;")
c_e("}")
c_e("static int kshana_eq_f(kshana_arr_f *a, kshana_arr_f *b) {")
c_e("    long long la = a ? a->len : 0, lb = b ? b->len : 0;")
c_e("    if (la != lb) return 0;")
c_e("    for (long long k = 0; k < la; k++) if (a->data[k] != b->data[k]) return 0;")
c_e("    return 1;")
c_e("}")
c_e("static int kshana_cmp_f(const void *x, const void *y) { double d = *(const double *)x - *(const double *)y; return (d > 0) - (d < 0); }")
c_e("static void kshana_sort_f(kshana_arr_f *a) {")
c_e("    if (a && a->len > 1) qsort(a->data, (size_t)a->len, sizeof(double), kshana_cmp_f);")
c_e("}")
c_e("static void kshana_rev_f(kshana_arr_f *a) {")
c_e("    if (!a) return;")
c_e("    for (long long k = 0; k < a->len / 2; k++) { double t = a->data[k];")
c_e("        a->data[k] = a->data[a->len - 1 - k]; a->data[a->len - 1 - k] = t; }")
c_e("}")
c_e("static void kshana_print_f(kshana_arr_f *a) {")
c_e("    printf(\"[\");")
c_e("    if (a) for (long long k = 0; k < a->len; k++) {")
c_e("        printf(\"%s%.15g\", k ? \", \" : \"\", a->data[k]);")
c_e("    }")
c_e("    printf(\"]\");")
c_e("}")
c_e("static double kshana_sum_f(kshana_arr_f *a) {")
c_e("    double t = 0;")
c_e("    if (a) for (long long k = 0; k < a->len; k++) t += a->data[k];")
c_e("    return t;")
c_e("}")
c_e("")
c_e("typedef struct kshana_arr_s { long long len; long long cap; int owned; const char * *data; } kshana_arr_s;")
c_e("static kshana_arr_s *kshana_arr_s_new(void) {")
c_e("    kshana_arr_s *a = (kshana_arr_s *)kshana_alloc(sizeof(kshana_arr_s));")
c_e("    a->len = 0; a->cap = 0; a->data = NULL; return a;")
c_e("}")
c_e("static kshana_arr_s *kshana_push_s(kshana_arr_s *a, const char * v) {")
c_e("    if (!a) a = kshana_arr_s_new();")
c_e("    if (a->len == a->cap) { a->cap = a->cap ? a->cap * 2 : 8;")
c_e("        a->data = (const char * *)kshana_grow(a->data, &a->owned, sizeof(const char *), a->len, a->cap); }")
c_e("    a->data[a->len++] = v; return a;")
c_e("}")
c_e("static kshana_arr_s *kshana_arr_s_of(int n, ...) {")
c_e("    kshana_arr_s *a = kshana_arr_s_new(); va_list ap; va_start(ap, n);")
c_e("    for (int k = 0; k < n; k++) kshana_push_s(a, va_arg(ap, const char *));")
c_e("    va_end(ap); return a;")
c_e("}")
c_e("static const char * kshana_get_s(kshana_arr_s *a, long long idx, int line) {")
c_e("    long long len = a ? a->len : 0;")
c_e("    return a->data[kshana_norm(idx, len, line)];")
c_e("}")
c_e("static void kshana_set_s(kshana_arr_s *a, long long idx, const char * v, int line) {")
c_e("    long long len = a ? a->len : 0;")
c_e("    a->data[kshana_norm(idx, len, line)] = v;")
c_e("}")
c_e("static const char * kshana_pop_s(kshana_arr_s *a, int line) {")
c_e("    if (!a || a->len == 0) kshana_oob(-1, 0, line);")
c_e("    return a->data[--a->len];")
c_e("}")
c_e("static kshana_arr_s *kshana_slice_s(kshana_arr_s *a, long long lo, int has_lo, long long hi, int has_hi) {")
c_e("    kshana_arr_s *r = kshana_arr_s_new(); long long len = a ? a->len : 0;")
c_e("    long long x, y; kshana_slice_bounds(len, lo, has_lo, hi, has_hi, &x, &y);")
c_e("    for (long long k = x; k < y; k++) kshana_push_s(r, a->data[k]);")
c_e("    return r;")
c_e("}")
c_e("static kshana_arr_s *kshana_cat_s(kshana_arr_s *a, kshana_arr_s *b) {")
c_e("    kshana_arr_s *r = kshana_arr_s_new();")
c_e("    if (a) for (long long k = 0; k < a->len; k++) kshana_push_s(r, a->data[k]);")
c_e("    if (b) for (long long k = 0; k < b->len; k++) kshana_push_s(r, b->data[k]);")
c_e("    return r;")
c_e("}")
c_e("static int kshana_eq_s(kshana_arr_s *a, kshana_arr_s *b) {")
c_e("    long long la = a ? a->len : 0, lb = b ? b->len : 0;")
c_e("    if (la != lb) return 0;")
c_e("    for (long long k = 0; k < la; k++) if (strcmp(a->data[k], b->data[k]) != 0) return 0;")
c_e("    return 1;")
c_e("}")
c_e("static int kshana_cmp_s(const void *x, const void *y) { return strcmp(*(const char *const *)x, *(const char *const *)y); }")
c_e("static void kshana_sort_s(kshana_arr_s *a) {")
c_e("    if (a && a->len > 1) qsort(a->data, (size_t)a->len, sizeof(const char *), kshana_cmp_s);")
c_e("}")
c_e("static void kshana_rev_s(kshana_arr_s *a) {")
c_e("    if (!a) return;")
c_e("    for (long long k = 0; k < a->len / 2; k++) { const char * t = a->data[k];")
c_e("        a->data[k] = a->data[a->len - 1 - k]; a->data[a->len - 1 - k] = t; }")
c_e("}")
c_e("static void kshana_print_s(kshana_arr_s *a) {")
c_e("    printf(\"[\");")
c_e("    if (a) for (long long k = 0; k < a->len; k++) {")
c_e("        printf(\"%s\\\"%s\\\"\", k ? \", \" : \"\", a->data[k]);")
c_e("    }")
c_e("    printf(\"]\");")
c_e("}")
c_e("")
c_e("typedef struct kshana_arr_b { long long len; long long cap; int owned; int *data; } kshana_arr_b;")
c_e("static kshana_arr_b *kshana_arr_b_new(void) {")
c_e("    kshana_arr_b *a = (kshana_arr_b *)kshana_alloc(sizeof(kshana_arr_b));")
c_e("    a->len = 0; a->cap = 0; a->data = NULL; return a;")
c_e("}")
c_e("static kshana_arr_b *kshana_push_b(kshana_arr_b *a, int v) {")
c_e("    if (!a) a = kshana_arr_b_new();")
c_e("    if (a->len == a->cap) { a->cap = a->cap ? a->cap * 2 : 8;")
c_e("        a->data = (int *)kshana_grow(a->data, &a->owned, sizeof(int), a->len, a->cap); }")
c_e("    a->data[a->len++] = v; return a;")
c_e("}")
c_e("static kshana_arr_b *kshana_arr_b_of(int n, ...) {")
c_e("    kshana_arr_b *a = kshana_arr_b_new(); va_list ap; va_start(ap, n);")
c_e("    for (int k = 0; k < n; k++) kshana_push_b(a, va_arg(ap, int));")
c_e("    va_end(ap); return a;")
c_e("}")
c_e("static int kshana_get_b(kshana_arr_b *a, long long idx, int line) {")
c_e("    long long len = a ? a->len : 0;")
c_e("    return a->data[kshana_norm(idx, len, line)];")
c_e("}")
c_e("static void kshana_set_b(kshana_arr_b *a, long long idx, int v, int line) {")
c_e("    long long len = a ? a->len : 0;")
c_e("    a->data[kshana_norm(idx, len, line)] = v;")
c_e("}")
c_e("static int kshana_pop_b(kshana_arr_b *a, int line) {")
c_e("    if (!a || a->len == 0) kshana_oob(-1, 0, line);")
c_e("    return a->data[--a->len];")
c_e("}")
c_e("static kshana_arr_b *kshana_slice_b(kshana_arr_b *a, long long lo, int has_lo, long long hi, int has_hi) {")
c_e("    kshana_arr_b *r = kshana_arr_b_new(); long long len = a ? a->len : 0;")
c_e("    long long x, y; kshana_slice_bounds(len, lo, has_lo, hi, has_hi, &x, &y);")
c_e("    for (long long k = x; k < y; k++) kshana_push_b(r, a->data[k]);")
c_e("    return r;")
c_e("}")
c_e("static kshana_arr_b *kshana_cat_b(kshana_arr_b *a, kshana_arr_b *b) {")
c_e("    kshana_arr_b *r = kshana_arr_b_new();")
c_e("    if (a) for (long long k = 0; k < a->len; k++) kshana_push_b(r, a->data[k]);")
c_e("    if (b) for (long long k = 0; k < b->len; k++) kshana_push_b(r, b->data[k]);")
c_e("    return r;")
c_e("}")
c_e("static int kshana_eq_b(kshana_arr_b *a, kshana_arr_b *b) {")
c_e("    long long la = a ? a->len : 0, lb = b ? b->len : 0;")
c_e("    if (la != lb) return 0;")
c_e("    for (long long k = 0; k < la; k++) if (a->data[k] != b->data[k]) return 0;")
c_e("    return 1;")
c_e("}")
c_e("static int kshana_cmp_b(const void *x, const void *y) { return *(const int *)x - *(const int *)y; }")
c_e("static void kshana_sort_b(kshana_arr_b *a) {")
c_e("    if (a && a->len > 1) qsort(a->data, (size_t)a->len, sizeof(int), kshana_cmp_b);")
c_e("}")
c_e("static void kshana_rev_b(kshana_arr_b *a) {")
c_e("    if (!a) return;")
c_e("    for (long long k = 0; k < a->len / 2; k++) { int t = a->data[k];")
c_e("        a->data[k] = a->data[a->len - 1 - k]; a->data[a->len - 1 - k] = t; }")
c_e("}")
c_e("static void kshana_print_b(kshana_arr_b *a) {")
c_e("    printf(\"[\");")
c_e("    if (a) for (long long k = 0; k < a->len; k++) {")
c_e("        printf(\"%s%s\", k ? \", \" : \"\", a->data[k] ? \"true\" : \"false\");")
c_e("    }")
c_e("    printf(\"]\");")
c_e("}")
c_e("")
c_e("static const char *kshana_str_at(const char *s, long long idx, int line) {")
c_e("    long long len = (long long)strlen(s);")
c_e("    long long j = kshana_norm(idx, len, line);")
c_e("    char *r = (char *)kshana_alloc_raw(2); r[0] = s[j]; r[1] = 0; return r;")
c_e("}")
c_e("static const char *kshana_str_slice(const char *s, long long lo, int has_lo, long long hi, int has_hi) {")
c_e("    long long len = (long long)strlen(s); long long x, y;")
c_e("    kshana_slice_bounds(len, lo, has_lo, hi, has_hi, &x, &y);")
c_e("    char *r = (char *)kshana_alloc_raw((size_t)(y - x) + 1);")
c_e("    memcpy(r, s + x, (size_t)(y - x)); r[y - x] = 0; return r;")
c_e("}")
c_e("static kshana_arr_s *kshana_split(const char *s, const char *sep) {")
c_e("    kshana_arr_s *r = kshana_arr_s_new();")
c_e("    size_t sl = strlen(sep);")
c_e("    if (sl == 0) { kshana_push_s(r, s); return r; }")
c_e("    size_t n = strlen(s);")
c_e("    char *buf = (char *)kshana_alloc_raw(n + 1); memcpy(buf, s, n + 1);")
c_e("    /* one pass, data array grows: dense separators make per-match")
c_e("       memchr/strstr calls the bottleneck (measured 2x slower) */")
c_e("    r->cap = (long long)(n / 8) + 16; r->len = 0;")
c_e("    r->data = (const char **)kshana_alloc_raw(sizeof(const char *) * (size_t)r->cap);")
c_e("    r->data[r->len++] = buf;")
c_e("    if (sl == 1) {")
c_e("        for (char *p = buf; p < buf + n; p++) {")
c_e("            if (*p == sep[0]) {")
c_e("                *p = 0;")
c_e("                if (r->len == r->cap) { r->cap *= 2; r->data = (const char **)kshana_grow(r->data, &r->owned, sizeof(const char *), r->len, r->cap); }")
c_e("                r->data[r->len++] = p + 1;")
c_e("            }")
c_e("        }")
c_e("        return r;")
c_e("    }")
c_e("    char *w = buf;")
c_e("    for (;;) { char *q = strstr(w, sep);")
c_e("        if (!q) break;")
c_e("        *q = 0; w = q + sl;")
c_e("        if (r->len == r->cap) { r->cap *= 2; r->data = (const char **)kshana_grow(r->data, &r->owned, sizeof(const char *), r->len, r->cap); }")
c_e("        r->data[r->len++] = w; }")
c_e("    return r;")
c_e("}")
c_e("static const char *kshana_join(kshana_arr_s *a, const char *sep) {")
c_e("    size_t sl = strlen(sep); long long n = a ? a->len : 0; size_t total = 1 + (n > 1 ? sl * (size_t)(n - 1) : 0);")
c_e("    for (long long k = 0; k < n; k++) total += strlen(a->data[k]);")
c_e("    char *r = (char *)kshana_alloc_raw(total); char *w = r;")
c_e("    for (long long k = 0; k < n; k++) { size_t m = strlen(a->data[k]);")
c_e("        if (k) { memcpy(w, sep, sl); w += sl; } memcpy(w, a->data[k], m); w += m; }")
c_e("    *w = 0;")
c_e("    return r;")
c_e("}")
c_e("static const char *kshana_i2s(long long v) { char *r = (char *)kshana_alloc_raw(32); char tmp[32]; int i = 0; unsigned long long u = v < 0 ? 0ULL - (unsigned long long)v : (unsigned long long)v; do { tmp[i++] = (char)('0' + (int)(u % 10)); u /= 10; } while (u); int j = 0; if (v < 0) r[j++] = '-'; while (i > 0) r[j++] = tmp[--i]; r[j] = 0; return r; }")
c_e("static const char *kshana_f2s(double v) { char *r = (char *)kshana_alloc_raw(40); snprintf(r, 40, \"%.15g\", v); return r; }")
c_e("static long long kshana_min_i(long long a, long long b) { return a < b ? a : b; }")
c_e("static long long kshana_max_i(long long a, long long b) { return a > b ? a : b; }")
c_e("static double kshana_min_f(double a, double b) { return a < b ? a : b; }")
c_e("static double kshana_max_f(double a, double b) { return a > b ? a : b; }")
c_e("static char *kshana_rt_in_buf = NULL; static size_t kshana_rt_in_pos = 0; static size_t kshana_rt_in_len = 0;")
c_e("static void kshana_in_load(void) {")
c_e("    if (kshana_rt_in_buf) return;")
c_e("    size_t cap = 65536; kshana_rt_in_buf = (char *)kshana_alloc(cap);")
c_e("    size_t got;")
c_e("    while ((got = fread(kshana_rt_in_buf + kshana_rt_in_len, 1, cap - kshana_rt_in_len, stdin)) > 0) {")
c_e("        kshana_rt_in_len += got;")
c_e("        if (kshana_rt_in_len == cap) { cap *= 2; kshana_rt_in_buf = (char *)kshana_realloc(kshana_rt_in_buf, cap); } }")
c_e("}")
c_e("static int kshana_eof(void) {")
c_e("    kshana_in_load();")
c_e("    size_t p = kshana_rt_in_pos;")
c_e("    while (p < kshana_rt_in_len && (kshana_rt_in_buf[p] == ' ' || kshana_rt_in_buf[p] == '\\t' || kshana_rt_in_buf[p] == '\\n' || kshana_rt_in_buf[p] == '\\r')) p++;")
c_e("    return p >= kshana_rt_in_len;")
c_e("}")
c_e("static const char *kshana_rd(void) {")
c_e("    kshana_in_load();")
c_e("    if (kshana_rt_in_pos >= kshana_rt_in_len) return \"\";")
c_e("    size_t start = kshana_rt_in_pos;")
c_e("    while (kshana_rt_in_pos < kshana_rt_in_len && kshana_rt_in_buf[kshana_rt_in_pos] != '\\n') kshana_rt_in_pos++;")
c_e("    size_t end = kshana_rt_in_pos;")
c_e("    if (kshana_rt_in_pos < kshana_rt_in_len) kshana_rt_in_pos++;")
c_e("    if (end > start && kshana_rt_in_buf[end - 1] == '\\r') end--;")
c_e("    char *r = (char *)kshana_alloc(end - start + 1);")
c_e("    memcpy(r, kshana_rt_in_buf + start, end - start); r[end - start] = 0;")
c_e("    return r;")
c_e("}")
c_e("static long long kshana_rdi(void) {")
c_e("    kshana_in_load();")
c_e("    while (kshana_rt_in_pos < kshana_rt_in_len && (kshana_rt_in_buf[kshana_rt_in_pos] == ' ' || kshana_rt_in_buf[kshana_rt_in_pos] == '\\t' || kshana_rt_in_buf[kshana_rt_in_pos] == '\\n' || kshana_rt_in_buf[kshana_rt_in_pos] == '\\r')) kshana_rt_in_pos++;")
c_e("    if (kshana_rt_in_pos >= kshana_rt_in_len) return 0;")
c_e("    char *endp; long long v = strtoll(kshana_rt_in_buf + kshana_rt_in_pos, &endp, 10);")
c_e("    kshana_rt_in_pos = (size_t)(endp - kshana_rt_in_buf); return v;")
c_e("}")
c_e("static double kshana_rdf(void) {")
c_e("    kshana_in_load();")
c_e("    while (kshana_rt_in_pos < kshana_rt_in_len && (kshana_rt_in_buf[kshana_rt_in_pos] == ' ' || kshana_rt_in_buf[kshana_rt_in_pos] == '\\t' || kshana_rt_in_buf[kshana_rt_in_pos] == '\\n' || kshana_rt_in_buf[kshana_rt_in_pos] == '\\r')) kshana_rt_in_pos++;")
c_e("    if (kshana_rt_in_pos >= kshana_rt_in_len) return 0.0;")
c_e("    char *endp; double v = strtod(kshana_rt_in_buf + kshana_rt_in_pos, &endp);")
c_e("    kshana_rt_in_pos = (size_t)(endp - kshana_rt_in_buf); return v;")
c_e("}")
c_e("static const char *kshana_up(const char *s) {")
c_e("    size_t n = strlen(s); char *r = (char *)kshana_alloc(n + 1);")
c_e("    for (size_t k = 0; k < n; k++) r[k] = (s[k] >= 'a' && s[k] <= 'z') ? (char)(s[k] - 32) : s[k];")
c_e("    r[n] = 0; return r;")
c_e("}")
c_e("static const char *kshana_lo(const char *s) {")
c_e("    size_t n = strlen(s); char *r = (char *)kshana_alloc(n + 1);")
c_e("    for (size_t k = 0; k < n; k++) r[k] = (s[k] >= 'A' && s[k] <= 'Z') ? (char)(s[k] + 32) : s[k];")
c_e("    r[n] = 0; return r;")
c_e("}")
c_e("static const char *kshana_tr(const char *s) {")
c_e("    while (*s == ' ' || *s == '\\t' || *s == '\\n' || *s == '\\r') s++;")
c_e("    size_t n = strlen(s);")
c_e("    while (n && (s[n-1] == ' ' || s[n-1] == '\\t' || s[n-1] == '\\n' || s[n-1] == '\\r')) n--;")
c_e("    char *r = (char *)kshana_alloc_raw(n + 1); memcpy(r, s, n); r[n] = 0; return r;")
c_e("}")
c_e("static int kshana_has(const char *s, const char *sub) { return strstr(s, sub) != NULL; }")
c_e("static int kshana_pre(const char *s, const char *p) { return strncmp(s, p, strlen(p)) == 0; }")
c_e("static int kshana_suf(const char *s, const char *p) {")
c_e("    size_t n = strlen(s), m = strlen(p);")
c_e("    return m <= n && strcmp(s + n - m, p) == 0;")
c_e("}")
c_e("static const char *kshana_rep(const char *s, const char *old_s, const char *new_s) {")
c_e("    size_t ol = strlen(old_s), nl = strlen(new_s);")
c_e("    if (ol == 0) return s;")
c_e("    size_t count = 0; const char *p = s;")
c_e("    while ((p = strstr(p, old_s)) != NULL) { count++; p += ol; }")
c_e("    char *r = (char *)kshana_alloc(strlen(s) + count * nl + 1); char *w = r; p = s;")
c_e("    for (;;) { const char *q = strstr(p, old_s);")
c_e("        if (!q) { strcpy(w, p); break; }")
c_e("        memcpy(w, p, (size_t)(q - p)); w += q - p;")
c_e("        memcpy(w, new_s, nl); w += nl; p = q + ol; }")
c_e("    return r;")
c_e("}")
c_e("static int kshana_rt_argc = 0; static char **kshana_rt_argv = NULL;")
c_e("static kshana_arr_s *kshana_args(void) {")
c_e("    kshana_arr_s *r = kshana_arr_s_new();")
c_e("    for (int k = 1; k < kshana_rt_argc; k++) kshana_push_s(r, kshana_rt_argv[k]);")
c_e("    return r;")
c_e("}")
c_e("static void kshana_err(const char *s) { if (!kshana_hush_flag) fprintf(stderr, \"%s\\n\", s); }")
c_e("static long long kshana_ord(const char *s, long long idx, int line) {")
c_e("    long long len = (long long)strlen(s);")
c_e("    return (unsigned char)s[kshana_norm(idx, len, line)];")
c_e("}")
c_e("static const char *kshana_chr(long long code) {")
c_e("    char *r = (char *)kshana_alloc_raw(2);")
c_e("    r[0] = (char)(code & 0xff); r[1] = 0; return r;")
c_e("}")
c_e("static long long kshana_char_code_str(const char *s) {")
c_e("    return s[0] ? (unsigned char)s[0] : -1;")
c_e("}")
c_e("static int kshana_alp(long long c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_'; }")
c_e("static int kshana_dig(long long c) { return c >= '0' && c <= '9'; }")
c_e("static int kshana_aln(long long c) { return kshana_alp(c) || kshana_dig(c); }")
c_e("static int kshana_spc(long long c) { return c == ' ' || c == '\\t' || c == '\\n' || c == '\\r'; }")
c_e("static long long kshana_sys(const char *cmd) {")
c_e("    if (kshana_hush_flag) return 0;")
c_e("    int r = system(cmd);")
c_e("    if (r == -1) return -1;")
c_e("#ifdef _WIN32")
c_e("    return r; /* cmd.exe: system() already returns the exit code */")
c_e("#else")
c_e("    if (WIFEXITED(r)) return WEXITSTATUS(r);")
c_e("    return 128 + WTERMSIG(r);")
c_e("#endif")
c_e("}")
c_e("static long long kshana_pid(void) { return (long long)getpid(); }")
c_e("static const char *kshana_cwd(void) { char *b = (char *)kshana_alloc(4096); return getcwd(b, 4096) ? b : \"\"; }")
c_e("static const char *kshana_env(const char *n) { const char *v = getenv(n); return v ? v : \"\"; }")
c_e("static _Thread_local const char *kshana_rt_file_err = \"\";")
c_e("static const char *kshana_fe(void) { return kshana_rt_file_err; }")
c_e("static const char *kshana_fr(const char *path) {")
c_e("    FILE *f = fopen(path, \"rb\");")
c_e("    if (!f) { kshana_rt_file_err = \"cannot open file for reading\"; return \"\"; }")
c_e("    size_t cap = 65536, len = 0; char *buf = (char *)kshana_alloc(cap);")
c_e("    size_t got;")
c_e("    while ((got = fread(buf + len, 1, cap - len, f)) > 0) {")
c_e("        len += got;")
c_e("        if (len == cap) { cap *= 2; buf = (char *)kshana_realloc(buf, cap); } }")
c_e("    fclose(f);")
c_e("    if (len == cap) buf = (char *)kshana_realloc(buf, cap + 1);")
c_e("    buf[len] = 0; kshana_rt_file_err = \"\"; return buf;")
c_e("}")
c_e("static int kshana_fw_mode(const char *path, const char *content, const char *mode) {")
c_e("    if (kshana_hush_flag) { kshana_rt_file_err = \"\"; return 1; }")
c_e("    FILE *f = fopen(path, mode);")
c_e("    if (!f) { kshana_rt_file_err = \"cannot open file for writing\"; return 0; }")
c_e("    size_t n = strlen(content);")
c_e("    int ok = fwrite(content, 1, n, f) == n;")
c_e("    if (fclose(f) != 0) ok = 0;")
c_e("    kshana_rt_file_err = ok ? \"\" : \"write failed\"; return ok;")
c_e("}")
c_e("static int kshana_fw(const char *p, const char *c) { return kshana_fw_mode(p, c, \"wb\"); }")
c_e("static int kshana_fa(const char *p, const char *c) { return kshana_fw_mode(p, c, \"ab\"); }")
c_e("static int kshana_fx(const char *path) {")
c_e("    FILE *f = fopen(path, \"rb\"); if (!f) return 0; fclose(f); return 1;")
c_e("}")
c_e("/* v5.1 agent stdlib: JSON, HTTP via curl, time/random, POSIX regex,")
c_e("   process capture, path/file utils. Error-as-value throughout:")
c_e("   failure returns \"\"/0/false/empty and sets the fe() message. */")
c_e("static const char *kshana_strdup_n(const char *s, size_t n) {")
c_e("    char *r = (char *)kshana_alloc_raw(n + 1); memcpy(r, s, n); r[n] = 0; return r;")
c_e("}")
c_e("typedef struct { char *buf; size_t len; size_t cap; } kshana_sb;")
c_e("static void kshana_sb_putn(kshana_sb *b, const char *s, size_t n) {")
c_e("    if (b->len + n + 1 > b->cap) { b->cap = (b->len + n + 1) * 2;")
c_e("        b->buf = (char *)kshana_realloc(b->buf, b->cap); }")
c_e("    memcpy(b->buf + b->len, s, n); b->len += n; b->buf[b->len] = 0;")
c_e("}")
c_e("static void kshana_sb_puts(kshana_sb *b, const char *s) { kshana_sb_putn(b, s, strlen(s)); }")
c_e("static void kshana_sb_putc(kshana_sb *b, char c) { kshana_sb_putn(b, &c, 1); }")
c_e("static const char *kshana_sb_done(kshana_sb *b) { return b->buf ? b->buf : \"\"; }")
c_e("/* ---- JSON: recursive-descent validator + dotted-path lookup ---- */")
c_e("static const char *kshana_js_ws(const char *p) {")
c_e("    while (*p == ' ' || *p == '\\t' || *p == '\\n' || *p == '\\r') p++;")
c_e("    return p;")
c_e("}")
c_e("static const char *kshana_js_strend(const char *p) {")
c_e("    p++;")
c_e("    while (*p) {")
c_e("        if (*p == '\\\\') { if (!p[1]) return NULL; p += 2; continue; }")
c_e("        if (*p == '\"') return p + 1;")
c_e("        if ((unsigned char)*p < 0x20) return NULL;")
c_e("        p++;")
c_e("    }")
c_e("    return NULL;")
c_e("}")
c_e("static const char *kshana_js_skip(const char *p, int depth) {")
c_e("    if (depth > 200) return NULL;")
c_e("    p = kshana_js_ws(p);")
c_e("    if (*p == '\"') return kshana_js_strend(p);")
c_e("    if (*p == '{') {")
c_e("        p = kshana_js_ws(p + 1);")
c_e("        if (*p == '}') return p + 1;")
c_e("        for (;;) {")
c_e("            p = kshana_js_ws(p);")
c_e("            if (*p != '\"') return NULL;")
c_e("            p = kshana_js_strend(p); if (!p) return NULL;")
c_e("            p = kshana_js_ws(p); if (*p != ':') return NULL;")
c_e("            p = kshana_js_skip(p + 1, depth + 1); if (!p) return NULL;")
c_e("            p = kshana_js_ws(p);")
c_e("            if (*p == '}') return p + 1;")
c_e("            if (*p != ',') return NULL;")
c_e("            p++;")
c_e("        }")
c_e("    }")
c_e("    if (*p == '[') {")
c_e("        p = kshana_js_ws(p + 1);")
c_e("        if (*p == ']') return p + 1;")
c_e("        for (;;) {")
c_e("            p = kshana_js_skip(p, depth + 1); if (!p) return NULL;")
c_e("            p = kshana_js_ws(p);")
c_e("            if (*p == ']') return p + 1;")
c_e("            if (*p != ',') return NULL;")
c_e("            p++;")
c_e("        }")
c_e("    }")
c_e("    if (!strncmp(p, \"true\", 4)) return p + 4;")
c_e("    if (!strncmp(p, \"false\", 5)) return p + 5;")
c_e("    if (!strncmp(p, \"null\", 4)) return p + 4;")
c_e("    const char *q = p;")
c_e("    if (*q == '-') q++;")
c_e("    if (*q == '0') q++;")
c_e("    else if (*q >= '1' && *q <= '9') { while (*q >= '0' && *q <= '9') q++; }")
c_e("    else return NULL;")
c_e("    if (*q == '.') { q++; if (!(*q >= '0' && *q <= '9')) return NULL;")
c_e("        while (*q >= '0' && *q <= '9') q++; }")
c_e("    if (*q == 'e' || *q == 'E') { q++; if (*q == '+' || *q == '-') q++;")
c_e("        if (!(*q >= '0' && *q <= '9')) return NULL;")
c_e("        while (*q >= '0' && *q <= '9') q++; }")
c_e("    return q;")
c_e("}")
c_e("static int kshana_js(const char *s) {")
c_e("    const char *p = kshana_js_skip(s, 0);")
c_e("    if (!p) return 0;")
c_e("    return *kshana_js_ws(p) == 0;")
c_e("}")
c_e("static void kshana_sb_utf8(kshana_sb *b, unsigned cp) {")
c_e("    if (cp < 0x80) kshana_sb_putc(b, (char)cp);")
c_e("    else if (cp < 0x800) { kshana_sb_putc(b, (char)(0xC0 | (cp >> 6)));")
c_e("        kshana_sb_putc(b, (char)(0x80 | (cp & 0x3F))); }")
c_e("    else if (cp < 0x10000) { kshana_sb_putc(b, (char)(0xE0 | (cp >> 12)));")
c_e("        kshana_sb_putc(b, (char)(0x80 | ((cp >> 6) & 0x3F)));")
c_e("        kshana_sb_putc(b, (char)(0x80 | (cp & 0x3F))); }")
c_e("    else { kshana_sb_putc(b, (char)(0xF0 | (cp >> 18)));")
c_e("        kshana_sb_putc(b, (char)(0x80 | ((cp >> 12) & 0x3F)));")
c_e("        kshana_sb_putc(b, (char)(0x80 | ((cp >> 6) & 0x3F)));")
c_e("        kshana_sb_putc(b, (char)(0x80 | (cp & 0x3F))); }")
c_e("}")
c_e("static int kshana_hex4(const char *p, unsigned *out) {")
c_e("    unsigned v = 0;")
c_e("    for (int k = 0; k < 4; k++) {")
c_e("        char c = p[k]; v <<= 4;")
c_e("        if (c >= '0' && c <= '9') v |= (unsigned)(c - '0');")
c_e("        else if (c >= 'a' && c <= 'f') v |= (unsigned)(c - 'a' + 10);")
c_e("        else if (c >= 'A' && c <= 'F') v |= (unsigned)(c - 'A' + 10);")
c_e("        else return 0;")
c_e("    }")
c_e("    *out = v; return 1;")
c_e("}")
c_e("static const char *kshana_js_decode(const char *p) {")
c_e("    kshana_sb b = {0, 0, 0}; p++;")
c_e("    while (*p && *p != '\"') {")
c_e("        if (*p == '\\\\') {")
c_e("            p++;")
c_e("            switch (*p) {")
c_e("            case 'n': kshana_sb_putc(&b, '\\n'); break;")
c_e("            case 't': kshana_sb_putc(&b, '\\t'); break;")
c_e("            case 'r': kshana_sb_putc(&b, '\\r'); break;")
c_e("            case 'b': kshana_sb_putc(&b, '\\b'); break;")
c_e("            case 'f': kshana_sb_putc(&b, '\\f'); break;")
c_e("            case 'u': {")
c_e("                unsigned cp = 0;")
c_e("                if (kshana_hex4(p + 1, &cp)) {")
c_e("                    p += 4;")
c_e("                    if (cp >= 0xD800 && cp <= 0xDBFF && p[1] == '\\\\' && p[2] == 'u') {")
c_e("                        unsigned lo = 0;")
c_e("                        if (kshana_hex4(p + 3, &lo) && lo >= 0xDC00 && lo <= 0xDFFF) {")
c_e("                            cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00); p += 6;")
c_e("                        }")
c_e("                    }")
c_e("                    kshana_sb_utf8(&b, cp);")
c_e("                }")
c_e("                break;")
c_e("            }")
c_e("            default: kshana_sb_putc(&b, *p); break;")
c_e("            }")
c_e("            p++;")
c_e("        } else { kshana_sb_putc(&b, *p); p++; }")
c_e("    }")
c_e("    return kshana_sb_done(&b);")
c_e("}")
c_e("static const char *kshana_js_find(const char *json, const char *path) {")
c_e("    if (!kshana_js(json)) return NULL;")
c_e("    const char *p = kshana_js_ws(json);")
c_e("    if (!path[0]) return p;")
c_e("    const char *seg = path;")
c_e("    for (;;) {")
c_e("        const char *dot = strchr(seg, '.');")
c_e("        size_t sl = dot ? (size_t)(dot - seg) : strlen(seg);")
c_e("        p = kshana_js_ws(p);")
c_e("        if (*p == '{') {")
c_e("            p = kshana_js_ws(p + 1);")
c_e("            const char *found = NULL;")
c_e("            if (*p != '}') {")
c_e("                for (;;) {")
c_e("                    const char *ke = kshana_js_strend(p);")
c_e("                    const char *kd = kshana_js_decode(p);")
c_e("                    const char *v = kshana_js_ws(kshana_js_ws(ke) + 1);")
c_e("                    const char *ve = kshana_js_skip(v, 0);")
c_e("                    if (strlen(kd) == sl && !strncmp(kd, seg, sl)) found = v;")
c_e("                    p = kshana_js_ws(ve);")
c_e("                    if (*p == '}') break;")
c_e("                    p = kshana_js_ws(p + 1);")
c_e("                }")
c_e("            }")
c_e("            if (!found) return NULL;")
c_e("            p = found;")
c_e("        } else if (*p == '[') {")
c_e("            char *endp = NULL;")
c_e("            long long want = strtoll(seg, &endp, 10);")
c_e("            if (endp != seg + (long long)sl || want < 0) return NULL;")
c_e("            p = kshana_js_ws(p + 1);")
c_e("            if (*p == ']') return NULL;")
c_e("            long long idx = 0;")
c_e("            const char *found = NULL;")
c_e("            for (;;) {")
c_e("                const char *v = kshana_js_ws(p);")
c_e("                const char *ve = kshana_js_skip(v, 0);")
c_e("                if (idx == want) found = v;")
c_e("                idx++;")
c_e("                p = kshana_js_ws(ve);")
c_e("                if (*p == ']') break;")
c_e("                p++;")
c_e("            }")
c_e("            if (!found) return NULL;")
c_e("            p = found;")
c_e("        } else return NULL;")
c_e("        if (!dot) break;")
c_e("        seg = dot + 1;")
c_e("        if (!*seg) return NULL;")
c_e("    }")
c_e("    return kshana_js_ws(p);")
c_e("}")
c_e("static const char *kshana_js_tostr(const char *p) {")
c_e("    p = kshana_js_ws(p);")
c_e("    if (*p == '\"') return kshana_js_decode(p);")
c_e("    const char *e = kshana_js_skip(p, 0);")
c_e("    if (!e) return \"\";")
c_e("    return kshana_strdup_n(p, (size_t)(e - p));")
c_e("}")
c_e("static const char *kshana_jget(const char *json, const char *key) {")
c_e("    const char *p = kshana_js_find(json, key);")
c_e("    if (!p) { kshana_rt_file_err = \"json key not found or invalid json\"; return \"\"; }")
c_e("    kshana_rt_file_err = \"\";")
c_e("    return kshana_js_tostr(p);")
c_e("}")
c_e("static double kshana_jnum(const char *json, const char *key) {")
c_e("    const char *p = kshana_js_find(json, key);")
c_e("    if (!p) { kshana_rt_file_err = \"json key not found or invalid json\"; return 0.0; }")
c_e("    kshana_rt_file_err = \"\";")
c_e("    if (*p == '\"') return strtod(kshana_js_decode(p), NULL);")
c_e("    return strtod(p, NULL);")
c_e("}")
c_e("static kshana_arr_s *kshana_jarr(const char *json, const char *key) {")
c_e("    kshana_arr_s *r = kshana_arr_s_new();")
c_e("    const char *p = kshana_js_find(json, key);")
c_e("    if (!p || *p != '[') { kshana_rt_file_err = \"json value is not an array\"; return r; }")
c_e("    kshana_rt_file_err = \"\";")
c_e("    p = kshana_js_ws(p + 1);")
c_e("    if (*p == ']') return r;")
c_e("    for (;;) {")
c_e("        const char *v = kshana_js_ws(p);")
c_e("        const char *ve = kshana_js_skip(v, 0);")
c_e("        kshana_push_s(r, kshana_js_tostr(v));")
c_e("        p = kshana_js_ws(ve);")
c_e("        if (*p == ']') break;")
c_e("        p++;")
c_e("    }")
c_e("    return r;")
c_e("}")
c_e("static kshana_arr_s *kshana_jkeys(const char *json, const char *key) {")
c_e("    kshana_arr_s *r = kshana_arr_s_new();")
c_e("    const char *p = kshana_js_find(json, key);")
c_e("    if (!p || *p != '{') { kshana_rt_file_err = \"json value is not an object\"; return r; }")
c_e("    kshana_rt_file_err = \"\";")
c_e("    p = kshana_js_ws(p + 1);")
c_e("    if (*p == '}') return r;")
c_e("    for (;;) {")
c_e("        const char *ke = kshana_js_strend(p);")
c_e("        kshana_push_s(r, kshana_js_decode(p));")
c_e("        const char *v = kshana_js_ws(kshana_js_ws(ke) + 1);")
c_e("        const char *ve = kshana_js_skip(v, 0);")
c_e("        p = kshana_js_ws(ve);")
c_e("        if (*p == '}') break;")
c_e("        p = kshana_js_ws(p + 1);")
c_e("    }")
c_e("    return r;")
c_e("}")
c_e("static const char *kshana_jesc(const char *s) {")
c_e("    kshana_sb b = {0, 0, 0};")
c_e("    for (const unsigned char *p = (const unsigned char *)s; *p; p++) {")
c_e("        switch (*p) {")
c_e("        case '\"': kshana_sb_puts(&b, \"\\\\\\\"\"); break;")
c_e("        case '\\\\': kshana_sb_puts(&b, \"\\\\\\\\\"); break;")
c_e("        case '\\n': kshana_sb_puts(&b, \"\\\\n\"); break;")
c_e("        case '\\t': kshana_sb_puts(&b, \"\\\\t\"); break;")
c_e("        case '\\r': kshana_sb_puts(&b, \"\\\\r\"); break;")
c_e("        case '\\b': kshana_sb_puts(&b, \"\\\\b\"); break;")
c_e("        case '\\f': kshana_sb_puts(&b, \"\\\\f\"); break;")
c_e("        default:")
c_e("            if (*p < 0x20) { char tmp[8]; snprintf(tmp, 8, \"\\\\u%04x\", *p);")
c_e("                kshana_sb_puts(&b, tmp); }")
c_e("            else kshana_sb_putc(&b, (char)*p);")
c_e("        }")
c_e("    }")
c_e("    return kshana_sb_done(&b);")
c_e("}")
c_e("static const char *kshana_jobj(kshana_arr_s *keys, kshana_arr_s *vals) {")
c_e("    kshana_sb b = {0, 0, 0};")
c_e("    long long nk = keys ? keys->len : 0, nv = vals ? vals->len : 0;")
c_e("    long long n = nk < nv ? nk : nv;")
c_e("    kshana_sb_putc(&b, '{');")
c_e("    for (long long k = 0; k < n; k++) {")
c_e("        if (k) kshana_sb_putc(&b, ',');")
c_e("        kshana_sb_putc(&b, '\"'); kshana_sb_puts(&b, kshana_jesc(keys->data[k]));")
c_e("        kshana_sb_puts(&b, \"\\\":\");")
c_e("        const char *v = vals->data[k];")
c_e("        const char *w = kshana_js_ws(v);")
c_e("        if (*w != '\"' && kshana_js(v)) kshana_sb_puts(&b, v);")
c_e("        else { kshana_sb_putc(&b, '\"'); kshana_sb_puts(&b, kshana_jesc(v));")
c_e("            kshana_sb_putc(&b, '\"'); }")
c_e("    }")
c_e("    kshana_sb_putc(&b, '}');")
c_e("    return kshana_sb_done(&b);")
c_e("}")
c_e("/* ---- process capture + HTTP (curl subprocess; curl must be installed) ---- */")
c_e("static const char *kshana_shq(const char *s) {")
c_e("    kshana_sb b = {0, 0, 0};")
c_e("    kshana_sb_putc(&b, '\\'');")
c_e("    for (const char *p = s; *p; p++) {")
c_e("        if (*p == '\\'') kshana_sb_puts(&b, \"'\\\\''\");")
c_e("        else kshana_sb_putc(&b, *p);")
c_e("    }")
c_e("    kshana_sb_putc(&b, '\\'');")
c_e("    return kshana_sb_done(&b);")
c_e("}")
c_e("static const char *kshana_capture(const char *cmd, long long *code) {")
c_e("    FILE *f = popen(cmd, \"r\");")
c_e("    if (!f) { kshana_rt_file_err = \"cannot start process\"; *code = -1; return \"\"; }")
c_e("    kshana_sb b = {0, 0, 0};")
c_e("    char tmp[8192]; size_t got;")
c_e("    while ((got = fread(tmp, 1, sizeof(tmp), f)) > 0) kshana_sb_putn(&b, tmp, got);")
c_e("    int r = pclose(f);")
c_e("    if (r == -1) *code = -1;")
c_e("#ifdef _WIN32")
c_e("    else *code = r; /* _pclose returns the exit code directly */")
c_e("#else")
c_e("    else if (WIFEXITED(r)) *code = WEXITSTATUS(r);")
c_e("    else *code = 128 + WTERMSIG(r);")
c_e("#endif")
c_e("    return kshana_sb_done(&b);")
c_e("}")
c_e("static const char *kshana_sh(const char *cmd) {")
c_e("    if (kshana_hush_flag) { kshana_rt_file_err = \"\"; return \"\"; }")
c_e("    long long code = 0;")
c_e("    const char *out = kshana_capture(cmd, &code);")
c_e("    size_t n = strlen(out);")
c_e("    while (n && (out[n - 1] == '\\n' || out[n - 1] == '\\r')) n--;")
c_e("    kshana_rt_file_err = code == 0 ? \"\" : \"command exited with non-zero status\";")
c_e("    return kshana_strdup_n(out, n);")
c_e("}")
c_e("static long long kshana_shc(const char *cmd) {")
c_e("    if (kshana_hush_flag) { kshana_rt_file_err = \"\"; return 0; }")
c_e("    long long code = 0;")
c_e("    kshana_capture(cmd, &code);")
c_e("    kshana_rt_file_err = code == 0 ? \"\" : \"command exited with non-zero status\";")
c_e("    return code;")
c_e("}")
c_e("static const char *kshana_capture_stdin(const char *cmd, const char *body, long long *code);")
c_e("static const char *kshana_hget(const char *url) {")
c_e("    kshana_sb b = {0, 0, 0};")
c_e("    kshana_sb_puts(&b, \"curl -g -sS -L -m 30 --proto '=http,https' --proto-redir '=http,https' -- \");")
c_e("    kshana_sb_puts(&b, kshana_shq(url));")
c_e("    kshana_sb_puts(&b, \" 2>/dev/null\");")
c_e("    long long code = 0;")
c_e("    const char *out = kshana_capture(kshana_sb_done(&b), &code);")
c_e("    kshana_rt_file_err = code == 0 ? \"\" : \"http request failed (curl missing or network error)\";")
c_e("    return out;")
c_e("}")
c_e("static const char *kshana_hpost(const char *url, const char *body) {")
c_e("    if (kshana_hush_flag) { kshana_rt_file_err = \"\"; return \"\"; }")
c_e("    kshana_sb b = {0, 0, 0};")
c_e("    kshana_sb_puts(&b, \"curl -g -sS -L -m 30 --proto '=http,https' --proto-redir '=http,https' -H 'Content-Type: application/json' --data-binary @-\");")
c_e("    kshana_sb_puts(&b, \" -- \");")
c_e("    kshana_sb_puts(&b, kshana_shq(url));")
c_e("    kshana_sb_puts(&b, \" 2>/dev/null\");")
c_e("    long long code = 0;")
c_e("    const char *out = kshana_capture_stdin(kshana_sb_done(&b), body, &code);")
c_e("    kshana_rt_file_err = code == 0 ? \"\" : \"http request failed (curl missing or network error)\";")
c_e("    return out;")
c_e("}")
c_e("static long long kshana_hcode(const char *url) {")
c_e("    kshana_sb b = {0, 0, 0};")
c_e("    kshana_sb_puts(&b, \"curl -g -s -L -m 30 --proto '=http,https' --proto-redir '=http,https' -o /dev/null -w '%{http_code}' -- \");")
c_e("    kshana_sb_puts(&b, kshana_shq(url));")
c_e("    kshana_sb_puts(&b, \" 2>/dev/null\");")
c_e("    long long code = 0;")
c_e("    const char *out = kshana_capture(kshana_sb_done(&b), &code);")
c_e("    long long status = strtoll(out, NULL, 10);")
c_e("    kshana_rt_file_err = status > 0 ? \"\" : \"http request failed (curl missing or network error)\";")
c_e("    return status;")
c_e("}")
c_e("/* ---- time + random (xorshift64*, seed() makes it deterministic) ---- */")
c_e("static long long kshana_now(void) { return (long long)time(NULL); }")
c_e("static double kshana_clock(void) {")
c_e("    struct timespec ts;")
c_e("    clock_gettime(CLOCK_MONOTONIC, &ts);")
c_e("    return (double)ts.tv_sec + (double)ts.tv_nsec / 1000000000.0;")
c_e("}")
c_e("static const char *kshana_date(const char *fmt) {")
c_e("    time_t t = time(NULL);")
c_e("    struct tm tmv;")
c_e("#ifdef _WIN32")
c_e("    { struct tm *lt = localtime(&t); if (lt) tmv = *lt; }")
c_e("#else")
c_e("    localtime_r(&t, &tmv);")
c_e("#endif")
c_e("    char *b = (char *)kshana_alloc(256);")
c_e("    if (!strftime(b, 256, fmt, &tmv)) return \"\";")
c_e("    return b;")
c_e("}")
c_e("static const char *kshana_today(void) { return kshana_date(\"%Y-%m-%d\"); }")
c_e("static _Thread_local unsigned long long kshana_rt_rng_state = 0;")
c_e("static void kshana_seed(long long n) {")
c_e("    kshana_rt_rng_state = n ? (unsigned long long)n * 2685821657736338717ULL")
c_e("                         : 88172645463325252ULL;")
c_e("}")
c_e("static unsigned long long kshana_rng_next(void) {")
c_e("    if (!kshana_rt_rng_state)")
c_e("        kshana_rt_rng_state = (unsigned long long)time(NULL) * 2685821657736338717ULL")
c_e("            ^ ((unsigned long long)getpid() << 32) ^ 88172645463325252ULL;")
c_e("    unsigned long long x = kshana_rt_rng_state;")
c_e("    x ^= x >> 12; x ^= x << 25; x ^= x >> 27;")
c_e("    kshana_rt_rng_state = x;")
c_e("    return x * 2685821657736338717ULL;")
c_e("}")
c_e("static double kshana_rnd(void) {")
c_e("    return (double)(kshana_rng_next() >> 11) * (1.0 / 9007199254740992.0);")
c_e("}")
c_e("static long long kshana_rndi(long long lo, long long hi) {")
c_e("    if (hi < lo) { long long t = lo; lo = hi; hi = t; }")
c_e("    unsigned long long span = (unsigned long long)(hi - lo) + 1;")
c_e("    return lo + (long long)(kshana_rng_next() % span);")
c_e("}")
c_e("/* ---- POSIX extended regex (mingw has no regex.h: Windows stub) ---- */")
c_e("#ifndef _WIN32")
c_e("static int kshana_rx_compile(regex_t *re, const char *pat) {")
c_e("    if (regcomp(re, pat, REG_EXTENDED | REG_NEWLINE) != 0) {")
c_e("        kshana_rt_file_err = \"invalid regex pattern\";")
c_e("        return 0;")
c_e("    }")
c_e("    kshana_rt_file_err = \"\";")
c_e("    return 1;")
c_e("}")
c_e("static int kshana_rxm(const char *s, const char *pat) {")
c_e("    regex_t re;")
c_e("    if (!kshana_rx_compile(&re, pat)) return 0;")
c_e("    int ok = regexec(&re, s, 0, NULL, 0) == 0;")
c_e("    regfree(&re);")
c_e("    return ok;")
c_e("}")
c_e("static const char *kshana_rxf(const char *s, const char *pat) {")
c_e("    regex_t re;")
c_e("    if (!kshana_rx_compile(&re, pat)) return \"\";")
c_e("    regmatch_t m;")
c_e("    const char *r = \"\";")
c_e("    if (regexec(&re, s, 1, &m, 0) == 0)")
c_e("        r = kshana_strdup_n(s + m.rm_so, (size_t)(m.rm_eo - m.rm_so));")
c_e("    regfree(&re);")
c_e("    return r;")
c_e("}")
c_e("static const char *kshana_rxr(const char *s, const char *pat, const char *repl) {")
c_e("    regex_t re;")
c_e("    if (!kshana_rx_compile(&re, pat)) return s;")
c_e("    kshana_sb b = {0, 0, 0};")
c_e("    size_t off = 0, len = strlen(s);")
c_e("    for (;;) {")
c_e("        regmatch_t m;")
c_e("        int flags = (off > 0 && s[off - 1] != '\\n') ? REG_NOTBOL : 0;")
c_e("        if (regexec(&re, s + off, 1, &m, flags) != 0) break;")
c_e("        kshana_sb_putn(&b, s + off, (size_t)m.rm_so);")
c_e("        for (const char *p = repl; *p; p++) {")
c_e("            if (*p == '&') kshana_sb_putn(&b, s + off + m.rm_so,")
c_e("                                           (size_t)(m.rm_eo - m.rm_so));")
c_e("            else if (*p == '\\\\' && p[1] == '&') { kshana_sb_putc(&b, '&'); p++; }")
c_e("            else kshana_sb_putc(&b, *p);")
c_e("        }")
c_e("        off += (size_t)m.rm_eo;")
c_e("        if (m.rm_eo == m.rm_so) {")
c_e("            if (off >= len) break;")
c_e("            kshana_sb_putc(&b, s[off]);")
c_e("            off++;")
c_e("        }")
c_e("    }")
c_e("    kshana_sb_puts(&b, s + off);")
c_e("    regfree(&re);")
c_e("    return kshana_sb_done(&b);")
c_e("}")
c_e("#else")
c_e("static int kshana_rxm(const char *s, const char *pat) { (void)s; (void)pat; kshana_rt_file_err = \"regex unavailable on Windows (no POSIX regex.h)\"; return 0; }")
c_e("static const char *kshana_rxf(const char *s, const char *pat) { (void)s; (void)pat; kshana_rt_file_err = \"regex unavailable on Windows (no POSIX regex.h)\"; return \"\"; }")
c_e("static const char *kshana_rxr(const char *s, const char *pat, const char *repl) { (void)pat; (void)repl; kshana_rt_file_err = \"regex unavailable on Windows (no POSIX regex.h)\"; return s; }")
c_e("#endif")
c_e("/* ---- path / file utils ---- */")
c_e("static int kshana_isd(const char *path) {")
c_e("    struct stat st;")
c_e("    return stat(path, &st) == 0 && S_ISDIR(st.st_mode);")
c_e("}")
c_e("static kshana_arr_s *kshana_ls(const char *dir) {")
c_e("    kshana_arr_s *r = kshana_arr_s_new();")
c_e("    DIR *d = opendir(dir[0] ? dir : \".\");")
c_e("    if (!d) { kshana_rt_file_err = \"cannot open directory\"; return r; }")
c_e("    kshana_rt_file_err = \"\";")
c_e("    struct dirent *ent;")
c_e("    while ((ent = readdir(d)) != NULL) {")
c_e("        if (!strcmp(ent->d_name, \".\") || !strcmp(ent->d_name, \"..\")) continue;")
c_e("        kshana_push_s(r, kshana_strdup_n(ent->d_name, strlen(ent->d_name)));")
c_e("    }")
c_e("    closedir(d);")
c_e("    kshana_sort_s(r);")
c_e("    return r;")
c_e("}")
c_e("static int kshana_mkdir1(const char *path) {")
c_e("#ifdef _WIN32")
c_e("    return mkdir(path);")
c_e("#else")
c_e("    return mkdir(path, 0777);")
c_e("#endif")
c_e("}")
c_e("static int kshana_mkd(const char *path) {")
c_e("    if (kshana_hush_flag) { kshana_rt_file_err = \"\"; return 1; }")
c_e("    if (!path[0]) { kshana_rt_file_err = \"empty path\"; return 0; }")
c_e("    char *tmp = (char *)kshana_strdup_n(path, strlen(path));")
c_e("    size_t n = strlen(tmp);")
c_e("    while (n > 1 && tmp[n - 1] == '/') tmp[--n] = 0;")
c_e("    for (size_t k = 1; k < n; k++) {")
c_e("        if (tmp[k] == '/') { tmp[k] = 0; kshana_mkdir1(tmp); tmp[k] = '/'; }")
c_e("    }")
c_e("    kshana_mkdir1(tmp);")
c_e("    int ok = kshana_isd(tmp);")
c_e("    kshana_rt_file_err = ok ? \"\" : \"cannot create directory\";")
c_e("    return ok;")
c_e("}")
c_e("static int kshana_rm(const char *path) {")
c_e("    if (kshana_hush_flag) { kshana_rt_file_err = \"\"; return 1; }")
c_e("    int ok = kshana_isd(path) ? rmdir(path) == 0 : unlink(path) == 0;")
c_e("    kshana_rt_file_err = ok ? \"\" : \"cannot remove (missing, or non-empty directory)\";")
c_e("    return ok;")
c_e("}")
c_e("static int kshana_cp(const char *src, const char *dst) {")
c_e("    if (kshana_hush_flag) { kshana_rt_file_err = \"\"; return 1; }")
c_e("    FILE *in = fopen(src, \"rb\");")
c_e("    if (!in) { kshana_rt_file_err = \"cannot open source file\"; return 0; }")
c_e("    FILE *out = fopen(dst, \"wb\");")
c_e("    if (!out) { fclose(in); kshana_rt_file_err = \"cannot open destination file\"; return 0; }")
c_e("    char tmp[8192]; size_t got; int ok = 1;")
c_e("    while ((got = fread(tmp, 1, sizeof(tmp), in)) > 0)")
c_e("        if (fwrite(tmp, 1, got, out) != got) { ok = 0; break; }")
c_e("    if (ferror(in)) ok = 0;")
c_e("    fclose(in);")
c_e("    if (fclose(out) != 0) ok = 0;")
c_e("    if (ok) { struct stat st; if (stat(src, &st) == 0) chmod(dst, st.st_mode & 0777); }")
c_e("    kshana_rt_file_err = ok ? \"\" : \"copy failed\";")
c_e("    return ok;")
c_e("}")
c_e("static int kshana_mv(const char *src, const char *dst) {")
c_e("    if (kshana_hush_flag) { kshana_rt_file_err = \"\"; return 1; }")
c_e("    if (rename(src, dst) == 0) { kshana_rt_file_err = \"\"; return 1; }")
c_e("    if (kshana_cp(src, dst) && unlink(src) == 0) { kshana_rt_file_err = \"\"; return 1; }")
c_e("    kshana_rt_file_err = \"cannot move file\";")
c_e("    return 0;")
c_e("}")
c_e("static const char *kshana_base(const char *path) {")
c_e("    size_t n = strlen(path);")
c_e("    while (n > 1 && path[n - 1] == '/') n--;")
c_e("    if (n == 0) return \"\";")
c_e("    size_t k = n;")
c_e("    while (k > 0 && path[k - 1] != '/') k--;")
c_e("    return kshana_strdup_n(path + k, n - k);")
c_e("}")
c_e("static const char *kshana_dir(const char *path) {")
c_e("    size_t n = strlen(path);")
c_e("    while (n > 1 && path[n - 1] == '/') n--;")
c_e("    size_t k = n;")
c_e("    while (k > 0 && path[k - 1] != '/') k--;")
c_e("    if (k == 0) return \".\";")
c_e("    size_t e = k - 1;")
c_e("    while (e > 1 && path[e - 1] == '/') e--;")
c_e("    if (e == 0) return \"/\";")
c_e("    return kshana_strdup_n(path, e);")
c_e("}")
c_e("static const char *kshana_ext(const char *path) {")
c_e("    const char *b = kshana_base(path);")
c_e("    const char *dot = strrchr(b, '.');")
c_e("    if (!dot || dot == b || !dot[1]) return \"\";")
c_e("    return dot + 1;")
c_e("}")
c_e("/* ---- v6.2: always-on stack trace (frame-pointer walk), try/catch ---- */")
c_e("static _Thread_local const char *kshana_rt_stack_fn[256];")
c_e("static _Thread_local int kshana_rt_stack_line[256];")
c_e("static _Thread_local int kshana_rt_stack_depth = 0;")
c_e("static int kshana_rt_debug = -1;")
c_e("static _Thread_local const char *kshana_rt_ex = \"\";")
c_e("static _Thread_local const char *kshana_rt_ex_stack = \"\";")
c_e("static _Thread_local jmp_buf kshana_try_stack[64];")
c_e("static _Thread_local int kshana_try_depth = 0;")
c_e("static _Thread_local int kshana_rt_stack_at_try[64];")
c_e("typedef struct { const void *addr; const char *name; int line; } kshana_fn_ent;")
c_e("static const kshana_fn_ent *kshana_fn_table = 0;")
c_e("static int kshana_fn_count = 0;")
c_e("static void *kshana_box(const void *p, size_t n) {")
c_e("    void *r = kshana_alloc(n);")
c_e("    memcpy(r, p, n);")
c_e("    return r;")
c_e("}")
c_e("static void kshana_trace_enter(const char *fn, int line) {")
c_e("    fprintf(stderr, \"DBG enter %s (line %d) depth %d\\n\", fn, line, kshana_rt_stack_depth);")
c_e("}")
c_e("static void kshana_trace_pop(void) {")
c_e("    if (kshana_rt_stack_depth > 0) kshana_rt_stack_depth--;")
c_e("}")
c_e("/* ---- v6.3 interactive debugger (compiled into --debug builds) ----")
c_e("   Activated by KSHANA_DBG=1 or KSHANA_BREAK=line,fn,... (the CLI sets")
c_e("   these for `kshana debug` / `--break`). Stops at program entry, then")
c_e("   at breakpoints; commands come from stdin, prompt/output on stderr:")
c_e("   b <line|fn>  clear <line|fn>  info  c  s (step)  n (next, over calls)")
c_e("   p <var>  vars  bt  q  help. EOF on stdin disables the debugger and")
c_e("   the program runs on. Variable tables are registered per frame by")
c_e("   codegen (params+locals; globals in the main frame). */")
c_e("typedef struct { const char *name; const char *type; void *ptr; } kshana_dbg_var;")
c_e("typedef struct { const char *fn; int line; const kshana_dbg_var *vars; int nvars; } kshana_dbg_frame;")
c_e("static _Thread_local kshana_dbg_frame kshana_dbg_frames[256];")
c_e("static _Thread_local int kshana_dbg_depth = 0;")
c_e("static _Thread_local int kshana_dbg_mode = 0;")
c_e("static _Thread_local int kshana_dbg_next_depth = 0;")
c_e("static _Thread_local int kshana_dbg_started = 0;")
c_e("static int kshana_dbg_on = -1;")
c_e("static int kshana_dbg_bp_line[256];")
c_e("static int kshana_dbg_bp_nline = 0;")
c_e("static char kshana_dbg_bp_fn[64][128];")
c_e("static int kshana_dbg_bp_nfn = 0;")
c_e("static int kshana_dbg_isnum(const char *s) {")
c_e("    if (!s[0]) return 0;")
c_e("    for (int k = 0; s[k]; k++) if (s[k] < '0' || s[k] > '9') return 0;")
c_e("    return 1;")
c_e("}")
c_e("static void kshana_dbg_add_bp(const char *s) {")
c_e("    if (kshana_dbg_isnum(s)) {")
c_e("        int line = atoi(s);")
c_e("        for (int k = 0; k < kshana_dbg_bp_nline; k++) if (kshana_dbg_bp_line[k] == line) return;")
c_e("        if (kshana_dbg_bp_nline < 256) kshana_dbg_bp_line[kshana_dbg_bp_nline++] = line;")
c_e("    } else if (s[0]) {")
c_e("        for (int k = 0; k < kshana_dbg_bp_nfn; k++) if (!strcmp(kshana_dbg_bp_fn[k], s)) return;")
c_e("        if (kshana_dbg_bp_nfn < 64) {")
c_e("            snprintf(kshana_dbg_bp_fn[kshana_dbg_bp_nfn], 128, \"%s\", s);")
c_e("            kshana_dbg_bp_nfn++;")
c_e("        }")
c_e("    }")
c_e("}")
c_e("static void kshana_dbg_clear_bp(const char *s) {")
c_e("    if (kshana_dbg_isnum(s)) {")
c_e("        int line = atoi(s);")
c_e("        for (int k = 0; k < kshana_dbg_bp_nline; k++)")
c_e("            if (kshana_dbg_bp_line[k] == line) { kshana_dbg_bp_line[k] = kshana_dbg_bp_line[--kshana_dbg_bp_nline]; return; }")
c_e("    } else {")
c_e("        for (int k = 0; k < kshana_dbg_bp_nfn; k++)")
c_e("            if (!strcmp(kshana_dbg_bp_fn[k], s)) {")
c_e("                kshana_dbg_bp_nfn--;")
c_e("                if (k != kshana_dbg_bp_nfn) memcpy(kshana_dbg_bp_fn[k], kshana_dbg_bp_fn[kshana_dbg_bp_nfn], 128);")
c_e("                return;")
c_e("            }")
c_e("    }")
c_e("}")
c_e("static void kshana_dbg_init(void) {")
c_e("    if (kshana_dbg_on >= 0) return;")
c_e("    const char *e = getenv(\"KSHANA_DBG\");")
c_e("    kshana_dbg_on = (e && e[0] && strcmp(e, \"0\")) ? 1 : 0;")
c_e("    if (kshana_dbg_on && !getenv(\"KSHANA_DEBUG\")) kshana_rt_debug = 0;")
c_e("    const char *b = getenv(\"KSHANA_BREAK\");")
c_e("    if (b && b[0]) {")
c_e("        kshana_dbg_on = 1;")
c_e("        char buf[1024];")
c_e("        snprintf(buf, sizeof buf, \"%s\", b);")
c_e("        char *p = buf;")
c_e("        while (*p) {")
c_e("            char *comma = strchr(p, ',');")
c_e("            if (comma) *comma = 0;")
c_e("            while (*p == ' ') p++;")
c_e("            char *end = p + strlen(p);")
c_e("            while (end > p && end[-1] == ' ') *--end = 0;")
c_e("            if (*p) kshana_dbg_add_bp(p);")
c_e("            if (!comma) break;")
c_e("            p = comma + 1;")
c_e("        }")
c_e("    }")
c_e("    if (kshana_dbg_on && !getenv(\"KSHANA_DEBUG\")) kshana_rt_debug = 0;")
c_e("}")
c_e("static void kshana_dbg_push(const char *fn, const kshana_dbg_var *vars, int nvars) {")
c_e("    kshana_dbg_init();")
c_e("    if (kshana_dbg_depth < 256) {")
c_e("        kshana_dbg_frames[kshana_dbg_depth].fn = fn;")
c_e("        kshana_dbg_frames[kshana_dbg_depth].line = 0;")
c_e("        kshana_dbg_frames[kshana_dbg_depth].vars = vars;")
c_e("        kshana_dbg_frames[kshana_dbg_depth].nvars = nvars;")
c_e("        kshana_dbg_depth++;")
c_e("    }")
c_e("}")
c_e("static void kshana_dbg_pop(void) {")
c_e("    if (kshana_dbg_depth > 0) kshana_dbg_depth--;")
c_e("}")
c_e("static void kshana_dbg_print_var(const kshana_dbg_var *v) {")
c_e("    fprintf(stderr, \"%s:%s = \", v->name, v->type);")
c_e("    if (!strcmp(v->type, \"i\")) fprintf(stderr, \"%lld\\n\", *(long long *)v->ptr);")
c_e("    else if (!strcmp(v->type, \"f\")) fprintf(stderr, \"%g\\n\", *(double *)v->ptr);")
c_e("    else if (!strcmp(v->type, \"b\")) fprintf(stderr, \"%s\\n\", *(int *)v->ptr ? \"true\" : \"false\");")
c_e("    else if (!strcmp(v->type, \"s\")) {")
c_e("        const char *s = *(const char **)v->ptr;")
c_e("        fprintf(stderr, \"\\\"%s\\\"\\n\", s ? s : \"\");")
c_e("    } else if (v->type[0] == 'a' || v->type[0] == 'm') {")
c_e("        void *p = *(void **)v->ptr;")
c_e("        if (p) fprintf(stderr, \"<%s len=%lld>\\n\", v->type, *(long long *)p);")
c_e("        else fprintf(stderr, \"<%s null>\\n\", v->type);")
c_e("    } else fprintf(stderr, \"<%s>\\n\", v->type);")
c_e("}")
c_e("static int kshana_dbg_show(const char *name) {")
c_e("    for (int f = kshana_dbg_depth - 1; f >= 0; f--)")
c_e("        for (int k = 0; k < kshana_dbg_frames[f].nvars; k++)")
c_e("            if (!strcmp(kshana_dbg_frames[f].vars[k].name, name)) {")
c_e("                kshana_dbg_print_var(&kshana_dbg_frames[f].vars[k]);")
c_e("                return 1;")
c_e("            }")
c_e("    return 0;")
c_e("}")
c_e("static void kshana_dbg_prompt(int line, const char *fn) {")
c_e("    fprintf(stderr, \"kdbg: stopped at line %d in %s\\n\", line, fn);")
c_e("    for (;;) {")
c_e("        fprintf(stderr, \"(kdbg) \");")
c_e("        fflush(stderr);")
c_e("        char buf[512];")
c_e("        if (!fgets(buf, sizeof buf, stdin)) {")
c_e("            fprintf(stderr, \"\\nkdbg: stdin EOF, continuing\\n\");")
c_e("            kshana_dbg_on = 0;")
c_e("            kshana_dbg_mode = 0;")
c_e("            return;")
c_e("        }")
c_e("        char *p = buf;")
c_e("        while (*p == ' ' || *p == '\\t') p++;")
c_e("        char *end = p + strlen(p);")
c_e("        while (end > p && (end[-1] == '\\n' || end[-1] == '\\r' || end[-1] == ' ' || end[-1] == '\\t')) *--end = 0;")
c_e("        if (!*p) continue;")
c_e("        char *arg = p;")
c_e("        while (*arg && *arg != ' ' && *arg != '\\t') arg++;")
c_e("        if (*arg) { *arg = 0; arg++; while (*arg == ' ' || *arg == '\\t') arg++; }")
c_e("        if (!strcmp(p, \"c\") || !strcmp(p, \"continue\")) { kshana_dbg_mode = 0; return; }")
c_e("        if (!strcmp(p, \"s\") || !strcmp(p, \"step\")) { kshana_dbg_mode = 1; return; }")
c_e("        if (!strcmp(p, \"n\") || !strcmp(p, \"next\")) {")
c_e("            kshana_dbg_mode = 2;")
c_e("            kshana_dbg_next_depth = kshana_rt_stack_depth;")
c_e("            return;")
c_e("        }")
c_e("        if (!strcmp(p, \"q\") || !strcmp(p, \"quit\")) {")
c_e("            fprintf(stderr, \"kdbg: quit\\n\");")
c_e("            exit(0);")
c_e("        }")
c_e("        if (!strcmp(p, \"b\") || !strcmp(p, \"break\")) {")
c_e("            if (*arg) { kshana_dbg_add_bp(arg); fprintf(stderr, \"kdbg: breakpoint set: %s\\n\", arg); }")
c_e("            else fprintf(stderr, \"kdbg: usage: b <line|function>\\n\");")
c_e("            continue;")
c_e("        }")
c_e("        if (!strcmp(p, \"clear\") || !strcmp(p, \"delete\")) {")
c_e("            if (*arg) { kshana_dbg_clear_bp(arg); fprintf(stderr, \"kdbg: breakpoint cleared: %s\\n\", arg); }")
c_e("            else fprintf(stderr, \"kdbg: usage: clear <line|function>\\n\");")
c_e("            continue;")
c_e("        }")
c_e("        if (!strcmp(p, \"info\")) {")
c_e("            for (int k = 0; k < kshana_dbg_bp_nline; k++)")
c_e("                fprintf(stderr, \"kdbg: breakpoint line %d\\n\", kshana_dbg_bp_line[k]);")
c_e("            for (int k = 0; k < kshana_dbg_bp_nfn; k++)")
c_e("                fprintf(stderr, \"kdbg: breakpoint function %s\\n\", kshana_dbg_bp_fn[k]);")
c_e("            if (!kshana_dbg_bp_nline && !kshana_dbg_bp_nfn)")
c_e("                fprintf(stderr, \"kdbg: no breakpoints\\n\");")
c_e("            continue;")
c_e("        }")
c_e("        if (!strcmp(p, \"p\") || !strcmp(p, \"print\")) {")
c_e("            if (!*arg) fprintf(stderr, \"kdbg: usage: p <variable>\\n\");")
c_e("            else if (!kshana_dbg_show(arg))")
c_e("                fprintf(stderr, \"kdbg: no variable '%s' in scope\\n\", arg);")
c_e("            continue;")
c_e("        }")
c_e("        if (!strcmp(p, \"vars\") || !strcmp(p, \"locals\")) {")
c_e("            if (kshana_dbg_depth > 0) {")
c_e("                kshana_dbg_frame *fr = &kshana_dbg_frames[kshana_dbg_depth - 1];")
c_e("                for (int k = 0; k < fr->nvars; k++) kshana_dbg_print_var(&fr->vars[k]);")
c_e("                if (!fr->nvars) fprintf(stderr, \"kdbg: no variables in %s\\n\", fr->fn);")
c_e("            }")
c_e("            continue;")
c_e("        }")
c_e("        if (!strcmp(p, \"bt\") || !strcmp(p, \"backtrace\") || !strcmp(p, \"where\")) {")
c_e("            for (int f = kshana_dbg_depth - 1; f >= 0; f--)")
c_e("                fprintf(stderr, \"#%d %s line %d\\n\", kshana_dbg_depth - 1 - f,")
c_e("                        kshana_dbg_frames[f].fn, kshana_dbg_frames[f].line);")
c_e("            continue;")
c_e("        }")
c_e("        if (!strcmp(p, \"h\") || !strcmp(p, \"help\")) {")
c_e("            fprintf(stderr, \"kdbg: b <line|fn> | clear <line|fn> | info | c | s | n | p <var> | vars | bt | q\\n\");")
c_e("            continue;")
c_e("        }")
c_e("        fprintf(stderr, \"kdbg: unknown command '%s' (help)\\n\", p);")
c_e("    }")
c_e("}")
c_e("static void kshana_dbg_enter(const char *fn, int line) {")
c_e("    kshana_dbg_init();")
c_e("    if (!kshana_dbg_on) return;")
c_e("    if (kshana_dbg_depth > 0) kshana_dbg_frames[kshana_dbg_depth - 1].line = line;")
c_e("    if (!kshana_dbg_started) {")
c_e("        kshana_dbg_started = 1;")
c_e("        kshana_dbg_prompt(line, fn);")
c_e("        return;")
c_e("    }")
c_e("    for (int k = 0; k < kshana_dbg_bp_nfn; k++)")
c_e("        if (!strcmp(kshana_dbg_bp_fn[k], fn)) { kshana_dbg_prompt(line, fn); return; }")
c_e("}")
c_e("static void kshana_trace_line(int line) {")
c_e("    if (kshana_rt_debug > 0) fprintf(stderr, \"DBG line %d\\n\", line);")
c_e("    kshana_dbg_init();")
c_e("    if (!kshana_dbg_on) return;")
c_e("    while (kshana_dbg_depth > kshana_rt_stack_depth && kshana_dbg_depth > 0) kshana_dbg_depth--;")
c_e("    if (kshana_dbg_depth > 0) kshana_dbg_frames[kshana_dbg_depth - 1].line = line;")
c_e("    const char *fn = kshana_dbg_depth > 0 ? kshana_dbg_frames[kshana_dbg_depth - 1].fn : \"main\";")
c_e("    if (kshana_dbg_mode == 1) { kshana_dbg_mode = 0; kshana_dbg_prompt(line, fn); return; }")
c_e("    if (kshana_dbg_mode == 2 && kshana_rt_stack_depth <= kshana_dbg_next_depth) {")
c_e("        kshana_dbg_mode = 0; kshana_dbg_prompt(line, fn); return;")
c_e("    }")
c_e("    for (int k = 0; k < kshana_dbg_bp_nline; k++)")
c_e("        if (kshana_dbg_bp_line[k] == line) { kshana_dbg_prompt(line, fn); return; }")
c_e("}")
c_e("static const char *kshana_fn_name(const void *ret, int *line) {")
c_e("    const kshana_fn_ent *best = 0;")
c_e("    int k;")
c_e("    if (!kshana_fn_table) return 0;")
c_e("    for (k = 0; k < kshana_fn_count; k++) {")
c_e("        if (kshana_fn_table[k].addr <= ret && (!best || kshana_fn_table[k].addr > best->addr)) best = &kshana_fn_table[k];")
c_e("    }")
c_e("    if (!best || !best->name[0]) return 0;")
c_e("    if ((const char *)ret - (const char *)best->addr > 4194304) return 0;")
c_e("    *line = best->line;")
c_e("    return best->name;")
c_e("}")
c_e("static int kshana_collect_stack(const char **names, int *lines, int max) {")
c_e("    int n = 0;")
c_e("#if defined(__GNUC__) || defined(__clang__)")
c_e("    void **fp = (void **)__builtin_frame_address(0);")
c_e("    int depth;")
c_e("    for (depth = 0; fp && depth < 512 && n < max; depth++) {")
c_e("        void *ret;")
c_e("        void **next;")
c_e("        int line = 0;")
c_e("        const char *name;")
c_e("        if (((unsigned long)fp & 7) != 0) break;")
c_e("        ret = fp[1];")
c_e("        next = (void **)fp[0];")
c_e("        name = ret ? kshana_fn_name((const char *)ret - 1, &line) : 0;")
c_e("        if (name) { names[n] = name; lines[n] = line; n++; if (strcmp(name, \"main\") == 0) break; }")
c_e("        if (!next || next <= fp) break;")
c_e("        if ((char *)next - (char *)fp > 16777216) break;")
c_e("        fp = next;")
c_e("    }")
c_e("#endif")
c_e("    if (n == 0 && kshana_rt_stack_depth > 0) {")
c_e("        int k;")
c_e("        for (k = kshana_rt_stack_depth - 1; k >= 0 && n < max; k--) { names[n] = kshana_rt_stack_fn[k]; lines[n] = kshana_rt_stack_line[k]; n++; }")
c_e("    }")
c_e("    return n;")
c_e("}")
c_e("static const char *kshana_stack_str(void) {")
c_e("    const char *names[256];")
c_e("    int lines[256];")
c_e("    int n = kshana_collect_stack(names, lines, 256);")
c_e("    kshana_sb b = {0, 0, 0};")
c_e("    char tmp[64];")
c_e("    int k;")
c_e("    for (k = n - 1; k >= 0; k--) {")
c_e("        if (k < n - 1) kshana_sb_puts(&b, \" > \");")
c_e("        kshana_sb_puts(&b, names[k]);")
c_e("        snprintf(tmp, sizeof(tmp), \":%d\", lines[k]);")
c_e("        kshana_sb_puts(&b, tmp);")
c_e("    }")
c_e("    return kshana_sb_done(&b);")
c_e("}")
c_e("static const char *kshana_trace(void) {")
c_e("    if (kshana_rt_ex_stack[0]) return kshana_rt_ex_stack;")
c_e("    return kshana_stack_str();")
c_e("}")
c_e("static const char *kshana_stack_json(void) {")
c_e("    const char *names[256];")
c_e("    int lines[256];")
c_e("    int n = kshana_collect_stack(names, lines, 256);")
c_e("    kshana_sb b = {0, 0, 0};")
c_e("    char tmp[64];")
c_e("    int k;")
c_e("    kshana_sb_putc(&b, '[');")
c_e("    for (k = n - 1; k >= 0; k--) {")
c_e("        if (k < n - 1) kshana_sb_putc(&b, ',');")
c_e("        kshana_sb_putc(&b, '\"');")
c_e("        kshana_sb_puts(&b, names[k]);")
c_e("        snprintf(tmp, sizeof(tmp), \":%d\", lines[k]);")
c_e("        kshana_sb_puts(&b, tmp);")
c_e("        kshana_sb_putc(&b, '\"');")
c_e("    }")
c_e("    kshana_sb_putc(&b, ']');")
c_e("    return kshana_sb_done(&b);")
c_e("}")
c_e("static void kshana_rt_error(const char *code, const char *msg, int line) {")
c_e("    kshana_rt_ex = msg;")
c_e("    kshana_rt_ex_stack = kshana_stack_str();")
c_e("    if (kshana_try_depth > 0) {")
c_e("        kshana_try_depth--;")
c_e("        kshana_rt_stack_depth = kshana_rt_stack_at_try[kshana_try_depth];")
c_e("        longjmp(kshana_try_stack[kshana_try_depth], 1);")
c_e("    }")
c_e("    fprintf(stderr, \"{\\\"ok\\\":false,\\\"error\\\":{\\\"code\\\":\\\"%s\\\",\\\"severity\\\":\\\"error\\\",\\\"message\\\":\\\"%s\\\",\\\"line\\\":%d,\\\"stack\\\":%s}}\\n\",")
c_e("            code, kshana_jesc(msg), line, kshana_stack_json());")
c_e("    exit(1);")
c_e("}")
c_e("static void kshana_thr(const char *msg) { kshana_rt_error(\"R199\", msg, 0); }")
c_e("static const char *kshana_ex(void) { return kshana_rt_ex; }")
c_e("/* ---- v6.6 stack guard: deep recursion -> structured R110, not SIGSEGV.")
c_e("   Handler runs on an alternate signal stack (the real stack is full).")
c_e("   POSIX only; Windows keeps the OS default. --fast tail calls avoid")
c_e("   the overflow entirely for tail-recursive functions. */")
c_e("#ifndef _WIN32")
c_e("static void kshana_segv_handler(int sig) {")
c_e("    (void)sig;")
c_e("    static const char msg[] = \"{\\\"ok\\\":false,\\\"error\\\":{\\\"code\\\":\\\"R110\\\",\\\"severity\\\":\\\"error\\\",\\\"message\\\":\\\"stack overflow (deep recursion) or invalid memory access; tail-recursive code can use --fast\\\",\\\"line\\\":0,\\\"stack\\\":[]}}\\n\";")
c_e("    ssize_t w = write(2, msg, sizeof(msg) - 1); (void)w;")
c_e("    _exit(1);")
c_e("}")
c_e("static char kshana_altstack[65536];")
c_e("#endif")
c_e("static void kshana_guard_install(void) {")
c_e("#ifndef _WIN32")
c_e("    stack_t ss; ss.ss_sp = kshana_altstack; ss.ss_size = sizeof(kshana_altstack); ss.ss_flags = 0;")
c_e("    sigaltstack(&ss, NULL);")
c_e("    struct sigaction sa; memset(&sa, 0, sizeof(sa));")
c_e("    sa.sa_handler = kshana_segv_handler; sa.sa_flags = SA_ONSTACK;")
c_e("    sigaction(SIGSEGV, &sa, NULL);")
c_e("    sigaction(SIGBUS, &sa, NULL);")
c_e("#endif")
c_e("}")
c_e("static long long kshana_idiv(long long a, long long b, int line) {")
c_e("    if (!b) kshana_rt_error(\"R103\", \"division by zero\", line);")
c_e("    if (a == LLONG_MIN && b == -1) return a;")
c_e("    return a / b;")
c_e("}")
c_e("static long long kshana_imod(long long a, long long b, int line) {")
c_e("    if (!b) kshana_rt_error(\"R103\", \"modulo by zero\", line);")
c_e("    if (a == LLONG_MIN && b == -1) return 0;")
c_e("    return a % b;")
c_e("}")
c_e("/* ---- v6 math ---- */")
c_e("static double kshana_sin(double x) { return sin(x); }")
c_e("static double kshana_cos(double x) { return cos(x); }")
c_e("static double kshana_tan(double x) { return tan(x); }")
c_e("static double kshana_asin(double x) { return asin(x); }")
c_e("static double kshana_acos(double x) { return acos(x); }")
c_e("static double kshana_atan(double x) { return atan(x); }")
c_e("static double kshana_atan2(double y, double x) { return atan2(y, x); }")
c_e("static double kshana_log(double x) { return log(x); }")
c_e("static double kshana_log10(double x) { return log10(x); }")
c_e("static double kshana_exp(double x) { return exp(x); }")
c_e("static double kshana_sinh(double x) { return sinh(x); }")
c_e("static double kshana_cosh(double x) { return cosh(x); }")
c_e("static double kshana_tanh(double x) { return tanh(x); }")
c_e("static double kshana_hypot(double x, double y) { return hypot(x, y); }")
c_e("static long long kshana_sgn(double x) { return (x > 0) - (x < 0); }")
c_e("static long long kshana_clamp_i(long long x, long long lo, long long hi) {")
c_e("    if (hi < lo) { long long t = lo; lo = hi; hi = t; }")
c_e("    return x < lo ? lo : (x > hi ? hi : x);")
c_e("}")
c_e("static double kshana_clamp_f(double x, double lo, double hi) {")
c_e("    if (hi < lo) { double t = lo; lo = hi; hi = t; }")
c_e("    return x < lo ? lo : (x > hi ? hi : x);")
c_e("}")
c_e("/* ---- v6 strings ---- */")
c_e("static const char *kshana_padl(const char *s, long long w, const char *c) {")
c_e("    long long n = (long long)strlen(s);")
c_e("    if (w <= n) return s;")
c_e("    if (w > (long long)((size_t)-1 / 2)) kshana_oom();")
c_e("    char ch = c[0] ? c[0] : ' ';")
c_e("    char *r = (char *)kshana_alloc((size_t)w + 1);")
c_e("    memset(r, ch, (size_t)(w - n));")
c_e("    memcpy(r + (w - n), s, (size_t)n + 1);")
c_e("    return r;")
c_e("}")
c_e("static const char *kshana_padr(const char *s, long long w, const char *c) {")
c_e("    long long n = (long long)strlen(s);")
c_e("    if (w <= n) return s;")
c_e("    if (w > (long long)((size_t)-1 / 2)) kshana_oom();")
c_e("    char ch = c[0] ? c[0] : ' ';")
c_e("    char *r = (char *)kshana_alloc((size_t)w + 1);")
c_e("    memcpy(r, s, (size_t)n);")
c_e("    memset(r + n, ch, (size_t)(w - n));")
c_e("    r[w] = 0;")
c_e("    return r;")
c_e("}")
c_e("static const char *kshana_rpt(const char *s, long long count) {")
c_e("    if (count <= 0) return \"\";")
c_e("    size_t n = strlen(s);")
c_e("    if (n && (size_t)count > ((size_t)-1 / 2) / n) kshana_oom();")
c_e("    char *r = (char *)kshana_alloc(n * (size_t)count + 1);")
c_e("    for (long long k = 0; k < count; k++) memcpy(r + (size_t)k * n, s, n);")
c_e("    r[n * (size_t)count] = 0;")
c_e("    return r;")
c_e("}")
c_e("static const char *kshana_rvs(const char *s) {")
c_e("    size_t n = strlen(s);")
c_e("    char *r = (char *)kshana_alloc(n + 1);")
c_e("    for (size_t k = 0; k < n; k++) r[k] = s[n - 1 - k];")
c_e("    r[n] = 0;")
c_e("    return r;")
c_e("}")
c_e("static long long kshana_cnt(const char *s, const char *sub) {")
c_e("    size_t m = strlen(sub);")
c_e("    if (!m) return 0;")
c_e("    long long count = 0;")
c_e("    size_t n = strlen(s);")
c_e("    const char *p = s;")
c_e("    if (m == 1) {")
c_e("        while ((p = (const char *)memchr(p, sub[0], (size_t)(s + n - p))) != NULL) { count++; p++; }")
c_e("        return count;")
c_e("    }")
c_e("    /* first-byte scan + memcmp beats strstr/memchr when matches are")
c_e("       dense (measured ~2-4x on the string benchmark) */")
c_e("    for (p = s; p + m <= s + n; p++) {")
c_e("        if (p[0] == sub[0] && memcmp(p, sub, m) == 0) { count++; p += m - 1; }")
c_e("    }")
c_e("    return count;")
c_e("}")
c_e("static const char *kshana_cap(const char *s) {")
c_e("    char *r = (char *)kshana_strdup_n(s, strlen(s));")
c_e("    if (r[0] >= 'a' && r[0] <= 'z') r[0] = (char)(r[0] - 32);")
c_e("    return r;")
c_e("}")
c_e("static const char *kshana_ttl(const char *s) {")
c_e("    char *r = (char *)kshana_strdup_n(s, strlen(s));")
c_e("    int start = 1;")
c_e("    for (size_t k = 0; r[k]; k++) {")
c_e("        if (r[k] == ' ' || r[k] == '\\t' || r[k] == '\\n') { start = 1; continue; }")
c_e("        if (start && r[k] >= 'a' && r[k] <= 'z') r[k] = (char)(r[k] - 32);")
c_e("        else if (!start && r[k] >= 'A' && r[k] <= 'Z') r[k] = (char)(r[k] + 32);")
c_e("        start = 0;")
c_e("    }")
c_e("    return r;")
c_e("}")
c_e("/* ---- v6 files / paths / process ---- */")
c_e("static long long kshana_fsz(const char *path) {")
c_e("    struct stat st;")
c_e("    if (stat(path, &st) != 0) { kshana_rt_file_err = \"cannot stat file\"; return -1; }")
c_e("    kshana_rt_file_err = \"\";")
c_e("    return (long long)st.st_size;")
c_e("}")
c_e("static long long kshana_fmtm(const char *path) {")
c_e("    struct stat st;")
c_e("    if (stat(path, &st) != 0) { kshana_rt_file_err = \"cannot stat file\"; return -1; }")
c_e("    kshana_rt_file_err = \"\";")
c_e("    return (long long)st.st_mtime;")
c_e("}")
c_e("static const char *kshana_apth(const char *path) {")
c_e("#ifdef _WIN32")
c_e("    char full[4096];")
c_e("    if (_fullpath(full, path, sizeof full)) {")
c_e("        kshana_rt_file_err = \"\";")
c_e("        return kshana_strdup_n(full, strlen(full));")
c_e("    }")
c_e("#else")
c_e("    char *rp = realpath(path, NULL);")
c_e("    if (rp) {")
c_e("        const char *r = kshana_strdup_n(rp, strlen(rp));")
c_e("        free(rp);")
c_e("        kshana_rt_file_err = \"\";")
c_e("        return r;")
c_e("    }")
c_e("#endif")
c_e("    kshana_rt_file_err = \"path does not exist\";")
c_e("    if (path[0] == '/') return path;")
c_e("    kshana_sb b = {0, 0, 0};")
c_e("    kshana_sb_puts(&b, kshana_cwd());")
c_e("    kshana_sb_putc(&b, '/');")
c_e("    kshana_sb_puts(&b, path);")
c_e("    return kshana_sb_done(&b);")
c_e("}")
c_e("static const char *kshana_home(void) {")
c_e("    const char *v = getenv(\"HOME\");")
c_e("#ifdef _WIN32")
c_e("    if (!v || !v[0]) v = getenv(\"USERPROFILE\");")
c_e("#endif")
c_e("    return v ? v : \"\";")
c_e("}")
c_e("static const char *kshana_tmpd(void) {")
c_e("    const char *v = getenv(\"TMPDIR\");")
c_e("#ifdef _WIN32")
c_e("    if (!v || !v[0]) v = getenv(\"TEMP\");")
c_e("    if (!v || !v[0]) v = getenv(\"TMP\");")
c_e("#endif")
c_e("    return (v && v[0]) ? v : \"/tmp\";")
c_e("}")
c_e("static const char *kshana_exe(void) {")
c_e("    return kshana_rt_argc > 0 ? kshana_rt_argv[0] : \"\";")
c_e("}")
c_e("static void kshana_slp(long long ms) {")
c_e("    if (ms <= 0 || kshana_hush_flag) return;")
c_e("    struct timespec ts;")
c_e("    ts.tv_sec = (time_t)(ms / 1000);")
c_e("    ts.tv_nsec = (long)(ms % 1000) * 1000000L;")
c_e("    nanosleep(&ts, NULL);")
c_e("}")
c_e("static long long kshana_nproc(void) {")
c_e("#ifdef _WIN32")
c_e("    const char *v = getenv(\"NUMBER_OF_PROCESSORS\");")
c_e("    long n = v ? atol(v) : 1;")
c_e("#else")
c_e("    long n = sysconf(_SC_NPROCESSORS_ONLN);")
c_e("#endif")
c_e("    return n > 0 ? (long long)n : 1;")
c_e("}")
c_e("static const char *kshana_uuid(void) {")
c_e("    unsigned long long a = kshana_rng_next();")
c_e("    unsigned long long b = kshana_rng_next();")
c_e("    char *r = (char *)kshana_alloc(37);")
c_e("    snprintf(r, 37, \"%08llx-%04llx-4%03llx-%llx%03llx-%012llx\",")
c_e("             a >> 32, (a >> 16) & 0xffffULL, a & 0xfffULL,")
c_e("             8ULL | ((b >> 60) & 3ULL), (b >> 48) & 0xfffULL,")
c_e("             b & 0xffffffffffffULL);")
c_e("    return r;")
c_e("}")
c_e("/* ---- v6 HTTP with headers (curl subprocess) ---- */")
c_e("static const char *kshana_http_h(const char *url, const char *body, int is_post, kshana_arr_s *headers, int head_only) {")
c_e("    if (kshana_hush_flag && is_post) { kshana_rt_file_err = \"\"; return \"\"; }")
c_e("    kshana_sb b = {0, 0, 0};")
c_e("    kshana_sb_puts(&b, \"curl -g -sS -L -m 30 --proto '=http,https' --proto-redir '=http,https'\");")
c_e("    if (head_only) kshana_sb_puts(&b, \" -I\");")
c_e("    if (headers) {")
c_e("        for (long long k = 0; k < headers->len; k++) {")
c_e("            if (strchr(headers->data[k], 13) || strchr(headers->data[k], 10)) {")
c_e("                kshana_rt_file_err = \"invalid header (CR/LF)\"; return \"\"; }")
c_e("            kshana_sb_puts(&b, \" -H \");")
c_e("            kshana_sb_puts(&b, kshana_shq(headers->data[k]));")
c_e("        }")
c_e("    }")
c_e("    if (is_post) {")
c_e("        kshana_sb_puts(&b, \" --data-binary @-\");")
c_e("    }")
c_e("    kshana_sb_puts(&b, \" -- \");")
c_e("    kshana_sb_puts(&b, kshana_shq(url));")
c_e("    kshana_sb_puts(&b, \" 2>/dev/null\");")
c_e("    long long code = 0;")
c_e("    const char *out = kshana_capture_stdin(kshana_sb_done(&b), body, &code);")
c_e("    kshana_rt_file_err = code == 0 ? \"\" : \"http request failed (curl missing or network error)\";")
c_e("    return out;")
c_e("}")
c_e("static const char *kshana_hgeth(const char *url, kshana_arr_s *headers) {")
c_e("    return kshana_http_h(url, \"\", 0, headers, 0);")
c_e("}")
c_e("static const char *kshana_hposth(const char *url, const char *body, kshana_arr_s *headers) {")
c_e("    return kshana_http_h(url, body, 1, headers, 0);")
c_e("}")
c_e("static const char *kshana_hhead(const char *url) {")
c_e("    return kshana_http_h(url, \"\", 0, NULL, 1);")
c_e("}")
c_e("/* ---- v6 crypto: SHA-256 + MD5 (own implementation, no OpenSSL) ---- */")
c_e("static const unsigned int kshana_sha_k[64] = {0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};")
c_e("static unsigned int kshana_rotr(unsigned int x, int n) { return (x >> n) | (x << (32 - n)); }")
c_e("static const char *kshana_sha256(const char *s) {")
c_e("    unsigned int h[8] = {0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};")
c_e("    size_t len = strlen(s);")
c_e("    size_t total = ((len + 9 + 63) / 64) * 64;")
c_e("    unsigned char *msg = (unsigned char *)kshana_alloc(total);")
c_e("    memcpy(msg, s, len);")
c_e("    msg[len] = 0x80;")
c_e("    memset(msg + len + 1, 0, total - len - 1);")
c_e("    unsigned long long bits = (unsigned long long)len * 8;")
c_e("    for (int k = 0; k < 8; k++) msg[total - 1 - k] = (unsigned char)(bits >> (8 * k));")
c_e("    for (size_t off = 0; off < total; off += 64) {")
c_e("        unsigned int w[64];")
c_e("        for (int k = 0; k < 16; k++)")
c_e("            w[k] = ((unsigned int)msg[off + 4*k] << 24) | ((unsigned int)msg[off + 4*k + 1] << 16) | ((unsigned int)msg[off + 4*k + 2] << 8) | (unsigned int)msg[off + 4*k + 3];")
c_e("        for (int k = 16; k < 64; k++) {")
c_e("            unsigned int s0 = kshana_rotr(w[k-15], 7) ^ kshana_rotr(w[k-15], 18) ^ (w[k-15] >> 3);")
c_e("            unsigned int s1 = kshana_rotr(w[k-2], 17) ^ kshana_rotr(w[k-2], 19) ^ (w[k-2] >> 10);")
c_e("            w[k] = w[k-16] + s0 + w[k-7] + s1;")
c_e("        }")
c_e("        unsigned int a=h[0],bb=h[1],c=h[2],d=h[3],e=h[4],f=h[5],g=h[6],hh=h[7];")
c_e("        for (int k = 0; k < 64; k++) {")
c_e("            unsigned int s1 = kshana_rotr(e, 6) ^ kshana_rotr(e, 11) ^ kshana_rotr(e, 25);")
c_e("            unsigned int ch = (e & f) ^ (~e & g);")
c_e("            unsigned int t1 = hh + s1 + ch + kshana_sha_k[k] + w[k];")
c_e("            unsigned int s0 = kshana_rotr(a, 2) ^ kshana_rotr(a, 13) ^ kshana_rotr(a, 22);")
c_e("            unsigned int maj = (a & bb) ^ (a & c) ^ (bb & c);")
c_e("            unsigned int t2 = s0 + maj;")
c_e("            hh=g; g=f; f=e; e=d+t1; d=c; c=bb; bb=a; a=t1+t2;")
c_e("        }")
c_e("        h[0]+=a; h[1]+=bb; h[2]+=c; h[3]+=d; h[4]+=e; h[5]+=f; h[6]+=g; h[7]+=hh;")
c_e("    }")
c_e("    char *r = (char *)kshana_alloc(65);")
c_e("    for (int k = 0; k < 8; k++) snprintf(r + 8*k, 9, \"%08x\", h[k]);")
c_e("    return r;")
c_e("}")
c_e("/* SHA-1 (v7.4): websocket Sec-WebSocket-Accept + general digest.")
c_e("   Legacy hash -- collision-broken, do not use for security. */")
c_e("static const char *kshana_sha1(const char *s) {")
c_e("    unsigned int h[5] = {0x67452301,0xEFCDAB89,0x98BADCFE,0x10325476,0xC3D2E1F0};")
c_e("    size_t len = strlen(s);")
c_e("    size_t total = ((len + 9 + 63) / 64) * 64;")
c_e("    unsigned char *msg = (unsigned char *)kshana_alloc(total);")
c_e("    memcpy(msg, s, len); msg[len] = 0x80;")
c_e("    memset(msg + len + 1, 0, total - len - 1);")
c_e("    unsigned long long bits = (unsigned long long)len * 8;")
c_e("    for (int k = 0; k < 8; k++) msg[total - 1 - k] = (unsigned char)(bits >> (8 * k));")
c_e("    for (size_t off = 0; off < total; off += 64) {")
c_e("        unsigned int w[80];")
c_e("        for (int k = 0; k < 16; k++)")
c_e("            w[k] = ((unsigned int)msg[off + 4*k] << 24) | ((unsigned int)msg[off + 4*k + 1] << 16) | ((unsigned int)msg[off + 4*k + 2] << 8) | (unsigned int)msg[off + 4*k + 3];")
c_e("        for (int k = 16; k < 80; k++) { unsigned int x = w[k-3] ^ w[k-8] ^ w[k-14] ^ w[k-16]; w[k] = (x << 1) | (x >> 31); }")
c_e("        unsigned int a=h[0],b=h[1],c=h[2],d=h[3],e=h[4];")
c_e("        for (int k = 0; k < 80; k++) {")
c_e("            unsigned int f, kk;")
c_e("            if (k < 20) { f = (b & c) | (~b & d); kk = 0x5A827999; }")
c_e("            else if (k < 40) { f = b ^ c ^ d; kk = 0x6ED9EBA1; }")
c_e("            else if (k < 60) { f = (b & c) | (b & d) | (c & d); kk = 0x8F1BBCDC; }")
c_e("            else { f = b ^ c ^ d; kk = 0xCA62C1D6; }")
c_e("            unsigned int tmp = ((a << 5) | (a >> 27)) + f + e + kk + w[k];")
c_e("            e = d; d = c; c = (b << 30) | (b >> 2); b = a; a = tmp;")
c_e("        }")
c_e("        h[0]+=a; h[1]+=b; h[2]+=c; h[3]+=d; h[4]+=e;")
c_e("    }")
c_e("    char *r = (char *)kshana_alloc(41);")
c_e("    for (int k = 0; k < 5; k++) snprintf(r + 8*k, 9, \"%08x\", h[k]);")
c_e("    return r;")
c_e("}")
c_e("static const unsigned int kshana_md5_k[64] = {0xd76aa478,0xe8c7b756,0x242070db,0xc1bdceee,0xf57c0faf,0x4787c62a,0xa8304613,0xfd469501,0x698098d8,0x8b44f7af,0xffff5bb1,0x895cd7be,0x6b901122,0xfd987193,0xa679438e,0x49b40821,0xf61e2562,0xc040b340,0x265e5a51,0xe9b6c7aa,0xd62f105d,0x02441453,0xd8a1e681,0xe7d3fbc8,0x21e1cde6,0xc33707d6,0xf4d50d87,0x455a14ed,0xa9e3e905,0xfcefa3f8,0x676f02d9,0x8d2a4c8a,0xfffa3942,0x8771f681,0x6d9d6122,0xfde5380c,0xa4beea44,0x4bdecfa9,0xf6bb4b60,0xbebfbc70,0x289b7ec6,0xeaa127fa,0xd4ef3085,0x04881d05,0xd9d4d039,0xe6db99e5,0x1fa27cf8,0xc4ac5665,0xf4292244,0x432aff97,0xab9423a7,0xfc93a039,0x655b59c3,0x8f0ccc92,0xffeff47d,0x85845dd1,0x6fa87e4f,0xfe2ce6e0,0xa3014314,0x4e0811a1,0xf7537e82,0xbd3af235,0x2ad7d2bb,0xeb86d391};")
c_e("static const int kshana_md5_s[64] = {7,12,17,22,7,12,17,22,7,12,17,22,7,12,17,22,5,9,14,20,5,9,14,20,5,9,14,20,5,9,14,20,4,11,16,23,4,11,16,23,4,11,16,23,4,11,16,23,6,10,15,21,6,10,15,21,6,10,15,21,6,10,15,21};")
c_e("static const char *kshana_md5(const char *s) {")
c_e("    unsigned int a0=0x67452301,b0=0xefcdab89,c0=0x98badcfe,d0=0x10325476;")
c_e("    size_t len = strlen(s);")
c_e("    size_t total = ((len + 9 + 63) / 64) * 64;")
c_e("    unsigned char *msg = (unsigned char *)kshana_alloc(total);")
c_e("    memcpy(msg, s, len);")
c_e("    msg[len] = 0x80;")
c_e("    memset(msg + len + 1, 0, total - len - 1);")
c_e("    unsigned long long bits = (unsigned long long)len * 8;")
c_e("    for (int k = 0; k < 8; k++) msg[total - 8 + k] = (unsigned char)(bits >> (8 * k));")
c_e("    for (size_t off = 0; off < total; off += 64) {")
c_e("        unsigned int m[16];")
c_e("        for (int k = 0; k < 16; k++)")
c_e("            m[k] = (unsigned int)msg[off + 4*k] | ((unsigned int)msg[off + 4*k + 1] << 8) | ((unsigned int)msg[off + 4*k + 2] << 16) | ((unsigned int)msg[off + 4*k + 3] << 24);")
c_e("        unsigned int a=a0,b=b0,c=c0,d=d0;")
c_e("        for (int k = 0; k < 64; k++) {")
c_e("            unsigned int f; int g;")
c_e("            if (k < 16) { f = (b & c) | (~b & d); g = k; }")
c_e("            else if (k < 32) { f = (d & b) | (~d & c); g = (5*k + 1) % 16; }")
c_e("            else if (k < 48) { f = b ^ c ^ d; g = (3*k + 5) % 16; }")
c_e("            else { f = c ^ (b | ~d); g = (7*k) % 16; }")
c_e("            f = f + a + kshana_md5_k[k] + m[g];")
c_e("            a = d; d = c; c = b;")
c_e("            b = b + ((f << kshana_md5_s[k]) | (f >> (32 - kshana_md5_s[k])));")
c_e("        }")
c_e("        a0+=a; b0+=b; c0+=c; d0+=d;")
c_e("    }")
c_e("    unsigned int h[4] = {a0, b0, c0, d0};")
c_e("    char *r = (char *)kshana_alloc(33);")
c_e("    for (int k = 0; k < 4; k++)")
c_e("        snprintf(r + 8*k, 9, \"%02x%02x%02x%02x\", h[k] & 0xff, (h[k] >> 8) & 0xff, (h[k] >> 16) & 0xff, (h[k] >> 24) & 0xff);")
c_e("    return r;")
c_e("}")
c_e("/* ---- v6 base64 + hex ---- */")
c_e("static const char *kshana_b64e(const char *s) {")
c_e("    static const char *tab = \"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/\";")
c_e("    size_t n = strlen(s);")
c_e("    char *r = (char *)kshana_alloc(((n + 2) / 3) * 4 + 1);")
c_e("    size_t o = 0;")
c_e("    for (size_t k = 0; k < n; k += 3) {")
c_e("        unsigned int v = (unsigned char)s[k] << 16;")
c_e("        if (k + 1 < n) v |= (unsigned char)s[k + 1] << 8;")
c_e("        if (k + 2 < n) v |= (unsigned char)s[k + 2];")
c_e("        r[o++] = tab[(v >> 18) & 63];")
c_e("        r[o++] = tab[(v >> 12) & 63];")
c_e("        r[o++] = k + 1 < n ? tab[(v >> 6) & 63] : '=';")
c_e("        r[o++] = k + 2 < n ? tab[v & 63] : '=';")
c_e("    }")
c_e("    r[o] = 0;")
c_e("    kshana_rt_file_err = \"\";")
c_e("    return r;")
c_e("}")
c_e("static int kshana_b64val(char c) {")
c_e("    if (c >= 'A' && c <= 'Z') return c - 'A';")
c_e("    if (c >= 'a' && c <= 'z') return c - 'a' + 26;")
c_e("    if (c >= '0' && c <= '9') return c - '0' + 52;")
c_e("    if (c == '+') return 62;")
c_e("    if (c == '/') return 63;")
c_e("    return -1;")
c_e("}")
c_e("static const char *kshana_b64d(const char *s) {")
c_e("    size_t n = strlen(s);")
c_e("    char *r = (char *)kshana_alloc(n + 1);")
c_e("    size_t o = 0;")
c_e("    unsigned int acc = 0;")
c_e("    int nbits = 0;")
c_e("    for (size_t k = 0; k < n; k++) {")
c_e("        if (s[k] == '=' || s[k] == ' ' || s[k] == '\\n' || s[k] == '\\r' || s[k] == '\\t') continue;")
c_e("        int v = kshana_b64val(s[k]);")
c_e("        if (v < 0) { kshana_rt_file_err = \"invalid base64\"; return \"\"; }")
c_e("        acc = (acc << 6) | (unsigned int)v;")
c_e("        nbits += 6;")
c_e("        if (nbits >= 8) {")
c_e("            nbits -= 8;")
c_e("            r[o++] = (char)((acc >> nbits) & 0xff);")
c_e("        }")
c_e("    }")
c_e("    r[o] = 0;")
c_e("    kshana_rt_file_err = \"\";")
c_e("    return r;")
c_e("}")
c_e("static const char *kshana_hex(const char *s) {")
c_e("    size_t n = strlen(s);")
c_e("    char *r = (char *)kshana_alloc(n * 2 + 1);")
c_e("    for (size_t k = 0; k < n; k++) snprintf(r + 2*k, 3, \"%02x\", (unsigned char)s[k]);")
c_e("    r[n * 2] = 0;")
c_e("    kshana_rt_file_err = \"\";")
c_e("    return r;")
c_e("}")
c_e("static int kshana_hexval(char c) {")
c_e("    if (c >= '0' && c <= '9') return c - '0';")
c_e("    if (c >= 'a' && c <= 'f') return c - 'a' + 10;")
c_e("    if (c >= 'A' && c <= 'F') return c - 'A' + 10;")
c_e("    return -1;")
c_e("}")
c_e("static const char *kshana_unhex(const char *s) {")
c_e("    size_t n = strlen(s);")
c_e("    if (n % 2) { kshana_rt_file_err = \"invalid hex (odd length)\"; return \"\"; }")
c_e("    char *r = (char *)kshana_alloc(n / 2 + 1);")
c_e("    for (size_t k = 0; k < n; k += 2) {")
c_e("        int hi = kshana_hexval(s[k]), lo = kshana_hexval(s[k + 1]);")
c_e("        if (hi < 0 || lo < 0) { kshana_rt_file_err = \"invalid hex\"; return \"\"; }")
c_e("        r[k / 2] = (char)(hi * 16 + lo);")
c_e("    }")
c_e("    r[n / 2] = 0;")
c_e("    kshana_rt_file_err = \"\";")
c_e("    return r;")
c_e("}")
c_e("/* ---- v6 interactive I/O (REPL) ---- */")
c_e("static const char *kshana_rln(void) {")
c_e("    size_t cap = 256, len = 0;")
c_e("    char *line = (char *)malloc(cap);")
c_e("    if (!line) { kshana_rt_file_err = \"eof\"; return \"\"; }")
c_e("    for (;;) {")
c_e("        if (!fgets(line + len, (int)(cap - len), stdin)) {")
c_e("            if (len == 0) { free(line); kshana_rt_file_err = \"eof\"; return \"\"; }")
c_e("            break;")
c_e("        }")
c_e("        len += strlen(line + len);")
c_e("        if (len > 0 && line[len - 1] == '\\n') break;")
c_e("        if (len + 1 < cap) break;")
c_e("        cap *= 2;")
c_e("        char *nl2 = (char *)realloc(line, cap);")
c_e("        if (!nl2) break;")
c_e("        line = nl2;")
c_e("    }")
c_e("    while (len > 0 && (line[len - 1] == '\\n' || line[len - 1] == '\\r')) line[--len] = 0;")
c_e("    const char *r = kshana_strdup_n(line, len);")
c_e("    free(line);")
c_e("    kshana_rt_file_err = \"\";")
c_e("    return r;")
c_e("}")
c_e("static const char *kshana_rdb(long long n) {")
c_e("    if (n <= 0) { kshana_rt_file_err = \"\"; return \"\"; }")
c_e("    char *buf = (char *)malloc((size_t)n + 1);")
c_e("    if (!buf) { kshana_rt_file_err = \"eof\"; return \"\"; }")
c_e("    size_t got = 0;")
c_e("    while (got < (size_t)n) {")
c_e("        size_t r = fread(buf + got, 1, (size_t)n - got, stdin);")
c_e("        if (r == 0) break;")
c_e("        got += r;")
c_e("    }")
c_e("    buf[got] = 0;")
c_e("    kshana_rt_file_err = got < (size_t)n ? \"eof\" : \"\";")
c_e("    const char *r = kshana_strdup_n(buf, got);")
c_e("    free(buf);")
c_e("    return r;")
c_e("}")
c_e("static int kshana_tty(void) { return isatty(0) ? 1 : 0; }")
c_e("static void kshana_out(const char *s) { if (kshana_hush_flag) return; fputs(s, stdout); fflush(stdout); }")
c_e("/* ---- v6 concurrency: pthread spawn/join, $f(i):i functions ---- */")
c_e("typedef struct kshana_spn_slot { pthread_t th; long long (*fn)(long long); long long arg; long long result; int used; volatile int done; } kshana_spn_slot;")
c_e("static kshana_spn_slot kshana_spn_slots[256];")
c_e("static void *kshana_spn_run(void *p) {")
c_e("    kshana_spn_slot *slot = (kshana_spn_slot *)p;")
c_e("    slot->result = slot->fn(slot->arg);")
c_e("    slot->done = 1;")
c_e("    return NULL;")
c_e("}")
c_e("static long long kshana_spn(void *fn, long long arg) {")
c_e("    for (int k = 0; k < 256; k++) {")
c_e("        if (!kshana_spn_slots[k].used) {")
c_e("            kshana_spn_slots[k].used = 1;")
c_e("            kshana_spn_slots[k].fn = (long long (*)(long long))fn;")
c_e("            kshana_spn_slots[k].arg = arg;")
c_e("            kshana_spn_slots[k].result = 0;")
c_e("            kshana_spn_slots[k].done = 0;")
c_e("            if (pthread_create(&kshana_spn_slots[k].th, NULL, kshana_spn_run, &kshana_spn_slots[k]) != 0) {")
c_e("                kshana_spn_slots[k].used = 0;")
c_e("                kshana_rt_file_err = \"cannot start thread\";")
c_e("                return -1;")
c_e("            }")
c_e("            kshana_rt_file_err = \"\";")
c_e("            return k;")
c_e("        }")
c_e("    }")
c_e("    kshana_rt_file_err = \"too many threads (max 256 live)\";")
c_e("    return -1;")
c_e("}")
c_e("static long long kshana_thr_join(long long id) {")
c_e("    if (id < 0 || id >= 256 || !kshana_spn_slots[id].used) {")
c_e("        kshana_rt_file_err = \"invalid thread handle\";")
c_e("        return 0;")
c_e("    }")
c_e("    pthread_join(kshana_spn_slots[id].th, NULL);")
c_e("    kshana_spn_slots[id].used = 0;")
c_e("    kshana_rt_file_err = \"\";")
c_e("    return kshana_spn_slots[id].result;")
c_e("}")
c_e("/* ---- v6.1 locks + channels (pthreads) ----")
c_e("   Locks are ERRORCHECK mutexes: recursive lock / foreign unlock is a")
c_e("   structured R106 instead of a silent deadlock. Channels are bounded")
c_e("   (cap > 0) or rendezvous (cap == 0), int values, close wakes everyone:")
c_e("   blocked/future senders get R107, receivers drain then get R107.")
c_e("   Timeout variants return false / [0,0] with fe() set instead. */")
c_e("static pthread_mutex_t kshana_sync_mu = PTHREAD_MUTEX_INITIALIZER;")
c_e("typedef struct { pthread_mutex_t mu; int used; } kshana_lock_slot;")
c_e("static kshana_lock_slot kshana_locks[256];")
c_e("static long long kshana_lnew(void) {")
c_e("    pthread_mutex_lock(&kshana_sync_mu);")
c_e("    for (int k = 0; k < 256; k++) if (!kshana_locks[k].used) {")
c_e("        pthread_mutexattr_t at; pthread_mutexattr_init(&at);")
c_e("        pthread_mutexattr_settype(&at, PTHREAD_MUTEX_ERRORCHECK);")
c_e("        pthread_mutex_init(&kshana_locks[k].mu, &at);")
c_e("        pthread_mutexattr_destroy(&at);")
c_e("        kshana_locks[k].used = 1;")
c_e("        pthread_mutex_unlock(&kshana_sync_mu);")
c_e("        kshana_rt_file_err = \"\"; return k;")
c_e("    }")
c_e("    pthread_mutex_unlock(&kshana_sync_mu);")
c_e("    kshana_rt_file_err = \"too many locks (max 256)\"; return -1;")
c_e("}")
c_e("static kshana_lock_slot *kshana_lock_at(long long id, int line) {")
c_e("    if (id < 0 || id >= 256 || !kshana_locks[id].used)")
c_e("        kshana_rt_error(\"R105\", \"invalid lock handle\", line);")
c_e("    return &kshana_locks[id];")
c_e("}")
c_e("static void kshana_lock(long long id, int line) {")
c_e("    if (pthread_mutex_lock(&kshana_lock_at(id, line)->mu) != 0)")
c_e("        kshana_rt_error(\"R106\", \"deadlock: lock already held by this thread\", line);")
c_e("}")
c_e("static void kshana_unlock(long long id, int line) {")
c_e("    if (pthread_mutex_unlock(&kshana_lock_at(id, line)->mu) != 0)")
c_e("        kshana_rt_error(\"R106\", \"unlock of a lock not held by this thread\", line);")
c_e("}")
c_e("static int kshana_ltry(long long id) {")
c_e("    if (id < 0 || id >= 256 || !kshana_locks[id].used) {")
c_e("        kshana_rt_file_err = \"invalid lock handle\"; return 0;")
c_e("    }")
c_e("    if (pthread_mutex_trylock(&kshana_locks[id].mu) == 0) {")
c_e("        kshana_rt_file_err = \"\"; return 1;")
c_e("    }")
c_e("    kshana_rt_file_err = \"lock is held\"; return 0;")
c_e("}")
c_e("typedef struct { pthread_mutex_t mu; pthread_cond_t not_full; pthread_cond_t not_empty; long long *buf; long long cap; long long head; long long len; long long slot; long long gen; int has_slot; int used; int closed; int is_str; } kshana_chan;")
c_e("static kshana_chan kshana_chans[256];")
c_e("static long long kshana_chnew(long long cap, int line) {")
c_e("    if (cap < 0 || cap > 1000000)")
c_e("        kshana_rt_error(\"R105\", \"channel capacity must be between 0 and 1000000\", line);")
c_e("    pthread_mutex_lock(&kshana_sync_mu);")
c_e("    for (int k = 0; k < 256; k++) if (!kshana_chans[k].used) {")
c_e("        kshana_chan *c = &kshana_chans[k];")
c_e("        pthread_mutex_init(&c->mu, NULL);")
c_e("        pthread_cond_init(&c->not_full, NULL);")
c_e("        pthread_cond_init(&c->not_empty, NULL);")
c_e("        c->buf = cap ? (long long *)kshana_alloc(sizeof(long long) * (size_t)cap) : NULL;")
c_e("        c->cap = cap; c->head = 0; c->len = 0; c->slot = 0; c->gen = 0;")
c_e("        c->has_slot = 0; c->closed = 0; c->used = 1; c->is_str = 0;")
c_e("        pthread_mutex_unlock(&kshana_sync_mu);")
c_e("        kshana_rt_file_err = \"\"; return k;")
c_e("    }")
c_e("    pthread_mutex_unlock(&kshana_sync_mu);")
c_e("    kshana_rt_file_err = \"too many channels (max 256)\"; return -1;")
c_e("}")
c_e("static kshana_chan *kshana_chan_at(long long id, int line) {")
c_e("    if (id < 0 || id >= 256 || !kshana_chans[id].used)")
c_e("        kshana_rt_error(\"R105\", \"invalid channel handle\", line);")
c_e("    return &kshana_chans[id];")
c_e("}")
c_e("static struct timespec kshana_deadline(long long ms) {")
c_e("    struct timespec ts; clock_gettime(CLOCK_REALTIME, &ts);")
c_e("    if (ms < 0) ms = 0;")
c_e("    ts.tv_sec += ms / 1000;")
c_e("    ts.tv_nsec += (ms % 1000) * 1000000L;")
c_e("    if (ts.tv_nsec >= 1000000000L) { ts.tv_sec++; ts.tv_nsec -= 1000000000L; }")
c_e("    return ts;")
c_e("}")
c_e("static int kshana_chsend2(long long id, long long v, long long ms, int timed, int line) {")
c_e("    kshana_chan *c = kshana_chan_at(id, line);")
c_e("    struct timespec dl = kshana_deadline(ms);")
c_e("    pthread_mutex_lock(&c->mu);")
c_e("    if (c->cap > 0) {")
c_e("        while (c->len == c->cap && !c->closed) {")
c_e("            int r = timed ? pthread_cond_timedwait(&c->not_full, &c->mu, &dl)")
c_e("                          : pthread_cond_wait(&c->not_full, &c->mu);")
c_e("            if (timed && r == ETIMEDOUT && c->len == c->cap && !c->closed) {")
c_e("                pthread_mutex_unlock(&c->mu);")
c_e("                kshana_rt_file_err = \"channel send timed out\"; return 0;")
c_e("            }")
c_e("        }")
c_e("        if (c->closed) {")
c_e("            pthread_mutex_unlock(&c->mu);")
c_e("            kshana_rt_file_err = \"send on closed channel\";")
c_e("            if (timed) return 0;")
c_e("            kshana_rt_error(\"R107\", \"send on closed channel\", line);")
c_e("        }")
c_e("        c->buf[(c->head + c->len) % c->cap] = v; c->len++;")
c_e("        pthread_cond_signal(&c->not_empty);")
c_e("        pthread_mutex_unlock(&c->mu);")
c_e("        kshana_rt_file_err = \"\"; return 1;")
c_e("    }")
c_e("    while (c->has_slot && !c->closed) {")
c_e("        int r = timed ? pthread_cond_timedwait(&c->not_full, &c->mu, &dl)")
c_e("                      : pthread_cond_wait(&c->not_full, &c->mu);")
c_e("        if (timed && r == ETIMEDOUT && c->has_slot && !c->closed) {")
c_e("            pthread_mutex_unlock(&c->mu);")
c_e("            kshana_rt_file_err = \"channel send timed out\"; return 0;")
c_e("        }")
c_e("    }")
c_e("    if (c->closed) {")
c_e("        pthread_mutex_unlock(&c->mu);")
c_e("        kshana_rt_file_err = \"send on closed channel\";")
c_e("        if (timed) return 0;")
c_e("        kshana_rt_error(\"R107\", \"send on closed channel\", line);")
c_e("    }")
c_e("    c->slot = v; c->has_slot = 1; long long mygen = ++c->gen;")
c_e("    pthread_cond_signal(&c->not_empty);")
c_e("    while (c->has_slot && c->gen == mygen && !c->closed) {")
c_e("        int r = timed ? pthread_cond_timedwait(&c->not_full, &c->mu, &dl)")
c_e("                      : pthread_cond_wait(&c->not_full, &c->mu);")
c_e("        if (timed && r == ETIMEDOUT && c->has_slot && c->gen == mygen && !c->closed) {")
c_e("            c->has_slot = 0;")
c_e("            pthread_cond_broadcast(&c->not_empty);")
c_e("            pthread_mutex_unlock(&c->mu);")
c_e("            kshana_rt_file_err = \"channel send timed out\"; return 0;")
c_e("        }")
c_e("    }")
c_e("    if (c->has_slot && c->gen == mygen) {")
c_e("        c->has_slot = 0;")
c_e("        pthread_mutex_unlock(&c->mu);")
c_e("        kshana_rt_file_err = \"send on closed channel\";")
c_e("        if (timed) return 0;")
c_e("        kshana_rt_error(\"R107\", \"send on closed channel\", line);")
c_e("    }")
c_e("    pthread_mutex_unlock(&c->mu);")
c_e("    kshana_rt_file_err = \"\"; return 1;")
c_e("}")
c_e("static int kshana_chrecv2(long long id, long long ms, int timed, int line, long long *out) {")
c_e("    kshana_chan *c = kshana_chan_at(id, line);")
c_e("    struct timespec dl = kshana_deadline(ms);")
c_e("    pthread_mutex_lock(&c->mu);")
c_e("    if (c->cap > 0) {")
c_e("        while (c->len == 0 && !c->closed) {")
c_e("            int r = timed ? pthread_cond_timedwait(&c->not_empty, &c->mu, &dl)")
c_e("                          : pthread_cond_wait(&c->not_empty, &c->mu);")
c_e("            if (timed && r == ETIMEDOUT && c->len == 0 && !c->closed) {")
c_e("                pthread_mutex_unlock(&c->mu);")
c_e("                kshana_rt_file_err = \"channel receive timed out\"; return 0;")
c_e("            }")
c_e("        }")
c_e("        if (c->len == 0) {")
c_e("            pthread_mutex_unlock(&c->mu);")
c_e("            kshana_rt_file_err = \"receive on closed channel\";")
c_e("            if (timed) return 0;")
c_e("            kshana_rt_error(\"R107\", \"receive on closed channel\", line);")
c_e("        }")
c_e("        *out = c->buf[c->head]; c->head = (c->head + 1) % c->cap; c->len--;")
c_e("        pthread_cond_signal(&c->not_full);")
c_e("        pthread_mutex_unlock(&c->mu);")
c_e("        kshana_rt_file_err = \"\"; return 1;")
c_e("    }")
c_e("    while (!c->has_slot && !c->closed) {")
c_e("        int r = timed ? pthread_cond_timedwait(&c->not_empty, &c->mu, &dl)")
c_e("                      : pthread_cond_wait(&c->not_empty, &c->mu);")
c_e("        if (timed && r == ETIMEDOUT && !c->has_slot && !c->closed) {")
c_e("            pthread_mutex_unlock(&c->mu);")
c_e("            kshana_rt_file_err = \"channel receive timed out\"; return 0;")
c_e("        }")
c_e("    }")
c_e("    if (!c->has_slot) {")
c_e("        pthread_mutex_unlock(&c->mu);")
c_e("        kshana_rt_file_err = \"receive on closed channel\";")
c_e("        if (timed) return 0;")
c_e("        kshana_rt_error(\"R107\", \"receive on closed channel\", line);")
c_e("    }")
c_e("    *out = c->slot; c->has_slot = 0;")
c_e("    pthread_cond_signal(&c->not_full);")
c_e("    pthread_mutex_unlock(&c->mu);")
c_e("    kshana_rt_file_err = \"\"; return 1;")
c_e("}")
c_e("/* ---- v6.6 string channels: same queue, pointer stored in the slot.")
c_e("   Kind is fixed at creation; mixing int/string ops is R111. */")
c_e("static void kshana_chan_kind(long long id, int line, int is_str) {")
c_e("    kshana_chan *c = kshana_chan_at(id, line);")
c_e("    if (c->is_str != is_str)")
c_e("        kshana_rt_error(\"R111\", is_str ? \"string channel operation on an int channel (use chnews)\" : \"int channel operation on a string channel (use chnew)\", line);")
c_e("}")
c_e("static long long kshana_chnews(long long cap, int line) {")
c_e("    long long id = kshana_chnew(cap, line);")
c_e("    if (id >= 0) kshana_chans[id].is_str = 1;")
c_e("    return id;")
c_e("}")
c_e("static void kshana_chsends(long long id, const char *v, int line) {")
c_e("    kshana_chan_kind(id, line, 1);")
c_e("    kshana_chsend2(id, (long long)(size_t)v, 0, 0, line);")
c_e("}")
c_e("static int kshana_chsendts(long long id, const char *v, long long ms, int line) {")
c_e("    kshana_chan_kind(id, line, 1);")
c_e("    return kshana_chsend2(id, (long long)(size_t)v, ms, 1, line);")
c_e("}")
c_e("static const char *kshana_chrecvs(long long id, int line) {")
c_e("    kshana_chan_kind(id, line, 1);")
c_e("    long long v = 0; kshana_chrecv2(id, 0, 0, line, &v);")
c_e("    return (const char *)(size_t)v;")
c_e("}")
c_e("static kshana_arr_s *kshana_chrecvts(long long id, long long ms, int line) {")
c_e("    kshana_chan_kind(id, line, 1);")
c_e("    long long v = 0;")
c_e("    int ok = kshana_chrecv2(id, ms, 1, line, &v);")
c_e("    return kshana_arr_s_of(2, ok ? \"1\" : \"0\", ok ? (const char *)(size_t)v : \"\");")
c_e("}")
c_e("static void kshana_chsend(long long id, long long v, int line) {")
c_e("    kshana_chan_kind(id, line, 0);")
c_e("    kshana_chsend2(id, v, 0, 0, line);")
c_e("}")
c_e("static int kshana_chsendt(long long id, long long v, long long ms, int line) {")
c_e("    kshana_chan_kind(id, line, 0);")
c_e("    return kshana_chsend2(id, v, ms, 1, line);")
c_e("}")
c_e("static long long kshana_chrecv(long long id, int line) {")
c_e("    kshana_chan_kind(id, line, 0);")
c_e("    long long v = 0; kshana_chrecv2(id, 0, 0, line, &v); return v;")
c_e("}")
c_e("static kshana_arr_i *kshana_chrecvt(long long id, long long ms, int line) {")
c_e("    kshana_chan_kind(id, line, 0);")
c_e("    long long v = 0;")
c_e("    int ok = kshana_chrecv2(id, ms, 1, line, &v);")
c_e("    return kshana_arr_i_of(2, (long long)ok, v);")
c_e("}")
c_e("static void kshana_chclose(long long id, int line) {")
c_e("    kshana_chan *c = kshana_chan_at(id, line);")
c_e("    pthread_mutex_lock(&c->mu);")
c_e("    c->closed = 1;")
c_e("    pthread_cond_broadcast(&c->not_full);")
c_e("    pthread_cond_broadcast(&c->not_empty);")
c_e("    pthread_mutex_unlock(&c->mu);")
c_e("    kshana_rt_file_err = \"\";")
c_e("}")
c_e("/* ---- v6.7 futures: ui handle over the spn thread slots. fut() starts")
c_e("   $f(i):i on a thread; await() joins (consumes the future), awaitt()")
c_e("   polls with a timeout ([1,value] / [0,0]), futdone() peeks, futall()")
c_e("   joins an aui in order, futrace() joins the first to finish (the")
c_e("   others keep running and stay awaitable). Single-await: awaiting a")
c_e("   consumed/invalid future returns 0 with fe() set. ---- */")
c_e("static void kshana_fut_sleep(long long ms) {")
c_e("    struct timespec ts;")
c_e("    ts.tv_sec = (time_t)(ms / 1000);")
c_e("    ts.tv_nsec = (long)(ms % 1000) * 1000000L;")
c_e("    nanosleep(&ts, NULL);")
c_e("}")
c_e("static long long kshana_fut(void *fn, long long arg) {")
c_e("    if (kshana_hush_flag) { kshana_rt_file_err = \"hush: future not started\"; return -1; }")
c_e("    return kshana_spn(fn, arg);")
c_e("}")
c_e("static int kshana_futsdone(long long id);")
c_e("static int kshana_futdone(long long id) {")
c_e("    if (id >= 1000000) return kshana_futsdone(id);")
c_e("    if (id < 0 || id >= 256 || !kshana_spn_slots[id].used) return 0;")
c_e("    return kshana_spn_slots[id].done ? 1 : 0;")
c_e("}")
c_e("static long long kshana_await(long long id) {")
c_e("    if (id < 0) { kshana_rt_file_err = \"invalid future\"; return 0; }")
c_e("    return kshana_thr_join(id);")
c_e("}")
c_e("static kshana_arr_i *kshana_awaitt(long long id, long long ms) {")
c_e("    long long waited = 0;")
c_e("    while (!kshana_futdone(id)) {")
c_e("        if (id < 0 || id >= 256 || !kshana_spn_slots[id].used) {")
c_e("            kshana_rt_file_err = \"invalid future\";")
c_e("            return kshana_arr_i_of(2, 0LL, 0LL);")
c_e("        }")
c_e("        if (waited >= ms) {")
c_e("            kshana_rt_file_err = \"timeout\";")
c_e("            return kshana_arr_i_of(2, 0LL, 0LL);")
c_e("        }")
c_e("        kshana_fut_sleep(1);")
c_e("        waited++;")
c_e("    }")
c_e("    kshana_rt_file_err = \"\";")
c_e("    return kshana_arr_i_of(2, 1LL, kshana_thr_join(id));")
c_e("}")
c_e("typedef struct { long long len; long long cap; int owned; long long *data; } kshana_arr_ll;")
c_e("static kshana_arr_i *kshana_futall(void *vp) {")
c_e("    kshana_arr_ll *a = (kshana_arr_ll *)vp;")
c_e("    kshana_arr_i *r = kshana_arr_i_new();")
c_e("    long long n = a ? a->len : 0;")
c_e("    for (long long k = 0; k < n; k++)")
c_e("        kshana_push_i(r, kshana_await(a->data[k]));")
c_e("    return r;")
c_e("}")
c_e("static long long kshana_futrace(void *vp) {")
c_e("    kshana_arr_ll *a = (kshana_arr_ll *)vp;")
c_e("    long long n = a ? a->len : 0;")
c_e("    if (n == 0) { kshana_rt_file_err = \"futrace: empty futures\"; return 0; }")
c_e("    for (;;) {")
c_e("        int any = 0;")
c_e("        for (long long k = 0; k < n; k++) {")
c_e("            long long id = a->data[k];")
c_e("            if (id >= 0 && id < 256 && kshana_spn_slots[id].used) {")
c_e("                any = 1;")
c_e("                if (kshana_spn_slots[id].done) return kshana_thr_join(id);")
c_e("            }")
c_e("        }")
c_e("        if (!any) { kshana_rt_file_err = \"invalid future\"; return 0; }")
c_e("        kshana_fut_sleep(1);")
c_e("    }")
c_e("}")
c_e("/* ---- v6.7 UTF-8 codepoint strings. Strings stay byte strings; these")
c_e("   builtins decode UTF-8 (Hindi/Devanagari text = 3 bytes per codepoint).")
c_e("   Invalid bytes decode as one U+FFFD-sized step of 1 byte so ulen/uat")
c_e("   never crash; uvalid() reports strict validity. Indices are codepoint")
c_e("   indices, negative counts from the end (uat/ucode), uslice clamps. ---- */")
c_e("static long long kshana_u8_decode(const unsigned char *s, long long *cp) {")
c_e("    unsigned char c = s[0];")
c_e("    if (c < 0x80) { *cp = c; return 1; }")
c_e("    if ((c & 0xE0) == 0xC0 && (s[1] & 0xC0) == 0x80) {")
c_e("        long long v = ((long long)(c & 0x1F) << 6) | (s[1] & 0x3F);")
c_e("        if (v >= 0x80) { *cp = v; return 2; }")
c_e("    }")
c_e("    if ((c & 0xF0) == 0xE0 && (s[1] & 0xC0) == 0x80 && (s[2] & 0xC0) == 0x80) {")
c_e("        long long v = ((long long)(c & 0x0F) << 12) | ((long long)(s[1] & 0x3F) << 6) | (s[2] & 0x3F);")
c_e("        if (v >= 0x800 && !(v >= 0xD800 && v <= 0xDFFF)) { *cp = v; return 3; }")
c_e("    }")
c_e("    if ((c & 0xF8) == 0xF0 && (s[1] & 0xC0) == 0x80 && (s[2] & 0xC0) == 0x80 && (s[3] & 0xC0) == 0x80) {")
c_e("        long long v = ((long long)(c & 0x07) << 18) | ((long long)(s[1] & 0x3F) << 12) | ((long long)(s[2] & 0x3F) << 6) | (s[3] & 0x3F);")
c_e("        if (v >= 0x10000 && v <= 0x10FFFF) { *cp = v; return 4; }")
c_e("    }")
c_e("    *cp = 0xFFFD;")
c_e("    return -1;")
c_e("}")
c_e("static long long kshana_ulen(const char *s) {")
c_e("    const unsigned char *p = (const unsigned char *)s;")
c_e("    long long n = 0;")
c_e("    while (*p) { long long cp; long long w = kshana_u8_decode(p, &cp); p += w > 0 ? w : 1; n++; }")
c_e("    return n;")
c_e("}")
c_e("static int kshana_uvalid(const char *s) {")
c_e("    const unsigned char *p = (const unsigned char *)s;")
c_e("    while (*p) { long long cp; long long w = kshana_u8_decode(p, &cp); if (w < 0) return 0; p += w; }")
c_e("    return 1;")
c_e("}")
c_e("static const unsigned char *kshana_u8_at(const char *s, long long idx, long long *w) {")
c_e("    long long n = kshana_ulen(s);")
c_e("    long long j = idx < 0 ? idx + n : idx;")
c_e("    if (j < 0 || j >= n) return NULL;")
c_e("    const unsigned char *p = (const unsigned char *)s;")
c_e("    for (long long k = 0; k < j; k++) { long long cp; long long d = kshana_u8_decode(p, &cp); p += d > 0 ? d : 1; }")
c_e("    long long cp; long long d = kshana_u8_decode(p, &cp);")
c_e("    *w = d > 0 ? d : 1;")
c_e("    return p;")
c_e("}")
c_e("static const char *kshana_uat(const char *s, long long idx) {")
c_e("    long long w = 0;")
c_e("    const unsigned char *p = kshana_u8_at(s, idx, &w);")
c_e("    if (!p) return \"\";")
c_e("    return kshana_strdup_n((const char *)p, (size_t)w);")
c_e("}")
c_e("static long long kshana_ucode(const char *s, long long idx) {")
c_e("    long long w = 0;")
c_e("    const unsigned char *p = kshana_u8_at(s, idx, &w);")
c_e("    if (!p) return -1;")
c_e("    long long cp; kshana_u8_decode(p, &cp);")
c_e("    return cp;")
c_e("}")
c_e("static const char *kshana_uchr(long long cp) {")
c_e("    char buf[8]; int n = 0;")
c_e("    if (cp < 0 || cp > 0x10FFFF || (cp >= 0xD800 && cp <= 0xDFFF)) return \"\";")
c_e("    if (cp < 0x80) buf[n++] = (char)cp;")
c_e("    else if (cp < 0x800) { buf[n++] = (char)(0xC0 | (cp >> 6)); buf[n++] = (char)(0x80 | (cp & 0x3F)); }")
c_e("    else if (cp < 0x10000) { buf[n++] = (char)(0xE0 | (cp >> 12)); buf[n++] = (char)(0x80 | ((cp >> 6) & 0x3F)); buf[n++] = (char)(0x80 | (cp & 0x3F)); }")
c_e("    else { buf[n++] = (char)(0xF0 | (cp >> 18)); buf[n++] = (char)(0x80 | ((cp >> 12) & 0x3F)); buf[n++] = (char)(0x80 | ((cp >> 6) & 0x3F)); buf[n++] = (char)(0x80 | (cp & 0x3F)); }")
c_e("    buf[n] = 0;")
c_e("    return kshana_strdup_n(buf, (size_t)n);")
c_e("}")
c_e("static const char *kshana_uslice(const char *s, long long lo, long long hi) {")
c_e("    long long n = kshana_ulen(s);")
c_e("    long long a = lo < 0 ? lo + n : lo;")
c_e("    long long b = hi < 0 ? hi + n : hi;")
c_e("    if (a < 0) a = 0;")
c_e("    if (b > n) b = n;")
c_e("    if (b <= a) return \"\";")
c_e("    const unsigned char *p = (const unsigned char *)s;")
c_e("    const unsigned char *start = p;")
c_e("    const unsigned char *end = p;")
c_e("    for (long long k = 0; k < n; k++) {")
c_e("        if (k == a) start = p;")
c_e("        long long cp; long long d = kshana_u8_decode(p, &cp);")
c_e("        p += d > 0 ? d : 1;")
c_e("        if (k == b - 1) end = p;")
c_e("    }")
c_e("    return kshana_strdup_n((const char *)start, (size_t)(end - start));")
c_e("}")
c_e("/* ---- v6.7 TCP sockets (POSIX + Winsock2 since v7.5). Error-as-value:")
c_e("   tcplisten/tcpaccept/tcpconnect return fd >= 0 or -1, tcpsend returns")
c_e("   bytes sent or -1, tcprecv returns \"\" on close/error, tcperr() gives")
c_e("   the last socket error (\"\" when ok), tcpport(fd) reads the bound port")
c_e("   (listen on port 0 for an ephemeral port). hush: no real sockets. ---- */")
c_e("static _Thread_local const char *kshana_rt_tcp_err = \"\";")
c_e("static const char *kshana_tcperr(void) { return kshana_rt_tcp_err; }")
c_e("#ifndef _WIN32")
c_e("static long long kshana_tcp_fail(void) {")
c_e("    const char *m = strerror(errno);")
c_e("    kshana_rt_tcp_err = kshana_strdup_n(m, strlen(m));")
c_e("    kshana_rt_file_err = kshana_rt_tcp_err;")
c_e("    return -1;")
c_e("}")
c_e("static long long kshana_tcplisten(long long port) {")
c_e("    if (kshana_hush_flag) { kshana_rt_tcp_err = \"hush: socket not opened\"; return -1; }")
c_e("    signal(SIGPIPE, SIG_IGN);")
c_e("    int fd = socket(AF_INET, SOCK_STREAM, 0);")
c_e("    if (fd < 0) return kshana_tcp_fail();")
c_e("    int one = 1;")
c_e("    setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));")
c_e("    struct sockaddr_in addr;")
c_e("    memset(&addr, 0, sizeof(addr));")
c_e("    addr.sin_family = AF_INET;")
c_e("    addr.sin_addr.s_addr = htonl(INADDR_ANY);")
c_e("    addr.sin_port = htons((unsigned short)port);")
c_e("    if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) != 0 || listen(fd, 128) != 0) {")
c_e("        long long r = kshana_tcp_fail();")
c_e("        close(fd);")
c_e("        return r;")
c_e("    }")
c_e("    kshana_rt_tcp_err = \"\";")
c_e("    return fd;")
c_e("}")
c_e("static long long kshana_tcpport(long long fd) {")
c_e("    struct sockaddr_in addr;")
c_e("    socklen_t len = sizeof(addr);")
c_e("    if (fd < 0 || getsockname((int)fd, (struct sockaddr *)&addr, &len) != 0)")
c_e("        return kshana_tcp_fail();")
c_e("    kshana_rt_tcp_err = \"\";")
c_e("    return ntohs(addr.sin_port);")
c_e("}")
c_e("static long long kshana_tcpaccept(long long srv) {")
c_e("    if (kshana_hush_flag) { kshana_rt_tcp_err = \"hush: socket not opened\"; return -1; }")
c_e("    int fd = accept((int)srv, NULL, NULL);")
c_e("    if (fd < 0) return kshana_tcp_fail();")
c_e("    kshana_rt_tcp_err = \"\";")
c_e("    return fd;")
c_e("}")
c_e("static long long kshana_tcpacceptt(long long srv, long long ms) {")
c_e("    if (kshana_hush_flag) { kshana_rt_tcp_err = \"hush: socket not opened\"; return -1; }")
c_e("    struct pollfd pfd;")
c_e("    pfd.fd = (int)srv; pfd.events = POLLIN; pfd.revents = 0;")
c_e("    int r = poll(&pfd, 1, (int)ms);")
c_e("    if (r == 0) { kshana_rt_tcp_err = \"timeout\"; kshana_rt_file_err = \"timeout\"; return -1; }")
c_e("    if (r < 0) return kshana_tcp_fail();")
c_e("    return kshana_tcpaccept(srv);")
c_e("}")
c_e("static long long kshana_tcpconnect(const char *host, long long port) {")
c_e("    if (kshana_hush_flag) { kshana_rt_tcp_err = \"hush: socket not opened\"; return -1; }")
c_e("    char portbuf[16];")
c_e("    snprintf(portbuf, sizeof(portbuf), \"%lld\", port);")
c_e("    struct addrinfo hints;")
c_e("    memset(&hints, 0, sizeof(hints));")
c_e("    hints.ai_family = AF_UNSPEC;")
c_e("    hints.ai_socktype = SOCK_STREAM;")
c_e("    struct addrinfo *res = NULL;")
c_e("    if (getaddrinfo(host, portbuf, &hints, &res) != 0) {")
c_e("        kshana_rt_tcp_err = \"cannot resolve host\";")
c_e("        kshana_rt_file_err = kshana_rt_tcp_err;")
c_e("        return -1;")
c_e("    }")
c_e("    int fd = -1;")
c_e("    for (struct addrinfo *ai = res; ai; ai = ai->ai_next) {")
c_e("        fd = socket(ai->ai_family, ai->ai_socktype, ai->ai_protocol);")
c_e("        if (fd < 0) continue;")
c_e("        if (connect(fd, ai->ai_addr, ai->ai_addrlen) == 0) break;")
c_e("        close(fd);")
c_e("        fd = -1;")
c_e("    }")
c_e("    freeaddrinfo(res);")
c_e("    if (fd < 0) return kshana_tcp_fail();")
c_e("    kshana_rt_tcp_err = \"\";")
c_e("    return fd;")
c_e("}")
c_e("static long long kshana_tcpsend(long long fd, const char *data) {")
c_e("    if (kshana_hush_flag) return (long long)strlen(data);")
c_e("    size_t n = strlen(data);")
c_e("    size_t sent = 0;")
c_e("    while (sent < n) {")
c_e("        ssize_t r = send((int)fd, data + sent, n - sent, 0);")
c_e("        if (r <= 0) return kshana_tcp_fail();")
c_e("        sent += (size_t)r;")
c_e("    }")
c_e("    kshana_rt_tcp_err = \"\";")
c_e("    return (long long)sent;")
c_e("}")
c_e("static const char *kshana_tcprecv(long long fd, long long max) {")
c_e("    if (max <= 0) max = 65536;")
c_e("    char *buf = (char *)kshana_alloc_raw((size_t)max + 1);")
c_e("    ssize_t r = recv((int)fd, buf, (size_t)max, 0);")
c_e("    if (r < 0) { kshana_tcp_fail(); return \"\"; }")
c_e("    if (r == 0) { kshana_rt_tcp_err = \"closed\"; kshana_rt_file_err = \"closed\"; return \"\"; }")
c_e("    buf[r] = 0;")
c_e("    kshana_rt_tcp_err = \"\";")
c_e("    return kshana_strdup_n(buf, (size_t)r);")
c_e("}")
c_e("/* Raw byte socket IO (v7.4): ai of 0-255, NUL-safe (websocket frames). */")
c_e("static long long kshana_tcpsendb(long long fd, kshana_arr_i *bytes) {")
c_e("    if (!bytes) return 0;")
c_e("    if (kshana_hush_flag) return bytes->len;")
c_e("    unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)(bytes->len ? bytes->len : 1));")
c_e("    for (long long k = 0; k < bytes->len; k++) buf[k] = (unsigned char)(bytes->data[k] & 255);")
c_e("    size_t sent = 0;")
c_e("    while (sent < (size_t)bytes->len) {")
c_e("        ssize_t r = send((int)fd, buf + sent, (size_t)bytes->len - sent, 0);")
c_e("        if (r <= 0) return kshana_tcp_fail();")
c_e("        sent += (size_t)r;")
c_e("    }")
c_e("    kshana_rt_tcp_err = \"\";")
c_e("    return (long long)sent;")
c_e("}")
c_e("static kshana_arr_i *kshana_tcprecvb(long long fd, long long max) {")
c_e("    if (max <= 0) max = 65536;")
c_e("    unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)max);")
c_e("    ssize_t r = recv((int)fd, buf, (size_t)max, 0);")
c_e("    kshana_arr_i *out = kshana_arr_i_new();")
c_e("    if (r < 0) { kshana_tcp_fail(); return out; }")
c_e("    if (r == 0) { kshana_rt_tcp_err = \"closed\"; kshana_rt_file_err = \"closed\"; return out; }")
c_e("    for (ssize_t k = 0; k < r; k++) kshana_push_i(out, (long long)buf[k]);")
c_e("    kshana_rt_tcp_err = \"\";")
c_e("    return out;")
c_e("}")
c_e("static int kshana_tcpclose(long long fd) {")
c_e("    if (fd < 0) return 0;")
c_e("    if (close((int)fd) != 0) { kshana_tcp_fail(); return 0; }")
c_e("    kshana_rt_tcp_err = \"\";")
c_e("    return 1;")
c_e("}")
c_e("#else")
c_e("/* Windows sockets (v7.5): real Winsock2 implementation. Handles are")
c_e("   SOCKET values carried in long long; WSAStartup is lazy + once.")
c_e("   Link: -lws2_32 (compiler adds it on Windows; pragma above for")
c_e("   MSVC/clang-cl). Compile-verified with zig cc x86_64-windows-gnu;")
c_e("   not yet run on a real Windows machine. */")
c_e("static int kshana_wsa_started = 0;")
c_e("static int kshana_wsa_init(void) {")
c_ei("if (kshana_wsa_started) return 1;",1)
c_ei("WSADATA wsa;",1)
c_ei("if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) {",1)
c_ei("kshana_rt_tcp_err = \"WSAStartup failed\";",2)
c_ei("kshana_rt_file_err = kshana_rt_tcp_err;",2)
c_ei("return 0;",2)
c_ei("}",1)
c_ei("kshana_wsa_started = 1;",1)
c_ei("return 1;",1)
c_e("}")
c_e("static long long kshana_tcp_fail(void) {")
c_ei("int code = WSAGetLastError();",1)
c_ei("char buf[256];",1)
c_ei("DWORD n = FormatMessageA(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS,",1)
c_ei("NULL, (DWORD)code, 0, buf, sizeof(buf), NULL);",2)
c_ei("if (n == 0) snprintf(buf, sizeof(buf), \"winsock error %d\", code);",1)
c_ei("while (n > 0 && (buf[n-1] == 13 || buf[n-1] == 10)) buf[--n] = 0;",1)
c_ei("kshana_rt_tcp_err = kshana_strdup_n(buf, strlen(buf));",1)
c_ei("kshana_rt_file_err = kshana_rt_tcp_err;",1)
c_ei("return -1;",1)
c_e("}")
c_e("static long long kshana_tcplisten(long long port) {")
c_ei("if (kshana_hush_flag) { kshana_rt_tcp_err = \"hush: socket not opened\"; return -1; }",1)
c_ei("if (!kshana_wsa_init()) return -1;",1)
c_ei("SOCKET fd = socket(AF_INET, SOCK_STREAM, 0);",1)
c_ei("if (fd == INVALID_SOCKET) return kshana_tcp_fail();",1)
c_ei("int one = 1;",1)
c_ei("setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, (const char *)&one, sizeof(one));",1)
c_ei("struct sockaddr_in addr;",1)
c_ei("memset(&addr, 0, sizeof(addr));",1)
c_ei("addr.sin_family = AF_INET;",1)
c_ei("addr.sin_addr.s_addr = htonl(INADDR_ANY);",1)
c_ei("addr.sin_port = htons((unsigned short)port);",1)
c_ei("if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) != 0 || listen(fd, 128) != 0) {",1)
c_ei("long long r = kshana_tcp_fail();",2)
c_ei("closesocket(fd);",2)
c_ei("return r;",2)
c_ei("}",1)
c_ei("kshana_rt_tcp_err = \"\";",1)
c_ei("return (long long)(uintptr_t)fd;",1)
c_e("}")
c_e("static long long kshana_tcpport(long long fd) {")
c_ei("if (!kshana_wsa_init()) return -1;",1)
c_ei("struct sockaddr_in addr;",1)
c_ei("int len = sizeof(addr);",1)
c_ei("if (fd < 0 || getsockname((SOCKET)(uintptr_t)fd, (struct sockaddr *)&addr, &len) != 0)",1)
c_ei("return kshana_tcp_fail();",2)
c_ei("kshana_rt_tcp_err = \"\";",1)
c_ei("return ntohs(addr.sin_port);",1)
c_e("}")
c_e("static long long kshana_tcpaccept(long long srv) {")
c_ei("if (kshana_hush_flag) { kshana_rt_tcp_err = \"hush: socket not opened\"; return -1; }",1)
c_ei("if (!kshana_wsa_init()) return -1;",1)
c_ei("SOCKET fd = accept((SOCKET)(uintptr_t)srv, NULL, NULL);",1)
c_ei("if (fd == INVALID_SOCKET) return kshana_tcp_fail();",1)
c_ei("kshana_rt_tcp_err = \"\";",1)
c_ei("return (long long)(uintptr_t)fd;",1)
c_e("}")
c_e("static long long kshana_tcpacceptt(long long srv, long long ms) {")
c_ei("if (kshana_hush_flag) { kshana_rt_tcp_err = \"hush: socket not opened\"; return -1; }",1)
c_ei("if (!kshana_wsa_init()) return -1;",1)
c_ei("fd_set rfds;",1)
c_ei("FD_ZERO(&rfds);",1)
c_ei("FD_SET((SOCKET)(uintptr_t)srv, &rfds);",1)
c_ei("struct timeval tv;",1)
c_ei("tv.tv_sec = (long)(ms / 1000);",1)
c_ei("tv.tv_usec = (long)((ms % 1000) * 1000);",1)
c_ei("int r = select(0, &rfds, NULL, NULL, ms < 0 ? NULL : &tv);",1)
c_ei("if (r == 0) { kshana_rt_tcp_err = \"timeout\"; kshana_rt_file_err = \"timeout\"; return -1; }",1)
c_ei("if (r < 0) return kshana_tcp_fail();",1)
c_ei("return kshana_tcpaccept(srv);",1)
c_e("}")
c_e("static long long kshana_tcpconnect(const char *host, long long port) {")
c_ei("if (kshana_hush_flag) { kshana_rt_tcp_err = \"hush: socket not opened\"; return -1; }",1)
c_ei("if (!kshana_wsa_init()) return -1;",1)
c_ei("char portbuf[16];",1)
c_ei("snprintf(portbuf, sizeof(portbuf), \"%lld\", port);",1)
c_ei("struct addrinfo hints;",1)
c_ei("memset(&hints, 0, sizeof(hints));",1)
c_ei("hints.ai_family = AF_UNSPEC;",1)
c_ei("hints.ai_socktype = SOCK_STREAM;",1)
c_ei("struct addrinfo *res = NULL;",1)
c_ei("if (getaddrinfo(host, portbuf, &hints, &res) != 0) {",1)
c_ei("kshana_rt_tcp_err = \"cannot resolve host\";",2)
c_ei("kshana_rt_file_err = kshana_rt_tcp_err;",2)
c_ei("return -1;",2)
c_ei("}",1)
c_ei("SOCKET fd = INVALID_SOCKET;",1)
c_ei("for (struct addrinfo *ai = res; ai; ai = ai->ai_next) {",1)
c_ei("fd = socket(ai->ai_family, ai->ai_socktype, ai->ai_protocol);",2)
c_ei("if (fd == INVALID_SOCKET) continue;",2)
c_ei("if (connect(fd, ai->ai_addr, (int)ai->ai_addrlen) == 0) break;",2)
c_ei("closesocket(fd);",2)
c_ei("fd = INVALID_SOCKET;",2)
c_ei("}",1)
c_ei("freeaddrinfo(res);",1)
c_ei("if (fd == INVALID_SOCKET) return kshana_tcp_fail();",1)
c_ei("kshana_rt_tcp_err = \"\";",1)
c_ei("return (long long)(uintptr_t)fd;",1)
c_e("}")
c_e("static long long kshana_tcpsend(long long fd, const char *data) {")
c_ei("if (kshana_hush_flag) return (long long)strlen(data);",1)
c_ei("size_t n = strlen(data);",1)
c_ei("size_t sent = 0;",1)
c_ei("while (sent < n) {",1)
c_ei("int r = send((SOCKET)(uintptr_t)fd, data + sent, (int)(n - sent), 0);",2)
c_ei("if (r <= 0) return kshana_tcp_fail();",2)
c_ei("sent += (size_t)r;",2)
c_ei("}",1)
c_ei("kshana_rt_tcp_err = \"\";",1)
c_ei("return (long long)sent;",1)
c_e("}")
c_e("static const char *kshana_tcprecv(long long fd, long long max) {")
c_ei("if (max <= 0) max = 65536;",1)
c_ei("char *buf = (char *)kshana_alloc_raw((size_t)max + 1);",1)
c_ei("int r = recv((SOCKET)(uintptr_t)fd, buf, (int)max, 0);",1)
c_ei("if (r < 0) { kshana_tcp_fail(); return \"\"; }",1)
c_ei("if (r == 0) { kshana_rt_tcp_err = \"closed\"; kshana_rt_file_err = \"closed\"; return \"\"; }",1)
c_ei("buf[r] = 0;",1)
c_ei("kshana_rt_tcp_err = \"\";",1)
c_ei("return kshana_strdup_n(buf, (size_t)r);",1)
c_e("}")
c_e("static long long kshana_tcpsendb(long long fd, kshana_arr_i *bytes) {")
c_ei("if (!bytes) return 0;",1)
c_ei("if (kshana_hush_flag) return bytes->len;",1)
c_ei("unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)(bytes->len ? bytes->len : 1));",1)
c_ei("for (long long k = 0; k < bytes->len; k++) buf[k] = (unsigned char)(bytes->data[k] & 255);",1)
c_ei("size_t sent = 0;",1)
c_ei("while (sent < (size_t)bytes->len) {",1)
c_ei("int r = send((SOCKET)(uintptr_t)fd, (const char *)buf + sent, (int)((size_t)bytes->len - sent), 0);",2)
c_ei("if (r <= 0) return kshana_tcp_fail();",2)
c_ei("sent += (size_t)r;",2)
c_ei("}",1)
c_ei("kshana_rt_tcp_err = \"\";",1)
c_ei("return (long long)sent;",1)
c_e("}")
c_e("static kshana_arr_i *kshana_tcprecvb(long long fd, long long max) {")
c_ei("if (max <= 0) max = 65536;",1)
c_ei("unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)max);",1)
c_ei("int r = recv((SOCKET)(uintptr_t)fd, (char *)buf, (int)max, 0);",1)
c_ei("kshana_arr_i *out = kshana_arr_i_new();",1)
c_ei("if (r < 0) { kshana_tcp_fail(); return out; }",1)
c_ei("if (r == 0) { kshana_rt_tcp_err = \"closed\"; kshana_rt_file_err = \"closed\"; return out; }",1)
c_ei("for (int k = 0; k < r; k++) kshana_push_i(out, (long long)buf[k]);",1)
c_ei("kshana_rt_tcp_err = \"\";",1)
c_ei("return out;",1)
c_e("}")
c_e("static int kshana_tcpclose(long long fd) {")
c_ei("if (fd < 0) return 0;",1)
c_ei("if (closesocket((SOCKET)(uintptr_t)fd) != 0) { kshana_tcp_fail(); return 0; }",1)
c_ei("kshana_rt_tcp_err = \"\";",1)
c_ei("return 1;",1)
c_e("}")
c_e("#endif")
c_e("/* ---- v6.8: assert, string futures (us), generic HTTP request, TLS via")
c_e("   dlopen(libssl), SQLite via dlopen(libsqlite3), profiling + coverage.")
c_e("   dlopen keeps the generated binary free of link-time -lssl/-lsqlite3:")
c_e("   the libraries are loaded only when a tls/sql builtin is first used,")
c_e("   and a missing library is an error-as-value (-1/false + tlserr/sqlerr),")
c_e("   never a link failure. hush: no threads/sockets/db/http side effects. ---- */")
c_e("static long long kshana_assert_count = 0;")
c_e("static int kshana_assert(long long cond, int line) {")
c_e("    if (kshana_hush_flag) return 1;")
c_e("    if (!cond) kshana_rt_error(\"R112\", \"assert failed\", line);")
c_e("    kshana_assert_count++;")
c_e("    return 1;")
c_e("}")
c_e("static int kshana_assertm(long long cond, const char *msg, int line) {")
c_e("    if (kshana_hush_flag) return 1;")
c_e("    if (!cond) kshana_rt_error(\"R112\", msg && msg[0] ? msg : \"assert failed\", line);")
c_e("    kshana_assert_count++;")
c_e("    return 1;")
c_e("}")
c_e("static const char *kshana_hreq(const char *method, const char *url, const char *body, kshana_arr_s *headers) {")
c_e("    if (kshana_hush_flag) { kshana_rt_file_err = \"\"; return \"\"; }")
c_e("    for (const char *p = method; *p; p++) {")
c_e("        int ok = (*p >= 'A' && *p <= 'Z') || (*p >= 'a' && *p <= 'z') || *p == '-';")
c_e("        if (!ok) { kshana_rt_file_err = \"invalid HTTP method\"; return \"\"; }")
c_e("    }")
c_e("    if (!method[0]) { kshana_rt_file_err = \"invalid HTTP method\"; return \"\"; }")
c_e("    kshana_sb b = {0, 0, 0};")
c_e("    kshana_sb_puts(&b, \"curl -g -sS -L -m 30 --proto '=http,https' --proto-redir '=http,https' -X \");")
c_e("    kshana_sb_puts(&b, method);")
c_e("    if (headers) {")
c_e("        for (long long k = 0; k < headers->len; k++) {")
c_e("            if (strchr(headers->data[k], 13) || strchr(headers->data[k], 10)) {")
c_e("                kshana_rt_file_err = \"invalid header (CR/LF)\"; return \"\"; }")
c_e("            kshana_sb_puts(&b, \" -H \");")
c_e("            kshana_sb_puts(&b, kshana_shq(headers->data[k]));")
c_e("        }")
c_e("    }")
c_e("    if (body && body[0]) {")
c_e("        kshana_sb_puts(&b, \" --data-binary @-\");")
c_e("    }")
c_e("    kshana_sb_puts(&b, \" -- \");")
c_e("    kshana_sb_puts(&b, kshana_shq(url));")
c_e("    kshana_sb_puts(&b, \" 2>/dev/null\");")
c_e("    long long code = 0;")
c_e("    const char *out = kshana_capture_stdin(kshana_sb_done(&b), body, &code);")
c_e("    kshana_rt_file_err = code == 0 ? \"\" : \"http request failed (curl missing or network error)\";")
c_e("    return out;")
c_e("}")
c_e("typedef const char *(*kshana_strfn)(const char *);")
c_e("typedef struct { pthread_t th; int used; volatile int done; kshana_strfn fn; const char *arg; const char *result; } kshana_futs_slot;")
c_e("static kshana_futs_slot kshana_futs_slots[256];")
c_e("static pthread_mutex_t kshana_futs_mu = PTHREAD_MUTEX_INITIALIZER;")
c_e("static void *kshana_futs_run(void *vp) {")
c_e("    kshana_futs_slot *s = (kshana_futs_slot *)vp;")
c_e("    s->result = s->fn(s->arg);")
c_e("    s->done = 1;")
c_e("    return NULL;")
c_e("}")
c_e("static long long kshana_futs(void *fn, const char *arg) {")
c_e("    if (kshana_hush_flag) { kshana_rt_file_err = \"hush: future not started\"; return -1; }")
c_e("    pthread_mutex_lock(&kshana_futs_mu);")
c_e("    long long id = -1;")
c_e("    for (long long k = 0; k < 256; k++) {")
c_e("        if (!kshana_futs_slots[k].used) { id = k; break; }")
c_e("    }")
c_e("    if (id < 0) {")
c_e("        pthread_mutex_unlock(&kshana_futs_mu);")
c_e("        kshana_rt_file_err = \"too many string futures (256)\";")
c_e("        return -1;")
c_e("    }")
c_e("    kshana_futs_slot *s = &kshana_futs_slots[id];")
c_e("    s->used = 1; s->done = 0; s->fn = (kshana_strfn)fn; s->arg = arg; s->result = \"\";")
c_e("    pthread_mutex_unlock(&kshana_futs_mu);")
c_e("    if (pthread_create(&s->th, NULL, kshana_futs_run, s) != 0) {")
c_e("        s->used = 0;")
c_e("        kshana_rt_file_err = \"cannot start thread\";")
c_e("        return -1;")
c_e("    }")
c_e("    kshana_rt_file_err = \"\";")
c_e("    return id + 1000000;")
c_e("}")
c_e("static int kshana_futsdone(long long id) {")
c_e("    long long k = id - 1000000;")
c_e("    if (k < 0 || k >= 256 || !kshana_futs_slots[k].used) return 0;")
c_e("    return kshana_futs_slots[k].done ? 1 : 0;")
c_e("}")
c_e("static const char *kshana_awaits(long long id) {")
c_e("    long long k = id - 1000000;")
c_e("    if (k < 0 || k >= 256 || !kshana_futs_slots[k].used) {")
c_e("        kshana_rt_file_err = \"invalid future\";")
c_e("        return \"\";")
c_e("    }")
c_e("    pthread_join(kshana_futs_slots[k].th, NULL);")
c_e("    const char *r = kshana_futs_slots[k].result;")
c_e("    kshana_futs_slots[k].used = 0;")
c_e("    kshana_rt_file_err = \"\";")
c_e("    return r ? r : \"\";")
c_e("}")
c_e("static kshana_arr_s *kshana_awaitts(long long id, long long ms) {")
c_e("    long long waited = 0;")
c_e("    while (!kshana_futsdone(id)) {")
c_e("        long long k = id - 1000000;")
c_e("        if (k < 0 || k >= 256 || !kshana_futs_slots[k].used) {")
c_e("            kshana_rt_file_err = \"invalid future\";")
c_e("            kshana_arr_s *r = kshana_arr_s_new();")
c_e("            kshana_push_s(r, \"0\"); kshana_push_s(r, \"\");")
c_e("            return r;")
c_e("        }")
c_e("        if (waited >= ms) {")
c_e("            kshana_rt_file_err = \"timeout\";")
c_e("            kshana_arr_s *r = kshana_arr_s_new();")
c_e("            kshana_push_s(r, \"0\"); kshana_push_s(r, \"\");")
c_e("            return r;")
c_e("        }")
c_e("        kshana_fut_sleep(1);")
c_e("        waited++;")
c_e("    }")
c_e("    kshana_arr_s *r = kshana_arr_s_new();")
c_e("    kshana_push_s(r, \"1\");")
c_e("    kshana_push_s(r, kshana_awaits(id));")
c_e("    return r;")
c_e("}")
c_e("static kshana_arr_s *kshana_futsall(void *vp) {")
c_e("    kshana_arr_ll *a = (kshana_arr_ll *)vp;")
c_e("    kshana_arr_s *r = kshana_arr_s_new();")
c_e("    long long n = a ? a->len : 0;")
c_e("    for (long long k = 0; k < n; k++)")
c_e("        kshana_push_s(r, kshana_awaits(a->data[k]));")
c_e("    return r;")
c_e("}")
c_e("static const char *kshana_futsrace(void *vp) {")
c_e("    kshana_arr_ll *a = (kshana_arr_ll *)vp;")
c_e("    long long n = a ? a->len : 0;")
c_e("    if (n == 0) { kshana_rt_file_err = \"futsrace: empty futures\"; return \"\"; }")
c_e("    for (;;) {")
c_e("        int any = 0;")
c_e("        for (long long k = 0; k < n; k++) {")
c_e("            long long id = a->data[k];")
c_e("            long long j = id - 1000000;")
c_e("            if (j >= 0 && j < 256 && kshana_futs_slots[j].used) {")
c_e("                any = 1;")
c_e("                if (kshana_futs_slots[j].done) return kshana_awaits(id);")
c_e("            }")
c_e("        }")
c_e("        if (!any) { kshana_rt_file_err = \"invalid future\"; return \"\"; }")
c_e("        kshana_fut_sleep(1);")
c_e("    }")
c_e("}")
c_e("static const char *kshana_prof_names[1024];")
c_e("static long long kshana_prof_calls[1024];")
c_e("static long long kshana_prof_ns[1024];")
c_e("static int kshana_prof_n = 0;")
c_e("static long long kshana_prof_now_ns(void) {")
c_e("    struct timespec ts;")
c_e("    clock_gettime(CLOCK_MONOTONIC, &ts);")
c_e("    return (long long)ts.tv_sec * 1000000000LL + (long long)ts.tv_nsec;")
c_e("}")
c_e("static void kshana_prof_name(long long idx, const char *name) {")
c_e("    if (idx < 0 || idx >= 1024) return;")
c_e("    kshana_prof_names[idx] = name;")
c_e("    if (idx >= kshana_prof_n) kshana_prof_n = (int)idx + 1;")
c_e("}")
c_e("static long long kshana_prof_enter(long long idx) {")
c_e("    if (idx < 0 || idx >= 1024) return 0;")
c_e("    kshana_prof_calls[idx]++;")
c_e("    return kshana_prof_now_ns();")
c_e("}")
c_e("static void kshana_prof_exit(long long idx, long long start) {")
c_e("    if (idx < 0 || idx >= 1024 || start <= 0) return;")
c_e("    kshana_prof_ns[idx] += kshana_prof_now_ns() - start;")
c_e("}")
c_e("static void kshana_prof_report(void) {")
c_e("    int order[1024];")
c_e("    int m = 0;")
c_e("    for (int k = 0; k < kshana_prof_n; k++)")
c_e("        if (kshana_prof_names[k]) order[m++] = k;")
c_e("    for (int a = 0; a < m; a++)")
c_e("        for (int b = a + 1; b < m; b++)")
c_e("            if (kshana_prof_ns[order[b]] > kshana_prof_ns[order[a]]) {")
c_e("                int t = order[a]; order[a] = order[b]; order[b] = t;")
c_e("            }")
c_e("    fprintf(stderr, \"prof: function calls total_ms (inclusive)\\n\");")
c_e("    for (int k = 0; k < m; k++) {")
c_e("        int j = order[k];")
c_e("        fprintf(stderr, \"prof: %s calls=%lld total_ms=%.3f\\n\",")
c_e("                kshana_prof_names[j], kshana_prof_calls[j],")
c_e("                (double)kshana_prof_ns[j] / 1000000.0);")
c_e("    }")
c_e("}")
c_e("static unsigned char kshana_cov_reg[100000];")
c_e("static unsigned char kshana_cov_hit_map[100000];")
c_e("static void kshana_cov_add(long long line) {")
c_e("    if (line > 0 && line < 100000) kshana_cov_reg[line] = 1;")
c_e("}")
c_e("static void kshana_cov_hit(long long line) {")
c_e("    if (line > 0 && line < 100000) kshana_cov_hit_map[line] = 1;")
c_e("}")
c_e("static void kshana_cov_report(void) {")
c_e("    long long total = 0;")
c_e("    long long hit = 0;")
c_e("    for (long long k = 1; k < 100000; k++) {")
c_e("        if (kshana_cov_reg[k]) {")
c_e("            total++;")
c_e("            if (kshana_cov_hit_map[k]) hit++;")
c_e("        }")
c_e("    }")
c_e("    double pct = total ? 100.0 * (double)hit / (double)total : 100.0;")
c_e("    fprintf(stderr, \"coverage: %lld/%lld lines (%.1f%%)\\n\", hit, total, pct);")
c_e("    if (hit < total) {")
c_e("        fprintf(stderr, \"coverage: uncovered lines:\");")
c_e("        long long shown = 0;")
c_e("        for (long long k = 1; k < 100000 && shown < 50; k++) {")
c_e("            if (kshana_cov_reg[k] && !kshana_cov_hit_map[k]) {")
c_e("                fprintf(stderr, \" %lld\", k);")
c_e("                shown++;")
c_e("            }")
c_e("        }")
c_e("        if (total - hit > shown) fprintf(stderr, \" ...\");")
c_e("        fprintf(stderr, \"\\n\");")
c_e("    }")
c_e("}")
c_e("static _Thread_local const char *kshana_rt_tls_err = \"\";")
c_e("static _Thread_local const char *kshana_rt_sql_err = \"\";")
c_e("static const char *kshana_tlserr(void) { return kshana_rt_tls_err; }")
c_e("static const char *kshana_sqlerr(void) { return kshana_rt_sql_err; }")
c_e("/* Dynamic loading (v7.5 Windows too): dlopen/dlsym on POSIX,")
c_e("   LoadLibraryA/GetProcAddress on Windows. libssl/sqlite3 DLLs are")
c_e("   loaded only when a tls/sql builtin is first used; missing DLL =")
c_e("   error-as-value, never a link failure. */")
c_e("#ifdef _WIN32")
c_e("#define ks_dlopen(n) ((void *)LoadLibraryA(n))")
c_e("#define ks_dlsym(h, n) ((void *)GetProcAddress((HMODULE)(h), n))")
c_e("#else")
c_e("#define ks_dlopen(n) dlopen(n, RTLD_NOW)")
c_e("#define ks_dlsym(h, n) dlsym(h, n)")
c_e("#endif")
c_e("typedef void *(*kshana_ssl_method_fn)(void);")
c_e("typedef void *(*kshana_ssl_ctx_new_fn)(void *);")
c_e("typedef int (*kshana_ssl_ctx_file_fn)(void *, const char *, int);")
c_e("typedef int (*kshana_ssl_ctx_check_fn)(void *);")
c_e("typedef void *(*kshana_ssl_new_fn)(void *);")
c_e("typedef int (*kshana_ssl_setfd_fn)(void *, int);")
c_e("typedef int (*kshana_ssl_io_fn)(void *);")
c_e("typedef int (*kshana_ssl_write_fn)(void *, const void *, int);")
c_e("typedef int (*kshana_ssl_read_fn)(void *, void *, int);")
c_e("typedef void (*kshana_ssl_free_fn)(void *);")
c_e("typedef long (*kshana_ssl_ctrl_fn)(void *, int, long, void *);")
c_e("typedef int (*kshana_ssl_host_fn)(void *, const char *);")
c_e("typedef long (*kshana_ssl_verify_fn)(void *);")
c_e("typedef int (*kshana_ssl_ctx_paths_fn)(void *);")
c_e("typedef void (*kshana_ssl_ctx_verify_fn)(void *, int, void *);")
c_e("typedef unsigned long (*kshana_err_get_fn)(void);")
c_e("typedef void (*kshana_err_str_fn)(unsigned long, char *, size_t);")
c_e("static void *kshana_ssl_lib = NULL;")
c_e("static int kshana_ssl_tried = 0;")
c_e("static kshana_ssl_method_fn ks_TLS_server_method = NULL;")
c_e("static kshana_ssl_method_fn ks_TLS_client_method = NULL;")
c_e("static kshana_ssl_ctx_new_fn ks_SSL_CTX_new = NULL;")
c_e("static kshana_ssl_ctx_file_fn ks_SSL_CTX_use_certificate_file = NULL;")
c_e("static kshana_ssl_ctx_file_fn ks_SSL_CTX_use_PrivateKey_file = NULL;")
c_e("static kshana_ssl_ctx_check_fn ks_SSL_CTX_check_private_key = NULL;")
c_e("static kshana_ssl_new_fn ks_SSL_new = NULL;")
c_e("static kshana_ssl_setfd_fn ks_SSL_set_fd = NULL;")
c_e("static kshana_ssl_io_fn ks_SSL_accept = NULL;")
c_e("static kshana_ssl_io_fn ks_SSL_connect = NULL;")
c_e("static kshana_ssl_io_fn ks_SSL_shutdown = NULL;")
c_e("static kshana_ssl_write_fn ks_SSL_write = NULL;")
c_e("static kshana_ssl_read_fn ks_SSL_read = NULL;")
c_e("static kshana_ssl_free_fn ks_SSL_free = NULL;")
c_e("static kshana_ssl_free_fn ks_SSL_CTX_free = NULL;")
c_e("static kshana_ssl_ctrl_fn ks_SSL_ctrl = NULL;")
c_e("static kshana_ssl_host_fn ks_SSL_set1_host = NULL;")
c_e("static kshana_ssl_verify_fn ks_SSL_get_verify_result = NULL;")
c_e("static kshana_ssl_ctx_paths_fn ks_SSL_CTX_set_default_verify_paths = NULL;")
c_e("static kshana_ssl_ctx_verify_fn ks_SSL_CTX_set_verify = NULL;")
c_e("static kshana_err_get_fn ks_ERR_get_error = NULL;")
c_e("static kshana_err_str_fn ks_ERR_error_string_n = NULL;")
c_e("static int kshana_tls_load(void) {")
c_e("    if (kshana_ssl_lib) return 1;")
c_e("    if (kshana_ssl_tried) return 0;")
c_e("    kshana_ssl_tried = 1;")
c_e("#ifdef _WIN32")
c_ei("const char *names[4] = {\"libssl-3-x64.dll\", \"libssl-3.dll\", \"libssl-1_1-x64.dll\", \"libssl.dll\"};",1)
c_e("#else")
c_ei("const char *names[4] = {\"libssl.so.3\", \"libssl.so\", \"libssl.so.1.1\", \"libssl.dylib\"};",1)
c_e("#endif")
c_e("    for (int k = 0; k < 4 && !kshana_ssl_lib; k++)")
c_e("        kshana_ssl_lib = ks_dlopen(names[k]);")
c_e("    if (!kshana_ssl_lib) {")
c_e("        kshana_rt_tls_err = \"libssl not found (install OpenSSL runtime)\";")
c_e("        kshana_rt_file_err = kshana_rt_tls_err;")
c_e("        return 0;")
c_e("    }")
c_e("    ks_TLS_server_method = (kshana_ssl_method_fn)ks_dlsym(kshana_ssl_lib, \"TLS_server_method\");")
c_e("    ks_TLS_client_method = (kshana_ssl_method_fn)ks_dlsym(kshana_ssl_lib, \"TLS_client_method\");")
c_e("    ks_SSL_CTX_new = (kshana_ssl_ctx_new_fn)ks_dlsym(kshana_ssl_lib, \"SSL_CTX_new\");")
c_e("    ks_SSL_CTX_use_certificate_file = (kshana_ssl_ctx_file_fn)ks_dlsym(kshana_ssl_lib, \"SSL_CTX_use_certificate_file\");")
c_e("    ks_SSL_CTX_use_PrivateKey_file = (kshana_ssl_ctx_file_fn)ks_dlsym(kshana_ssl_lib, \"SSL_CTX_use_PrivateKey_file\");")
c_e("    ks_SSL_CTX_check_private_key = (kshana_ssl_ctx_check_fn)ks_dlsym(kshana_ssl_lib, \"SSL_CTX_check_private_key\");")
c_e("    ks_SSL_new = (kshana_ssl_new_fn)ks_dlsym(kshana_ssl_lib, \"SSL_new\");")
c_e("    ks_SSL_set_fd = (kshana_ssl_setfd_fn)ks_dlsym(kshana_ssl_lib, \"SSL_set_fd\");")
c_e("    ks_SSL_accept = (kshana_ssl_io_fn)ks_dlsym(kshana_ssl_lib, \"SSL_accept\");")
c_e("    ks_SSL_connect = (kshana_ssl_io_fn)ks_dlsym(kshana_ssl_lib, \"SSL_connect\");")
c_e("    ks_SSL_shutdown = (kshana_ssl_io_fn)ks_dlsym(kshana_ssl_lib, \"SSL_shutdown\");")
c_e("    ks_SSL_write = (kshana_ssl_write_fn)ks_dlsym(kshana_ssl_lib, \"SSL_write\");")
c_e("    ks_SSL_read = (kshana_ssl_read_fn)ks_dlsym(kshana_ssl_lib, \"SSL_read\");")
c_e("    ks_SSL_free = (kshana_ssl_free_fn)ks_dlsym(kshana_ssl_lib, \"SSL_free\");")
c_e("    ks_SSL_CTX_free = (kshana_ssl_free_fn)ks_dlsym(kshana_ssl_lib, \"SSL_CTX_free\");")
c_e("    ks_SSL_ctrl = (kshana_ssl_ctrl_fn)ks_dlsym(kshana_ssl_lib, \"SSL_ctrl\");")
c_e("    ks_SSL_set1_host = (kshana_ssl_host_fn)ks_dlsym(kshana_ssl_lib, \"SSL_set1_host\");")
c_e("    ks_SSL_get_verify_result = (kshana_ssl_verify_fn)ks_dlsym(kshana_ssl_lib, \"SSL_get_verify_result\");")
c_e("    ks_SSL_CTX_set_default_verify_paths = (kshana_ssl_ctx_paths_fn)ks_dlsym(kshana_ssl_lib, \"SSL_CTX_set_default_verify_paths\");")
c_e("    ks_SSL_CTX_set_verify = (kshana_ssl_ctx_verify_fn)ks_dlsym(kshana_ssl_lib, \"SSL_CTX_set_verify\");")
c_e("    ks_ERR_get_error = (kshana_err_get_fn)ks_dlsym(kshana_ssl_lib, \"ERR_get_error\");")
c_e("    ks_ERR_error_string_n = (kshana_err_str_fn)ks_dlsym(kshana_ssl_lib, \"ERR_error_string_n\");")
c_e("    if (!ks_TLS_server_method || !ks_TLS_client_method || !ks_SSL_CTX_new || !ks_SSL_new || !ks_SSL_accept || !ks_SSL_connect) {")
c_e("        kshana_rt_tls_err = \"libssl symbols missing (OpenSSL 1.1+ chahiye)\";")
c_e("        kshana_rt_file_err = kshana_rt_tls_err;")
c_e("        return 0;")
c_e("    }")
c_e("    return 1;")
c_e("}")
c_e("static long long kshana_tls_fail(const char *fallback) {")
c_e("    char buf[256];")
c_e("    buf[0] = 0;")
c_e("    if (ks_ERR_get_error && ks_ERR_error_string_n) {")
c_e("        unsigned long e = ks_ERR_get_error();")
c_e("        if (e) ks_ERR_error_string_n(e, buf, sizeof(buf));")
c_e("    }")
c_e("    if (!buf[0]) snprintf(buf, sizeof(buf), \"%s\", fallback);")
c_e("    kshana_rt_tls_err = kshana_strdup_n(buf, strlen(buf));")
c_e("    kshana_rt_file_err = kshana_rt_tls_err;")
c_e("    return -1;")
c_e("}")
c_e("typedef struct { void *ssl; void *ctx; long long fd; int used; } kshana_tls_slot;")
c_e("static kshana_tls_slot kshana_tls_slots[64];")
c_e("static long long kshana_tls_slot_new(void *ssl, void *ctx, long long fd) {")
c_e("    for (long long k = 0; k < 64; k++) {")
c_e("        if (!kshana_tls_slots[k].used) {")
c_e("            kshana_tls_slots[k].ssl = ssl;")
c_e("            kshana_tls_slots[k].ctx = ctx;")
c_e("            kshana_tls_slots[k].fd = fd;")
c_e("            kshana_tls_slots[k].used = 1;")
c_e("            return k;")
c_e("        }")
c_e("    }")
c_e("    kshana_rt_tls_err = \"too many TLS handles (64)\";")
c_e("    kshana_rt_file_err = kshana_rt_tls_err;")
c_e("    return -1;")
c_e("}")
c_e("static kshana_tls_slot *kshana_tls_at(long long h) {")
c_e("    if (h < 0 || h >= 64 || !kshana_tls_slots[h].used) return NULL;")
c_e("    return &kshana_tls_slots[h];")
c_e("}")
c_e("static long long kshana_tlslisten(long long port, const char *cert, const char *key) {")
c_e("    if (kshana_hush_flag) { kshana_rt_tls_err = \"hush: TLS not opened\"; return -1; }")
c_e("    if (!kshana_tls_load()) return -1;")
c_e("    void *ctx = ks_SSL_CTX_new(ks_TLS_server_method());")
c_e("    if (!ctx) return kshana_tls_fail(\"SSL_CTX_new failed\");")
c_e("    if (ks_SSL_CTX_use_certificate_file(ctx, cert, 1) != 1 ||")
c_e("        ks_SSL_CTX_use_PrivateKey_file(ctx, key, 1) != 1 ||")
c_e("        ks_SSL_CTX_check_private_key(ctx) != 1) {")
c_e("        long long r = kshana_tls_fail(\"TLS certificate/key load failed (PEM paths check karo)\");")
c_e("        ks_SSL_CTX_free(ctx);")
c_e("        return r;")
c_e("    }")
c_e("    long long fd = kshana_tcplisten(port);")
c_e("    if (fd < 0) {")
c_e("        kshana_rt_tls_err = kshana_rt_tcp_err;")
c_e("        ks_SSL_CTX_free(ctx);")
c_e("        return -1;")
c_e("    }")
c_e("    long long h = kshana_tls_slot_new(NULL, ctx, fd);")
c_e("    if (h < 0) { kshana_tcpclose(fd); ks_SSL_CTX_free(ctx); return -1; }")
c_e("    kshana_rt_tls_err = \"\";")
c_e("    return h;")
c_e("}")
c_e("static long long kshana_tlsport(long long h) {")
c_e("    kshana_tls_slot *s = kshana_tls_at(h);")
c_e("    if (!s) { kshana_rt_tls_err = \"invalid TLS handle\"; return -1; }")
c_e("    long long p = kshana_tcpport(s->fd);")
c_e("    kshana_rt_tls_err = p < 0 ? kshana_rt_tcp_err : \"\";")
c_e("    return p;")
c_e("}")
c_e("static long long kshana_tlsacceptt(long long h, long long ms) {")
c_e("    if (kshana_hush_flag) { kshana_rt_tls_err = \"hush: TLS not opened\"; return -1; }")
c_e("    kshana_tls_slot *srv = kshana_tls_at(h);")
c_e("    if (!srv || !srv->ctx) { kshana_rt_tls_err = \"invalid TLS server handle\"; return -1; }")
c_e("    long long fd = ms < 0 ? kshana_tcpaccept(srv->fd) : kshana_tcpacceptt(srv->fd, ms);")
c_e("    if (fd < 0) { kshana_rt_tls_err = kshana_rt_tcp_err; return -1; }")
c_e("    void *ssl = ks_SSL_new(srv->ctx);")
c_e("    if (!ssl) { kshana_tcpclose(fd); return kshana_tls_fail(\"SSL_new failed\"); }")
c_e("    ks_SSL_set_fd(ssl, (int)fd);")
c_e("    if (ks_SSL_accept(ssl) != 1) {")
c_e("        long long r = kshana_tls_fail(\"TLS handshake failed (accept)\");")
c_e("        ks_SSL_free(ssl);")
c_e("        kshana_tcpclose(fd);")
c_e("        return r;")
c_e("    }")
c_e("    long long nh = kshana_tls_slot_new(ssl, NULL, fd);")
c_e("    if (nh < 0) { ks_SSL_free(ssl); kshana_tcpclose(fd); return -1; }")
c_e("    kshana_rt_tls_err = \"\";")
c_e("    return nh;")
c_e("}")
c_e("static long long kshana_tlsaccept(long long h) { return kshana_tlsacceptt(h, -1); }")
c_e("static long long kshana_tlsconnect2(const char *host, long long port, int verify) {")
c_e("    if (kshana_hush_flag) { kshana_rt_tls_err = \"hush: TLS not opened\"; return -1; }")
c_e("    if (!kshana_tls_load()) return -1;")
c_e("    long long fd = kshana_tcpconnect(host, port);")
c_e("    if (fd < 0) { kshana_rt_tls_err = kshana_rt_tcp_err; return -1; }")
c_e("    void *ctx = ks_SSL_CTX_new(ks_TLS_client_method());")
c_e("    if (!ctx) { kshana_tcpclose(fd); return kshana_tls_fail(\"SSL_CTX_new failed\"); }")
c_e("    if (verify) {")
c_e("        if (ks_SSL_CTX_set_default_verify_paths) ks_SSL_CTX_set_default_verify_paths(ctx);")
c_e("        if (ks_SSL_CTX_set_verify) ks_SSL_CTX_set_verify(ctx, 1, NULL);")
c_e("    }")
c_e("    void *ssl = ks_SSL_new(ctx);")
c_e("    if (!ssl) { kshana_tcpclose(fd); ks_SSL_CTX_free(ctx); return kshana_tls_fail(\"SSL_new failed\"); }")
c_e("    ks_SSL_set_fd(ssl, (int)fd);")
c_e("    if (ks_SSL_ctrl) ks_SSL_ctrl(ssl, 55, 0, (void *)host);")
c_e("    if (verify && ks_SSL_set1_host) ks_SSL_set1_host(ssl, host);")
c_e("    if (ks_SSL_connect(ssl) != 1) {")
c_e("        long long r = kshana_tls_fail(\"TLS handshake failed (connect)\");")
c_e("        ks_SSL_free(ssl);")
c_e("        ks_SSL_CTX_free(ctx);")
c_e("        kshana_tcpclose(fd);")
c_e("        return r;")
c_e("    }")
c_e("    if (verify && ks_SSL_get_verify_result && ks_SSL_get_verify_result(ssl) != 0) {")
c_e("        kshana_rt_tls_err = \"TLS certificate verification failed\";")
c_e("        kshana_rt_file_err = kshana_rt_tls_err;")
c_e("        ks_SSL_free(ssl);")
c_e("        ks_SSL_CTX_free(ctx);")
c_e("        kshana_tcpclose(fd);")
c_e("        return -1;")
c_e("    }")
c_e("    long long h = kshana_tls_slot_new(ssl, ctx, fd);")
c_e("    if (h < 0) { ks_SSL_free(ssl); ks_SSL_CTX_free(ctx); kshana_tcpclose(fd); return -1; }")
c_e("    kshana_rt_tls_err = \"\";")
c_e("    return h;")
c_e("}")
c_e("static long long kshana_tlsconnect(const char *host, long long port) {")
c_e("    return kshana_tlsconnect2(host, port, 1);")
c_e("}")
c_e("static long long kshana_tlsconnectv(const char *host, long long port) {")
c_e("    return kshana_tlsconnect2(host, port, 1);")
c_e("}")
c_e("/* Explicit insecure opt-out (self-signed dev servers only). */")
c_e("static long long kshana_tlsconnecti(const char *host, long long port) {")
c_e("    return kshana_tlsconnect2(host, port, 0);")
c_e("}")
c_e("static long long kshana_tlssend(long long h, const char *data) {")
c_e("    if (kshana_hush_flag) return (long long)strlen(data);")
c_e("    kshana_tls_slot *s = kshana_tls_at(h);")
c_e("    if (!s || !s->ssl) { kshana_rt_tls_err = \"invalid TLS handle\"; return -1; }")
c_e("    size_t n = strlen(data);")
c_e("    size_t sent = 0;")
c_e("    while (sent < n) {")
c_e("        int r = ks_SSL_write(s->ssl, data + sent, (int)(n - sent));")
c_e("        if (r <= 0) return kshana_tls_fail(\"TLS write failed\");")
c_e("        sent += (size_t)r;")
c_e("    }")
c_e("    kshana_rt_tls_err = \"\";")
c_e("    return (long long)sent;")
c_e("}")
c_e("static const char *kshana_tlsrecv(long long h, long long max) {")
c_e("    kshana_tls_slot *s = kshana_tls_at(h);")
c_e("    if (!s || !s->ssl) { kshana_rt_tls_err = \"invalid TLS handle\"; return \"\"; }")
c_e("    if (max <= 0) max = 65536;")
c_e("    char *buf = (char *)kshana_alloc_raw((size_t)max + 1);")
c_e("    int r = ks_SSL_read(s->ssl, buf, (int)max);")
c_e("    if (r <= 0) {")
c_e("        kshana_rt_tls_err = \"closed\";")
c_e("        kshana_rt_file_err = \"closed\";")
c_e("        return \"\";")
c_e("    }")
c_e("    buf[r] = 0;")
c_e("    kshana_rt_tls_err = \"\";")
c_e("    return kshana_strdup_n(buf, (size_t)r);")
c_e("}")
c_e("/* Raw TLS byte IO (v7.5): ai of 0-255, NUL-safe (wss frames). */")
c_e("static long long kshana_tlssendb(long long h, kshana_arr_i *bytes) {")
c_ei("if (!bytes) return 0;",1)
c_ei("if (kshana_hush_flag) return bytes->len;",1)
c_ei("kshana_tls_slot *s = kshana_tls_at(h);",1)
c_ei("if (!s || !s->ssl) { kshana_rt_tls_err = \"invalid TLS handle\"; return -1; }",1)
c_ei("unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)(bytes->len ? bytes->len : 1));",1)
c_ei("for (long long k = 0; k < bytes->len; k++) buf[k] = (unsigned char)(bytes->data[k] & 255);",1)
c_ei("size_t sent = 0;",1)
c_ei("while (sent < (size_t)bytes->len) {",1)
c_ei("int r = ks_SSL_write(s->ssl, buf + sent, (int)((size_t)bytes->len - sent));",2)
c_ei("if (r <= 0) return kshana_tls_fail(\"TLS write failed\");",2)
c_ei("sent += (size_t)r;",2)
c_ei("}",1)
c_ei("kshana_rt_tls_err = \"\";",1)
c_ei("return (long long)sent;",1)
c_e("}")
c_e("static kshana_arr_i *kshana_tlsrecvb(long long h, long long max) {")
c_ei("kshana_arr_i *out = kshana_arr_i_new();",1)
c_ei("kshana_tls_slot *s = kshana_tls_at(h);",1)
c_ei("if (!s || !s->ssl) { kshana_rt_tls_err = \"invalid TLS handle\"; return out; }",1)
c_ei("if (max <= 0) max = 65536;",1)
c_ei("unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)max);",1)
c_ei("int r = ks_SSL_read(s->ssl, buf, (int)max);",1)
c_ei("if (r <= 0) {",1)
c_ei("kshana_rt_tls_err = \"closed\";",2)
c_ei("kshana_rt_file_err = \"closed\";",2)
c_ei("return out;",2)
c_ei("}",1)
c_ei("for (int k = 0; k < r; k++) kshana_push_i(out, (long long)buf[k]);",1)
c_ei("kshana_rt_tls_err = \"\";",1)
c_ei("return out;",1)
c_e("}")
c_e("static int kshana_tlsclose(long long h) {")
c_e("    kshana_tls_slot *s = kshana_tls_at(h);")
c_e("    if (!s) return 0;")
c_e("    if (s->ssl) {")
c_e("        if (ks_SSL_shutdown) ks_SSL_shutdown(s->ssl);")
c_e("        ks_SSL_free(s->ssl);")
c_e("    }")
c_e("    if (s->fd >= 0) kshana_tcpclose(s->fd);")
c_e("    if (s->ctx) ks_SSL_CTX_free(s->ctx);")
c_e("    s->ssl = NULL; s->ctx = NULL; s->fd = -1; s->used = 0;")
c_e("    kshana_rt_tls_err = \"\";")
c_e("    return 1;")
c_e("}")
c_e("typedef int (*kshana_sql_open_fn)(const char *, void **);")
c_e("typedef int (*kshana_sql_close_fn)(void *);")
c_e("typedef int (*kshana_sql_exec_fn)(void *, const char *, void *, void *, char **);")
c_e("typedef int (*kshana_sql_prepare_fn)(void *, const char *, int, void **, const char **);")
c_e("typedef int (*kshana_sql_step_fn)(void *);")
c_e("typedef int (*kshana_sql_cols_fn)(void *);")
c_e("typedef const unsigned char *(*kshana_sql_text_fn)(void *, int);")
c_e("typedef int (*kshana_sql_finalize_fn)(void *);")
c_e("typedef const char *(*kshana_sql_errmsg_fn)(void *);")
c_e("typedef void (*kshana_sql_free_fn)(void *);")
c_e("typedef int (*kshana_sql_bind_fn)(void *, int, const char *, int, void *);")
c_e("typedef int (*kshana_sql_bcount_fn)(void *);")
c_e("static void *kshana_sql_lib = NULL;")
c_e("static int kshana_sql_tried = 0;")
c_e("static kshana_sql_open_fn ks_sqlite3_open = NULL;")
c_e("static kshana_sql_close_fn ks_sqlite3_close = NULL;")
c_e("static kshana_sql_exec_fn ks_sqlite3_exec = NULL;")
c_e("static kshana_sql_prepare_fn ks_sqlite3_prepare_v2 = NULL;")
c_e("static kshana_sql_step_fn ks_sqlite3_step = NULL;")
c_e("static kshana_sql_cols_fn ks_sqlite3_column_count = NULL;")
c_e("static kshana_sql_text_fn ks_sqlite3_column_text = NULL;")
c_e("static kshana_sql_finalize_fn ks_sqlite3_finalize = NULL;")
c_e("static kshana_sql_errmsg_fn ks_sqlite3_errmsg = NULL;")
c_e("static kshana_sql_free_fn ks_sqlite3_free = NULL;")
c_e("static kshana_sql_bind_fn ks_sqlite3_bind_text = NULL;")
c_e("static kshana_sql_bcount_fn ks_sqlite3_bind_parameter_count = NULL;")
c_e("static void *kshana_sql_dbs[64];")
c_e("static int kshana_sql_load(void) {")
c_e("    if (kshana_sql_lib) return 1;")
c_e("    if (kshana_sql_tried) return 0;")
c_e("    kshana_sql_tried = 1;")
c_e("#ifdef _WIN32")
c_ei("const char *names[4] = {\"sqlite3.dll\", \"libsqlite3-0.dll\", \"libsqlite3.dll\", \"winsqlite3.dll\"};",1)
c_e("#else")
c_ei("const char *names[4] = {\"libsqlite3.so.0\", \"libsqlite3.so\", \"libsqlite3.dylib\", \"/usr/lib/libsqlite3.dylib\"};",1)
c_e("#endif")
c_e("    for (int k = 0; k < 4 && !kshana_sql_lib; k++)")
c_e("        kshana_sql_lib = ks_dlopen(names[k]);")
c_e("    if (!kshana_sql_lib) {")
c_e("        kshana_rt_sql_err = \"libsqlite3 not found (install SQLite runtime)\";")
c_e("        kshana_rt_file_err = kshana_rt_sql_err;")
c_e("        return 0;")
c_e("    }")
c_e("    ks_sqlite3_open = (kshana_sql_open_fn)ks_dlsym(kshana_sql_lib, \"sqlite3_open\");")
c_e("    ks_sqlite3_close = (kshana_sql_close_fn)ks_dlsym(kshana_sql_lib, \"sqlite3_close\");")
c_e("    ks_sqlite3_exec = (kshana_sql_exec_fn)ks_dlsym(kshana_sql_lib, \"sqlite3_exec\");")
c_e("    ks_sqlite3_prepare_v2 = (kshana_sql_prepare_fn)ks_dlsym(kshana_sql_lib, \"sqlite3_prepare_v2\");")
c_e("    ks_sqlite3_step = (kshana_sql_step_fn)ks_dlsym(kshana_sql_lib, \"sqlite3_step\");")
c_e("    ks_sqlite3_column_count = (kshana_sql_cols_fn)ks_dlsym(kshana_sql_lib, \"sqlite3_column_count\");")
c_e("    ks_sqlite3_column_text = (kshana_sql_text_fn)ks_dlsym(kshana_sql_lib, \"sqlite3_column_text\");")
c_e("    ks_sqlite3_finalize = (kshana_sql_finalize_fn)ks_dlsym(kshana_sql_lib, \"sqlite3_finalize\");")
c_e("    ks_sqlite3_errmsg = (kshana_sql_errmsg_fn)ks_dlsym(kshana_sql_lib, \"sqlite3_errmsg\");")
c_e("    ks_sqlite3_free = (kshana_sql_free_fn)ks_dlsym(kshana_sql_lib, \"sqlite3_free\");")
c_e("    ks_sqlite3_bind_text = (kshana_sql_bind_fn)ks_dlsym(kshana_sql_lib, \"sqlite3_bind_text\");")
c_e("    ks_sqlite3_bind_parameter_count = (kshana_sql_bcount_fn)ks_dlsym(kshana_sql_lib, \"sqlite3_bind_parameter_count\");")
c_e("    if (!ks_sqlite3_open || !ks_sqlite3_exec || !ks_sqlite3_prepare_v2) {")
c_e("        kshana_rt_sql_err = \"libsqlite3 symbols missing\";")
c_e("        kshana_rt_file_err = kshana_rt_sql_err;")
c_e("        return 0;")
c_e("    }")
c_e("    return 1;")
c_e("}")
c_e("static void kshana_sql_seterr(void *db) {")
c_e("    const char *m = db && ks_sqlite3_errmsg ? ks_sqlite3_errmsg(db) : \"sqlite error\";")
c_e("    if (!m) m = \"sqlite error\";")
c_e("    kshana_rt_sql_err = kshana_strdup_n(m, strlen(m));")
c_e("    kshana_rt_file_err = kshana_rt_sql_err;")
c_e("}")
c_e("static long long kshana_sqlopen(const char *path) {")
c_e("    if (kshana_hush_flag) { kshana_rt_sql_err = \"hush: database not opened\"; return -1; }")
c_e("    if (!kshana_sql_load()) return -1;")
c_e("    void *db = NULL;")
c_e("    int rc = ks_sqlite3_open(path, &db);")
c_e("    if (rc != 0 || !db) {")
c_e("        kshana_sql_seterr(db);")
c_e("        if (db && ks_sqlite3_close) ks_sqlite3_close(db);")
c_e("        return -1;")
c_e("    }")
c_e("    for (long long k = 0; k < 64; k++) {")
c_e("        if (!kshana_sql_dbs[k]) {")
c_e("            kshana_sql_dbs[k] = db;")
c_e("            kshana_rt_sql_err = \"\";")
c_e("            return k;")
c_e("        }")
c_e("    }")
c_e("    ks_sqlite3_close(db);")
c_e("    kshana_rt_sql_err = \"too many open databases (64)\";")
c_e("    return -1;")
c_e("}")
c_e("static void *kshana_sql_at(long long h) {")
c_e("    if (h < 0 || h >= 64) return NULL;")
c_e("    return kshana_sql_dbs[h];")
c_e("}")
c_e("static int kshana_sqlexec(long long h, const char *sql) {")
c_e("    if (kshana_hush_flag) return 1;")
c_e("    void *db = kshana_sql_at(h);")
c_e("    if (!db) { kshana_rt_sql_err = \"invalid database handle\"; return 0; }")
c_e("    char *emsg = NULL;")
c_e("    int rc = ks_sqlite3_exec(db, sql, NULL, NULL, &emsg);")
c_e("    if (rc != 0) {")
c_e("        if (emsg) {")
c_e("            kshana_rt_sql_err = kshana_strdup_n(emsg, strlen(emsg));")
c_e("            kshana_rt_file_err = kshana_rt_sql_err;")
c_e("            if (ks_sqlite3_free) ks_sqlite3_free(emsg);")
c_e("        } else kshana_sql_seterr(db);")
c_e("        return 0;")
c_e("    }")
c_e("    kshana_rt_sql_err = \"\";")
c_e("    return 1;")
c_e("}")
c_e("static kshana_arr_s *kshana_sqlquery(long long h, const char *sql) {")
c_e("    kshana_arr_s *rows = kshana_arr_s_new();")
c_e("    void *db = kshana_sql_at(h);")
c_e("    if (!db) { kshana_rt_sql_err = \"invalid database handle\"; return rows; }")
c_e("    void *stmt = NULL;")
c_e("    int rc = ks_sqlite3_prepare_v2(db, sql, -1, &stmt, NULL);")
c_e("    if (rc != 0 || !stmt) {")
c_e("        kshana_sql_seterr(db);")
c_e("        if (stmt) ks_sqlite3_finalize(stmt);")
c_e("        return rows;")
c_e("    }")
c_e("    while ((rc = ks_sqlite3_step(stmt)) == 100) {")
c_e("        int cols = ks_sqlite3_column_count(stmt);")
c_e("        kshana_sb b = {0, 0, 0};")
c_e("        for (int c = 0; c < cols; c++) {")
c_e("            if (c) kshana_sb_putc(&b, 9);")
c_e("            const unsigned char *t = ks_sqlite3_column_text(stmt, c);")
c_e("            if (t) kshana_sb_puts(&b, (const char *)t);")
c_e("        }")
c_e("        kshana_push_s(rows, kshana_sb_done(&b));")
c_e("    }")
c_e("    ks_sqlite3_finalize(stmt);")
c_e("    if (rc != 101) {")
c_e("        kshana_sql_seterr(db);")
c_e("        return kshana_arr_s_new();")
c_e("    }")
c_e("    kshana_rt_sql_err = \"\";")
c_e("    return rows;")
c_e("}")
c_e("/* Parameter binding: ? placeholders bound as TEXT via sqlite3_bind_text")
c_e("   (values never spliced into SQL -- injection-safe by construction). */")
c_e("static void *kshana_sql_prepare_p(void *db, const char *sql, kshana_arr_s *params) {")
c_e("    if (!ks_sqlite3_bind_text || !ks_sqlite3_bind_parameter_count) {")
c_e("        kshana_rt_sql_err = \"libsqlite3 bind symbols missing\"; return NULL;")
c_e("    }")
c_e("    void *stmt = NULL;")
c_e("    int rc = ks_sqlite3_prepare_v2(db, sql, -1, &stmt, NULL);")
c_e("    if (rc != 0 || !stmt) { kshana_sql_seterr(db); if (stmt) ks_sqlite3_finalize(stmt); return NULL; }")
c_e("    long long want = ks_sqlite3_bind_parameter_count(stmt);")
c_e("    long long have = params ? params->len : 0;")
c_e("    if (want != have) {")
c_e("        kshana_rt_sql_err = \"sql params count mismatch (? placeholders vs params array)\";")
c_e("        kshana_rt_file_err = kshana_rt_sql_err;")
c_e("        ks_sqlite3_finalize(stmt); return NULL;")
c_e("    }")
c_e("    for (long long k = 0; k < have; k++) {")
c_e("        const char *v = params->data[k] ? params->data[k] : \"\";")
c_e("        rc = ks_sqlite3_bind_text(stmt, (int)(k + 1), v, -1, (void *)-1);")
c_e("        if (rc != 0) { kshana_sql_seterr(db); ks_sqlite3_finalize(stmt); return NULL; }")
c_e("    }")
c_e("    return stmt;")
c_e("}")
c_e("static int kshana_sqlexecp(long long h, const char *sql, kshana_arr_s *params) {")
c_e("    if (kshana_hush_flag) return 1;")
c_e("    void *db = kshana_sql_at(h);")
c_e("    if (!db) { kshana_rt_sql_err = \"invalid database handle\"; return 0; }")
c_e("    void *stmt = kshana_sql_prepare_p(db, sql, params);")
c_e("    if (!stmt) return 0;")
c_e("    int rc;")
c_e("    while ((rc = ks_sqlite3_step(stmt)) == 100) { }")
c_e("    ks_sqlite3_finalize(stmt);")
c_e("    if (rc != 101) { kshana_sql_seterr(db); return 0; }")
c_e("    kshana_rt_sql_err = \"\";")
c_e("    return 1;")
c_e("}")
c_e("static kshana_arr_s *kshana_sqlqueryp(long long h, const char *sql, kshana_arr_s *params) {")
c_e("    kshana_arr_s *rows = kshana_arr_s_new();")
c_e("    void *db = kshana_sql_at(h);")
c_e("    if (!db) { kshana_rt_sql_err = \"invalid database handle\"; return rows; }")
c_e("    void *stmt = kshana_sql_prepare_p(db, sql, params);")
c_e("    if (!stmt) return rows;")
c_e("    int rc;")
c_e("    while ((rc = ks_sqlite3_step(stmt)) == 100) {")
c_e("        int cols = ks_sqlite3_column_count(stmt);")
c_e("        kshana_sb b = {0, 0, 0};")
c_e("        for (int c = 0; c < cols; c++) {")
c_e("            if (c) kshana_sb_putc(&b, 9);")
c_e("            const unsigned char *t = ks_sqlite3_column_text(stmt, c);")
c_e("            if (t) kshana_sb_puts(&b, (const char *)t);")
c_e("        }")
c_e("        kshana_push_s(rows, kshana_sb_done(&b));")
c_e("    }")
c_e("    ks_sqlite3_finalize(stmt);")
c_e("    if (rc != 101) { kshana_sql_seterr(db); return kshana_arr_s_new(); }")
c_e("    kshana_rt_sql_err = \"\";")
c_e("    return rows;")
c_e("}")
c_e("static int kshana_sqlclose(long long h) {")
c_e("    void *db = kshana_sql_at(h);")
c_e("    if (!db) return 0;")
c_e("    kshana_sql_dbs[h] = NULL;")
c_e("    if (ks_sqlite3_close) ks_sqlite3_close(db);")
c_e("    kshana_rt_sql_err = \"\";")
c_e("    return 1;")
c_e("}")
c_e("/* ---- v6.9: string builder append, overflow checks, sorted/sortcmp,")
c_e("   JSON parsed handle, stdin capture for HTTP bodies ---- */")
c_e("/* Capacity-doubling append for owned string vars (codegen only emits")
c_e("   this when the variable provably does not alias). Buffers are malloc'd")
c_e("   and tracked in a table; growth frees the old buffer. */")
c_e("typedef struct { char *buf; size_t len; size_t cap; } kshana_strb;")
c_e("static kshana_strb kshana_strb_table[1024];")
c_e("static pthread_mutex_t kshana_strb_mu = PTHREAD_MUTEX_INITIALIZER;")
c_e("static const char *kshana_str_append(const char *a, const char *b) {")
c_e("    size_t bl = strlen(b);")
c_e("    pthread_mutex_lock(&kshana_strb_mu);")
c_e("    for (int k = 0; k < 1024; k++) {")
c_e("        if (kshana_strb_table[k].buf && kshana_strb_table[k].buf == a) {")
c_e("            kshana_strb *s = &kshana_strb_table[k];")
c_e("            if (s->len + bl + 1 > s->cap) {")
c_e("                size_t ncap = s->cap ? s->cap : 64;")
c_e("                while (ncap < s->len + bl + 1) ncap *= 2;")
c_e("                char *nb = (char *)malloc(ncap);")
c_e("                if (!nb) { pthread_mutex_unlock(&kshana_strb_mu); kshana_oom(); }")
c_e("                memcpy(nb, s->buf, s->len + 1);")
c_e("                free(s->buf);")
c_e("                s->buf = nb; s->cap = ncap;")
c_e("            }")
c_e("            memcpy(s->buf + s->len, b, bl + 1);")
c_e("            s->len += bl;")
c_e("            const char *r = s->buf;")
c_e("            pthread_mutex_unlock(&kshana_strb_mu);")
c_e("            return r;")
c_e("        }")
c_e("    }")
c_e("    size_t al = strlen(a);")
c_e("    size_t cap = 64;")
c_e("    while (cap < al + bl + 1) cap *= 2;")
c_e("    char *buf = (char *)malloc(cap);")
c_e("    if (!buf) { pthread_mutex_unlock(&kshana_strb_mu); kshana_oom(); }")
c_e("    memcpy(buf, a, al);")
c_e("    memcpy(buf + al, b, bl + 1);")
c_e("    for (int k = 0; k < 1024; k++) {")
c_e("        if (!kshana_strb_table[k].buf) {")
c_e("            kshana_strb_table[k].buf = buf;")
c_e("            kshana_strb_table[k].len = al + bl;")
c_e("            kshana_strb_table[k].cap = cap;")
c_e("            break;")
c_e("        }")
c_e("    }")
c_e("    pthread_mutex_unlock(&kshana_strb_mu);")
c_e("    return buf;")
c_e("}")
c_e("static long long kshana_add_chk(long long a, long long b, int line) {")
c_e("    long long r;")
c_e("#if defined(__GNUC__) || defined(__clang__)")
c_e("    if (__builtin_add_overflow(a, b, &r)) kshana_rt_error(\"R113\", \"integer overflow\", line);")
c_e("#else")
c_e("    r = a + b;")
c_e("#endif")
c_e("    return r;")
c_e("}")
c_e("static long long kshana_sub_chk(long long a, long long b, int line) {")
c_e("    long long r;")
c_e("#if defined(__GNUC__) || defined(__clang__)")
c_e("    if (__builtin_sub_overflow(a, b, &r)) kshana_rt_error(\"R113\", \"integer overflow\", line);")
c_e("#else")
c_e("    r = a - b;")
c_e("#endif")
c_e("    return r;")
c_e("}")
c_e("static long long kshana_mul_chk(long long a, long long b, int line) {")
c_e("    long long r;")
c_e("#if defined(__GNUC__) || defined(__clang__)")
c_e("    if (__builtin_mul_overflow(a, b, &r)) kshana_rt_error(\"R113\", \"integer overflow\", line);")
c_e("#else")
c_e("    r = a * b;")
c_e("#endif")
c_e("    return r;")
c_e("}")
c_e("static kshana_arr_i *kshana_sorted_i(kshana_arr_i *a) {")
c_e("    kshana_arr_i *r = kshana_arr_i_new();")
c_e("    if (a) for (long long k = 0; k < a->len; k++) kshana_push_i(r, a->data[k]);")
c_e("    kshana_sort_i(r);")
c_e("    return r;")
c_e("}")
c_e("static kshana_arr_f *kshana_sorted_f(kshana_arr_f *a) {")
c_e("    kshana_arr_f *r = kshana_arr_f_new();")
c_e("    if (a) for (long long k = 0; k < a->len; k++) kshana_push_f(r, a->data[k]);")
c_e("    kshana_sort_f(r);")
c_e("    return r;")
c_e("}")
c_e("static kshana_arr_s *kshana_sorted_s(kshana_arr_s *a) {")
c_e("    kshana_arr_s *r = kshana_arr_s_new();")
c_e("    if (a) for (long long k = 0; k < a->len; k++) kshana_push_s(r, a->data[k]);")
c_e("    kshana_sort_s(r);")
c_e("    return r;")
c_e("}")
c_e("static kshana_arr_b *kshana_sorted_b(kshana_arr_b *a) {")
c_e("    kshana_arr_b *r = kshana_arr_b_new();")
c_e("    if (a) for (long long k = 0; k < a->len; k++) kshana_push_b(r, a->data[k]);")
c_e("    kshana_sort_b(r);")
c_e("    return r;")
c_e("}")
c_e("typedef long long (*kshana_cmp_i_fn)(long long, long long);")
c_e("typedef long long (*kshana_cmp_s_fn)(const char *, const char *);")
c_e("typedef long long (*kshana_cmp_f_fn)(double, double);")
c_e("/* Stable merge sort O(n log n) comparator calls (v7; was insertion). */")
c_e("static void kshana_msort_i(long long *d, long long *tmp, long long lo, long long hi, kshana_cmp_i_fn cmp) {")
c_e("    if (hi - lo < 2) return;")
c_e("    long long mid = lo + (hi - lo) / 2;")
c_e("    kshana_msort_i(d, tmp, lo, mid, cmp);")
c_e("    kshana_msort_i(d, tmp, mid, hi, cmp);")
c_e("    long long a = lo, b = mid, k = lo;")
c_e("    while (a < mid && b < hi) tmp[k++] = cmp(d[a], d[b]) <= 0 ? d[a++] : d[b++];")
c_e("    while (a < mid) tmp[k++] = d[a++];")
c_e("    while (b < hi) tmp[k++] = d[b++];")
c_e("    for (long long j = lo; j < hi; j++) d[j] = tmp[j];")
c_e("}")
c_e("static kshana_arr_i *kshana_sortcmp_i(kshana_arr_i *a, kshana_cmp_i_fn cmp) {")
c_e("    if (!a || a->len < 2) return a;")
c_e("    long long *tmp = (long long *)malloc(sizeof(long long) * (size_t)a->len);")
c_e("    if (!tmp) return a;")
c_e("    kshana_msort_i(a->data, tmp, 0, a->len, cmp);")
c_e("    free(tmp);")
c_e("    return a;")
c_e("}")
c_e("/* Stable merge sort O(n log n) comparator calls (v7; was insertion). */")
c_e("static void kshana_msort_s(const char * *d, const char * *tmp, long long lo, long long hi, kshana_cmp_s_fn cmp) {")
c_e("    if (hi - lo < 2) return;")
c_e("    long long mid = lo + (hi - lo) / 2;")
c_e("    kshana_msort_s(d, tmp, lo, mid, cmp);")
c_e("    kshana_msort_s(d, tmp, mid, hi, cmp);")
c_e("    long long a = lo, b = mid, k = lo;")
c_e("    while (a < mid && b < hi) tmp[k++] = cmp(d[a], d[b]) <= 0 ? d[a++] : d[b++];")
c_e("    while (a < mid) tmp[k++] = d[a++];")
c_e("    while (b < hi) tmp[k++] = d[b++];")
c_e("    for (long long j = lo; j < hi; j++) d[j] = tmp[j];")
c_e("}")
c_e("static kshana_arr_s *kshana_sortcmp_s(kshana_arr_s *a, kshana_cmp_s_fn cmp) {")
c_e("    if (!a || a->len < 2) return a;")
c_e("    const char * *tmp = (const char * *)malloc(sizeof(const char *) * (size_t)a->len);")
c_e("    if (!tmp) return a;")
c_e("    kshana_msort_s(a->data, tmp, 0, a->len, cmp);")
c_e("    free(tmp);")
c_e("    return a;")
c_e("}")
c_e("/* Stable merge sort O(n log n) comparator calls (v7; was insertion). */")
c_e("static void kshana_msort_f(double *d, double *tmp, long long lo, long long hi, kshana_cmp_f_fn cmp) {")
c_e("    if (hi - lo < 2) return;")
c_e("    long long mid = lo + (hi - lo) / 2;")
c_e("    kshana_msort_f(d, tmp, lo, mid, cmp);")
c_e("    kshana_msort_f(d, tmp, mid, hi, cmp);")
c_e("    long long a = lo, b = mid, k = lo;")
c_e("    while (a < mid && b < hi) tmp[k++] = cmp(d[a], d[b]) <= 0 ? d[a++] : d[b++];")
c_e("    while (a < mid) tmp[k++] = d[a++];")
c_e("    while (b < hi) tmp[k++] = d[b++];")
c_e("    for (long long j = lo; j < hi; j++) d[j] = tmp[j];")
c_e("}")
c_e("static kshana_arr_f *kshana_sortcmp_f(kshana_arr_f *a, kshana_cmp_f_fn cmp) {")
c_e("    if (!a || a->len < 2) return a;")
c_e("    double *tmp = (double *)malloc(sizeof(double) * (size_t)a->len);")
c_e("    if (!tmp) return a;")
c_e("    kshana_msort_f(a->data, tmp, 0, a->len, cmp);")
c_e("    free(tmp);")
c_e("    return a;")
c_e("}")
c_e("/* JSON parsed handle: validate once, look up many times. */")
c_e("static const char *kshana_jdocs[256];")
c_e("static long long kshana_jparse(const char *json) {")
c_e("    if (!kshana_js(json)) { kshana_rt_file_err = \"invalid json\"; return -1; }")
c_e("    for (int k = 0; k < 256; k++) {")
c_e("        if (!kshana_jdocs[k]) {")
c_e("            kshana_jdocs[k] = kshana_strdup_n(json, strlen(json));")
c_e("            kshana_rt_file_err = \"\";")
c_e("            return k;")
c_e("        }")
c_e("    }")
c_e("    kshana_rt_file_err = \"too many json handles\";")
c_e("    return -1;")
c_e("}")
c_e("static const char *kshana_jgeth(long long h, const char *key) {")
c_e("    if (h < 0 || h >= 256 || !kshana_jdocs[h]) {")
c_e("        kshana_rt_file_err = \"invalid json handle\";")
c_e("        return \"\";")
c_e("    }")
c_e("    return kshana_jget(kshana_jdocs[h], key);")
c_e("}")
c_e("static int kshana_jfree(long long h) {")
c_e("    if (h < 0 || h >= 256 || !kshana_jdocs[h]) return 0;")
c_e("    kshana_jdocs[h] = NULL;")
c_e("    return 1;")
c_e("}")
c_e("/* Run cmd feeding body on stdin (HTTP bodies must not ride argv). */")
c_e("static const char *kshana_capture_stdin(const char *cmd, const char *body, long long *code) {")
c_e("#ifdef _WIN32")
c_e("    (void)body;")
c_e("    return kshana_capture(cmd, code);")
c_e("#else")
c_e("    int inpipe[2]; int outpipe[2];")
c_e("    if (pipe(inpipe) != 0 || pipe(outpipe) != 0) {")
c_e("        kshana_rt_file_err = \"cannot start process\"; *code = -1; return \"\";")
c_e("    }")
c_e("    pid_t pid = fork();")
c_e("    if (pid == 0) {")
c_e("        dup2(inpipe[0], 0);")
c_e("        dup2(outpipe[1], 1);")
c_e("        close(inpipe[0]); close(inpipe[1]);")
c_e("        close(outpipe[0]); close(outpipe[1]);")
c_e("        execl(\"/bin/sh\", \"sh\", \"-c\", cmd, (char *)NULL);")
c_e("        _exit(127);")
c_e("    }")
c_e("    close(inpipe[0]); close(outpipe[1]);")
c_e("    size_t bl = strlen(body); size_t sent = 0;")
c_e("    kshana_sb b = {0, 0, 0};")
c_e("    int infd = inpipe[1]; int outfd = outpipe[0];")
c_e("    while (infd >= 0 || outfd >= 0) {")
c_e("        struct pollfd pf[2];")
c_e("        pf[0].fd = infd; pf[0].events = POLLOUT; pf[0].revents = 0;")
c_e("        pf[1].fd = outfd; pf[1].events = POLLIN; pf[1].revents = 0;")
c_e("        if (poll(pf, 2, 30000) < 0) break;")
c_e("        if (infd >= 0 && (pf[0].revents & (POLLOUT | POLLERR | POLLHUP))) {")
c_e("            ssize_t w = write(infd, body + sent, bl - sent > 8192 ? 8192 : bl - sent);")
c_e("            if (w > 0) sent += (size_t)w;")
c_e("            if (w <= 0 || sent >= bl) { close(infd); infd = -1; }")
c_e("        }")
c_e("        if (outfd >= 0 && (pf[1].revents & (POLLIN | POLLERR | POLLHUP))) {")
c_e("            char tmp[8192];")
c_e("            ssize_t got = read(outfd, tmp, sizeof(tmp));")
c_e("            if (got > 0) kshana_sb_putn(&b, tmp, (size_t)got);")
c_e("            else { close(outfd); outfd = -1; }")
c_e("        }")
c_e("    }")
c_e("    if (infd >= 0) close(infd);")
c_e("    if (outfd >= 0) close(outfd);")
c_e("    int status = 0;")
c_e("    waitpid(pid, &status, 0);")
c_e("    if (WIFEXITED(status)) *code = WEXITSTATUS(status);")
c_e("    else if (WIFSIGNALED(status)) *code = 128 + WTERMSIG(status);")
c_e("    else *code = -1;")
c_e("    return kshana_sb_done(&b);")
c_e("#endif")
c_e("}")
c_e("static void kshana_rt_end(void) { }")
c_e("")
c_e("/* kshana:runtime-end */")
}

# ---- structs -------------------------------------------------------------
$c_visitstruct(name:s){
*cgorder,cgseen
?c_hasin(cgseen,name){^}
cgseen<<name
fts:=structfieldtypes(name)
@ft:fts{?c_isstruct(ft){c_visitstruct(ft)}}
cgorder<<name
}
$c_structorder():as{
*cgorder,cgseen
cgorder:=[];cgseen:=[]
@n:sname{c_visitstruct(n)}
^cgorder
}
$c_printval(t:s,code:s,ind:i){
?(c_isstruct(t))||(c_isiface(t))||(c_iscomp(t))||(c_isresult(t)){c_ei(c_printfn(t)+"("+code+");",ind);^}
?t=="float"{c_ei("printf(\"%.15g\", "+code+");",ind);^}
?t=="bool"{c_ei("printf(\"%s\", ("+code+" ? \"true\" : \"false\"));",ind);^}
?t=="string"{c_ei("printf(\"%s\", "+code+");",ind);^}
c_ei("printf(\"%lld\", "+code+");",ind)
}
$c_emitstructs(){
order:=c_structorder()
?|order|==0{
@t:cgcomp{
?!has(" ai af as ab "," "+t+" "){
c_e("static void "+c_printfn(t)+"("+c_ctype(t)+" v);")
c_e("static int "+c_eqfn(t)+"("+c_ctype(t)+" a, "+c_ctype(t)+" b);")
}
}
^
}
@name:order{
fns:=structfields(name);fts:=structfieldtypes(name)
parts:as:=[]
k:=0;~k<|fns|{parts<<c_ctype(fts[k])+" f_"+fns[k]+";";k+=1}
c_e("typedef struct ks_"+name+" { "+jn(parts," ")+" } ks_"+name+";")
}
c_e("")
@name:order{
c_e("static void kshana_print_"+name+"(ks_"+name+" v);")
c_e("static int kshana_eq_"+name+"(ks_"+name+" a, ks_"+name+" b);")
}
@t:cgcomp{
?!has(" ai af as ab "," "+t+" "){
c_e("static void "+c_printfn(t)+"("+c_ctype(t)+" v);")
c_e("static int "+c_eqfn(t)+"("+c_ctype(t)+" a, "+c_ctype(t)+" b);")
}
}
c_e("")
@name:order{
fns:=structfields(name);fts:=structfieldtypes(name)
c_e("static void kshana_print_"+name+"(ks_"+name+" v) {")
c_ei("printf(\""+name+"{\");",1)
k:=0
~k<|fns|{
sep:="";?k>0{sep:=", "}
c_ei("printf(\""+sep+fns[k]+"=\");",1)
c_printval(fts[k],"v.f_"+fns[k],1)
k+=1
}
c_ei("printf(\"}\");",1)
c_e("}")
conds:as:=[]
k:=0
~k<|fns|{
ft:=fts[k];fnm:=fns[k]
conds<<c_eqexpr(ft,"a.f_"+fnm,"b.f_"+fnm)
k+=1
}
c_e("static int kshana_eq_"+name+"(ks_"+name+" a, ks_"+name+" b) {")
c_ei("return "+jn(conds," && ")+";",1)
c_e("}")
}
@name:order{
arr:="kshana_arr_"+name;ct:="ks_"+name
c_e("typedef struct "+arr+" { long long len; long long cap; int owned; "+ct+" *data; } "+arr+";")
c_e("static "+arr+" *kshana_arr_"+name+"_new(void) {")
c_ei(arr+" *a = ("+arr+" *)kshana_alloc(sizeof("+arr+"));",1)
c_ei("a->len = 0; a->cap = 0; a->data = NULL; return a;",1)
c_e("}")
c_e("static "+arr+" *kshana_push_"+name+"("+arr+" *a, "+ct+" v) {")
c_ei("if (!a) a = kshana_arr_"+name+"_new();",1)
c_ei("if (a->len == a->cap) { a->cap = a->cap ? a->cap * 2 : 8;",1)
c_ei("a->data = ("+ct+" *)kshana_grow(a->data, &a->owned, sizeof("+ct+"), a->len, a->cap); }",2)
c_ei("a->data[a->len++] = v; return a;",1)
c_e("}")
c_e("static "+arr+" *kshana_arr_"+name+"_of(int n, ...) {")
c_ei(arr+" *a = kshana_arr_"+name+"_new(); va_list ap; va_start(ap, n);",1)
c_ei("for (int k = 0; k < n; k++) kshana_push_"+name+"(a, va_arg(ap, "+ct+"));",1)
c_ei("va_end(ap); return a;",1)
c_e("}")
c_e("static "+ct+" kshana_get_"+name+"("+arr+" *a, long long idx, int line) {")
c_ei("long long len = a ? a->len : 0;",1)
c_ei("return a->data[kshana_norm(idx, len, line)];",1)
c_e("}")
c_e("static void kshana_set_"+name+"("+arr+" *a, long long idx, "+ct+" v, int line) {")
c_ei("long long len = a ? a->len : 0;",1)
c_ei("a->data[kshana_norm(idx, len, line)] = v;",1)
c_e("}")
c_e("static "+ct+" kshana_pop_"+name+"("+arr+" *a, int line) {")
c_ei("if (!a || a->len == 0) kshana_oob(-1, 0, line);",1)
c_ei("return a->data[--a->len];",1)
c_e("}")
c_e("static "+arr+" *kshana_slice_"+name+"("+arr+" *a, long long lo, int has_lo, long long hi, int has_hi) {")
c_ei(arr+" *r = kshana_arr_"+name+"_new(); long long len = a ? a->len : 0;",1)
c_ei("long long x, y; kshana_slice_bounds(len, lo, has_lo, hi, has_hi, &x, &y);",1)
c_ei("for (long long k = x; k < y; k++) kshana_push_"+name+"(r, a->data[k]);",1)
c_ei("return r;",1)
c_e("}")
c_e("static "+arr+" *kshana_cat_"+name+"("+arr+" *a, "+arr+" *b) {")
c_ei(arr+" *r = kshana_arr_"+name+"_new();",1)
c_ei("if (a) for (long long k = 0; k < a->len; k++) kshana_push_"+name+"(r, a->data[k]);",1)
c_ei("if (b) for (long long k = 0; k < b->len; k++) kshana_push_"+name+"(r, b->data[k]);",1)
c_ei("return r;",1)
c_e("}")
c_e("static int kshana_eq_arr_"+name+"("+arr+" *a, "+arr+" *b) {")
c_ei("long long la = a ? a->len : 0, lb = b ? b->len : 0;",1)
c_ei("if (la != lb) return 0;",1)
c_ei("for (long long k = 0; k < la; k++) if (!kshana_eq_"+name+"(a->data[k], b->data[k])) return 0;",1)
c_ei("return 1;",1)
c_e("}")
c_e("static void kshana_rev_"+name+"("+arr+" *a) {")
c_ei("if (!a) return;",1)
c_ei("for (long long k = 0; k < a->len / 2; k++) { "+ct+" t = a->data[k];",1)
c_ei("a->data[k] = a->data[a->len - 1 - k]; a->data[a->len - 1 - k] = t; }",2)
c_e("}")
c_e("static void kshana_print_arr_"+name+"("+arr+" *a) {")
c_ei("printf(\"[\");",1)
c_ei("if (a) for (long long k = 0; k < a->len; k++) {",1)
c_ei("if (k) printf(\", \");",2)
c_ei("kshana_print_"+name+"(a->data[k]);",2)
c_ei("}",1)
c_ei("printf(\"]\");",1)
c_e("}")
}
c_e("")
}


# ---- nested arrays + maps runtime (mirror _emit_composites) ----------------
$c_emitresult(t:s){
code:=c_arrcode(t);elem:=c_elem(t);ect:=c_ctype(elem)
c_e("struct ks_res_"+code+" { int ok; "+ect+" val; const char *err; };")
c_e("static void kshana_print_res_"+code+"(ks_res_"+code+" *v) {")
c_ei("if (!v) { printf(\"bad(\\\"nil\\\")\"); return; }",1)
c_ei("if (!v->ok) { printf(\"bad(\\\"%s\\\")\", v->err); return; }",1)
c_ei("printf(\"ok(\");",1)
?elem=="string"{c_ei("printf(\"\\\"%s\\\"\", v->val);",1)}:{c_printval(elem,"v->val",1)}
c_ei("printf(\")\");",1)
c_e("}")
c_e("static int kshana_eq_res_"+code+"(ks_res_"+code+" *a, ks_res_"+code+" *b) {")
c_ei("if (!a || !b) return a == b;",1)
c_ei("if (a->ok != b->ok) return 0;",1)
eq:=c_eqexpr(elem,"a->val","b->val")
c_ei("return a->ok ? ("+eq+") : strcmp(a->err, b->err) == 0;",1)
c_e("}")
}
$c_emitifacedispatch(){
ii:=0
~ii<|iname|{
inamev:=iname[ii]
impls:=c_iface_impls(inamev)
k:=0
~k<a_imcount[ii]{
mn:=a_imname[a_imstart[ii]+k]
pts:=a_imptypes[a_imstart[ii]+k]
retv:=a_imret[a_imstart[ii]+k]
ptlist:as:=[]
?pts!=""{ptlist:=sp(pts,",")}
params:as:=["ks_iface_"+inamev+" self"]
argstr:=""
j:=0;~j<|ptlist|{
params<<c_ctype(ptlist[j])+" a"+ts(j)
argstr+=", a"+ts(j)
j+=1
}
c_e("static "+c_ctype(retv)+" ks_iface_"+inamev+"_"+mn+"("+jn(params,", ")+") {")
c_ei("switch (self.tag) {",1)
tag:=1
@snamev:impls{
owner:=a_resolve_method(snamev,mn)
call:="kf_"+owner+"_"+mn+"(*(ks_"+snamev+" *)self.data"+argstr+")"
?owner!=snamev{
fparts:as:=[]
@f:structfields(owner){fparts<<"(*(ks_"+snamev+" *)self.data).f_"+f}
call="kf_"+owner+"_"+mn+"((ks_"+owner+"){"+jn(fparts,", ")+"}"+argstr+")"
}
?retv=="void"{
c_ei("case "+ts(tag)+": "+call+"; return;",1)
}:{
c_ei("case "+ts(tag)+": return "+call+";",1)
}
tag+=1
}
c_ei("default:",1)
c_ei("kshana_rt_error(\"R109\", \"interface "+inamev+" value is empty (nil), method "+mn+" call hua\", 0);",2)
?retv!="void"{c_ei("return "+c_defaultexpr(retv)+";",2)}
c_ei("}",1)
c_e("}")
k+=1
}
c_e("static void kshana_print_iface_"+inamev+"(ks_iface_"+inamev+" v) {")
c_ei("switch (v.tag) {",1)
tag:=1
@snamev:impls{
c_ei("case "+ts(tag)+": kshana_print_"+snamev+"(*(ks_"+snamev+" *)v.data); return;",1)
tag+=1
}
c_ei("default: printf(\"nil\"); return;",1)
c_ei("}",1)
c_e("}")
c_e("static int kshana_eq_iface_"+inamev+"(ks_iface_"+inamev+" a, ks_iface_"+inamev+" b) {")
c_ei("if (a.tag != b.tag) return 0;",1)
c_ei("switch (a.tag) {",1)
tag:=1
@snamev:impls{
c_ei("case "+ts(tag)+": return kshana_eq_"+snamev+"(*(ks_"+snamev+" *)a.data, *(ks_"+snamev+" *)b.data);",1)
tag+=1
}
c_ei("default: return 1;",1)
c_ei("}",1)
c_e("}")
ii+=1
}
?|iname|>0{c_e("")}
}
$c_emitnested(t:s){
code:=c_arrcode(t);elem:=c_elem(t);arr:="kshana_arr_"+code;ect:=c_ctype(elem)
c_e("typedef struct "+arr+" { long long len; long long cap; int owned; "+ect+" *data; } "+arr+";")
c_e("static "+arr+" *kshana_arr_"+code+"_new(void) {")
c_ei(arr+" *a = ("+arr+" *)kshana_alloc(sizeof("+arr+"));",1)
c_ei("a->len = 0; a->cap = 0; a->data = NULL; return a;",1)
c_e("}")
c_e("static "+arr+" *kshana_push_"+code+"("+arr+" *a, "+ect+" v) {")
c_ei("if (!a) a = kshana_arr_"+code+"_new();",1)
c_ei("if (a->len == a->cap) { a->cap = a->cap ? a->cap * 2 : 8;",1)
c_ei("a->data = ("+ect+" *)kshana_grow(a->data, &a->owned, sizeof("+ect+"), a->len, a->cap); }",2)
c_ei("a->data[a->len++] = v; return a;",1)
c_e("}")
c_e("static "+arr+" *kshana_arr_"+code+"_of(int n, ...) {")
c_ei(arr+" *a = kshana_arr_"+code+"_new(); va_list ap; va_start(ap, n);",1)
c_ei("for (int k = 0; k < n; k++) kshana_push_"+code+"(a, va_arg(ap, "+ect+"));",1)
c_ei("va_end(ap); return a;",1)
c_e("}")
c_e("static "+ect+" kshana_get_"+code+"("+arr+" *a, long long idx, int line) {")
c_ei("long long len = a ? a->len : 0;",1)
c_ei("return a->data[kshana_norm(idx, len, line)];",1)
c_e("}")
c_e("static void kshana_set_"+code+"("+arr+" *a, long long idx, "+ect+" v, int line) {")
c_ei("long long len = a ? a->len : 0;",1)
c_ei("a->data[kshana_norm(idx, len, line)] = v;",1)
c_e("}")
c_e("static "+ect+" kshana_pop_"+code+"("+arr+" *a, int line) {")
c_ei("if (!a || a->len == 0) kshana_oob(-1, 0, line);",1)
c_ei("return a->data[--a->len];",1)
c_e("}")
c_e("static "+arr+" *kshana_slice_"+code+"("+arr+" *a, long long lo, int has_lo, long long hi, int has_hi) {")
c_ei(arr+" *r = kshana_arr_"+code+"_new(); long long len = a ? a->len : 0;",1)
c_ei("long long x, y; kshana_slice_bounds(len, lo, has_lo, hi, has_hi, &x, &y);",1)
c_ei("for (long long k = x; k < y; k++) kshana_push_"+code+"(r, a->data[k]);",1)
c_ei("return r;",1)
c_e("}")
c_e("static "+arr+" *kshana_cat_"+code+"("+arr+" *a, "+arr+" *b) {")
c_ei(arr+" *r = kshana_arr_"+code+"_new();",1)
c_ei("if (a) for (long long k = 0; k < a->len; k++) kshana_push_"+code+"(r, a->data[k]);",1)
c_ei("if (b) for (long long k = 0; k < b->len; k++) kshana_push_"+code+"(r, b->data[k]);",1)
c_ei("return r;",1)
c_e("}")
c_e("static int kshana_eq_arr_"+code+"("+arr+" *a, "+arr+" *b) {")
c_ei("long long la = a ? a->len : 0, lb = b ? b->len : 0;",1)
c_ei("if (la != lb) return 0;",1)
eq:=c_eqexpr(elem,"a->data[k]","b->data[k]")
c_ei("for (long long k = 0; k < la; k++) if (!("+eq+")) return 0;",1)
c_ei("return 1;",1)
c_e("}")
c_e("static void kshana_rev_"+code+"("+arr+" *a) {")
c_ei("if (!a) return;",1)
c_ei("for (long long k = 0; k < a->len / 2; k++) { "+ect+" t = a->data[k];",1)
c_ei("a->data[k] = a->data[a->len - 1 - k]; a->data[a->len - 1 - k] = t; }",2)
c_e("}")
c_e("static void kshana_print_arr_"+code+"("+arr+" *a) {")
c_ei("printf(\"[\");",1)
c_ei("if (a) for (long long k = 0; k < a->len; k++) {",1)
c_ei("if (k) printf(\", \");",2)
c_printval(elem,"a->data[k]",2)
c_ei("}",1)
c_ei("printf(\"]\");",1)
c_e("}")
}
# v7.2: hash index over insertion-ordered keys/vals (mirror of
# compiler.py _emit_map; iteration order unchanged)
$c_emitmap(t:s){
code:=c_arrcode(t);val:=c_elem(t);mp:="kshana_map_"+code;vct:=c_ctype(val)
ikey:=c_isimap(t);kct:="const char *";?ikey{kct:="long long"}
c_e("typedef struct "+mp+" { long long len; long long cap; "+kct+" *keys; "+vct+" *vals; long long *htab; long long hcap; } "+mp+";")
c_e("static "+mp+" *kshana_map_"+code+"_new(void) {")
c_ei(mp+" *m = ("+mp+" *)kshana_alloc(sizeof("+mp+"));",1)
c_ei("m->len = 0; m->cap = 0; m->keys = NULL; m->vals = NULL; m->htab = NULL; m->hcap = 0; return m;",1)
c_e("}")
c_e("static unsigned long long kshana_mhash_"+code+"("+kct+" k) {")
?ikey{
c_ei("unsigned long long h = (unsigned long long)k * 11400714819323198485ULL;",1)
c_ei("return h ^ (h >> 32);",1)
}:{
c_ei("unsigned long long h = 1469598103934665603ULL;",1)
c_ei("for (const unsigned char *p = (const unsigned char *)k; *p; p++) { h ^= *p; h *= 1099511628211ULL; }",1)
c_ei("return h;",1)
}
c_e("}")
c_e("static void kshana_mrehash_"+code+"("+mp+" *m, long long ncap) {")
c_ei("long long *nt = (long long *)kshana_alloc(sizeof(long long) * (size_t)ncap);",1)
c_ei("for (long long i = 0; i < ncap; i++) nt[i] = 0;",1)
c_ei("for (long long i = 0; i < m->len; i++) {",1)
c_ei("unsigned long long h = kshana_mhash_"+code+"(m->keys[i]) & (unsigned long long)(ncap - 1);",2)
c_ei("while (nt[h]) h = (h + 1) & (unsigned long long)(ncap - 1);",2)
c_ei("nt[h] = i + 1;",2)
c_ei("}",1)
c_ei("m->htab = nt; m->hcap = ncap;",1)
c_e("}")
c_e("static long long kshana_mfind_"+code+"("+mp+" *m, "+kct+" k) {")
c_ei("if (!m || m->hcap == 0) return -1;",1)
c_ei("unsigned long long h = kshana_mhash_"+code+"(k) & (unsigned long long)(m->hcap - 1);",1)
c_ei("while (m->htab[h]) {",1)
c_ei("long long i = m->htab[h] - 1;",2)
?ikey{c_ei("if (m->keys[i] == k) return i;",2)}:{c_ei("if (strcmp(m->keys[i], k) == 0) return i;",2)}
c_ei("h = (h + 1) & (unsigned long long)(m->hcap - 1);",2)
c_ei("}",1)
c_ei("return -1;",1)
c_e("}")
c_e("static "+vct+" kshana_mget_"+code+"("+mp+" *m, "+kct+" k, int line) {")
c_ei("long long i = kshana_mfind_"+code+"(m, k);",1)
c_ei("if (i < 0) {",1)
c_ei("static _Thread_local char buf[256];",2)
?ikey{c_ei("snprintf(buf, sizeof(buf), \"map key not found: %lld\", k);",2)}:{c_ei("snprintf(buf, sizeof(buf), \"map key not found: %s\", k);",2)}
c_ei("kshana_rt_error(\"R104\", buf, line);",2)
c_ei("}",1)
c_ei("return m->vals[i];",1)
c_e("}")
c_e("static "+vct+" kshana_mgetd_"+code+"("+mp+" *m, "+kct+" k, "+vct+" dflt) {")
c_ei("long long i = kshana_mfind_"+code+"(m, k);",1)
c_ei("return i < 0 ? dflt : m->vals[i];",1)
c_e("}")
c_e("static "+mp+" *kshana_mset_"+code+"("+mp+" *m, "+kct+" k, "+vct+" v) {")
c_ei("if (!m) m = kshana_map_"+code+"_new();",1)
c_ei("long long i = kshana_mfind_"+code+"(m, k);",1)
c_ei("if (i >= 0) { m->vals[i] = v; return m; }",1)
c_ei("if (m->len == m->cap) { m->cap = m->cap ? m->cap * 2 : 8;",1)
c_ei("m->keys = ("+kct+" *)kshana_realloc(m->keys, sizeof("+kct+") * (size_t)m->cap);",2)
c_ei("m->vals = ("+vct+" *)kshana_realloc(m->vals, sizeof("+vct+") * (size_t)m->cap); }",2)
c_ei("m->keys[m->len] = k; m->vals[m->len] = v; m->len++;",1)
c_ei("if (m->len * 2 > m->hcap) kshana_mrehash_"+code+"(m, m->hcap ? m->hcap * 2 : 16);",1)
c_ei("else {",1)
c_ei("unsigned long long h = kshana_mhash_"+code+"(k) & (unsigned long long)(m->hcap - 1);",2)
c_ei("while (m->htab[h]) h = (h + 1) & (unsigned long long)(m->hcap - 1);",2)
c_ei("m->htab[h] = m->len;",2)
c_ei("}",1)
c_ei("return m;",1)
c_e("}")
c_e("static int kshana_mhas_"+code+"("+mp+" *m, "+kct+" k) {")
c_ei("return kshana_mfind_"+code+"(m, k) >= 0;",1)
c_e("}")
c_e("static int kshana_mdel_"+code+"("+mp+" *m, "+kct+" k) {")
c_ei("long long i = kshana_mfind_"+code+"(m, k);",1)
c_ei("if (i < 0) return 0;",1)
c_ei("for (long long j = i + 1; j < m->len; j++) { m->keys[j - 1] = m->keys[j]; m->vals[j - 1] = m->vals[j]; }",1)
c_ei("m->len--;",1)
c_ei("if (m->hcap) kshana_mrehash_"+code+"(m, m->hcap);",1)
c_ei("return 1;",1)
c_e("}")
karr:="kshana_arr_s";kpush:="kshana_push_s";?ikey{karr:="kshana_arr_i";kpush:="kshana_push_i"}
c_e("static "+karr+" *kshana_mkeys_"+code+"("+mp+" *m) {")
c_ei(karr+" *r = "+karr+"_new();",1)
c_ei("if (m) for (long long i = 0; i < m->len; i++) "+kpush+"(r, m->keys[i]);",1)
c_ei("return r;",1)
c_e("}")
c_e("static "+mp+" *kshana_mcat_"+code+"("+mp+" *a, "+mp+" *b) {")
c_ei(mp+" *r = kshana_map_"+code+"_new();",1)
c_ei("if (a) for (long long i = 0; i < a->len; i++) kshana_mset_"+code+"(r, a->keys[i], a->vals[i]);",1)
c_ei("if (b) for (long long i = 0; i < b->len; i++) kshana_mset_"+code+"(r, b->keys[i], b->vals[i]);",1)
c_ei("return r;",1)
c_e("}")
c_e("static int kshana_eq_map_"+code+"("+mp+" *a, "+mp+" *b) {")
c_ei("long long la = a ? a->len : 0, lb = b ? b->len : 0;",1)
c_ei("if (la != lb) return 0;",1)
c_ei("for (long long i = 0; i < la; i++) {",1)
c_ei("long long j = kshana_mfind_"+code+"(b, a->keys[i]);",2)
eq:=c_eqexpr(val,"a->vals[i]","b->vals[j]")
c_ei("if (j < 0 || !("+eq+")) return 0;",2)
c_ei("}",1)
c_ei("return 1;",1)
c_e("}")
c_e("static void kshana_print_map_"+code+"("+mp+" *m) {")
c_ei("printf(\"{\");",1)
c_ei("if (m) for (long long k = 0; k < m->len; k++) {",1)
?ikey{c_ei("printf(\"%s%lld: \", k ? \", \" : \"\", m->keys[k]);",2)}:{c_ei("printf(\"%s\\\"%s\\\": \", k ? \", \" : \"\", m->keys[k]);",2)}
?val=="string"{c_ei("printf(\"\\\"%s\\\"\", m->vals[k]);",2)}:{c_printval(val,"m->vals[k]",2)}
c_ei("}",1)
c_ei("printf(\"}\");",1)
c_e("}")
}
$c_emitcomposites(){
todo:=0
@t:cgcomp{
?!has(" ai af as ab "," "+t+" "){
?!(c_isarr(t)&&c_isstruct(c_elem(t))){
todo+=1
?c_isresult(t){c_emitresult(t)}:?c_isarr(t){c_emitnested(t)}:{c_emitmap(t)}
}
}
}
?todo>0{c_e("")}
}

# ---- map/flt/red helpers ---------------------------------------------------
$c_helpername(node:i,scope:s):s{
*cghelpk,cghelparr,cghelpfn,cghelpacc,cghelpname
kind:=nv[node]
arrt:=typeof(kidat(node,0),scope)
fnname:=nv[kidat(node,nkids(node)-1)]
acct:=""
?kind=="red"{acct:=typeof(kidat(node,1),scope)}
k:=0
~k<|cghelpk|{
?(cghelpk[k]==kind)&&(cghelparr[k]==arrt)&&(cghelpfn[k]==fnname)&&(cghelpacc[k]==acct){^cghelpname[k]}
k+=1
}
hname:="kshana_"+kind+"_"+arrt+"_"+fnname
?acct!=""{hname+="_"+acct}
cghelpk<<kind;cghelparr<<arrt;cghelpfn<<fnname;cghelpacc<<acct;cghelpname<<hname
^hname
}
$c_walkhelp(node:i,scope:s){
?nk[node]=="Match"{
c_walkhelp(kidat(node,0),scope)
k:=1;~k<nkids(node){cs:=kidat(node,k);?naux[cs]!="default"{c_walkhelp(cs,scope)};k+=1}
k:=1;~k<nkids(node){cs:=kidat(node,k);?naux[cs]=="default"{c_walkhelp(cs,scope)};k+=1}
^
}
?(nk[node]=="Call")&&has(" map flt red "," "+nv[node]+" "){c_helpername(node,scope)}
k:=0;~k<nkids(node){c_walkhelp(kidat(node,k),scope);k+=1}
}
$c_emithelpers(){
k:=0
~k<|cghelpk|{
kind:=cghelpk[k];arrt:=cghelparr[k];fnname:=cghelpfn[k];acct:=cghelpacc[k];helper:=cghelpname[k]
acode:=c_arrcode(arrt);arrc:=c_ctype(arrt)
?kind=="map"{
fi:=c_idxof(fnames,fnname);rt:="int";?fi>=0{rt:=c_normret(fret[fi],fnode[fi])}
rest:=c_arrtype(rt)
resc:=c_ctype(rest);rescode:=c_arrcode(rest)
c_e("static "+resc+" "+helper+"("+arrc+" a) {")
c_ei(resc+" r = kshana_arr_"+rescode+"_new();",1)
c_ei("if (a) for (long long k = 0; k < a->len; k++) kshana_push_"+rescode+"(r, kf_"+fnname+"(a->data[k]));",1)
c_ei("return r;",1)
}:?kind=="flt"{
c_e("static "+arrc+" "+helper+"("+arrc+" a) {")
c_ei(arrc+" r = kshana_arr_"+acode+"_new();",1)
c_ei("if (a) for (long long k = 0; k < a->len; k++) if (kf_"+fnname+"(a->data[k])) kshana_push_"+acode+"(r, a->data[k]);",1)
c_ei("return r;",1)
}:{
accc:=c_ctype(acct)
c_e("static "+accc+" "+helper+"("+arrc+" a, "+accc+" acc) {")
c_ei("if (a) for (long long k = 0; k < a->len; k++) acc = kf_"+fnname+"(acc, a->data[k]);",1)
c_ei("return acc;",1)
}
c_e("}")
k+=1
}
?|cghelpk|>0{c_e("")}
}

# ---- locals collection (Python _collect_vars order) ------------------------
$c_findglobals(node:i,skip:as){
?nk[node]=="GlobalDecl"{
k:=0;~k<nkids(node){nm:=nv[kidat(node,k)];?!c_hasin(skip,nm){skip<<nm};k+=1}
^
}
k:=0;~k<nkids(node){c_findglobals(kidat(node,k),skip);k+=1}
}
$c_collectblock(block:i,locals:as,skip:as){
k:=0;~k<nkids(block){c_collect(kidat(block,k),locals,skip);k+=1}
}
$c_collect(stmt:i,locals:as,skip:as){
kind:=nk[stmt]
?kind=="Assign"{
?(!c_hasin(skip,nv[stmt]))&&(!c_hasin(locals,nv[stmt])){locals<<nv[stmt]}
^
}
?kind=="ForRange"{
?(!c_hasin(skip,nv[stmt]))&&(!c_hasin(locals,nv[stmt])){locals<<nv[stmt]}
c_collectblock(kidat(stmt,nkids(stmt)-1),locals,skip);^
}
?kind=="ForEach"{
?(!c_hasin(skip,nv[stmt]))&&(!c_hasin(locals,nv[stmt])){locals<<nv[stmt]}
c_collectblock(kidat(stmt,1),locals,skip);^
}
?kind=="If"{
c_collectblock(kidat(stmt,1),locals,skip)
?nkids(stmt)>2{c_collectblock(kidat(stmt,2),locals,skip)}
^
}
?kind=="While"{c_collectblock(kidat(stmt,1),locals,skip);^}
?kind=="Try"{
c_collectblock(kidat(stmt,0),locals,skip)
?nkids(stmt)>1{c_collectblock(kidat(stmt,1),locals,skip)}
^
}
?kind=="Match"{
k:=1;~k<nkids(stmt){cs:=kidat(stmt,k);?naux[cs]!="default"{c_collectblock(kidat(cs,nkids(cs)-1),locals,skip)};k+=1}
k:=1;~k<nkids(stmt){cs:=kidat(stmt,k);?naux[cs]=="default"{c_collectblock(kidat(cs,nkids(cs)-1),locals,skip)};k+=1}
^
}
?kind=="Block"{c_collectblock(stmt,locals,skip);^}
}
$c_paramsig(fnnode:i,fname:s):s{
pc:=ti(naux2[fnnode])
?pc==0{^"void"}
parts:as:=[]
k:=0
~k<pc{
pt:=c_normt(fparamtype(fname,k))
parts<<c_ctype(pt)+" ku_"+nv[kidat(fnnode,k)]
k+=1
}
^jn(parts,", ")
}
$c_usestry(node:i):b{
?nk[node]=="Try"{^true}
?(nk[node]=="Call")&&(nv[node]=="thr"){^true}
k:=0
~k<nkids(node){?c_usestry(kidat(node,k)){^true};k+=1}
^false
}
$c_histry(node:i):b{
?nk[node]=="Try"{^true}
k:=0
~k<nkids(node){?c_histry(kidat(node,k)){^true};k+=1}
^false
}
$c_dbgframe(fname:s,names:as,types:as,line:i){
?|names|>0{
dparts:as:=[]
k:=0
~k<|names|{
dparts<<"{\""+names[k]+"\", \""+c_typecode(c_normt(types[k]))+"\", &ku_"+names[k]+"}"
k+=1
}
c_ei("kshana_dbg_var kshana_dbg_vars[] = {"+jn(dparts,", ")+"};",1)
c_ei("kshana_dbg_push(\""+fname+"\", kshana_dbg_vars, "+ts(|names|)+");",1)
}:{c_ei("kshana_dbg_push(\""+fname+"\", 0, 0);",1)}
c_ei("kshana_dbg_enter(\""+fname+"\", "+ts(line)+");",1)
}
$c_genfunc(fnnode:i){
*cgscope,cglocals,cgtry,cgloop,cgfntry,cgret
fname:=nv[fnnode]
fi:=c_idxof(fnames,fname);rt:="void";?fi>=0{rt:=c_normret(fret[fi],fnnode)}
cgret:=rt
pc:=ti(naux2[fnnode])
cgscope:=fname
cglocals:=[]
params:as:=[]
k:=0;~k<pc{pn:=nv[kidat(fnnode,k)];params<<pn;cglocals<<pn;k+=1}
skip:as:=[]
k:=pc;~k<nkids(fnnode){c_findglobals(kidat(fnnode,k),skip);k+=1}
k:=pc;~k<nkids(fnnode){c_collect(kidat(fnnode,k),cglocals,skip);k+=1}
cgfntry:=false
k:=pc;~k<nkids(fnnode){?c_histry(kidat(fnnode,k)){cgfntry:=true};k+=1}
cgtry:=0;cgloop:=[]
implsfx:="";?cgprof{implsfx:="__profimpl"}
c_e("static KS_NOINLINE "+c_ctype(rt)+" kf_"+rep(fname,".","_")+implsfx+"("+c_paramsig(fnnode,fname)+") {")
k:=0
~k<|cglocals|{
nm:=cglocals[k]
?!c_hasin(params,nm){
t:=c_normt(vartype(fname,nm))
c_ei(c_ctype(t)+" ku_"+nm+" = "+c_cdef(t)+";",1)
}
k+=1
}
?rt!="void"{c_ei(c_ctype(rt)+" kshana_ret;",1)}
?cgfntry{c_ei("int kshana_try_save = kshana_try_depth;",1)}
?cgtrack{
c_ei("if (kshana_rt_stack_depth < 256) { kshana_rt_stack_fn[kshana_rt_stack_depth] = \""+fname+"\"; kshana_rt_stack_line[kshana_rt_stack_depth] = "+ts(nl[fnnode])+"; kshana_rt_stack_depth++; }",1)
dtypes:as:=[]
@cgl:cglocals{dtypes<<vartype(fname,cgl)}
c_dbgframe(fname,cglocals,dtypes,nl[fnnode])
c_ei("if (kshana_rt_debug > 0) kshana_trace_enter(\""+fname+"\", "+ts(nl[fnnode])+");",1)
}
k:=pc;~k<nkids(fnnode){c_stmt(kidat(fnnode,k),1);k+=1}
?cgtrack{c_ei("kshana_dbg_pop();",1);c_ei("if (kshana_rt_stack_depth > 0) kshana_rt_stack_depth--;",1)}
?rt!="void"{
lastk:=kidat(fnnode,nkids(fnnode)-1)
?nk[lastk]!="Return"{c_ei("return "+c_defaultexpr(rt)+";",1)}
}
c_e("}")
?cgprof{
pidx:=c_idxof(fnames,fname)
pargs:as:=[]
@pn:params{pargs<<"ku_"+pn}
c_e("static "+c_ctype(rt)+" kf_"+rep(fname,".","_")+"("+c_paramsig(fnnode,fname)+") {")
c_ei("long long kshana_prof_start = kshana_prof_enter("+ts(pidx)+");",1)
?rt!="void"{
c_ei(c_ctype(rt)+" kshana_prof_r = kf_"+rep(fname,".","_")+"__profimpl("+jn(pargs,", ")+");",1)
c_ei("kshana_prof_exit("+ts(pidx)+", kshana_prof_start);",1)
c_ei("return kshana_prof_r;",1)
}:{
c_ei("kf_"+rep(fname,".","_")+"__profimpl("+jn(pargs,", ")+");",1)
c_ei("kshana_prof_exit("+ts(pidx)+", kshana_prof_start);",1)
}
c_e("}")
}
c_e("")
}
$c_covwalk(node:i){
*cgcovlines
?has(" Assign Print If While ForRange ForEach Return Break Continue Exit ExprStmt PushStmt IndexAssign FieldAssign Try Match "," "+nk[node]+" "){
?idx(cgcovlines,nl[node])<0{cgcovlines<<nl[node]}
}
k:=0;~k<nkids(node){c_covwalk(kidat(node,k));k+=1}
}
$c_genmain(root:i){
*cgscope,cglocals,cgtry,cgloop,cgfntry,cgret
cgscope:="";cglocals:=[];cgret:="void"
cgfntry:=false
k:=0
~k<nkids(root){
stmt:=kidat(root,k)
?nk[stmt]!="FuncDef"&&c_histry(stmt){cgfntry:=true}
k+=1
}
cgtry:=0;cgloop:=[]
c_e("int main(int argc, char **argv) {")
c_ei("kshana_rt_argc = argc; kshana_rt_argv = argv;",1)
c_ei("atexit(kshana_arena_free);",1)
c_ei("if (getenv(\"KSHANA_MEM_REPORT\")) atexit(kshana_mem_report);",1)
c_ei("kshana_fn_table = kshana_fn_table_data;",1)
c_ei("kshana_fn_count = (int)(sizeof(kshana_fn_table_data) / sizeof(kshana_fn_table_data[0]));",1)
c_ei("kshana_rt_debug = getenv(\"KSHANA_DEBUG\") ? 1 : 0;",1)
c_ei("kshana_guard_install();",1)
?cgrel{c_ei("kshana_rt_unchecked = 1;",1)}
?cgdebug{c_ei("kshana_rt_debug = 1;",1)}
?cgcov{
@cl:cgcovlines{c_ei("kshana_cov_add("+ts(cl)+");",1)}
c_ei("atexit(kshana_cov_report);",1)
}
?cgprof{
k:=0;~k<|fnames|{c_ei("kshana_prof_name("+ts(k)+", \""+fnames[k]+"\");",1);k+=1}
c_ei("kshana_prof_name("+ts(|fnames|)+", \"main\");",1)
c_ei("atexit(kshana_prof_report);",1)
c_ei("long long kshana_prof_start = kshana_prof_enter("+ts(|fnames|)+");",1)
}
?cgfntry{c_ei("int kshana_try_save = kshana_try_depth;",1)}
?cgtrack{
c_ei("if (kshana_rt_stack_depth < 256) { kshana_rt_stack_fn[kshana_rt_stack_depth] = \"main\"; kshana_rt_stack_line[kshana_rt_stack_depth] = 1; kshana_rt_stack_depth++; }",1)
c_dbgframe("main",gname,gtype,1)
c_ei("if (kshana_rt_debug > 0) kshana_trace_enter(\"main\", 1);",1)
}
k:=0
~k<nkids(root){
stmt:=kidat(root,k)
?nk[stmt]!="FuncDef"{c_stmt(stmt,1)}
k+=1
}
?cgtrack{c_ei("kshana_dbg_pop();",1);c_ei("if (kshana_rt_stack_depth > 0) kshana_rt_stack_depth--;",1)}
?cgprof{c_ei("kshana_prof_exit("+ts(|fnames|)+", kshana_prof_start);",1)}
c_ei("return 0;",1)
c_e("}")
}


# ---- typed literals + lvalue assignment (mirror gen_typed/emit_lvalue) -----
$c_exprt(node:i,expected:s):s{
*cgscope,cgtemp
?(nk[node]=="ArrayLit")&&c_isarr(expected){^c_arraylit(node,expected)}
?(nk[node]=="MapLit")&&c_ismap(expected){^c_maplit(node,expected)}
?(nk[node]=="Call")&&has(" ok bad "," "+nv[node]+" ")&&c_isresult(expected){
^c_resultctor(node,expected)
}
srct:=typeof(node,cgscope)
?(c_isstruct(expected))&&(c_isstruct(srct))&&(expected!=srct){
isemb:=false
@embv:a_embeds_of(srct){?embv==expected{isemb:=true}}
?isemb{
cgtemp+=1;tmp:="kshana_cv"+ts(cgtemp)
fparts:as:=[]
@f:structfields(expected){fparts<<tmp+".f_"+f}
^"({ ks_"+srct+" "+tmp+" = "+c_expr(node)+"; (ks_"+expected+"){"+jn(fparts,", ")+"}; })"
}
}
?(c_isiface(expected))&&(c_isstruct(srct)){
impls:=c_iface_impls(expected)
tag:=c_idxof(impls,srct)+1
cgtemp+=1;tmp:="kshana_cv"+ts(cgtemp)
^"({ ks_"+srct+" "+tmp+" = "+c_expr(node)+"; (ks_iface_"+expected+"){"+ts(tag)+", kshana_box(&"+tmp+", sizeof("+tmp+"))}; })"
}
^c_expr(node)
}
$c_resultctor(node:i,t:s):s{
*cgscope,cgtemp
code:=c_arrcode(t);elem:=c_elem(t)
cgtemp+=1;tmp:="kshana_rv"+ts(cgtemp)
alloc:="ks_res_"+code+" *"+tmp+" = (ks_res_"+code+" *)kshana_alloc(sizeof(ks_res_"+code+"))"
?nv[node]=="ok"{
val:=c_cast(elem,c_exprt(kidat(node,0),elem))
^"({ "+alloc+"; "+tmp+"->ok = 1; "+tmp+"->val = "+val+"; "+tmp+"->err = \"\"; "+tmp+"; })"
}
msg:=c_expr(kidat(node,0))
^"({ "+alloc+"; "+tmp+"->ok = 0; "+tmp+"->val = "+c_defaultexpr(elem)+"; "+tmp+"->err = "+msg+"; "+tmp+"; })"
}
$c_resultctorbad(t:s,srctmp:s):s{
*cgtemp
code:=c_arrcode(t);elem:=c_elem(t)
cgtemp+=1;tmp:="kshana_rv"+ts(cgtemp)
^"({ ks_res_"+code+" *"+tmp+" = (ks_res_"+code+" *)kshana_alloc(sizeof(ks_res_"+code+")); "+tmp+"->ok = 0; "+tmp+"->val = "+c_defaultexpr(elem)+"; "+tmp+"->err = "+srctmp+" ? "+srctmp+"->err : \"nil result\"; "+tmp+"; })"
}
$c_resultmethod(node:i,bt:s,mn:s):s{
*cgscope,cgtemp
elem:=c_elem(bt)
cgtemp+=1;tmp:="kshana_rv"+ts(cgtemp)
basev:=c_ctype(bt)+tmp+" = "+c_expr(kidat(node,0))
?mn=="orelse"{
dflt:=c_exprt(kidat(node,1),elem)
^"({ "+basev+"; "+tmp+" && "+tmp+"->ok ? "+tmp+"->val : "+dflt+"; })"
}
?mn=="must"{
^"({ "+basev+"; if (!"+tmp+" || !"+tmp+"->ok) kshana_rt_error(\"R108\", "+tmp+" ? "+tmp+"->err : \"nil result\", "+ts(nl[node])+"); "+tmp+"->val; })"
}
fname:=nv[kidat(node,1)]
fi:=c_idxof(fnames,fname)
frt:=c_normret(fret[fi],fnode[fi])
?mn=="then"{
^"({ "+basev+"; "+tmp+" && "+tmp+"->ok ? kf_"+fname+"("+tmp+"->val) : "+c_resultctorbad(frt,tmp)+"; })"
}
rt:=a_restype(frt)
code:=c_arrcode(rt)
cgtemp+=1;outv:="kshana_rv"+ts(cgtemp)
^"({ "+basev+"; ks_res_"+code+" *"+outv+" = (ks_res_"+code+" *)kshana_alloc(sizeof(ks_res_"+code+")); if ("+tmp+" && "+tmp+"->ok) { "+outv+"->ok = 1; "+outv+"->val = kf_"+fname+"("+tmp+"->val); "+outv+"->err = \"\"; } else { "+outv+"->ok = 0; "+outv+"->val = "+c_defaultexpr(frt)+"; "+outv+"->err = "+tmp+" ? "+tmp+"->err : \"nil result\"; } "+outv+"; })"
}
$c_arraylit(node:i,t:s):s{
code:=c_arrcode(t)
?nkids(node)==0{^"kshana_arr_"+code+"_new()"}
elem:=c_elem(t)
parts:as:=[]
k:=0;~k<nkids(node){parts<<c_cast(elem,c_exprt(kidat(node,k),elem));k+=1}
^"kshana_arr_"+code+"_of("+ts(nkids(node))+", "+jn(parts,", ")+")"
}
$c_maplit(node:i,t:s):s{
*cgscope,cgtemp
code:=c_arrcode(t);val:=c_elem(t)
cgtemp+=1;tmp:="kshana_ml"+ts(cgtemp)
parts:as:=[c_ctype(t)+tmp+" = kshana_map_"+code+"_new()"]
k:=0
~k<nkids(node){
parts<<"kshana_mset_"+code+"("+tmp+", "+c_expr(kidat(node,k))+", "+c_cast(val,c_exprt(kidat(node,k+1),val))+")"
k+=2
}
parts<<tmp
^"({ "+jn(parts,"; ")+"; })"
}
$c_addressable(node:i):b{
?nk[node]=="Name"{^true}
?nk[node]=="Field"{^c_addressable(kidat(node,0))}
^false
}
$c_rhs(op:s,ft:s,lhs:s,val:s,line:i):s{
?op=="="{^val}
?has(" /= %= "," "+op+" ")&&has(" int bool "," "+ft+" "){
dfn:="kshana_idiv";?op=="%="{dfn:="kshana_imod"}
^dfn+"("+lhs+", "+val+", "+ts(line)+")"
}
?(op=="+=")&&(ft=="string"){^"kshana_concat("+lhs+", "+val+")"}
?(op=="+=")&&c_isarr(ft){^"kshana_cat_"+c_arrcode(ft)+"("+lhs+", "+val+")"}
?(op=="+=")&&c_ismap(ft){^"kshana_mcat_"+c_arrcode(ft)+"("+lhs+", "+val+")"}
^lhs+" "+op[0]+" ("+val+")"
}
$c_lvalue(node:i,op:s,val:s,line:i,ind:i){
*cgscope,cgtemp
?nk[node]=="Field"{
ft:=typeof(node,cgscope)
?c_addressable(kidat(node,0)){
lhs:=c_expr(node)
c_ei(lhs+" = "+c_rhs(op,ft,lhs,val,line)+";",ind);^
}
bt:=typeof(kidat(node,0),cgscope)
cgtemp+=1;tmp:="kshana_lv"+ts(cgtemp)
c_ei("{",ind)
c_ei(c_ctype(bt)+" "+tmp+" = "+c_expr(kidat(node,0))+";",ind+1)
lhs:=tmp+".f_"+nv[node]
c_ei(lhs+" = "+c_rhs(op,ft,lhs,val,line)+";",ind+1)
c_lvalue(kidat(node,0),"=",tmp,line,ind+1)
c_ei("}",ind);^
}
c_lvalueindex(kidat(node,0),kidat(node,1),op,val,line,ind)
}
$c_lvaluefield(basen:i,fname:s,val:s,line:i,ind:i){
*cgscope,cgtemp
bt:=typeof(basen,cgscope)
ft:=structfieldtype(bt,fname)
?c_addressable(basen){
lhs:="("+c_expr(basen)+").f_"+fname
c_ei(lhs+" = "+c_rhs("=",ft,lhs,val,line)+";",ind);^
}
cgtemp+=1;tmp:="kshana_lv"+ts(cgtemp)
c_ei("{",ind)
c_ei(c_ctype(bt)+" "+tmp+" = "+c_expr(basen)+";",ind+1)
lhs:=tmp+".f_"+fname
c_ei(lhs+" = "+c_rhs("=",ft,lhs,val,line)+";",ind+1)
c_lvalue(basen,"=",tmp,line,ind+1)
c_ei("}",ind)
}
$c_lvalueindex(basen:i,index:i,op:s,val:s,line:i,ind:i){
*cgscope,cgtemp
bt:=typeof(basen,cgscope);elem:=c_elem(bt);code:=c_arrcode(bt)
idxs:=c_expr(index)
?(!c_ismap(bt))&&(nk[basen]=="Name"){
var:="ku_"+nv[basen]
?op=="="{
c_ei("kshana_set_"+code+"("+var+", "+idxs+", "+val+", "+ts(line)+");",ind)
}:{
cgtemp+=1;iv:="kshana_ix"+ts(cgtemp)
cur:="kshana_get_"+code+"("+var+", "+iv+", "+ts(line)+")"
rhs:=c_rhs(op,elem,cur,val,line)
c_ei("{ long long "+iv+" = "+idxs+"; kshana_set_"+code+"("+var+", "+iv+", "+rhs+", "+ts(line)+"); }",ind)
}
^
}
cgtemp+=1;cv:="kshana_lc"+ts(cgtemp);iv:="kshana_ix"+ts(cgtemp)
c_ei("{",ind)
c_ei(c_ctype(bt)+cv+" = "+c_expr(basen)+";",ind+1)
itype:="long long";?(c_ismap(bt))&&(!c_isimap(bt)){itype:="const char *"}
c_ei(itype+" "+iv+" = "+idxs+";",ind+1)
?op=="="{newval:=val}
:?c_ismap(bt){newval:=c_rhs(op,elem,"kshana_mget_"+code+"("+cv+", "+iv+", "+ts(line)+")",val,line)}
:{newval:=c_rhs(op,elem,"kshana_get_"+code+"("+cv+", "+iv+", "+ts(line)+")",val,line)}
?c_ismap(bt){
c_ei(cv+" = kshana_mset_"+code+"("+cv+", "+iv+", "+newval+");",ind+1)
?c_addressable(basen){
c_ei(c_expr(basen)+" = "+cv+";",ind+1)
}:{c_lvalue(basen,"=",cv,line,ind+1)}
}:{
c_ei("kshana_set_"+code+"("+cv+", "+iv+", "+newval+", "+ts(line)+");",ind+1)
}
c_ei("}",ind)
}

# ---- statements --------------------------------------------------------------
$c_body(block:i,ind:i){
?nkids(block)==0{c_ei(";",ind)}
k:=0;~k<nkids(block){c_stmt(kidat(block,k),ind);k+=1}
}
$c_stmt(node:i,ind:i){
*cgscope,cgtemp,cgtry,cgloop
kind:=nk[node]
?(kind=="StructDef")||(kind=="Import")||(kind=="GlobalDecl")||(kind=="FuncDef"){^}
?cgdebug{c_ei("kshana_trace_line("+ts(nl[node])+");",ind)}
?cgcov{c_ei("kshana_cov_hit("+ts(nl[node])+");",ind)}
?kind=="Try"{
c_ei("if (setjmp(kshana_try_stack[kshana_try_depth]) == 0) {",ind)
c_ei("kshana_rt_stack_at_try[kshana_try_depth] = kshana_rt_stack_depth;",ind+1)
c_ei("kshana_try_depth++;",ind+1)
cgtry+=1
c_body(kidat(node,0),ind+1)
cgtry-=1
c_ei("kshana_try_depth--;",ind+1)
?nkids(node)>1{
c_ei("} else {",ind)
c_body(kidat(node,1),ind+1)
}
c_ei("}",ind)
^
}
?kind=="Match"{
cgtemp+=1;tmp:="kshana_m"+ts(cgtemp)
subj:=kidat(node,0);st:=typeof(subj,cgscope)
c_ei("{",ind)
c_ei(c_ctype(st)+" "+tmp+" = "+c_expr(subj)+";",ind+1)
first:=true
k:=1
~k<nkids(node){
cs:=kidat(node,k)
?naux[cs]!="default"{
conds:as:=[]
j:=0
~j<nkids(cs)-1{
lit:=c_expr(kidat(cs,j))
?st=="string"{conds<<"strcmp("+tmp+", "+lit+") == 0"}:{conds<<tmp+" == "+lit}
j+=1
}
kw:="else if";?first{kw:="if"}
first:=false
c_ei(kw+" ("+jn(conds," || ")+") {",ind+1)
c_body(kidat(cs,nkids(cs)-1),ind+2)
c_ei("}",ind+1)
}
k+=1
}
k:=1
~k<nkids(node){
cs:=kidat(node,k)
?(naux[cs]=="default")&&(nkids(kidat(cs,nkids(cs)-1))>0){
?first{c_body(kidat(cs,nkids(cs)-1),ind+1)}:{
c_ei("else {",ind+1)
c_body(kidat(cs,nkids(cs)-1),ind+2)
c_ei("}",ind+1)
}
}
k+=1
}
c_ei("}",ind)
^
}
?kind=="FieldAssign"{
target:=kidat(node,0)
ft:=typeof(target,cgscope)
val:=c_exprt(kidat(node,1),ft)
isemb:=false
?(nk[target]=="Field")&&(naux[node]=="=")&&c_isstruct(ft){
baset:=typeof(kidat(target,0),cgscope)
?c_isstruct(baset){
@embv:a_embeds_of(baset){?embv==nv[target]{isemb:=true}}
}
}
?isemb{
cgtemp+=1;tmp:="kshana_cv"+ts(cgtemp)
c_ei("{",ind)
c_ei("ks_"+ft+" "+tmp+" = "+val+";",ind+1)
@f:structfields(ft){
# Field node banana padega lvalue ke liye: base + field naam badlo
c_lvaluefield(kidat(target,0),f,tmp+".f_"+f,nl[node],ind+1)
}
c_ei("}",ind)
^
}
c_lvalue(target,naux[node],val,nl[node],ind)
^
}
?kind=="Assign"{
vname:=nv[node];op:=naux[node]
tt:=naux2[node]
?tt==""{tt:=vartype(cgscope,vname)}
?tt==""{tt:="int"}
val:=c_exprt(kidat(node,0),tt)
?op=="="{c_ei("ku_"+vname+" = "+val+";",ind)}
:?has(" /= %= "," "+op+" ")&&has(" int bool "," "+tt+" "){
dfn:="kshana_idiv";?op=="%="{dfn:="kshana_imod"}
c_ei("ku_"+vname+" = "+dfn+"(ku_"+vname+", "+val+", "+ts(nl[node])+");",ind)
}
:?((op=="+=")&&(tt=="string")){
afn:="kshana_concat";?idx(cgowned,cgscope+":"+vname)>=0{afn:="kshana_str_append"}
c_ei("ku_"+vname+" = "+afn+"(ku_"+vname+", "+val+");",ind)
}
:?cgchkof&&has(" int bool "," "+tt+" ")&&has(" += -= *= "," "+op+" "){
ofn:="kshana_add_chk";?op=="-="{ofn:="kshana_sub_chk"}?op=="*="{ofn:="kshana_mul_chk"}
c_ei("ku_"+vname+" = "+ofn+"(ku_"+vname+", "+val+", "+ts(nl[node])+");",ind)
}
:?((op=="+=")&&c_isarr(tt)){c_ei("ku_"+vname+" = kshana_cat_"+c_arrcode(tt)+"(ku_"+vname+", "+val+");",ind)}
:?((op=="+=")&&c_ismap(tt)){c_ei("ku_"+vname+" = kshana_mcat_"+c_arrcode(tt)+"(ku_"+vname+", "+val+");",ind)}
:{c_ei("ku_"+vname+" "+op+" "+val+";",ind)}
^
}
?kind=="Print"{
?nkids(node)==0{c_ei("printf(\"\\n\");",ind);^}
k:=0
~k<nkids(node){
?k>0{c_ei("printf(\" \");",ind)}
v:=kidat(node,k)
c_printval(typeof(v,cgscope),c_expr(v),ind)
k+=1
}
c_ei("printf(\"\\n\");",ind)
^
}
?kind=="If"{
c_ei("if ("+c_expr(kidat(node,0))+") {",ind)
c_body(kidat(node,1),ind+1)
?(nkids(node)>2)&&(nkids(kidat(node,2))>0){
c_ei("} else {",ind)
c_body(kidat(node,2),ind+1)
}
c_ei("}",ind)
^
}
?kind=="While"{
c_ei("while ("+c_expr(kidat(node,0))+") {",ind)
cgloop<<cgtry
c_body(kidat(node,1),ind+1)
pop(cgloop)
c_ei("}",ind)
^
}
?kind=="ForRange"{
cgtemp+=1
ename:="kshana_re"+ts(cgtemp);sname2:="kshana_rs"+ts(cgtemp);varname:="ku_"+nv[node]
lon:=kidat(node,0);hin:=kidat(node,1)
c_ei("long long "+ename+" = "+c_expr(hin)+";",ind)
?naux2[node]=="1"{
c_ei("long long "+sname2+" = "+c_expr(kidat(node,2))+";",ind)
header:="for ("+varname+" = "+c_expr(lon)+"; "+sname2+" >= 0 ? "+varname+" <= "+ename+" : "+varname+" >= "+ename+"; "+varname+" += "+sname2+")"
}:{
desc:=false
?(nk[lon]=="Literal")&&(nk[hin]=="Literal")&&has(" int float "," "+naux[lon]+" ")&&has(" int float "," "+naux[hin]+" "){
?tf(nv[lon])>tf(nv[hin]){desc:=true}
}
?desc{header:="for ("+varname+" = "+c_expr(lon)+"; "+varname+" >= "+ename+"; "+varname+"--)"}
:{header:="for ("+varname+" = "+c_expr(lon)+"; "+varname+" <= "+ename+"; "+varname+"++)"}
}
c_ei(header+" {",ind)
cgloop<<cgtry
c_body(kidat(node,nkids(node)-1),ind+1)
pop(cgloop)
c_ei("}",ind)
^
}
?kind=="ForEach"{
cgtemp+=1
kname:="kshana_fe"+ts(cgtemp);nname:="kshana_fn"+ts(cgtemp);srcname:="kshana_fs"+ts(cgtemp)
iter:=kidat(node,0);it:=typeof(iter,cgscope);code:=c_expr(iter)
?it=="string"{
c_ei("const char *"+srcname+" = "+code+";",ind)
c_ei("long long "+nname+" = (long long)strlen("+srcname+");",ind)
c_ei("for (long long "+kname+" = 0; "+kname+" < "+nname+"; "+kname+"++) {",ind)
c_ei("ku_"+nv[node]+" = kshana_str_at("+srcname+", "+kname+", "+ts(nl[node])+");",ind+1)
}:?c_ismap(it){
keys:="kshana_fk"+ts(cgtemp)
karr:="kshana_arr_s";?c_isimap(it){karr:="kshana_arr_i"}
c_ei(c_ctype(it)+srcname+" = "+code+";",ind)
c_ei(karr+" *"+keys+" = kshana_mkeys_"+c_arrcode(it)+"("+srcname+");",ind)
c_ei("long long "+nname+" = "+keys+"->len;",ind)
c_ei("for (long long "+kname+" = 0; "+kname+" < "+nname+"; "+kname+"++) {",ind)
c_ei("ku_"+nv[node]+" = "+keys+"->data["+kname+"];",ind+1)
}:{
ct:=c_ctype(it)
c_ei(ct+srcname+" = "+code+";",ind)
c_ei("long long "+nname+" = "+srcname+" ? "+srcname+"->len : 0;",ind)
c_ei("for (long long "+kname+" = 0; "+kname+" < "+nname+"; "+kname+"++) {",ind)
c_ei("ku_"+nv[node]+" = "+srcname+"->data["+kname+"];",ind+1)
}
cgloop<<cgtry
c_body(kidat(node,1),ind+1)
pop(cgloop)
c_ei("}",ind)
^
}
?kind=="PushStmt"{
basen:=kidat(node,0);bt:=typeof(basen,cgscope);acode:=c_arrcode(bt)
val:=c_exprt(kidat(node,1),c_elem(bt))
?nk[basen]=="Name"{
c_ei("ku_"+nv[basen]+" = kshana_push_"+acode+"(ku_"+nv[basen]+", "+val+");",ind)
}:?c_addressable(basen){
lhs:=c_expr(basen)
c_ei(lhs+" = kshana_push_"+acode+"("+lhs+", "+val+");",ind)
}:{
cgtemp+=1;cv:="kshana_lc"+ts(cgtemp)
c_ei("{",ind)
c_ei(c_ctype(bt)+cv+" = "+c_expr(basen)+";",ind+1)
c_ei(cv+" = kshana_push_"+acode+"("+cv+", "+val+");",ind+1)
c_lvalue(basen,"=",cv,nl[node],ind+1)
c_ei("}",ind)
}
^
}
?kind=="IndexAssign"{
bt:=typeof(kidat(node,0),cgscope)
val:=c_exprt(kidat(node,2),c_elem(bt))
c_lvalueindex(kidat(node,0),kidat(node,1),naux[node],val,nl[node],ind)
^
}
?kind=="Return"{
?nkids(node)>0{c_ei("kshana_ret = "+c_exprt(kidat(node,0),cgret)+";",ind)}
?cgfntry{c_ei("kshana_try_depth = kshana_try_save;",ind)}
?cgtrack{c_ei("kshana_dbg_pop();",ind);c_ei("if (kshana_rt_stack_depth > 0) kshana_rt_stack_depth--;",ind)}
?nkids(node)==0{c_ei("return;",ind)}:{c_ei("return kshana_ret;",ind)}
^
}
?(kind=="Break")||(kind=="Continue"){
?|cgloop|>0&&cgtry>cgloop[|cgloop|-1]{
c_ei("kshana_try_depth -= "+ts(cgtry-cgloop[|cgloop|-1])+";",ind)
}
?kind=="Break"{c_ei("break;",ind)}:{c_ei("continue;",ind)}
^
}
?kind=="Exit"{
ecode:="0";?nkids(node)>0{ecode:=c_expr(kidat(node,0))}
c_ei("exit((int)("+ecode+"));",ind)
^
}
?kind=="ExprStmt"{c_ei(c_expr(kidat(node,0))+";",ind);^}
?kind=="Block"{c_body(node,ind);^}
}

# ---- expressions -------------------------------------------------------------
$c_expr(node:i):s{
*cgtemp
kind:=nk[node]
?kind=="Literal"{
?naux[node]=="string"{^"\""+c_cesc(nv[node])+"\""}
?naux[node]=="bool"{?(nv[node]=="true")||(nv[node]=="sach")||(nv[node]=="1"){^"1"}^"0"}
?naux[node]=="float"{^c_floatlit(nv[node])}
^nv[node]+"LL"
}
?kind=="Name"{
?has(" pi tau eu "," "+nv[node]+" ")&&(!c_hasin(cglocals,nv[node]))&&(c_idxof(gname,nv[node])<0){
?nv[node]=="pi"{^"3.141592653589793"}
?nv[node]=="tau"{^"6.283185307179586"}
^"2.718281828459045"
}
^"ku_"+nv[node]
}
?kind=="StructLit"{
fts:=structfieldtypes(nv[node])
parts:as:=[]
k:=0
~k<nkids(node){
?k<|fts|{parts<<c_cast(fts[k],c_exprt(kidat(node,k),fts[k]))}:{parts<<c_expr(kidat(node,k))}
k+=1
}
^"(ks_"+nv[node]+"){"+jn(parts,", ")+"}"
}
?kind=="Field"{
bt:=typeof(kidat(node,0),cgscope)
?c_isresult(bt){
cgtemp+=1;tmp:="kshana_rv"+ts(cgtemp)
ct:=c_ctype(bt)
?nv[node]=="ok"{
^"({ "+ct+tmp+" = "+c_expr(kidat(node,0))+"; "+tmp+" ? "+tmp+"->ok : 0; })"
}
?nv[node]=="err"{
^"({ "+ct+tmp+" = "+c_expr(kidat(node,0))+"; "+tmp+" ? "+tmp+"->err : \"nil result\"; })"
}
elem:=c_elem(bt)
^"({ "+ct+tmp+" = "+c_expr(kidat(node,0))+"; "+tmp+" ? "+tmp+"->val : "+c_defaultexpr(elem)+"; })"
}
?c_isstruct(bt){
isemb:=false
@embv:a_embeds_of(bt){?embv==nv[node]{isemb:=true}}
?isemb{
cgtemp+=1;tmp:="kshana_cv"+ts(cgtemp)
fparts:as:=[]
@f:structfields(nv[node]){fparts<<tmp+".f_"+f}
^"({ ks_"+bt+" "+tmp+" = "+c_expr(kidat(node,0))+"; (ks_"+nv[node]+"){"+jn(fparts,", ")+"}; })"
}
}
^"("+c_expr(kidat(node,0))+").f_"+nv[node]
}
?kind=="UnaryOp"{^"("+nv[node]+c_expr(kidat(node,0))+")"}
?kind=="Call"{
?c_isbuiltin(nv[node]){^c_builtin(node)}
?pre(nv[node],"."){
bt:=typeof(kidat(node,0),cgscope)
mn:=nv[node][1:]
?c_isresult(bt){^c_resultmethod(node,bt,mn)}
?c_isiface(bt){
ii:=a_iidx(bt)
sigix:=-1
k:=0;~k<a_imcount[ii]{?a_imname[a_imstart[ii]+k]==mn{sigix:=k};k+=1}
pts:=a_imptypes[a_imstart[ii]+sigix]
ptlist:as:=[]
?pts!=""{ptlist:=sp(pts,",")}
parts:as:=[c_expr(kidat(node,0))]
k:=1
~k<nkids(node){parts<<c_exprt(kidat(node,k),ptlist[k-1]);k+=1}
^"ks_iface_"+bt+"_"+mn+"("+jn(parts,", ")+")"
}
owner:=a_resolve_method(bt,mn)
parts:as:=[c_exprt(kidat(node,0),owner)]
k:=1
~k<nkids(node){
pt:=fparamtype(owner+"."+mn,k)
?pt!=""{parts<<c_exprt(kidat(node,k),c_normt(pt))}:{parts<<c_expr(kidat(node,k))}
k+=1
}
^"kf_"+owner+"_"+mn+"("+jn(parts,", ")+")"
}
parts:as:=[]
k:=0
~k<nkids(node){
pt:=fparamtype(nv[node],k)
?pt!=""{parts<<c_exprt(kidat(node,k),c_normt(pt))}:{parts<<c_expr(kidat(node,k))}
k+=1
}
^"kf_"+nv[node]+"("+jn(parts,", ")+")"
}
?kind=="ArrayLit"{
t:=typeof(node,cgscope)
?!c_isarr(t){t:="ai"}
^c_arraylit(node,t)
}
?kind=="MapLit"{
t:=typeof(node,cgscope)
?!c_ismap(t){t:="mi"}
^c_maplit(node,t)
}
?kind=="Index"{
bt:=typeof(kidat(node,0),cgscope)
basev:=c_expr(kidat(node,0));idxs:=c_expr(kidat(node,1))
?bt=="string"{^"kshana_str_at("+basev+", "+idxs+", "+ts(nl[node])+")"}
?c_ismap(bt){^"kshana_mget_"+c_arrcode(bt)+"("+basev+", "+idxs+", "+ts(nl[node])+")"}
^"kshana_get_"+c_arrcode(bt)+"("+basev+", "+idxs+", "+ts(nl[node])+")"
}
?kind=="Slice"{
bt:=typeof(kidat(node,0),cgscope);basev:=c_expr(kidat(node,0))
flags:=sp(naux[node]," ")
haslo:=false;hashi:=false
?|flags|>=1{haslo:=flags[0]=="1"}
?|flags|>=2{hashi:=flags[1]=="1"}
los:="0";his:="0";hlo:="0";hhi:="0";pos:=1
?haslo{los:=c_expr(kidat(node,pos));hlo:="1";pos+=1}
?hashi{his:=c_expr(kidat(node,pos));hhi:="1"}
?bt=="string"{^"kshana_str_slice("+basev+", "+los+", "+hlo+", "+his+", "+hhi+")"}
^"kshana_slice_"+c_arrcode(bt)+"("+basev+", "+los+", "+hlo+", "+his+", "+hhi+")"
}
?kind=="Length"{
bt:=typeof(kidat(node,0),cgscope);code:=c_expr(kidat(node,0))
?bt=="string"{^"((long long)strlen("+code+"))"}
^"("+code+" ? "+code+"->len : 0)"
}
?kind=="BinOp"{
op:=nv[node];lt:=typeof(kidat(node,0),cgscope);rt:=typeof(kidat(node,1),cgscope)
?c_iscomp(lt)&&has(" + == != "," "+op+" "){
target:=lt
?has(" ArrayLit MapLit "," "+nk[kidat(node,0)]+" ")&&has(" ArrayLit MapLit "," "+nk[kidat(node,1)]+" ")==false{target:=rt}
left:=c_exprt(kidat(node,0),target);right:=c_exprt(kidat(node,1),target)
?op=="+"{
catfn:="kshana_cat_";?c_ismap(target){catfn:="kshana_mcat_"}
^catfn+c_arrcode(target)+"("+left+", "+right+")"
}
eq:=c_eqfn(target)+"("+left+", "+right+")"
?op=="=="{^"("+eq+")"}
^"(!"+eq+")"
}
?((op=="==")||(op=="!="))&&((c_isstruct(lt))||(c_isiface(lt))||(c_isresult(lt))||(c_isstruct(rt))||(c_isiface(rt))||(c_isresult(rt))){
target:=lt
?!(c_isstruct(lt))&&!(c_isiface(lt))&&!(c_isresult(lt)){target=rt}
left:=c_exprt(kidat(node,0),target);right:=c_exprt(kidat(node,1),target)
eq:=c_eqfn(target)+"("+left+", "+right+")"
?op=="=="{^"("+eq+")"}
^"(!"+eq+")"
}
left:=c_expr(kidat(node,0));right:=c_expr(kidat(node,1))
?(op=="+")&&(lt=="string"){^"kshana_concat("+left+", "+right+")"}
?has(" == != < <= > >= "," "+op+" ")&&(lt=="string"){
^"(strcmp("+left+", "+right+") "+op+" 0)"
}
?op=="**"{^"pow("+left+", "+right+")"}
?(op=="/")&&has(" int bool "," "+lt+" "){^"kshana_idiv("+left+", "+right+", "+ts(nl[node])+")"}
?op=="%"{^"kshana_imod("+left+", "+right+", "+ts(nl[node])+")"}
?cgchkof&&has(" int bool "," "+lt+" ")&&has(" + - * "," "+op+" "){
ofn:="kshana_add_chk";?op=="-"{ofn:="kshana_sub_chk"}?op=="*"{ofn:="kshana_mul_chk"}
^ofn+"("+left+", "+right+", "+ts(nl[node])+")"
}
^"("+left+" "+op+" "+right+")"
}
^"0"
}
$c_builtin(node:i):s{
*cgtemp
name:=nv[node]
?has(" ok bad "," "+name+" "){
t:=typeof(node,cgscope)
?!c_isresult(t){t:="ri"}
^c_resultctor(node,t)
}
?name=="trace"{^"kshana_trace()"}
aargs:as:=[];atypes:as:=[]
k:=0
~k<nkids(node){
aargs<<c_expr(kidat(node,k))
atypes<<typeof(kidat(node,k),cgscope)
k+=1
}
?name=="abs"{?atypes[0]=="int"{^"llabs("+aargs[0]+")"}^"fabs("+aargs[0]+")"}
?(name=="min")||(name=="max"){
suffix:="i";?c_hasin(atypes,"float"){suffix:="f"}
^"kshana_"+name+"_"+suffix+"("+aargs[0]+", "+aargs[1]+")"
}
?name=="sqrt"{^"sqrt("+aargs[0]+")"}
?name=="pow"{^"pow("+aargs[0]+", "+aargs[1]+")"}
?(name=="floor")||(name=="ceil"){^name+"("+aargs[0]+")"}
?(name=="sort")||(name=="rev"){^"kshana_"+name+"_"+c_arrcode(atypes[0])+"("+aargs[0]+")"}
?name=="sorted"{^"kshana_sorted_"+c_arrcode(atypes[0])+"("+aargs[0]+")"}
?name=="sortcmp"{^"kshana_sortcmp_"+c_arrcode(atypes[0])+"("+aargs[0]+", kf_"+nv[kidat(node,1)]+")"}
?has(" jparse jgeth jfree "," "+name+" "){^"kshana_"+name+"("+jn(aargs,", ")+")"}
?name=="sum"{^"kshana_sum_"+c_arrcode(atypes[0])+"("+aargs[0]+")"}
?name=="pop"{^"kshana_pop_"+c_arrcode(atypes[0])+"("+aargs[0]+", "+ts(nl[node])+")"}
?name=="sp"{^"kshana_split("+aargs[0]+", "+aargs[1]+")"}
?name=="jn"{^"kshana_join("+aargs[0]+", "+aargs[1]+")"}
?name=="rd"{^"kshana_rd()"}
?name=="rdi"{^"kshana_rdi()"}
?name=="rdf"{^"kshana_rdf()"}
?name=="eof"{^"kshana_eof()"}
?name=="len"{
?atypes[0]=="string"{^"((long long)strlen("+aargs[0]+"))"}
^"("+aargs[0]+" ? "+aargs[0]+"->len : 0)"
}
?has(" mhas mdel mkeys "," "+name+" "){
^"kshana_"+name+"_"+c_arrcode(atypes[0])+"("+jn(aargs,", ")+")"
}
?name=="mget"{
dflt:=c_exprt(kidat(node,2),c_elem(atypes[0]))
^"kshana_mgetd_"+c_arrcode(atypes[0])+"("+aargs[0]+", "+aargs[1]+", "+dflt+")"
}
?name=="lnew"{^"kshana_lnew()"}
?(name=="lock")||(name=="unlock"){^"kshana_"+name+"("+aargs[0]+", "+ts(nl[node])+")"}
?name=="ltry"{^"kshana_ltry("+aargs[0]+")"}
?name=="chnew"{^"kshana_chnew("+aargs[0]+", "+ts(nl[node])+")"}
?name=="chsend"{^"kshana_chsend("+aargs[0]+", "+aargs[1]+", "+ts(nl[node])+")"}
?name=="chrecv"{^"kshana_chrecv("+aargs[0]+", "+ts(nl[node])+")"}
?name=="chsendt"{^"kshana_chsendt("+aargs[0]+", "+aargs[1]+", "+aargs[2]+", "+ts(nl[node])+")"}
?name=="chrecvt"{^"kshana_chrecvt("+aargs[0]+", "+aargs[1]+", "+ts(nl[node])+")"}
?name=="chclose"{^"kshana_chclose("+aargs[0]+", "+ts(nl[node])+")"}
?name=="chnews"{^"kshana_chnews("+aargs[0]+", "+ts(nl[node])+")"}
?name=="chsends"{^"kshana_chsends("+aargs[0]+", "+aargs[1]+", "+ts(nl[node])+")"}
?name=="chrecvs"{^"kshana_chrecvs("+aargs[0]+", "+ts(nl[node])+")"}
?name=="chsendts"{^"kshana_chsendts("+aargs[0]+", "+aargs[1]+", "+aargs[2]+", "+ts(nl[node])+")"}
?name=="chrecvts"{^"kshana_chrecvts("+aargs[0]+", "+aargs[1]+", "+ts(nl[node])+")"}
?name=="hush"{^"kshana_sethush("+aargs[0]+")"}
?name=="push"{
vname:=nv[kidat(node,0)]
val:=c_exprt(kidat(node,1),c_elem(atypes[0]))
^"(ku_"+vname+" = kshana_push_"+c_arrcode(atypes[0])+"(ku_"+vname+", "+val+"))"
}
?name=="ti"{
?atypes[0]=="string"{^"strtoll("+aargs[0]+", NULL, 10)"}
^"((long long)("+aargs[0]+"))"
}
?name=="tf"{
?atypes[0]=="string"{^"strtod("+aargs[0]+", NULL)"}
^"((double)("+aargs[0]+"))"
}
?name=="jkeys"{
jpath:="\"\"";?|aargs|>1{jpath:=aargs[1]}
^"kshana_jkeys("+aargs[0]+", "+jpath+")"
}
?has(" fr fw fa fx up lo tr has pre suf rep sys env js jget jnum jarr jesc jobj hget hpost hcode now today date clock rnd rndi seed rxm rxf rxr sh shc ls mkd rm cp mv isd base dir ext sin cos tan asin acos atan atan2 log log10 exp sinh cosh tanh hypot sgn padl padr rpt rvs cap ttl cnt fsz fmtm apth home tmpd exe slp hgeth hposth hhead sha256 md5 b64e b64d hex unhex uuid thr ex nproc rln tty out rdb tcplisten tcpaccept tcpacceptt tcpconnect tcpsend tcprecv tcpclose tcpport tcperr ulen uat ucode uchr uslice uvalid await awaitt futdone futall futrace futsall futsrace awaits awaitts tlsaccept tlsacceptt tlsconnect tlsconnectv tlsconnecti tlssend tlsrecv tlsclose tlsport tlserr sqlopen sqlexec sqlquery sqlexecp sqlqueryp sqlclose sqlerr tlslisten hreq memmark memreset memstat tlsset tlsget sha1 memcheck tcpsendb tcprecvb tlssendb tlsrecvb "," "+name+" "){
^"kshana_"+name+"("+jn(aargs,", ")+")"
}
?name=="clamp"{
suffix:="i";?c_hasin(atypes,"float"){suffix:="f"}
^"kshana_clamp_"+suffix+"("+aargs[0]+", "+aargs[1]+", "+aargs[2]+")"
}
?name=="join"{^"kshana_thr_join("+aargs[0]+")"}
?name=="spn"{^"kshana_spn((void *)kf_"+nv[kidat(node,0)]+", "+aargs[1]+")"}
?name=="fut"{^"kshana_fut((void *)kf_"+nv[kidat(node,0)]+", "+aargs[1]+")"}
?name=="futs"{^"kshana_futs((void *)kf_"+nv[kidat(node,0)]+", "+aargs[1]+")"}
?name=="assert"{^"kshana_assert("+aargs[0]+", "+ts(nl[node])+")"}
?name=="assertm"{^"kshana_assertm("+aargs[0]+", "+aargs[1]+", "+ts(nl[node])+")"}
?name=="fe"{^"kshana_fe()"}
?name=="args"{^"kshana_args()"}
?name=="cwd"{^"kshana_cwd()"}
?name=="pid"{^"kshana_pid()"}
?name=="err"{^"kshana_err("+aargs[0]+")"}
?name=="ord"{
oidx:="0";?|aargs|>1{oidx:=aargs[1]}
^"kshana_ord("+aargs[0]+", "+oidx+", "+ts(nl[node])+")"
}
?name=="chr"{^"kshana_chr("+aargs[0]+")"}
?has(" alp dig aln spc "," "+name+" "){
ccode:=aargs[0]
?!has(" int bool "," "+atypes[0]+" "){ccode:="kshana_char_code_str("+aargs[0]+")"}
^"kshana_"+name+"("+ccode+")"
}
?(name=="map")||(name=="flt"){^c_helpername(node,cgscope)+"("+aargs[0]+")"}
?name=="red"{^c_helpername(node,cgscope)+"("+aargs[0]+", "+aargs[1]+")"}
?name=="idx"{
cgtemp+=1;av:="kshana_ia"+ts(cgtemp);rv:="kshana_ir"+ts(cgtemp);kv:="kshana_ik"+ts(cgtemp)
elem:=c_elem(atypes[0])
val:=c_exprt(kidat(node,1),elem)
eq:=c_eqexpr(elem,av+"->data["+kv+"]",val)
^"({ long long "+rv+" = -1; "+c_ctype(atypes[0])+" "+av+" = "+aargs[0]+"; if ("+av+") for (long long "+kv+" = 0; "+kv+" < "+av+"->len; "+kv+"++) if ("+eq+") { "+rv+" = "+kv+"; break; } "+rv+"; })"
}
?name=="ts"{
?atypes[0]=="string"{^aargs[0]}
?atypes[0]=="float"{^"kshana_f2s("+aargs[0]+")"}
?atypes[0]=="bool"{^"("+aargs[0]+" ? \"true\" : \"false\")"}
^"kshana_i2s("+aargs[0]+")"
}
^"0"
}

# ---- entry ---------------------------------------------------------------------
# v6.9 owned string vars: += may use capacity-doubling builder only
# when the var provably never aliases (mirror compiler.py).
cgcand:as:=[]
cgunsafe:as:=[]
cgowned:as:=[]
$c_adduniq(arr:as,v:s){?idx(arr,v)<0{arr<<v}}
$c_names_unsafe(node:i,scope:s){
*cgunsafe
?nk[node]=="Name"{c_adduniq(cgunsafe,scope+":"+nv[node])}
c:=nkid[node];~c!=-1{nx:=nnext[c];c_names_unsafe(c,scope);c:=nx}
}
$c_owned_walk(node:i,scope:s){
*cgcand,cgunsafe
kind:=nk[node]
?kind=="Assign"{
?naux[node]=="+="{c_adduniq(cgcand,scope+":"+nv[node])}
?(naux[node]=="=")&&(nkids(node)>0)&&(nk[kidat(node,0)]=="Name"){
c_adduniq(cgunsafe,scope+":"+nv[kidat(node,0)])
c_adduniq(cgunsafe,scope+":"+nv[node])
}
}
?kind=="Return"{
?(nkids(node)>0)&&(nk[kidat(node,0)]=="Name"){
c_adduniq(cgunsafe,scope+":"+nv[kidat(node,0)])
}
}
?kind=="Call"{
?!has(" len ts has pre suf up lo tr ord ulen uat ucode uslice uvalid cnt idx js jesc sha256 md5 b64e b64d hex unhex cap ttl rvs alp dig aln spc fx isd fsz fmtm base dir ext apth env assert assertm err out "," "+nv[node]+" "){
k:=0;~k<nkids(node){
arg:=kidat(node,k)
?nk[arg]=="Name"{c_adduniq(cgunsafe,scope+":"+nv[arg])}
k+=1
}
}
}
?has(" ArrayLit MapLit StructLit "," "+kind+" "){c_names_unsafe(node,scope)}
?has(" PushStmt IndexAssign FieldAssign "," "+kind+" "){
?nkids(node)>0{c_names_unsafe(kidat(node,nkids(node)-1),scope)}
}
?kind=="ForEach"{c_adduniq(cgunsafe,scope+":"+nv[node])}
?kind=="GlobalDecl"{
k:=0;~k<nkids(node){c_adduniq(cgunsafe,scope+":"+nv[kidat(node,k)]);k+=1}
}
c:=nkid[node];~c!=-1{nx:=nnext[c];c_owned_walk(c,scope);c:=nx}
}
$c_compute_owned(root:i){
*cgcand,cgunsafe,cgowned
cgcand:=[];cgunsafe:=[];cgowned:=[]
k:=0;~k<nkids(root){
stmt:=kidat(root,k);k+=1
?nk[stmt]=="FuncDef"{
pc:=ti(naux2[stmt])
j:=0;~j<pc{c_adduniq(cgunsafe,nv[stmt]+":"+nv[kidat(stmt,j)]);j+=1}
j:=pc;~j<nkids(stmt){c_owned_walk(kidat(stmt,j),nv[stmt]);j+=1}
}:{
c_owned_walk(stmt,"")
}
}
# main candidates referenced inside any function are unsafe
@cand:cgcand{
?pre(cand,":"){
nm:=cand[1:]
k:=0;~k<nkids(root){
stmt:=kidat(root,k);k+=1
?nk[stmt]=="FuncDef"{
found:as:=[]
c_collect_names(stmt,found)
?idx(found,nm)>=0{c_adduniq(cgunsafe,cand)}
}
}
}
}
@cand:cgcand{
?idx(cgunsafe,cand)<0{cgowned<<cand}
}
}
$c_collect_names(node:i,outv:as){
?nk[node]=="Name"{c_adduniq(outv,nv[node])}
c:=nkid[node];~c!=-1{nx:=nnext[c];c_collect_names(c,outv);c:=nx}
}
$gencode(root:i):s{
*cglines,cgscope,cgtemp,cglocals,cghelpk,cghelparr,cghelpfn,cghelpacc,cghelpname,cgtrack
cgtrack:=cgdebug
*cgcovlines
cgcovlines:=[]
?cgcov{
k:=0;~k<nkids(root){c_covwalk(kidat(root,k));k+=1}
sort(cgcovlines)
}
c_compute_owned(root)
cglines:=[];cgscope:="";cgtemp:=0;cglocals:=[]
cghelpk:=[];cghelparr:=[];cghelpfn:=[];cghelpacc:=[];cghelpname:=[]
c_runtime()
c_collecttypes(root)
fwd:=0
@t:cgcomp{
?!has(" ai af as ab "," "+t+" "){
?c_isresult(t){
c_e("typedef struct ks_res_"+c_arrcode(t)+" ks_res_"+c_arrcode(t)+";")
}:{
kind:="arr";?c_ismap(t){kind:="map"}
c_e("typedef struct kshana_"+kind+"_"+c_arrcode(t)+" kshana_"+kind+"_"+c_arrcode(t)+";")
}
fwd+=1
}
}
@inamev:iname{
c_e("typedef struct ks_iface_"+inamev+" { int tag; void *data; } ks_iface_"+inamev+";")
c_e("static void kshana_print_iface_"+inamev+"(ks_iface_"+inamev+" v);")
c_e("static int kshana_eq_iface_"+inamev+"(ks_iface_"+inamev+" a, ks_iface_"+inamev+" b);")
}
?(fwd>0)||(|iname|>0){c_e("")}
c_emitstructs()
c_emitcomposites()
k:=0
~k<|gname|{
t:=c_normt(gtype[k])
c_e("static "+c_ctype(t)+" ku_"+gname[k]+" = "+c_cdef(t)+";")
k+=1
}
?|gname|>0{c_e("")}
k:=0
~k<|fnames|{
fnnode:=fnode[k];rt:=c_normret(fret[k],fnnode)
c_e("static "+c_ctype(rt)+" kf_"+rep(fnames[k],".","_")+"("+c_paramsig(fnnode,fnames[k])+");")
k+=1
}
?|fnames|>0{c_e("")}
c_emitifacedispatch()
c_e("int main(int argc, char **argv);")
c_e("static void kshana_user_begin(void);")
entries:as:=["{(const void *)kshana_rt_begin, \"\", 0}","{(const void *)kshana_rt_end, \"\", 0}","{(const void *)kshana_user_begin, \"\", 0}"]
k:=0
~k<|fnames|{
entries<<"{(const void *)kf_"+rep(fnames[k],".","_")+", \""+fnames[k]+"\", "+ts(nl[fnode[k]])+"}"
k+=1
}
entries<<"{(const void *)main, \"main\", 1}"
c_e("static const kshana_fn_ent kshana_fn_table_data[] = {"+jn(entries,", ")+"};")
c_e("")
k:=0
~k<nkids(root){
stmt:=kidat(root,k);sc:="";?nk[stmt]=="FuncDef"{sc:=nv[stmt]}
c_walkhelp(stmt,sc)
k+=1
}
c_emithelpers()
c_e("static void kshana_user_begin(void) { }")
c_e("")
k:=0
~k<nkids(root){
stmt:=kidat(root,k)
?nk[stmt]=="FuncDef"{c_genfunc(stmt)}
k+=1
}
c_genmain(root)
^jn(cglines,"\n")+"\n"
}
