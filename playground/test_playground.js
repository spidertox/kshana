#!/usr/bin/env node
/* Playground subset tests: extract the interpreter from index.html and run
   it under node. The canonical programs listed in MATCH must produce
   byte-identical output to the native compiler's .expected files; the
   UNSUPPORTED ones must fail with the honest "not in the playground
   subset" error (stdin/file/modules/threads/locks/crypto/HTTP). */
"use strict";
const fs = require("fs");
const path = require("path");
const root = path.join(__dirname, "..");
const html = fs.readFileSync(path.join(__dirname, "index.html"), "utf8");
const m = html.match(/<script id="kshana-interp">([\s\S]*?)<\/script>/);
if (!m) { console.error("FAIL: interp script not found in index.html"); process.exit(1); }
const mod = { exports: {} };
new Function("module", "exports", m[1])(mod, mod.exports);
const { runKshana } = mod.exports;

const MATCH = ["01_fibonacci","03_primes","04_strings","05_if_else",
  "06_float_bool","07_factorial_while","08_nested_loops","09_arrays",
  "10_foreach_sort","11_strings","13_builtins","15_structs","16_match",
  "18_higher_order","20_selfhost","21_json","22_regex","26_regressions",
  "27_math_string","29_methods_try","32_stdlib_edges","33_nested_arrays",
  "34_maps","36_embedding_interfaces","37_result_trace","28_crypto"];
const UNSUPPORTED = ["12_input","14_data_demo","17_stdlib","19_modules",
  "24_process_http","25_paths","30_concurrency","31_file_misc",
  "35_locks_channels","38_stdlib_kshana"];
// 02_loop_sum (100M iterations) hits the playground step cap by design;
// 23_time_random depends on wall clock / seeded RNG sequence.

let passed = 0, failed = 0;
function check(name, fn) {
  try { fn(); passed++; console.log("PASS " + name); }
  catch (e) { failed++; console.log("FAIL " + name + ": " + e.message); }
}
for (const name of MATCH) check("canonical " + name, () => {
  const src = fs.readFileSync(path.join(root, "tests-symbol", name + ".ksh"), "utf8");
  const exp = fs.readFileSync(path.join(root, "tests-symbol", name + ".expected"), "utf8");
  const got = runKshana(src).output;
  if (got !== exp) throw new Error("expected " + JSON.stringify(exp) + " got " + JSON.stringify(got));
});
for (const name of UNSUPPORTED) check("unsupported " + name, () => {
  const src = fs.readFileSync(path.join(root, "tests-symbol", name + ".ksh"), "utf8");
  let msg = "";
  try { runKshana(src); } catch (e) { msg = e.message; }
  if (!/not in the playground subset/.test(msg))
    throw new Error("expected subset error, got: " + (msg || "(no error)"));
});
const CASES = [
  ["fib", "$fib(n){?n<2{^n}^fib(n-1)+fib(n-2)}!fib(20)", "6765\n"],
  ["nested+maps", "a:=[[1,2],[3,4]];a[0][1]:=9;h:={\"a\":[1]};h[\"a\"]<<9;!a,h",
   "[[1, 9], [3, 4]] {\"a\": [1, 9]}\n"],
  ["struct-method-embed",
   "%Animal{name:s,legs:i}\n$Animal.speak():s{^self.name+\" bolta hai\"}\n%Dog{+Animal,breed:s}\nd:=Dog{\"rex\",4,\"lab\"};!d.speak(),d.Animal",
   "rex bolta hai Animal{name=rex, legs=4}\n"],
  ["result-try", "$d(a:i,b:i):ri{?b==0{^bad(\"zero\")};^ok(a/b)}!d(10,2),d(1,0).orelse(-1)\n??{!d(1,0).must()}:{!ex()}",
   "ok(5) -1\nzero\n"],
  ["match", "@i:1..3{?=i{1{!\"one\"}2,3{!\"two-three\"}:{!\"other\"}}}",
   "one\ntwo-three\ntwo-three\n"],
  ["json", "j:=\"{\\\"a\\\":[1,2]}\";!js(j),jget(j,\"a.1\"),jkeys(j),jobj([\"x\"],[\"1\"])",
   "true 2 [\"a\"] {\"x\":1}\n"],
  ["power-intdiv", "!2**10,-2**2,7/2,7.0/2", "1024 -4 3 3.5\n"],
  ["bool-true-false", "!true,false,sach,jhooth", "true false true false\n"],
  ["sorted-sortcmp", "$desc(a:i,b:i):i{^b-a}\na:=[3,1,2];!sorted(a),a;!sortcmp(a,desc),a",
   "[1, 2, 3] [3, 1, 2]\n[3, 2, 1] [3, 2, 1]\n"],
  ["generics-subset", "$id<T>(x:T):T{^x}\n$first<T>(a:aT):T{^a[0]}\n%Box<T>{v:T}\n$Box<T>.get():T{^self.v}\nb:Box<i>:=Box{42};!id(7),id(\"s\"),first([9,8]),b.get()",
   "7 s 9 42\n"],
  ["exit-code", "!\"hi\";^^3", "hi\n", 3],
  ["crypto-unicode", "!sha1(\"abc\"),ulen(\"नमस्ते\"),uat(\"नमस्ते\",0),ucode(\"नमस्ते\",0),uslice(\"नमस्ते\",0,2)",
   "a9993e364706816aba3e25717850c26c9cd0d89d 6 न 2344 नम\n"],
  ["assert-jparse", "assert(1<2);h:=jparse(\"{\\\"a\\\":42}\");!jgeth(h,\"a\"),jfree(h)",
   "42 true\n"],
];
for (const [name, src, exp, code] of CASES) check("case " + name, () => {
  const r = runKshana(src);
  if (r.output !== exp) throw new Error("expected " + JSON.stringify(exp) + " got " + JSON.stringify(r.output));
  if ((code || 0) !== r.exitCode) throw new Error("exit " + r.exitCode + " != " + (code || 0));
});
console.log("\n" + passed + "/" + (passed + failed) + " playground tests pass");
process.exit(failed ? 1 : 0);
