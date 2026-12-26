#!/usr/bin/env python3
"""
KSHANA compiler v2 -- a programming language designed exclusively for AI
coding agents.  Primary syntax is symbol-dense and token-efficient
(ƒ ? ↻ ⟳ → ! ∧ ∨ ¬ ≤ ≥ ≠ ∈ := { }); Hinglish keywords and ASCII
fallbacks remain as backward-compatible aliases for the same AST.

Pipeline: source -> Lexer -> Parser -> AST -> type inference / semantic
checks -> C code generator -> gcc -O2 -> native binary.
"""
from __future__ import annotations

import argparse
import hashlib
import platform
import difflib
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import time
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

VERSION = "8.65.0"
# Deeply nested (but valid) programs recurse in parser/analyzer/codegen;
# CPython frames are heap-allocated, so a generous limit is safe and
# matches the self-hosted compiler, which handles thousands of levels.
sys.setrecursionlimit(100000)

KEYWORDS = {
    "kaam": "KAAM", "wapas": "WAPAS", "agar": "AGAR", "warna": "WARNA",
    "jabtak": "JABTAK", "dohrao": "DOHRAO", "in": "IN", "bolo": "BOLO",
    "sach": "SACH", "jhooth": "JHOOTH", "true": "SACH", "false": "JHOOTH",
    "aur": "AUR", "ya": "YA", "nahi": "NAHI", "roko": "ROKO",
    "jaari": "JAARI", "kadam": "KADAM",
    # English aliases (same meaning, for convenience)
    "if": "AGAR", "else": "WARNA", "while": "JABTAK", "for": "DOHRAO",
    "return": "WAPAS", "print": "BOLO", "and": "AUR", "or": "YA",
    "not": "NAHI", "break": "ROKO", "continue": "JAARI",
    # ASCII fallbacks for the symbol syntax (agent may emit plain ASCII)
    "fn": "KAAM", "ret": "WAPAS", "exit": "EXIT",
}
TYPE_NAMES = {"int", "float", "string", "bool", "void"}
# One-glyph type symbols: ℤ int, ℝ float, 𝕋 text/string, 𝔹 bool, ∅ void.
TYPE_SYMBOLS = {"ℤ": "int", "ℝ": "float", "𝕋": "string", "𝔹": "bool", "∅": "void"}
# Canonical ASCII type letters: i int, f float, s string, b bool, v void.
# Array types are recursive: ai/af/as/ab, aai (array of ai), aaPoint.
# Map types are recursive too: mi/ms/mf/mb, mai, mPoint (string keys);
# ni/ns/nf/nb, nai, nPoint are int-key maps (v6.6).
# Internal type strings keep the same spelling: "aai", "mi", "aPoint";
# primitives are int/float/string/bool/void, structs their Capital name.
TYPE_ALIASES = {"i": "int", "f": "float", "s": "string", "b": "bool", "v": "void",
                "ai": "ai", "af": "af", "as": "as", "ab": "ab"}
ARRAY_TYPES = {"ai", "af", "as", "ab"}
ELEM_TYPE = {"ai": "int", "af": "float", "as": "string", "ab": "bool",
             "mi": "int", "mf": "float", "ms": "string", "mb": "bool",
             "ni": "int", "nf": "float", "ns": "string", "nb": "bool", "ui": "int",
             "us": "string",
             "ri": "int", "rf": "float", "rs": "string", "rb": "bool"}
TYPE_CODE = {"int": "i", "float": "f", "string": "s", "bool": "b", "void": "v",
             "ai": "ai", "af": "af", "as": "as", "ab": "ab"}


def _valid_type_word(word) -> bool:
    """Syntactic type spelling: i/f/s/b/v, int/..., StructName, or a
    recursive a<elem>/m<value> composite (aai, mai, ami, aaPoint, mPoint)."""
    if not isinstance(word, str) or not word:
        return False
    if word in TYPE_NAMES or word in TYPE_ALIASES:
        return True
    if word[:1].isupper():
        return True
    if word[:1] in ("a", "m", "n", "r", "u") and len(word) >= 2:
        rest = word[1:]
        if rest in ("i", "f", "s", "b") or rest[:1].isupper():
            return True
        return len(rest) >= 2 and rest[:1] in ("a", "m", "n", "r", "u") \
            and _valid_type_word(rest)
    return False
# Built-in (stdlib) functions: name -> (min_args, max_args).  These names are
# reserved.  len/push are non-canonical aliases for |a| and a<<v.
BUILTINS = {"abs": (1, 1), "min": (2, 2), "max": (2, 2), "sqrt": (1, 1),
            "pow": (2, 2), "floor": (1, 1), "ceil": (1, 1),
            "sort": (1, 1), "rev": (1, 1), "sorted": (1, 1), "sortcmp": (2, 2), "sum": (1, 1), "pop": (1, 1),
            "sp": (2, 2), "jn": (2, 2), "rd": (0, 0), "rdi": (0, 0),
            "rdf": (0, 0), "eof": (0, 0), "ti": (1, 1), "tf": (1, 1),
            "ts": (1, 1), "len": (1, 1), "push": (2, 2),
            # v4: file I/O (error-as-value: fw/fa/fx/has/pre/suf -> bool,
            # fr -> "" on error, fe() -> last file error or "")
            "fr": (1, 1), "fw": (2, 2), "fa": (2, 2), "fx": (1, 1),
            "fe": (0, 0),
            # v4: strings
            "up": (1, 1), "lo": (1, 1), "tr": (1, 1), "has": (2, 2),
            "rep": (3, 3), "pre": (2, 2), "suf": (2, 2),
            # v4: higher-order array ops; last arg is a $function name
            "map": (2, 2), "flt": (2, 2), "red": (3, 3), "idx": (2, 2),
            # v4.1 self-hosting: argv, stderr, char codes/classification
            "args": (0, 0), "err": (1, 1), "ord": (1, 2), "chr": (1, 1),
            "alp": (1, 1), "dig": (1, 1), "aln": (1, 1), "spc": (1, 1),
            # v5 self-hosting CLI: run a shell command, process id
            "sys": (1, 1), "pid": (0, 0), "cwd": (0, 0), "env": (1, 1),
            # v5.1 agent stdlib: JSON / HTTP(curl) / time+random /
            # regex / process capture / path utils (see SPEC.md)
            "js": (1, 1), "jget": (2, 2), "jnum": (2, 2), "jarr": (2, 2), "jkeys": (1, 2), "jesc": (1, 1), "jobj": (2, 2), "jparse": (1, 1), "jgeth": (2, 2), "jfree": (1, 1), "hget": (1, 1), "hpost": (2, 2), "hcode": (1, 1), "now": (0, 0), "today": (0, 0), "date": (1, 1), "clock": (0, 0), "rnd": (0, 0), "rndi": (2, 2), "seed": (1, 1), "rxm": (2, 2), "rxf": (2, 2), "rxr": (3, 3), "sh": (1, 1), "shc": (1, 1), "ls": (1, 1), "mkd": (1, 1), "rm": (1, 1), "cp": (2, 2), "mv": (2, 2), "isd": (1, 1), "base": (1, 1), "dir": (1, 1), "ext": (1, 1),
            # v6 stdlib: math/string/file/http-headers/crypto/base64/
            # try-catch (thr/ex) / concurrency (spn/join) -- see SPEC.md
            "sin": (1, 1), "cos": (1, 1), "tan": (1, 1), "asin": (1, 1), "acos": (1, 1), "atan": (1, 1), "atan2": (2, 2), "log": (1, 1), "log10": (1, 1), "exp": (1, 1), "sinh": (1, 1), "cosh": (1, 1), "tanh": (1, 1), "hypot": (2, 2), "sgn": (1, 1), "clamp": (3, 3), "padl": (3, 3), "padr": (3, 3), "rpt": (2, 2), "rvs": (1, 1), "cap": (1, 1), "ttl": (1, 1), "cnt": (2, 2), "fsz": (1, 1), "fmtm": (1, 1), "apth": (1, 1), "home": (0, 0), "tmpd": (0, 0), "exe": (0, 0), "slp": (1, 1), "hgeth": (2, 2), "hposth": (3, 3), "hhead": (1, 1), "sha256": (1, 1), "md5": (1, 1), "b64e": (1, 1), "b64d": (1, 1), "hex": (1, 1), "unhex": (1, 1), "uuid": (0, 0), "thr": (1, 1), "ex": (0, 0), "spn": (2, 2), "join": (1, 1), "nproc": (0, 0),
            "rln": (0, 0), "tty": (0, 0), "out": (1, 1),
            # v6.1: maps + locks/channels
            "mhas": (2, 2), "mdel": (2, 2), "mkeys": (1, 1), "mget": (3, 3),
            "lnew": (0, 0), "lock": (1, 1), "unlock": (1, 1), "ltry": (1, 1),
            "chnew": (1, 1), "chsend": (2, 2), "chrecv": (1, 1),
            "chsendt": (3, 3), "chrecvt": (2, 2), "chclose": (1, 1),
            # v6.2: Result constructors + stack trace
            "ok": (1, 1), "bad": (1, 1), "trace": (0, 0), "rdb": (1, 1),
            # v6.6: string channels + hush (dry-run / REPL replay guard)
            "chnews": (1, 1), "chsends": (2, 2), "chrecvs": (1, 1),
            "chsendts": (3, 3), "chrecvts": (2, 2), "hush": (1, 1),
            # v6.7: TCP sockets (error-as-value: -1/"" + tcperr()),
            # UTF-8 codepoint strings, futures over spn (ui = future int)
            "tcplisten": (1, 1), "tcpaccept": (1, 1), "tcpacceptt": (2, 2),
            "tcpconnect": (2, 2), "tcpsend": (2, 2), "tcprecv": (2, 2),
            "tcpclose": (1, 1), "tcpport": (1, 1), "tcperr": (0, 0),
            "ulen": (1, 1), "uat": (2, 2), "ucode": (2, 2), "uchr": (1, 1),
            "uslice": (3, 3), "uvalid": (1, 1),
            "fut": (2, 2), "await": (1, 1), "awaitt": (2, 2),
            "futdone": (1, 1), "futall": (1, 1), "futrace": (1, 1),
            # v6.8: string futures (us), assert, generic HTTP, TLS (dlopen
            # libssl), SQLite (dlopen libsqlite3) -- error-as-value
            "futs": (2, 2), "awaits": (1, 1), "awaitts": (2, 2),
            "futsall": (1, 1), "futsrace": (1, 1),
            "assert": (1, 1), "assertm": (2, 2), "hreq": (4, 4),
            "tlslisten": (3, 3), "tlsaccept": (1, 1), "tlsacceptt": (2, 2),
            "tlsconnect": (2, 2), "tlsconnectv": (2, 2), "tlsconnecti": (2, 2),
            "tlssend": (2, 2), "tlsrecv": (2, 2), "tlsclose": (1, 1),
            "tlsport": (1, 1), "tlserr": (0, 0),
            "sqlopen": (1, 1), "sqlexec": (2, 2), "sqlquery": (2, 2),
            "sqlexecp": (3, 3), "sqlqueryp": (3, 3),
            "sqlclose": (1, 1), "sqlerr": (0, 0),
            # v7.3: arena scope/stats + thread-local slots
            "memmark": (0, 0), "memreset": (1, 1), "memstat": (0, 0),
            "tlsset": (2, 2), "tlsget": (1, 1),
            # v7.4: sha1 (websocket handshake), arena debug check
            "sha1": (1, 1), "memcheck": (0, 0),
            "tcpsendb": (2, 2), "tcprecvb": (2, 2),
            # v7.5: raw TLS bytes (wss websocket frames)
            "tlssendb": (2, 2), "tlsrecvb": (2, 2),
            # v7.6: zlib raw DEFLATE (websocket permessage-deflate)
            "zdef": (1, 1), "zinf": (1, 1), "zdefl": (2, 2), "zinfl": (2, 2),
            # v7.9: socket/TLS receive with timeout (slowloris guard)
            "tcprecvt": (3, 3), "tlsrecvt": (3, 3),
            # v8.58: raw TCP byte receive with timeout (DNS TCP fallback)
            "tcprecvbt": (3, 3),
            # v8.59: STARTTLS upgrade of a connected TCP fd (SMTP)
            "tlsstart": (2, 2), "tlsstarti": (2, 2),
            # v8.63: raw TLS byte receive with timeout (FTP data)
            "tlsrecvbt": (3, 3),
            # v8.42: HTTP/2 client (curl --http2, strict negotiation)
            "h2get": (1, 1), "h2post": (2, 2), "h2req": (4, 4),
            "h2ver": (1, 1), "h2last": (0, 0),
            # v8.44: TLS ALPN (opt-in h2/http1.1 negotiation)
            "tlslistenh2": (3, 3), "tlsconnecth2": (2, 2),
            "tlsconnecth2i": (2, 2), "tlsalpn": (1, 1),
            # v8.49: CSPRNG (OS secure random, error-as-value)
            "csprng": (1, 1), "csprnghex": (1, 1), "csprngb64": (1, 1),
            # v8.57: UDP datagrams (DNS client transport)
            "udpconnect": (2, 2), "udpbind": (1, 1), "udpsendb": (2, 2),
            "udpsendto": (4, 4), "udprecvb": (3, 3), "udpclose": (1, 1),
            "udperr": (0, 0)}
# Math constants (predefined float names, shadowable): pi, tau, eu.
CONSTANTS = {"pi": "3.141592653589793", "tau": "6.283185307179586",
             "eu": "2.718281828459045"}
# Single-glyph symbol syntax -> existing token kinds (same AST, so the
# Hinglish/ASCII/symbol forms are exact aliases of each other).
SYMBOL_TOKENS = {
    "ƒ": "KAAM",        # function definition
    "→": "ARROW",       # return (statement) / return-type (in ƒ header)
    "?": "AGAR",        # if
    "↻": "DOHRAO",      # for-range loop
    "⟳": "JABTAK",      # while loop
    "∈": "IN",          # range membership
    "↗": "KADAM",       # range step
    "∧": "AUR", "∨": "YA", "¬": "NAHI",
    "≤": "<=", "≥": ">=", "≠": "!=", "≡": "==",
    "⊤": "SACH", "⊥": "JHOOTH",
    "✕": "ROKO",        # break
    "↪": "JAARI",       # continue
    "⇥": "EXIT",        # exit with code
    "≔": "=", "←": "=",  # assign/declare
    "…": "..",          # inclusive range
}


def _classify_error(message: str) -> tuple[str, str]:
    """Map a human message to a stable machine code + agent-actionable hint.

    v8.55: rules are ordered specific-before-generic (a message about a
    field/argument/condition that mentions "string" must not fall into
    the generic string rule), unknown characters get a per-character
    canonical-form hint, and this table is byte-identical to classify()
    in self/cli.ksh (run_v855_tests.py pins both)."""
    m = message.lower()
    if "samajh nahi aaya:" in m:
        char_hints = {
        '&': 'Import is &"path.ksh"; logical AND is && (a single & is not an operator).',
        '`': 'No template strings: use "text"+ts(x) concatenation, or print parts: !"text",x.',
        '\\': 'Backslash only appears in string escapes (\\n \\\\ \\"); division is /, comments start with #.',
        '#': '# starts a comment; print is !expr.',
        '$': '$ defines a function: $name(args){...}; variables are plain names, x:=1.',
        '@': '@ starts a loop: @i:1..10{...} or @x:arr{...}.',
        '~': '~ starts a while loop: ~cond{...}; ~~ is continue inside a loop.',
        '^': '^ returns from a $function: ^value; ^^code exits the process.',
        '?': '? is if: ?cond{...}:{...}; ?=x{...} is match, ??{...}:{...} is try.',
        }
        tail = message.rsplit(":", 1)[-1].strip().strip("'\"")
        if tail in char_hints:
            return "E100", char_hints[tail]
        if tail and ord(tail[0]) > 127:
            return "E100", ("Unicode glyphs are aliases only; use the ASCII "
                            "sigil: $ ^ ? @ ~ ! := && || (docs/SYMBOLS.md).")
    rules = [
        ('literal range', 'E105', 'Int literals fit in signed 64-bit (max 9223372036854775807; write INT64_MIN as -9223372036854775807-1) and float literals must be finite.'),
        ('utf-8 nahi', 'E100', 'Source files must be UTF-8 text without NUL bytes.'),
        ('nesting bahut gehri', 'E105', 'Reduce expression/block nesting depth (limit 1000); split into $functions or intermediate variables.'),
        ('string band nahi', 'E102', 'Close the string with the matching quote on the same line: "text".'),
        ('unknown escape', 'E102', 'Valid escapes: \\n \\t \\r \\\\ \\" \\\' \\0. For a literal backslash write \\\\; regex patterns need doubled backslashes.'),
        ('c compiler', 'E900', 'Check the C compiler works (kshana doctor); if it does, report this as a compiler bug.'),
        ('statement ke baad', 'E103', 'One statement per line (or ; separator). Missing sigil? $f(){...} function, ?cond{...} if, @x:a{...} loop, !expr print, x:=value assign, ^value return.'),
        ('expected tha', 'E103', 'Insert the expected symbol at this position; arguments are comma-separated f(a,b), blocks use { }. See docs/AGENT-QUICKSTART.md.'),
        ('expected thi', 'E103', 'End the statement with ; or a newline, or close the block with }.'),
        ('non-canonical', 'E104', 'Use the canonical spelling in the message (one construct, one spelling), or run: kshana fmt -w <file.ksh>.'),
        ('unknown type', 'E203', 'Canonical types: i f s b v, arrays ai/af/as/ab/aai, maps mi/ms/ni, Result ri/rs, or a %StructName. int->i, float->f, string->s, bool->b, void->v.'),
        ('result type samajh', 'E203', 'Annotate the Result type: r:ri:=bad("msg") or return bad(...) from a function declared :ri.'),
        ('block khaali', 'E103', 'A block needs at least one statement: ?cond{!0} -- or remove the empty block/branch.'),
        ('khaali array', 'E203', 'Annotate an empty array/map: a:ai:=[], m:mi:={}, or push/assign so the type is inferred.'),
        ('value wapas karni', 'E203', 'Return a value on every path: ^value. For no value, declare the function :v and use bare ^.'),
        ('void', 'E203', 'void (:v) means no value: call it as a statement f(), do not assign/print/return its result.'),
        ('index sirf', 'E203', 'Index/slice bounds must be int: a[0], s[1:3]. Convert with ti(x); string keys only work on maps m["k"].'),
        ('array/map nahi hai', 'E203', 'Only arrays (ai/af/as/ab/aai/...), maps (mi/ms/...) and strings can be indexed; length is |x|.'),
        ('map ki key', 'E203', 'String-key maps are m<val>: m["k"]; int-key maps are n<val>: n[1]. Match the key type to the map type.'),
        ('condition', 'E203', 'Conditions must be bool or int (0=false): write an explicit comparison, e.g. s!="" or |a|>0.'),
        ('ka field', 'E203', "Pass a value of the field's declared type (convert with ti/tf/ts if needed); fields are positional in %Name{...} order."),
        ('ka argument', 'E203', "Pass an argument of the parameter's type (convert with ti/tf/ts if needed)."),
        ('match pattern', 'E203', 'Match patterns are literals of the subject type, or :{ } for default: ?=x{1{...}:{{...}}}.'),
        ('string ke saath', 'E203', 'Convert the other side first: "a"+ts(1), or print separately: !"a",1.'),
        ('string par', 'E203', 'Strings support +, ==/!=, </>, index s[0], slice s[1:3], sp/jn. Convert numbers with ts(x).'),
        ('string ki tulna', 'E203', 'Compare strings with strings: convert with ts(x), or parse the string with ti(s)/tf(s).'),
        ('mix nahi', 'E203', 'Arrays/maps are homogeneous: make every element the same type (convert with ts/ti/tf) or use separate variables.'),
        ('struct nahi hai', 'E203', '.field/.method() only work on %structs. Length is |a|, push is a<<v, other operations are builtins f(x).'),
        ('mein field', 'E203', "Use one of the struct's fields (listed in the hint), or add the field to the %Name{...} definition."),
        ('ka method', 'E201', 'Use a method listed in the hint, or define $Type.name(...){...} first. Builtins are called as f(x), not x.f().'),
        ('builtin', 'E202', 'Check the built-in name and argument count in docs/CHEATSHEET.md; fixed arity everywhere, no defaults.'),
        ('reserved naam', 'E205', 'Built-in names (abs/min/max/sort/rd/...) cannot be redefined as functions/structs; rename it. Variables may shadow builtins, but avoid that too.'),
        ('push sirf statement', 'E204', 'Use a<<value as a statement on its own line, not inside an expression.'),
        ('define nahi hai', 'E201', 'Define it before use: name:=value, $name(...){...} for a function, %Name{...} for a struct. Check spelling against the hint.'),
        ('argument chahiye', 'E202', 'Pass exactly the declared number of arguments (no defaults, no varargs); struct fields are positional in definition order.'),
        ('nahi daal sakte', 'E203', "Assign a value of the variable's declared/inferred type (convert with ti/tf/ts), or rename for a new variable of the other type."),
        ('wapas karta hai', 'E203', "Return a value of the function's declared return type (convert with ti/tf/ts), or change the :type in the $header."),
        ('sirf int', 'E203', 'Use int operands here (range bounds @i:a..b and % are int-only); convert with ti(x).'),
        ('indent', 'E101', 'Use { } blocks (canonical symbol syntax, indentation ignored) or consistent 4-space indent.'),
        ('samajh nahi aaya', 'E100', 'Remove/replace this character; canonical sigils: $ ^ ? @ ~ ! := && ||. See docs/AGENT-QUICKSTART.md.'),
        ('sirf loop ke andar', 'E204', '!! (break) and ~~ (continue) are only valid inside @/~ loops.'),
        ('sirf kaam', 'E204', '^ (return) is only valid inside a $ function body; at top level use ^^code to exit.'),
        ('top level', 'E204', 'Define $ functions, %structs and &imports only at file top level.'),
        ('cycle hai', 'E206', 'Remove the cycle: imports must form a DAG, structs cannot contain themselves by value.'),
        ('do baar define', 'E205', 'Rename or remove the duplicate definition (one definition per name).'),
        ('duplicate', 'E205', 'Give each parameter/field/case a unique name/value.'),
        ('file nahi mili', 'E901', 'Check the path: imports are &"relative/path.ksh" (relative to the importing file), &"stdlib/kjson.ksh", or &"pkg:name" after kshana install.'),
        ('import', 'E206', 'Import with &"path.ksh" relative to the importing file; cycles are rejected.'),
        ('array nahi hai', 'E203', 'Only arrays (ai/af/as/ab/aai/...) can be pushed/sliced/iterated like that; maps use m["k"], strings use s[lo:hi].'),
        ('map nahi hai', 'E203', 'Maps are mi/ms/mai/... (string keys) or ni/ns/... (int keys): m["k"], |m|, @k:m{...}, mhas/mdel/mkeys/mget.'),
        ('khaali hai', 'E103', 'A block needs at least one statement: ?cond{!0} -- or remove the empty block/branch.'),
        ('struct', 'E203', 'Structs: %Name{field:type} defines, Name{v,...} constructs (positional), p.field reads, $Name.m(){...} defines a method.'),
        ('constant', 'E205', 'pi/tau/eu are reserved math constants and cannot be assigned; rename the variable.'),
        ('string', 'E203', 'Check operand types; strings support +, ==/!=, </>, index, slice, sp/jn. Convert with ts(x)/ti(s).'),
        ('argument', 'E203', "Pass an argument of the parameter's type (convert with ti/tf/ts if needed)."),
    ]
    for needle, code, hint in rules:
        if needle in m:
            return code, hint
    return "E999", ("See docs/AGENT-QUICKSTART.md for canonical forms; "
                    "kshana check --canonical --json-errors <file> gives "
                    "the machine-readable error.")


def _expected_got(message: str) -> tuple[str, str]:
    """Derive (expected, got) for the JSON error from the message text,
    so an agent can fix in one retry without parsing Hinglish prose.
    Mirrored exactly by expgot() in self/cli.ksh (v8.55)."""
    msg = message
    if " expected tha, lekin " in msg:
        exp, _, rest = msg.partition(" expected tha, lekin ")
        return exp, rest.removesuffix(" mila")
    m = re.search(r"ko (\d+) argument chahiye, (\d+) diye", msg)
    if m:
        return f"{m.group(1)} arguments", f"{m.group(2)} arguments"
    m = re.search(r"ko (\d+) argument chahiye", msg)
    if m:
        return f"{m.group(1)} arguments", ""
    m = re.search(r"'[^']+' (\S+) hai, usme (\S+) nahi daal", msg)
    if m:
        return m.group(1), m.group(2)
    m = re.search(r"ka (?:argument|field '[^']+') (\S+) hai, (\S+) diya", msg)
    if m:
        return m.group(1), m.group(2)
    m = re.search(r"(\S+) wapas karta hai, (\S+) nahi", msg)
    if m:
        return m.group(1), m.group(2)
    m = re.search(r"ko (\S+) value wapas karni hai", msg)
    if m:
        return f"{m.group(1)} value", "bare ^ (no value)"
    m = re.search(r"index sirf int hota hai, (\S+) diya", msg)
    if m:
        return "int", m.group(1)
    m = re.search(r"map ki key sirf (\S+) hoti hai.*?, (\S+) diya", msg)
    if m:
        return m.group(1), m.group(2)
    m = re.search(r"string ke saath sirf string jod sakte ho, (\S+) diya", msg)
    if m:
        return "string", m.group(1)
    m = re.search(r"condition .*?, (\S+) diya", msg)
    if m:
        return "bool or int", m.group(1)
    m = re.search(r"struct '([^']+)' mein field '([^']+)' nahi hai", msg)
    if m:
        return f"field of {m.group(1)}", m.group(2)
    m = re.search(r"'([^']+)' ka method '([^']+)' define nahi hai", msg)
    if m:
        return f"method of {m.group(1)}", m.group(2)
    m = re.search(r"(function|variable|struct|interface) '([^']+)' define nahi hai", msg)
    if m:
        return f"defined {m.group(1)}", m.group(2)
    m = re.search(r"import file nahi mili: (.+)$", msg)
    if m:
        return "existing .ksh file", m.group(1)
    m = re.search(r"'([^']+)' reserved naam hai", msg)
    if m:
        return "non-reserved name", m.group(1)
    m = re.search(r"unknown type '([^']+)'", msg)
    if m:
        return "i/f/s/b/v/ai/mi/StructName", m.group(1)
    m = re.search(r"canonical hai '([^']+)'", msg)
    if m:
        first = re.search(r"'([^']+)'", msg)
        return m.group(1), first.group(1) if first else ""
    m = re.search(r"match pattern (\S+) hai, subject (\S+) hai", msg)
    if m:
        return m.group(2), m.group(1)
    return "", ""


class KshanaError(Exception):
    def __init__(self, message: str, line: int = 0, col: int = 0, filename: str = "",
                 code: str = "", hint: str = ""):
        self.message, self.line, self.col, self.filename = message, line, col, filename
        auto_code, auto_hint = _classify_error(message)
        self.code = code or auto_code
        self.hint = hint or auto_hint
        self.expected, self.got = _expected_got(message)
        loc = f"{filename}:" if filename else ""
        if line:
            loc += f"{line}:{col}: " if col else f"{line}: "
        super().__init__(f"{loc}error[{self.code}]: {message}")

    def to_dict(self) -> dict:
        context = ""
        if self.filename and self.line:
            try:
                lines = Path(self.filename).read_text(
                    encoding="utf-8").split("\n")
                if 1 <= self.line <= len(lines):
                    context = lines[self.line - 1].strip()
            except OSError:
                pass
        return {"file": self.filename, "line": self.line, "col": self.col,
                "code": self.code, "severity": "error",
                "message": self.message, "hint": self.hint,
                "expected": self.expected, "got": self.got,
                "context": context}


class KshanaMultiError(KshanaError):
    """Several analyzer errors collected in one pass (v7). The first
    error is the exception itself, so existing single-error handling
    (str(exc), .code, .line) keeps working; .errors holds all."""

    def __init__(self, errors):
        self.errors = errors
        first = errors[0]
        super().__init__(first.message, first.line, first.col,
                         first.filename, code=first.code, hint=first.hint)


# --------------------------------------------------------------------------
# Lexer
# --------------------------------------------------------------------------
@dataclass
class Token:
    kind: str
    value: object
    line: int
    col: int

    def describe(self) -> str:
        if self.kind == "EOF":
            return "file ka ant (end of file)"
        if self.kind == "NEWLINE":
            return "nayi line"
        if self.kind == "INDENT":
            return "indent"
        if self.kind == "DEDENT":
            return "dedent"
        return f"'{self.value}'"


class Lexer:
    def __init__(self, source: str, filename: str = "<kshana>"):
        self.src = source.replace("\r\n", "\n").replace("\r", "\n")
        self.filename = filename
        self.tokens: list[Token] = []
        self.comments: list = []       # (line, "# text") for fmt preservation
        self.single_quotes: list = []  # (line, col) strict-canonical
        self.underscore_nums: list = []
        self.errors: list = []  # v8.1 lexer multi-error collection

    def error(self, msg, line, col):
        raise KshanaError(msg, line, col, self.filename)

    def tokenize(self) -> list[Token]:
        lines = self.src.split("\n")
        # Symbol syntax uses { } blocks: indentation is then insignificant
        # and a whole program may be one dense line.  Legacy Hinglish
        # programs (no braces) keep Python-style INDENT/DEDENT blocks.
        self.brace_mode = "{" in self.src
        if self.brace_mode:
            for lineno, raw in enumerate(lines, start=1):
                if raw.strip():
                    mark = len(self.tokens)
                    try:
                        self._lex_line(raw.expandtabs(4), lineno)
                    except KshanaError as exc:
                        # v8.1: collect lexer errors per line, keep
                        # going so one pass reports every bad line.
                        del self.tokens[mark:]
                        self._collect(exc)
                        continue
                    self.tokens.append(Token("NEWLINE", "\n", lineno, len(raw) + 1))
            self.tokens.append(Token("EOF", None, len(lines), 1))
            self._raise_collected()
            return self.tokens
        indent_stack = [0]
        for lineno, raw in enumerate(lines, start=1):
            expanded = raw.expandtabs(4)
            stripped = expanded.strip()
            if not stripped:
                continue
            if stripped.startswith("#"):
                self.comments.append((lineno, stripped.rstrip()))
                continue
            indent = len(expanded) - len(expanded.lstrip(" "))
            if indent > indent_stack[-1]:
                indent_stack.append(indent)
                self.tokens.append(Token("INDENT", indent, lineno, 1))
            elif indent < indent_stack[-1]:
                while indent_stack and indent < indent_stack[-1]:
                    indent_stack.pop()
                    self.tokens.append(Token("DEDENT", indent, lineno, 1))
                if not indent_stack or indent_stack[-1] != indent:
                    self._collect(KshanaError(
                        "indent galat hai: ye level pehle kisi block se match nahi karta",
                        lineno, indent + 1, self.filename))
                    indent_stack = [0, indent] if indent > 0 else [0]
            mark = len(self.tokens)
            try:
                self._lex_line(expanded, lineno)
            except KshanaError as exc:
                del self.tokens[mark:]
                self._collect(exc)
                continue
            self.tokens.append(Token("NEWLINE", "\n", lineno, len(expanded) + 1))
        last = len(lines)
        while len(indent_stack) > 1:
            indent_stack.pop()
            self.tokens.append(Token("DEDENT", 0, last, 1))
        self.tokens.append(Token("EOF", None, last, 1))
        self._raise_collected()
        return self.tokens

    def _collect(self, exc):
        key = (exc.line, exc.col, exc.message)
        if len(self.errors) < 20 and key not in {
                (e.line, e.col, e.message) for e in self.errors}:
            self.errors.append(exc)

    def _raise_collected(self):
        if len(self.errors) == 1:
            raise self.errors[0]
        if self.errors:
            raise KshanaMultiError(self.errors)

    def _lex_line(self, line: str, lineno: int):
        i, n = 0, len(line)
        while i < n:
            c = line[i]
            col = i + 1
            if c in " \t":
                i += 1
                continue
            if c == "#" or c == "※" or line[i:i + 2] == "//":
                text = line[i:].rstrip()
                if text.startswith("//"):
                    text = "#" + text[2:]
                elif text.startswith("※"):
                    text = "#" + text[1:]
                self.comments.append((lineno, text))
                break
            # Canonical ASCII sigils (primary syntax; Unicode = alias only).
            # $ function, @ for-range, ~ while, ^ return, !! break,
            # ~~ continue, ^^ exit.  ASCII glyphs are single BPE tokens in
            # mainstream LLM tokenizers; exotic Unicode glyphs often split
            # into several tokens (see DESIGN-AI.md research notes).
            two_sigil = line[i:i + 2]
            if two_sigil == "?=":
                self.tokens.append(Token("MATCH", "?=", lineno, col))
                i += 2
                continue
            if two_sigil == "??":
                self.tokens.append(Token("TRY", "??", lineno, col))
                i += 2
                continue
            if two_sigil in ("!!", "~~", "^^"):
                kind = {"!!": "ROKO", "~~": "JAARI", "^^": "EXIT"}[two_sigil]
                self.tokens.append(Token(kind, two_sigil, lineno, col))
                i += 2
                continue
            if c == "&" and i + 1 < n and line[i + 1] in "\"'":
                self.tokens.append(Token("IMPORT", "&", lineno, col))
                i += 1
                continue
            if c in "$@~^":
                kind = {"$": "KAAM", "@": "DOHRAO", "~": "JABTAK", "^": "WAPAS"}[c]
                self.tokens.append(Token(kind, c, lineno, col))
                i += 1
                continue
            if c in SYMBOL_TOKENS:
                self.tokens.append(Token(SYMBOL_TOKENS[c], c, lineno, col))
                i += 1
                continue
            if c in TYPE_SYMBOLS:
                self.tokens.append(Token("NAME", TYPE_SYMBOLS[c], lineno, col))
                i += 1
                continue
            if c.isalpha() or c == "_":
                j = i
                while j < n and (line[j].isalnum() or line[j] == "_"):
                    j += 1
                word = line[i:j]
                kind = KEYWORDS.get(word, "NAME")
                self.tokens.append(Token(kind, word, lineno, col))
                i = j
                continue
            if c.isdigit():
                j = i
                seen_dot = False
                while j < n and (line[j].isdigit() or line[j] == "_"):
                    j += 1
                # A '.' is part of the number only if a digit follows it,
                # so that the range 1..10 lexes as 1, .., 10.
                if j < n and line[j] == "." and j + 1 < n and line[j + 1].isdigit():
                    seen_dot = True
                    j += 1
                    while j < n and (line[j].isdigit() or line[j] == "_"):
                        j += 1
                if j < n and line[j] in "eE":
                    k = j + 1
                    if k < n and line[k] in "+-":
                        k += 1
                    if k < n and line[k].isdigit():
                        seen_dot = True
                        j = k
                        while j < n and line[j].isdigit():
                            j += 1
                if "_" in line[i:j]:
                    self.underscore_nums.append((lineno, col))
                text = line[i:j].replace("_", "")
                if seen_dot:
                    value = float(text)
                    if not math.isfinite(value):
                        self.error("float literal range se bahar hai: "
                                   + text, lineno, col)
                else:
                    value = int(text)
                    if value > 9223372036854775807:
                        self.error("int literal range se bahar hai "
                                   "(max 9223372036854775807): " + text,
                                   lineno, col)
                self.tokens.append(Token("NUMBER", value, lineno, col))
                i = j
                continue
            if c in "\"'":
                if c == "'":
                    self.single_quotes.append((lineno, col))
                quote, j, buf = c, i + 1, []
                escapes = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\",
                           '"': '"', "'": "'", "0": "\0"}
                while j < n and line[j] != quote:
                    if line[j] == "\\" and j + 1 < n:
                        esc = line[j + 1]
                        if esc not in escapes:
                            self.error(f"unknown escape '\\{esc}' string mein", lineno, j + 1)
                        buf.append(escapes[esc])
                        j += 2
                    else:
                        buf.append(line[j])
                        j += 1
                if j >= n:
                    self.error("string band nahi hui (closing quote gayab hai)", lineno, col)
                self.tokens.append(Token("STRING", "".join(buf), lineno, col))
                i = j + 1
                continue
            two = line[i:i + 2]
            if two in ("==", "!=", "<=", ">=", "&&", "||", "..", "->",
                       "+=", "-=", "*=", "/=", "%=", ":=", ">>", "<<", "++", "--", "**"):
                kind = {"&&": "AUR", "||": "YA", ":=": "=", ">>": "BOLO"}.get(two, two)
                self.tokens.append(Token(kind, two, lineno, col))
                i += 2
                continue
            if c in "+-*/%=<>()!,:.{};[]|":
                # '!' is print at statement start, NOT inside an expression;
                # the parser disambiguates by position (see DESIGN-AI.md).
                kind = c
                self.tokens.append(Token(kind, c, lineno, col))
                i += 1
                continue
            self.error(f"ye character samajh nahi aaya: {c!r}", lineno, col)


# --------------------------------------------------------------------------
# AST
# --------------------------------------------------------------------------
@dataclass
class Node:
    line: int = 0
    col: int = 0

@dataclass
class Program(Node):
    body: list = field(default_factory=list)

@dataclass
class FuncDef(Node):
    name: str = ""
    params: list = field(default_factory=list)        # [(name, annotation|None)]
    return_annotation: Optional[str] = None
    body: list = field(default_factory=list)
    return_type: str = "unknown"
    param_types: list = field(default_factory=list)
    global_names: set = field(default_factory=set)

@dataclass
class Assign(Node):
    name: str = ""
    annotation: Optional[str] = None
    value: object = None
    op: str = "="                                      # =, +=, -=, ...

@dataclass
class Print(Node):
    values: list = field(default_factory=list)

@dataclass
class If(Node):
    cond: object = None
    then_body: list = field(default_factory=list)
    else_body: list = field(default_factory=list)

@dataclass
class While(Node):
    cond: object = None
    body: list = field(default_factory=list)

@dataclass
class ForRange(Node):
    var: str = ""
    start: object = None
    end: object = None
    step: object = None
    body: list = field(default_factory=list)

@dataclass
class Return(Node):
    value: object = None

@dataclass
class Break(Node):
    pass

@dataclass
class Continue(Node):
    pass

@dataclass
class Exit(Node):
    value: object = None


@dataclass
class ForEach(Node):
    var: str = ""
    iterable: object = None
    body: list = field(default_factory=list)

@dataclass
class IndexAssign(Node):
    base: object = None        # container expr (Name/Index/Field)
    index: object = None
    value: object = None
    op: str = "="

@dataclass
class PushStmt(Node):
    base: object = None        # container expr (Name/Index/Field)
    value: object = None

@dataclass
class ExprStmt(Node):
    value: object = None

@dataclass
class Literal(Node):
    value: object = None
    type_name: str = "int"

@dataclass
class Name(Node):
    id: str = ""

@dataclass
class BinOp(Node):
    op: str = ""
    left: object = None
    right: object = None

@dataclass
class UnaryOp(Node):
    op: str = ""
    operand: object = None

@dataclass
class Call(Node):
    func: str = ""
    args: list = field(default_factory=list)

@dataclass
class ArrayLit(Node):
    elements: list = field(default_factory=list)

@dataclass
class MapLit(Node):
    keys: list = field(default_factory=list)      # string-key expressions
    values: list = field(default_factory=list)

@dataclass
class Index(Node):
    base: object = None
    index: object = None

@dataclass
class Slice(Node):
    base: object = None
    lo: object = None          # None = start
    hi: object = None          # None = end (exclusive)

@dataclass
class Length(Node):
    operand: object = None

@dataclass
class StructDef(Node):
    name: str = ""
    fields: list = field(default_factory=list)   # [(name, type)]

@dataclass
class StructLit(Node):
    name: str = ""
    values: list = field(default_factory=list)

@dataclass
class Field(Node):
    base: object = None
    field_name: str = ""

@dataclass
class FieldAssign(Node):
    target: object = None      # Field node (possibly nested)
    value: object = None
    op: str = "="

@dataclass
class GlobalDecl(Node):
    names: list = field(default_factory=list)

@dataclass
class Import(Node):
    path: str = ""

@dataclass
class Try(Node):
    body: list = field(default_factory=list)
    handler: list = field(default_factory=list)

@dataclass
class Match(Node):
    subject: object = None
    cases: list = field(default_factory=list)    # [([literal values], body)]
    default_body: list = field(default_factory=list)


# --------------------------------------------------------------------------
# Parser (recursive descent)
# --------------------------------------------------------------------------
class Parser:
    MAX_DEPTH = 1000

    def __init__(self, tokens, filename="<kshana>"):
        self.tokens, self.pos, self.filename = tokens, 0, filename
        self.depth = 0
        self.errors: list = []  # v8.2 parse multi-error collection

    def _enter(self):
        self.depth += 1
        if self.depth > self.MAX_DEPTH:
            self.error("nesting bahut gehri hai (limit 1000)")

    @property
    def cur(self) -> Token:
        return self.tokens[self.pos]

    def peek(self, ahead=1) -> Token:
        return self.tokens[min(self.pos + ahead, len(self.tokens) - 1)]

    def advance(self) -> Token:
        tok = self.cur
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return tok

    def match(self, *kinds) -> Optional[Token]:
        if self.cur.kind in kinds:
            return self.advance()
        return None

    def expect(self, kind, what=None) -> Token:
        if self.cur.kind != kind:
            self.error(f"{what or repr(kind)} expected tha, lekin {self.cur.describe()} mila")
        return self.advance()

    def error(self, msg, tok=None):
        tok = tok or self.cur
        raise KshanaError(msg, tok.line, tok.col, self.filename)

    def skip_newlines(self):
        while self.cur.kind in ("NEWLINE", ";"):
            self.advance()

    @staticmethod
    def _is_type_name(word) -> bool:
        return _valid_type_word(word)

    def _parse_type(self, what="type"):
        t = self.expect("NAME", what)
        ann = TYPE_ALIASES.get(t.value, t.value)
        if not _valid_type_word(t.value):
            self.error(f"unknown type {t.value!r}; i/f/s/b/ai/aai/mi/mai ya StructName use karo", t)
        if self.cur.kind == "<":
            # Generic struct type: Box<T> / Box<i> / aBox<s> (v6.8)
            self.advance()
            inners = [self._parse_type(what)]
            while self.match(","):
                inners.append(self._parse_type(what))
            self.expect(">", "generic type ke baad '>'")
            ann = ann + "<" + ",".join(inners) + ">"
        return ann

    def _parse_tps(self):
        # cur is '<': generic type parameters, single Capital letters
        self.advance()
        tps = []
        while True:
            tp = self.expect("NAME", "generic type parameter (T, U, ...)")
            if len(tp.value) != 1 or not tp.value.isupper():
                self.error("generic type parameter ek Capital letter "
                           "hona chahiye (T, U, ...)", tp)
            if tp.value in tps:
                self.error(f"generic type parameter '{tp.value}' "
                           "do baar hai", tp)
            tps.append(tp.value)
            if not self.match(","):
                break
        self.expect(">", "generic type parameters ke baad '>'")
        return tps

    # -- program / statements ---------------------------------------------
    def _collect_parse(self, exc):
        key = (exc.line, exc.col, exc.message)
        if len(self.errors) < 20 and key not in {
                (e.line, e.col, e.message) for e in self.errors}:
            self.errors.append(exc)

    def _sync_statement(self):
        # Skip to the next statement boundary: NEWLINE/; at brace
        # depth 0, or a closing brace (left for the enclosing block).
        depth = 0
        while self.cur.kind != "EOF":
            kind = self.cur.kind
            if depth == 0 and kind in ("NEWLINE", ";", "DEDENT"):
                self.advance()
                return
            if depth == 0 and kind == "}":
                return
            if kind == "{":
                depth += 1
            elif kind == "}":
                depth -= 1
            self.advance()

    def _parse_recovering(self, top_level=False):
        """Parse one statement; on error collect it, sync to the
        next statement boundary, and return None (v8.2)."""
        start_pos, start_depth = self.pos, self.depth
        try:
            return self.parse_statement(top_level=top_level)
        except KshanaError as exc:
            self._collect_parse(exc)
            self.depth = start_depth
            if self.pos == start_pos:
                self.advance()
            self._sync_statement()
            return None

    def parse_program(self) -> Program:
        body = []
        self.skip_newlines()
        while self.cur.kind != "EOF":
            stmt = self._parse_recovering(top_level=True)
            if stmt is not None:
                body.append(stmt)
            self.skip_newlines()
        if len(self.errors) == 1:
            raise self.errors[0]
        if self.errors:
            raise KshanaMultiError(self.errors)
        return Program(body=body, line=1)

    def parse_block(self) -> list:
        self._enter()
        try:
            return self._parse_block_inner()
        finally:
            self.depth -= 1

    def _parse_block_inner(self) -> list:
        """{ } brace block (symbol syntax), indented block, or one statement."""
        if self.cur.kind == "{":
            self.advance()
            body = []
            self.skip_newlines()
            while self.cur.kind not in ("}", "EOF"):
                stmt = self._parse_recovering()
                if stmt is not None:
                    body.append(stmt)
                self.skip_newlines()
            self.expect("}", "block ke ant mein '}'")
            if not body and not self.errors:
                self.error("block khaali hai")
            return body
        if self.cur.kind == "NEWLINE":
            self.advance()
            self.expect("INDENT", "block ke liye indent (4 spaces)")
            body = []
            self.skip_newlines()
            while self.cur.kind not in ("DEDENT", "EOF"):
                stmt = self._parse_recovering()
                if stmt is not None:
                    body.append(stmt)
                self.skip_newlines()
            self.expect("DEDENT")
            if not body and not self.errors:
                self.error("block khaali hai")
            return body
        stmt = self.parse_statement()
        return [stmt]

    def parse_statement(self, top_level=False):
        tok = self.cur
        if tok.kind == "%":
            if not top_level:
                self.error("struct definition sirf file ke top level par hoti hai", tok)
            return self.parse_structdef()
        if tok.kind == "IMPORT":
            if not top_level:
                self.error("import sirf file ke top level par hota hai", tok)
            self.advance()
            path_tok = self.expect("STRING", 'import ke baad "path.ksh"')
            self.end_of_statement()
            return Import(path=path_tok.value, line=tok.line, col=tok.col)
        if tok.kind == "*":
            if top_level:
                self.error("*global declaration sirf function ke andar hoti hai", tok)
            self.advance()
            names = [self.expect("NAME", "* ke baad global ka naam").value]
            while self.match(","):
                names.append(self.expect("NAME", "* ke baad global ka naam").value)
            self.end_of_statement()
            return GlobalDecl(names=names, line=tok.line, col=tok.col)
        if tok.kind == "MATCH":
            return self.parse_match()
        if tok.kind == "TRY":
            self.advance()
            if self.cur.kind != "{":
                self.expect("{", "?? (try) ke baad '{'")
            body = self.parse_block()
            handler = []
            save = self.pos
            self.skip_newlines()
            if self.cur.kind == ":":
                self.advance()
                handler = self.parse_block()
            else:
                self.pos = save
            return Try(body=body, handler=handler, line=tok.line, col=tok.col)
        if tok.kind == "KAAM":
            if not top_level:
                self.error("kaam (function) sirf file ke top level par ban sakta hai", tok)
            return self.parse_funcdef()
        if tok.kind == "AGAR":
            return self.parse_if()
        if tok.kind == "JABTAK":
            self.advance()
            cond = self.parse_expr()
            if self.cur.kind != "{":
                self.expect(":", "⟳/jabtak condition ke baad '{' ya ':'")
            return While(cond=cond, body=self.parse_block(), line=tok.line, col=tok.col)
        if tok.kind == "DOHRAO":
            return self.parse_for()
        if tok.kind == "!":            # symbol print: !expr[, expr]
            self.advance()
            values = []
            if self.cur.kind not in ("NEWLINE", "EOF", "DEDENT", ";", "}"):
                values.append(self.parse_expr())
                while self.match(","):
                    values.append(self.parse_expr())
            self.end_of_statement()
            return Print(values=values, line=tok.line, col=tok.col)
        if tok.kind in ("ARROW", "->"):  # symbol return: →expr
            self.advance()
            value = None
            if self.cur.kind not in ("NEWLINE", "EOF", "DEDENT", ";", "}"):
                value = self.parse_expr()
            self.end_of_statement()
            return Return(value=value, line=tok.line, col=tok.col)
        if tok.kind == "EXIT":         # ⇥code -- exit process with code
            self.advance()
            value = None
            if self.cur.kind not in ("NEWLINE", "EOF", "DEDENT", ";", "}"):
                value = self.parse_expr()
            self.end_of_statement()
            return Exit(value=value, line=tok.line, col=tok.col)
        if tok.kind == "BOLO":
            self.advance()
            values = []
            if self.cur.kind not in ("NEWLINE", "EOF", "DEDENT", ";", "}"):
                values.append(self.parse_expr())
                while self.match(","):
                    values.append(self.parse_expr())
            self.end_of_statement()
            return Print(values=values, line=tok.line, col=tok.col)
        if tok.kind == "WAPAS":
            self.advance()
            value = None
            if self.cur.kind not in ("NEWLINE", "EOF", "DEDENT", ";", "}"):
                value = self.parse_expr()
            self.end_of_statement()
            return Return(value=value, line=tok.line, col=tok.col)
        if tok.kind == "ROKO":
            self.advance(); self.end_of_statement()
            return Break(line=tok.line, col=tok.col)
        if tok.kind == "JAARI":
            self.advance(); self.end_of_statement()
            return Continue(line=tok.line, col=tok.col)
        if tok.kind == "NAME" and self.peek().kind in ("++", "--"):
            self.advance()
            op = self.advance().kind
            self.end_of_statement()
            return Assign(name=tok.value, annotation=None,
                          value=Literal(value=1, type_name="int", line=tok.line, col=tok.col),
                          op="+=" if op == "++" else "-=", line=tok.line, col=tok.col)
        if tok.kind == "NAME" and self.peek().kind == "<<":
            self.advance(); self.advance()
            value = self.parse_expr()
            self.end_of_statement()
            return PushStmt(base=Name(id=tok.value, line=tok.line, col=tok.col),
                            value=value, line=tok.line, col=tok.col)
        if tok.kind == "NAME" and self.peek().kind in (".", "["):
            # Lvalue chain: p.x / a[i] / a[i][j] / m["k"] / p.tags[i] / a[i].x
            # followed by :=, +=, ++, ... or << (push into nested array).
            save = self.pos
            target = Name(id=tok.value, line=tok.line, col=tok.col)
            self.advance()
            ok = True
            while ok:
                if self.cur.kind == "." and self.peek().kind == "NAME":
                    self.advance()
                    f = self.advance()
                    target = Field(base=target, field_name=f.value,
                                   line=f.line, col=f.col)
                elif self.cur.kind == "[":
                    bracket = self.advance()
                    try:
                        idx = self.parse_expr()
                    except KshanaError:
                        ok = False
                        break
                    if self.cur.kind != "]":
                        ok = False
                        break
                    self.advance()
                    target = Index(base=target, index=idx,
                                   line=bracket.line, col=bracket.col)
                else:
                    break
            if ok and self.cur.kind == "<<":
                self.advance()
                value = self.parse_expr()
                self.end_of_statement()
                return PushStmt(base=target, value=value,
                                line=tok.line, col=tok.col)
            if ok and self.cur.kind in ("=", "+=", "-=", "*=", "/=", "%=",
                                         "++", "--"):
                op = self.advance().kind
                if op in ("++", "--"):
                    value = Literal(value=1, type_name="int",
                                    line=tok.line, col=tok.col)
                    op = "+=" if op == "++" else "-="
                else:
                    value = self.parse_expr()
                self.end_of_statement()
                if isinstance(target, Field):
                    return FieldAssign(target=target, value=value, op=op,
                                       line=tok.line, col=tok.col)
                return IndexAssign(base=target.base, index=target.index,
                                   value=value, op=op,
                                   line=tok.line, col=tok.col)
            self.pos = save
        if tok.kind == "NAME":
            nxt = self.peek()
            if nxt.kind in ("=", "+=", "-=", "*=", "/=", "%=") or (
                    nxt.kind == ":" and self.peek(2).kind == "NAME"
                    and self._is_type_name(self.peek(2).value)):
                return self.parse_assign()
        expr = self.parse_expr()
        self.end_of_statement()
        return ExprStmt(value=expr, line=tok.line, col=tok.col)

    def end_of_statement(self):
        if self.cur.kind in ("NEWLINE", ";"):
            self.advance()
        elif self.cur.kind not in ("EOF", "DEDENT", "}"):
            self.error(f"statement ke baad nayi line expected thi, lekin {self.cur.describe()} mila")

    def parse_assign(self):
        name_tok = self.expect("NAME")
        annotation = None
        if self.match(":"):
            annotation = self._parse_type("type ka naam (i/f/s/b ya StructName)")
            if annotation == "void":
                self.error("variable ka type void nahi ho sakta", name_tok)
        op_tok = self.cur
        if op_tok.kind not in ("=", "+=", "-=", "*=", "/=", "%="):
            self.error("assignment mein '=' expected tha", op_tok)
        self.advance()
        if annotation and op_tok.kind != "=":
            self.error("type annotation sirf pehle assignment '=' ke saath hoti hai", op_tok)
        value = self.parse_expr()
        self.end_of_statement()
        return Assign(name=name_tok.value, annotation=annotation, value=value,
                      op=op_tok.kind, line=name_tok.line, col=name_tok.col)

    def parse_funcdef(self):
        tok = self.expect("KAAM")
        name = self.expect("NAME", "kaam ke baad function ka naam").value
        # Generic function (v6.7): $id<T>(x:T):T{...}; generic method
        # (v6.8): $Point.pick<T>(x:T):T; generic-struct method:
        # $Box<T>.get():T / $Box<T>.pick<U>(x:U):U. Type params are
        # single Capital letters, encoded in the name so the AST shape
        # stays unchanged. Monomorphized in _expand_generics.
        tps = []
        if self.cur.kind == "<":
            tps = self._parse_tps()
            name = name + "<" + ",".join(tps) + ">"
        params = []
        if self.cur.kind == "." and self.peek().kind == "NAME":
            # Struct method: $Point.dist(args):i{...} -- implicit self:Point
            self.advance()
            mname = self.advance().value
            params.append(("self", name.split("<")[0]))
            name = name + "." + mname
            if self.cur.kind == "<":
                mtps = self._parse_tps()
                name = name + "<" + ",".join(mtps) + ">"
        self.expect("(", "function naam ke baad '('")
        if self.cur.kind != ")":
            while True:
                p = self.expect("NAME", "parameter ka naam")
                ann = None
                if self.match(":"):
                    ann = self._parse_type("parameter type")
                    if ann == "void":
                        self.error("parameter ka type void nahi ho sakta", p)
                params.append((p.value, ann))
                if not self.match(","):
                    break
        self.expect(")", "parameters ke baad ')'")
        return_ann = None
        if self.cur.kind in ("->", "ARROW"):
            self.advance()
            return_ann = self._parse_type("return type")
        if (return_ann is None and self.cur.kind == ":"
                and self.peek().kind == "NAME"
                and self._is_type_name(self.peek().value)
                and self.peek(2).kind in ("{", "<")):
            self.advance()  # canonical $name(args):i{...}
            return_ann = self._parse_type("return type")
        if self.cur.kind != "{":
            self.expect(":", "$/kaam definition ke baad '{' ya ':'")
        body = self.parse_block()
        return FuncDef(name=name, params=params, return_annotation=return_ann,
                       body=body, line=tok.line, col=tok.col)

    def parse_structdef(self):
        # %Name{field:type,+Embedded} struct (embedding = composition +
        # promoted fields/methods); %Name:Iface{...} implements-clause
        # (compile-time method-set check); %%Name{m(args):ret,...}
        # interface/protocol. Encoded in StructDef name/fields so the
        # AST shape (and the self compiler's node pool) stays unchanged:
        # iface name "%Shape", embedded field ("+Animal","Animal"),
        # iface method field (mname, "ptype,ptype>rettype").
        tok = self.expect("%")
        is_iface = self.match("%") is not None
        name_tok = self.expect("NAME", "% ke baad StructName (Capital se shuru)")
        if not name_tok.value[:1].isupper():
            self.error("struct ka naam Capital letter se shuru hona chahiye", name_tok)
        name = ("%" if is_iface else "") + name_tok.value
        if not is_iface and self.cur.kind == "<":
            # Generic struct (v6.8): %Box<T>{v:T}
            tps = self._parse_tps()
            name = name_tok.value + "<" + ",".join(tps) + ">"
        if not is_iface and self.cur.kind == ":":
            self.advance()
            impls = [self.expect("NAME", "implements ke baad InterfaceName").value]
            while self.match(","):
                impls.append(self.expect(
                    "NAME", "implements ke baad InterfaceName").value)
            name = name + ":" + ",".join(impls)
        self.expect("{", "struct naam ke baad '{field:type,...}'")
        fields = []
        while self.cur.kind != "}":
            if self.cur.kind == "+":
                self.advance()
                emb = self.expect("NAME", "+ ke baad embedded StructName")
                if not emb.value[:1].isupper():
                    self.error("+ ke baad embedded struct/interface ka "
                               "Capital naam chahiye", emb)
                fields.append(("+" + emb.value,
                               "" if is_iface else emb.value))
            elif is_iface:
                f = self.expect("NAME", "interface method ka naam")
                self.expect("(", "interface method ke baad '(args)'")
                ptypes = []
                if self.cur.kind != ")":
                    while True:
                        # name:type or bare type, both canonical-accepted
                        if self.cur.kind == "NAME" and \
                                self.peek().kind == ":":
                            self.advance()
                            self.advance()
                        ptypes.append(self._parse_type("parameter type"))
                        if not self.match(","):
                            break
                self.expect(")", "interface method args ke baad ')'")
                ret = "void"
                if self.cur.kind == ":" and self.peek().kind == "NAME" \
                        and self._is_type_name(self.peek().value):
                    self.advance()
                    ret = self._parse_type("return type")
                fields.append((f.value, ",".join(ptypes) + ">" + ret))
            else:
                f = self.expect("NAME", "field ka naam")
                self.expect(":", "field naam ke baad ':type'")
                fields.append((f.value, self._parse_type("field type")))
            if not self.match(","):
                break
        self.expect("}", "struct definition ke ant mein '}'")
        if not fields:
            self.error("struct mein kam se kam ek field chahiye", tok)
        self.skip_newlines()
        return StructDef(name=name, fields=fields,
                         line=tok.line, col=tok.col)

    def parse_match(self):
        # Canonical: ?=expr{lit{body}lit,lit{body}:{default}}
        tok = self.expect("MATCH")
        subject = self.parse_expr()
        self.expect("{", "match subject ke baad '{'")
        cases, default_body = [], []
        self.skip_newlines()
        while self.cur.kind != "}":
            if self.cur.kind == ":":
                self.advance()
                default_body = self.parse_block()
            else:
                patterns = [self._parse_pattern()]
                while self.match(","):
                    patterns.append(self._parse_pattern())
                cases.append((patterns, self.parse_block()))
            self.skip_newlines()
        self.expect("}", "match ke ant mein '}'")
        if not cases and not default_body:
            self.error("match khaali hai", tok)
        return Match(subject=subject, cases=cases, default_body=default_body,
                     line=tok.line, col=tok.col)

    def _parse_pattern(self):
        tok = self.cur
        if tok.kind == "-":
            self.advance()
            num = self.expect("NUMBER", "match pattern literal")
            return Literal(value=-num.value,
                           type_name="float" if isinstance(num.value, float) else "int",
                           line=tok.line, col=tok.col)
        if tok.kind == "NUMBER":
            self.advance()
            return Literal(value=tok.value,
                           type_name="float" if isinstance(tok.value, float) else "int",
                           line=tok.line, col=tok.col)
        if tok.kind == "STRING":
            self.advance()
            return Literal(value=tok.value, type_name="string",
                           line=tok.line, col=tok.col)
        if tok.kind in ("SACH", "JHOOTH"):
            self.advance()
            return Literal(value=(tok.kind == "SACH"), type_name="bool",
                           line=tok.line, col=tok.col)
        self.error("match pattern sirf literal hota hai (number/string/true/false)", tok)

    def parse_if(self):
        tok = self.expect("AGAR")
        cond = self.parse_expr()
        if self.cur.kind != "{":
            self.expect(":", "?/agar condition ke baad '{' ya ':'")
        then_body = self.parse_block()
        else_body = []
        # Else: ': { ... }' / ': ?cond { ... }' (symbol) or 'warna' (legacy,
        # may follow on the next line after dedent).
        save = self.pos
        self.skip_newlines()
        if self.cur.kind == ":":
            self.advance()
            if self.cur.kind == "AGAR":          # :?cond = else-if
                else_body = [self.parse_if()]
            elif self.cur.kind == "{":
                else_body = self.parse_block()
            else:                                # :stmt = single-stmt else
                else_body = [self.parse_statement()]
        elif self.cur.kind == "WARNA":
            self.advance()
            if self.cur.kind == "AGAR":          # warna agar = else-if
                else_body = [self.parse_if()]
            else:
                if self.cur.kind != "{":
                    self.expect(":", "warna ke baad ':'")
                else_body = self.parse_block()
        else:
            self.pos = save
        return If(cond=cond, then_body=then_body, else_body=else_body,
                  line=tok.line, col=tok.col)

    def parse_for(self):
        tok = self.expect("DOHRAO")
        var = self.expect("NAME", "@/dohrao ke baad variable ka naam").value
        if self.cur.kind in ("IN", ":"):
            self.advance()
        else:
            self.error("@ variable ke baad ':' (canonical @i:1..10) ya 'in' expected tha")
        start = self.parse_additive()
        if self.cur.kind != "..":
            # For-each: @x:a{...} / @x:[1,2]{...} / @c:s{...}
            if self.cur.kind != "{":
                self.error("@ range mein '..' (1..10) ya for-each mein array/string ke baad '{' expected tha")
            return ForEach(var=var, iterable=start, body=self.parse_block(),
                           line=tok.line, col=tok.col)
        self.expect("..", "range mein '..' (jaise 1..10)")
        end = self.parse_additive()
        step = None
        if self.match("KADAM"):
            step = self.parse_expr()
        elif self.cur.kind == ";":
            # Canonical step: @i:1..10;2{...} -- ';' only means step when
            # a '{' block follows the step expression; otherwise it is a
            # statement separator handled by the block parser.  Peek by
            # trying: step is a single additive expr then '{'.
            save = self.pos
            self.advance()
            try:
                cand = self.parse_additive()
            except KshanaError:
                cand = None
            if cand is not None and self.cur.kind == "{":
                step = cand
            else:
                self.pos = save
        if self.cur.kind != "{":
            self.expect(":", "↻/dohrao range ke baad '{' ya ':'")
        return ForRange(var=var, start=start, end=end, step=step,
                        body=self.parse_block(), line=tok.line, col=tok.col)

    # -- expressions (precedence climbing) ---------------------------------
    def parse_expr(self):
        self._enter()
        try:
            return self.parse_or()
        finally:
            self.depth -= 1

    def _binary_level(self, sub, ops):
        left = sub()
        chain = 0
        while self.cur.kind in ops:
            chain += 1
            if chain > self.MAX_DEPTH:
                self.error("nesting bahut gehri hai (limit 1000)")
            op = self.advance()
            right = sub()
            left = BinOp(op=ops[op.kind], left=left, right=right,
                         line=op.line, col=op.col)
        return left

    def parse_or(self):
        return self._binary_level(self.parse_and, {"YA": "||"})

    def parse_and(self):
        return self._binary_level(self.parse_equality, {"AUR": "&&"})

    def parse_equality(self):
        return self._binary_level(self.parse_comparison, {"==": "==", "!=": "!="})

    def parse_comparison(self):
        return self._binary_level(self.parse_additive,
                                  {"<": "<", "<=": "<=", ">": ">", ">=": ">="})

    def parse_additive(self):
        return self._binary_level(self.parse_multiplicative, {"+": "+", "-": "-"})

    def parse_multiplicative(self):
        return self._binary_level(self.parse_unary, {"*": "*", "/": "/", "%": "%"})

    def parse_power(self):
        # ** is right-associative and binds tighter than * / % (pow alias).
        left = self.parse_atom()
        if self.cur.kind == "**":
            op = self.advance()
            right = self.parse_unary()
            return BinOp(op="**", left=left, right=right,
                         line=op.line, col=op.col)
        return left

    def parse_unary(self):
        tok = self.cur
        if tok.kind in ("-", "NAHI", "!"):
            self.advance()
            self._enter()
            try:
                operand = self.parse_unary()
            finally:
                self.depth -= 1
            return UnaryOp(op="-" if tok.kind == "-" else "!",
                           operand=operand, line=tok.line, col=tok.col)
        return self.parse_power()

    def parse_atom(self):
        tok = self.cur
        if tok.kind == "NUMBER":
            self.advance()
            return self._postfix(Literal(
                value=tok.value,
                type_name="float" if isinstance(tok.value, float) else "int",
                line=tok.line, col=tok.col))
        if tok.kind == "STRING":
            self.advance()
            return self._postfix(Literal(value=tok.value, type_name="string",
                                         line=tok.line, col=tok.col))
        if tok.kind in ("SACH", "JHOOTH"):
            self.advance()
            return self._postfix(Literal(value=(tok.kind == "SACH"),
                                         type_name="bool",
                                         line=tok.line, col=tok.col))
        if tok.kind == "(":
            self.advance()
            expr = self.parse_expr()
            self.expect(")", "')'")
            return self._postfix(expr)
        if tok.kind == "[":
            self.advance()
            elements = []
            if self.cur.kind != "]":
                elements.append(self.parse_expr())
                while self.match(","):
                    if self.cur.kind == "]":
                        break
                    elements.append(self.parse_expr())
            self.expect("]", "array literal ke baad ']'")
            return self._postfix(ArrayLit(elements=elements, line=tok.line, col=tok.col))
        if tok.kind == "|":
            self.advance()
            operand = self.parse_expr()
            self.expect("|", "length ke ant mein '|' (|a|)")
            return self._postfix(Length(operand=operand, line=tok.line, col=tok.col))
        if tok.kind == "{":
            # Map literal {"key": value, ...}; {} needs a type annotation.
            self.advance()
            keys, values = [], []
            if self.cur.kind != "}":
                while True:
                    keys.append(self.parse_expr())
                    self.expect(":", 'map literal mein "key": value')
                    values.append(self.parse_expr())
                    if not self.match(","):
                        break
                    if self.cur.kind == "}":
                        break
            self.expect("}", "map literal ke baad '}'")
            return self._postfix(MapLit(keys=keys, values=values,
                                        line=tok.line, col=tok.col))
        if tok.kind == "NAME":
            self.advance()
            if tok.value[:1].isupper() and self.cur.kind == "{":
                self.advance()
                values = []
                if self.cur.kind != "}":
                    values.append(self.parse_expr())
                    while self.match(","):
                        values.append(self.parse_expr())
                self.expect("}", "struct construction ke baad '}'")
                return self._postfix(StructLit(name=tok.value, values=values,
                                               line=tok.line, col=tok.col))
            if self.match("("):
                args = []
                if self.cur.kind != ")":
                    args.append(self.parse_expr())
                    while self.match(","):
                        args.append(self.parse_expr())
                self.expect(")", "arguments ke baad ')'")
                return self._postfix(Call(func=tok.value, args=args,
                                          line=tok.line, col=tok.col))
            return self._postfix(Name(id=tok.value, line=tok.line, col=tok.col))
        self.error(f"expression expected tha, lekin {tok.describe()} mila", tok)

    def _postfix(self, expr):
        """Field p.x, index a[i] and slice a[lo:hi] / s[lo:hi] chains."""
        chain = 0
        while True:
            chain += 1
            if chain > self.MAX_DEPTH:
                self.error("nesting bahut gehri hai (limit 1000)")
            if self.cur.kind == "." and self.peek().kind == "NAME":
                self.advance()
                f = self.advance()
                if self.cur.kind == "(":
                    # Method call p.dist(args): base becomes first arg (self).
                    self.advance()
                    args = [expr]
                    if self.cur.kind != ")":
                        args.append(self.parse_expr())
                        while self.match(","):
                            args.append(self.parse_expr())
                    self.expect(")", "method arguments ke baad ')'")
                    expr = Call(func="." + f.value, args=args,
                                line=f.line, col=f.col)
                else:
                    expr = Field(base=expr, field_name=f.value,
                                 line=f.line, col=f.col)
                continue
            if self.cur.kind != "[":
                return expr
            bracket = self.advance()
            lo = None
            if self.cur.kind != ":":
                lo = self.parse_expr()
            if self.match(":"):
                hi = None
                if self.cur.kind != "]":
                    hi = self.parse_expr()
                self.expect("]", "slice ke baad ']'")
                expr = Slice(base=expr, lo=lo, hi=hi,
                             line=bracket.line, col=bracket.col)
            else:
                self.expect("]", "index ke baad ']'")
                expr = Index(base=expr, index=lo, line=bracket.line, col=bracket.col)


# --------------------------------------------------------------------------
# Type inference + semantic checks
# --------------------------------------------------------------------------
C_TYPES = {"int": "long long", "float": "double", "string": "const char *",
           "bool": "int", "void": "void", "ui": "long long", "us": "long long",
           "ai": "kshana_arr_i *", "af": "kshana_arr_f *",
           "as": "kshana_arr_s *", "ab": "kshana_arr_b *"}
C_DEFAULTS = {"int": "0", "float": "0.0", "string": '""', "bool": "0", "ui": "-1", "us": "-1",
              "ai": "NULL", "af": "NULL", "as": "NULL", "ab": "NULL"}


def unify(old: str, new: str) -> str:
    if old == "unknown":
        return new
    if new == "unknown" or old == new:
        return old
    if {old, new} == {"int", "float"}:
        return "float"
    if {old, new} == {"ai", "af"}:
        return "af"
    # Recursive composites: aai+aaf -> aaf, mi+mf -> mf, mai+maf -> maf.
    if len(old) >= 2 and len(new) >= 2 and old[0] == new[0] \
            and old[0] in ("a", "m", "n", "r", "u"):
        eo = ELEM_TYPE.get(old, old[1:])
        en = ELEM_TYPE.get(new, new[1:])
        merged = unify(eo, en)
        if merged != eo:
            return old[0] + TYPE_CODE.get(merged, merged)
    return old  # conflict is reported in the checking pass


class Analyzer:
    def __init__(self, program: Program, filename="<kshana>"):
        self.program, self.filename = program, filename
        self.functions: dict[str, FuncDef] = {}
        self.global_types: dict[str, str] = {}
        self.local_types: dict[int, dict[str, str]] = {}   # id(FuncDef) -> vars
        self.main_types: dict[str, str] = {}
        self.structs: dict[str, StructDef] = {}
        self.warnings: list[dict] = []
        self.errors: list = []  # v7 multi-error collection
        # v6.2: interfaces, embedding (flattened fields), implements
        self.ifaces: dict[str, dict] = {}   # name -> {methods,node}
        self.struct_fields: dict[str, list] = {}  # flattened [(f,t)]
        self.embeds: dict[str, list] = {}  # struct -> [embedded names]
        self.implements: dict[str, list] = {}

    def is_struct(self, t) -> bool:
        return t in self.structs

    def is_iface(self, t) -> bool:
        return t in self.ifaces

    def fields_of(self, name) -> list:
        return self.struct_fields.get(name, [])

    def _valid_composite(self, t) -> bool:
        if not isinstance(t, str) or len(t) < 2 or t[0] not in ("a", "m", "n", "r", "u"):
            return False
        rest = t[1:]
        if rest in ("i", "f", "s", "b"):
            return True
        if rest in self.structs or rest in self.ifaces:
            return True
        return self._valid_composite(rest)

    def is_array(self, t) -> bool:
        return isinstance(t, str) and t[:1] == "a" \
            and self._valid_composite(t)

    def is_map(self, t) -> bool:
        # m<val> = string-key map, n<val> = int-key map (v6.6)
        return isinstance(t, str) and t[:1] in ("m", "n") \
            and self._valid_composite(t)

    def is_imap(self, t) -> bool:
        return isinstance(t, str) and t[:1] == "n" \
            and self._valid_composite(t)

    def key_type(self, t) -> str:
        return "int" if self.is_imap(t) else "string"

    def is_future(self, t) -> bool:
        # u<val> = future: ui (future int, fut()) + us (future string, futs())
        return t in ("ui", "us")

    def is_result(self, t) -> bool:
        return isinstance(t, str) and t[:1] == "r" \
            and self._valid_composite(t)

    def is_composite(self, t) -> bool:
        # array/map only; Result and interfaces are separate value kinds
        return self.is_array(t) or self.is_map(t)

    def elem_of(self, t) -> str:
        """Array element / map value / Result payload type."""
        if t in ELEM_TYPE:
            return ELEM_TYPE[t]
        if self.is_composite(t) or self.is_result(t) or self.is_future(t):
            return t[1:]
        return "unknown"

    def arrtype_of(self, elem: str) -> str:
        if elem in ("int", "float", "string", "bool"):
            return "a" + TYPE_CODE[elem]
        if elem in self.structs or elem in self.ifaces \
                or self.is_composite(elem) or self.is_result(elem) \
                or self.is_future(elem):
            return "a" + elem
        return "unknown"

    def maptype_of(self, val: str, prefix: str = "m") -> str:
        if val in ("int", "float", "string", "bool"):
            return prefix + TYPE_CODE[val]
        if val in self.structs or val in self.ifaces \
                or self.is_composite(val) or self.is_result(val):
            return prefix + val
        return "unknown"

    def restype_of(self, elem: str) -> str:
        if elem in ("int", "float", "string", "bool"):
            return "r" + TYPE_CODE[elem]
        if elem in self.structs or elem in self.ifaces \
                or self.is_composite(elem) or self.is_result(elem):
            return "r" + elem
        return "unknown"

    def embeds_of(self, name) -> list:
        """All embedded structs, transitive, nearest first, deduped."""
        out, seen = [], set()
        def walk(n):
            for e in self.embeds.get(n, []):
                if e not in seen:
                    seen.add(e)
                    out.append(e)
                    walk(e)
        walk(name)
        return out

    def resolve_method(self, bt, mname):
        """(owner, FuncDef) for bt.mname, following embedding promotion.
        Returns (None, None) if absent; raises on ambiguous promotion."""
        fn = self.functions.get(bt + "." + mname)
        if fn is not None:
            return bt, fn
        found = []
        for e in self.embeds_of(bt):
            fn = self.functions.get(e + "." + mname)
            if fn is not None:
                found.append((e, fn))
        # a nearer embed shadows its own embeds (same owner chain)
        uniq = []
        for e, fn in found:
            if not any(e in self.embeds_of(o) for o, _ in uniq):
                uniq.append((e, fn))
        if len(uniq) > 1:
            self.error(f"method '{mname}' ambiguous hai: "
                       f"{' aur '.join(o for o, _ in uniq)} dono se aata hai "
                       f"(struct)", self.structs.get(bt))
        return uniq[0] if uniq else (None, None)

    def iface_problems(self, struct_name, iface_name) -> list:
        """Missing/mismatched methods of struct vs interface ([] = ok)."""
        problems = []
        for mname, ptypes, ret in self.ifaces[iface_name]["methods"]:
            try:
                owner, fn = self.resolve_method(struct_name, mname)
            except KshanaError:
                owner, fn = None, None
            if fn is None:
                problems.append(f"{mname}({','.join(ptypes)}):{ret} missing")
                continue
            got_p, got_r = fn.param_types[1:], fn.return_type
            if got_p != ptypes or got_r != ret:
                problems.append(
                    f"{mname}({','.join(got_p)}):{got_r} hai, "
                    f"interface ko {mname}({','.join(ptypes)}):{ret} chahiye")
        return problems

    def _common_type(self, a, b):
        """Widening for literal elements: [dog,animal]->Animal,
        [rect,circle]->Shape (common interface), [ok(1),bad..] handled
        by unknown. Returns "unknown" if no common type."""
        if a == "unknown":
            return b
        if b == "unknown" or a == b:
            return a
        merged = unify(a, b)
        if merged != a or self._compatible_exact(a, b) \
                or self._compatible_exact(b, a):
            return merged if merged != a else \
                ("float" if {a, b} == {"int", "float"} else a)
        if a in self.structs and b in self.structs:
            if b in self.embeds_of(a):
                return b
            if a in self.embeds_of(b):
                return a
            for emb in self.embeds_of(a):
                if emb in self.embeds_of(b):
                    return emb
            for iname in self.ifaces:
                if self.satisfies(a, iname) and self.satisfies(b, iname):
                    return iname
        if a in self.structs and b in self.ifaces \
                and self.satisfies(a, b):
            return b
        if b in self.structs and a in self.ifaces \
                and self.satisfies(b, a):
            return a
        if self.is_result(a) and self.is_result(b):
            inner = self._common_type(self.elem_of(a), self.elem_of(b))
            return self.restype_of(inner)
        if (self.is_array(a) and self.is_array(b)) or \
                (self.is_map(a) and self.is_map(b) and a[0] == b[0]):
            inner = self._common_type(self.elem_of(a), self.elem_of(b))
            if inner != "unknown":
                return (self.arrtype_of(inner) if self.is_array(a)
                        else self.maptype_of(inner, a[0]))
        return "unknown"

    def satisfies(self, struct_name, iface_name) -> bool:
        return struct_name in self.structs and iface_name in self.ifaces \
            and not self.iface_problems(struct_name, iface_name)

    def warn(self, code, message, node, hint=""):
        self.warnings.append({"code": code, "message": message,
                              "line": getattr(node, "line", 0),
                              "col": getattr(node, "col", 0), "hint": hint})

    def error(self, msg, node, hint=""):
        raise KshanaError(msg, getattr(node, "line", 0), getattr(node, "col", 0),
                          self.filename, hint=hint)

    def _did_you_mean(self, name, scope) -> str:
        candidates = list(scope) + list(self.global_types) + \
            list(self.functions) + list(BUILTINS)
        close = difflib.get_close_matches(name, candidates, n=1, cutoff=0.7)
        return close[0] if close else ""

    # v8.55 agent-error ergonomics: other-language names an agent
    # reaches for first get the canonical KSHANA form, not "define it".
    _ALIAS_FN = {'print': 'Print is !expr, no function needed: !x or !"a",x.', 'println': 'Print is !expr, no function needed: !x or !"a",x.', 'prnt': 'Print is !expr, no function needed: !x or !"a",x.', 'echo': 'Print is !expr, no function needed: !x or !"a",x.', 'log': 'Print is !expr, no function needed: !x or !"a",x.', 'str': 'Convert to string with ts(x).', 'string': 'Convert to string with ts(x).', 'tostring': 'Convert to string with ts(x).', 'int': 'Convert/parse to int with ti(x) (ti("42")=42).', 'integer': 'Convert/parse to int with ti(x) (ti("42")=42).', 'parseint': 'Convert/parse to int with ti(x) (ti("42")=42).', 'float': 'Convert/parse to float with tf(x).', 'double': 'Convert/parse to float with tf(x).', 'parsefloat': 'Convert/parse to float with tf(x).', 'input': 'Read stdin with rd() (line), rdi() (int) or rdf() (float).', 'readline': 'Read stdin with rd() (line), rdi() (int) or rdf() (float).', 'prompt': 'Read stdin with rd() (line), rdi() (int) or rdf() (float).', 'upper': 'Uppercase is up(s); lowercase is lo(s).', 'toupper': 'Uppercase is up(s); lowercase is lo(s).', 'lower': 'Lowercase is lo(s); uppercase is up(s).', 'tolower': 'Lowercase is lo(s); uppercase is up(s).', 'strip': 'Trim whitespace with tr(s).', 'trim': 'Trim whitespace with tr(s).', 'split': 'Split is sp(s,sep):as.', 'join': 'Join is jn(a,sep):s.', 'replace': 'Replace is rep(s,old,new).', 'contains': 'Contains is has(s,sub); array index is idx(a,v).', 'includes': 'Contains is has(s,sub); array index is idx(a,v).', 'startswith': 'Starts-with is pre(s,prefix); ends-with is suf(s,suffix).', 'endswith': 'Ends-with is suf(s,suffix); starts-with is pre(s,prefix).', 'keys': 'Map keys are mkeys(m); values via @k:m{!m[k]}.', 'range': 'Ranges are loops: @i:1..10{...} (inclusive), not a function.', 'type': 'Types are static (i/f/s/b/ai/mi/%Struct); there is no runtime type(). Annotate x:i:=... if needed.', 'typeof': 'Types are static (i/f/s/b/ai/mi/%Struct); there is no runtime type(). Annotate x:i:=... if needed.', 'exit': 'Exit the process with ^^code at statement level.', 'quit': 'Exit the process with ^^code at statement level.', 'throw': 'Throw with thr(msg); catch with ??{...}:{...} and ex().', 'raise': 'Throw with thr(msg); catch with ??{...}:{...} and ex().', 'list': 'Array literal is [1,2,3] (type ai); empty needs a:ai:=[] .', 'array': 'Array literal is [1,2,3] (type ai); empty needs a:ai:=[] .', 'dict': 'Map literal is {"k":1} (type mi); empty needs m:mi:={} .', 'map': 'Map literal is {"k":1} (type mi); empty needs m:mi:={} .', 'object': 'Map literal is {"k":1} (type mi); empty needs m:mi:={} .', 'open': 'Read a file with fr(path):s (fe() gives the error); write with fw(path,s).', 'readfile': 'Read a file with fr(path):s (fe() gives the error); write with fw(path,s).', 'writefile': 'Write a file with fw(path,s):b; append with fa(path,s).', 'sleep': 'Sleep is slp(ms).', 'delay': 'Sleep is slp(ms).', 'random': 'Random is rnd():f in [0,1) or rndi(lo,hi):i; seed(n) for determinism.', 'rand': 'Random is rnd():f in [0,1) or rndi(lo,hi):i; seed(n) for determinism.', 'filter': 'Filter is flt(a,f) with a $function name; map(a,f) and red(a,f,init) also exist.', 'reduce': 'Fold is red(a,f,init) with a $function name.', 'fold': 'Fold is red(a,f,init) with a $function name.', 'zip': 'Iterate by index: @i:0..|a|-1{!i,a[i]}.', 'enumerate': 'Iterate by index: @i:0..|a|-1{!i,a[i]}.', 'format': 'Format by concatenation: "x="+ts(x); kfmt stdlib has kfmtpad/kfmtnum.', 'sprintf': 'Format by concatenation: "x="+ts(x); kfmt stdlib has kfmtpad/kfmtnum.', 'len': 'Length is |x| (len(x) also works).', 'length': 'Length is |x| (len(x) also works).', 'size': 'Length is |x| (len(x) also works).', 'count': 'Length is |x| (len(x) also works).', 'append': 'Push is a<<v as a statement (push(a,v) also works).', 'push': 'Push is a<<v as a statement (push(a,v) also works).', 'add': 'Push is a<<v as a statement (push(a,v) also works).', 'charat': 'String index is s[i] (byte) or uat(s,i) (codepoint).', 'substring': 'Slice is s[lo:hi] / a[lo:hi].', 'substr': 'Slice is s[lo:hi] / a[lo:hi].', 'slice': 'Slice is s[lo:hi] / a[lo:hi].', 'indexof': 'Index search is idx(a,v) for arrays, has(s,sub) for strings.', 'find': 'Index search is idx(a,v) for arrays, has(s,sub) for strings.', 'get': 'Map get with default is mget(m,k,default); m[k] errors R104 if missing.'}
    _ALIAS_VAR = {'null': 'There is no null: use a default value (0/""/false), a bool flag, or Result ri/rs with ok(v)/bad(msg).', 'None': 'There is no null: use a default value (0/""/false), a bool flag, or Result ri/rs with ok(v)/bad(msg).', 'nil': 'There is no null: use a default value (0/""/false), a bool flag, or Result ri/rs with ok(v)/bad(msg).', 'undefined': 'There is no null: use a default value (0/""/false), a bool flag, or Result ri/rs with ok(v)/bad(msg).', 'NaN': 'There is no null: use a default value (0/""/false), a bool flag, or Result ri/rs with ok(v)/bad(msg).', 'nan': 'There is no null: use a default value (0/""/false), a bool flag, or Result ri/rs with ok(v)/bad(msg).', 'True': 'Boolean literals are true/false (lowercase).', 'TRUE': 'Boolean literals are true/false (lowercase).', 'False': 'Boolean literals are true/false (lowercase).', 'FALSE': 'Boolean literals are true/false (lowercase).', 'self': 'self only exists inside a $Type.method(){...} body; elsewhere use the variable name.', 'this': 'self only exists inside a $Type.method(){...} body; elsewhere use the variable name.', 'undefined': 'There is no undefined: define it first with name:=value.'}
    _METHOD_ALIAS = {'append': 'Push is a<<v as a statement, not a method.', 'push': 'Push is a<<v as a statement, not a method.', 'add': 'Push is a<<v as a statement, not a method.', 'length': 'Length is |a|, not a method/field.', 'size': 'Length is |a|, not a method/field.', 'count': 'Length is |a|, not a method/field.', 'len': 'Length is |a|, not a method/field.', 'pop': 'Pop is pop(a), a builtin function.', 'sort': 'Sort in place with sort(a); sorted(a) returns a copy.', 'reverse': 'Reverse with rev(a).', 'map': 'Map is map(a,f) with a $function name, not a method.', 'filter': 'Filter is flt(a,f) with a $function name.', 'join': 'Join is jn(a,sep).', 'split': 'Split is sp(s,sep).', 'upper': 'Uppercase is up(s).', 'toupper': 'Uppercase is up(s).', 'lower': 'Lowercase is lo(s).', 'tolower': 'Lowercase is lo(s).', 'trim': 'Trim is tr(s).', 'strip': 'Trim is tr(s).', 'replace': 'Replace is rep(s,old,new).', 'contains': 'Contains is has(s,sub); array membership is idx(a,v)>=0.', 'includes': 'Contains is has(s,sub); array membership is idx(a,v)>=0.', 'startswith': 'Starts-with is pre(s,prefix).', 'endswith': 'Ends-with is suf(s,suffix).', 'keys': 'Map keys are mkeys(m).', 'tostring': 'Convert with ts(x).', 'toString': 'Convert with ts(x).', 'charat': 'String index is s[i] or uat(s,i).', 'slice': 'Slice is s[lo:hi] / a[lo:hi].', 'substring': 'Slice is s[lo:hi] / a[lo:hi].', 'substr': 'Slice is s[lo:hi] / a[lo:hi].', 'indexof': 'Index search is idx(a,v).', 'concat': 'Concatenate with a+b (arrays) or s+t (strings).', 'get': 'Map get with default is mget(m,k,default).', 'clear': 'Delete a map key with mdel(m,k); arrays are rebuilt by slicing a[lo:hi].', 'remove': 'Delete a map key with mdel(m,k); arrays are rebuilt by slicing a[lo:hi].', 'delete': 'Delete a map key with mdel(m,k); arrays are rebuilt by slicing a[lo:hi].'}

    def _suggest(self, name, candidates) -> str:
        close = difflib.get_close_matches(name, candidates, n=1, cutoff=0.7)
        if close:
            return close[0]
        for c in candidates:  # dist->dist2, xx->x (prefix either way)
            if c and (name.startswith(c) or c.startswith(name)):
                return c
        return ""

    def _fn_hint(self, name, scope) -> str:
        if name in self._ALIAS_FN:
            return self._ALIAS_FN[name]
        sug = self._did_you_mean(name, scope)
        return f"Did you mean '{sug}'?" if sug else ""

    def _var_hint(self, name, scope) -> str:
        if name in self._ALIAS_VAR:
            return self._ALIAS_VAR[name]
        sug = self._did_you_mean(name, scope)
        return f"Did you mean '{sug}'?" if sug else ""

    def _field_hint(self, bt, fname, fnames) -> str:
        sug = self._suggest(fname, fnames)
        head = f"Did you mean '{sug}'? " if sug else ""
        return head + f"Fields of {bt}: {', '.join(fnames)}."

    def _methods_of(self, bt) -> list:
        out = []
        for owner in [bt] + self.embeds_of(bt):
            for key in self.functions:
                if key.startswith(owner + "."):
                    m = key[len(owner) + 1:]
                    if m not in out:
                        out.append(m)
        return out

    def _method_hint(self, bt, mname) -> str:
        methods = self._methods_of(bt)
        if not methods:
            return (f"{bt} has no methods yet; define "
                    f"${bt}.{mname}(... ){{...}} first.").replace("(... )", "(...)")
        sug = self._suggest(mname, methods)
        head = f"Did you mean '{sug}'? " if sug else ""
        return (head + f"Methods of {bt}: {', '.join(methods)}. "
                f"Define ${bt}.{mname}(... ){{...}} if it is new.").replace("(... )", "(...)")

    def _nonstruct_method_hint(self, bt, mname) -> str:
        if mname in self._METHOD_ALIAS:
            return self._METHOD_ALIAS[mname]
        return (f"Methods only exist on %structs; {bt} operations are "
                f"builtins f(x) (length |x|, push a<<v).")

    def _nonstruct_field_hint(self, bt, fname) -> str:
        if fname in self._METHOD_ALIAS:
            return self._METHOD_ALIAS[fname]
        return ("Fields only exist on %structs; length is |x|, "
                "index is x[i].")

    # scope collection ------------------------------------------------------
    def collect(self):
        # Interfaces first (%%Name), then structs (%Name[:Iface,...]).
        for stmt in self.program.body:
            if isinstance(stmt, StructDef) and stmt.name.startswith("%"):
                name = stmt.name[1:]
                if name in self.ifaces or name in self.structs:
                    self.error(f"interface '{name}' do baar define hua hai", stmt)
                if name in BUILTINS or name in CONSTANTS:
                    self.error(f"'{name}' reserved naam hai", stmt)
                self.ifaces[name] = {"methods": [], "node": stmt,
                                     "embeds": [f[1:] for f, _ in stmt.fields
                                                if f.startswith("+")]}
        for name, info in self.ifaces.items():
            methods, seen = [], set()
            def add_methods(iname, stack):
                if iname in stack:
                    self.error(f"interface cycle hai: "
                               f"{' -> '.join(stack + [iname])} (struct)",
                               info["node"])
                if iname not in self.ifaces:
                    self.error(f"interface '{iname}' define nahi hai (struct)",
                               info["node"])
                for fname, sig in self.ifaces[iname]["node"].fields:
                    if fname.startswith("+"):
                        add_methods(fname[1:], stack + [iname])
                        continue
                    pstr, _, ret = sig.partition(">")
                    ptypes = pstr.split(",") if pstr else []
                    if fname in seen:
                        old = [m for m in methods if m[0] == fname][0]
                        if old[1] != ptypes or old[2] != ret:
                            self.error(f"interface '{name}' mein method "
                                       f"'{fname}' ke do alag signature hain "
                                       f"(struct)", info["node"])
                        continue
                    seen.add(fname)
                    methods.append((fname, ptypes, ret))
            add_methods(name, [])
            info["methods"] = methods
            for mname, ptypes, ret in methods:
                for t in ptypes + [ret]:
                    if t not in TYPE_NAMES and not self.is_composite(t) \
                            and not self.is_result(t) \
                            and t not in self.structs and t not in self.ifaces:
                        # structs not collected yet: Capital = checked later
                        if not t[:1].isupper():
                            self.error(f"interface '{name}' ke method "
                                       f"'{mname}' ka type '{t}' define nahi "
                                       f"hai (struct)", info["node"])
                if "void" in ptypes:
                    self.error(f"interface '{name}' ke method '{mname}' ka "
                               f"parameter void nahi ho sakta", info["node"])
        for stmt in self.program.body:
            if isinstance(stmt, StructDef) and not stmt.name.startswith("%"):
                name, _, impl = stmt.name.partition(":")
                if name in self.structs or name in self.ifaces:
                    self.error(f"struct '{name}' do baar define hua hai", stmt)
                if name in BUILTINS or name in CONSTANTS:
                    self.error(f"'{name}' reserved naam hai", stmt)
                self.structs[name] = stmt
                self.implements[name] = impl.split(",") if impl else []
                self.embeds[name] = [f[1:] for f, _ in stmt.fields
                                     if f.startswith("+")]
        for name, impls in self.implements.items():
            for iname in impls:
                if iname not in self.ifaces:
                    self.error(f"struct '{name}' ka interface '{iname}' "
                               f"define nahi hai (struct)",
                               self.structs[name],
                               hint=f"Define it first: %%{iname}{{...}}")
        # Interface method types that named structs: verify now.
        for name, info in self.ifaces.items():
            for mname, ptypes, ret in info["methods"]:
                for t in ptypes + [ret]:
                    base = t
                    while base[:1] in ("a", "m", "r") and len(base) >= 2 \
                            and not base[:1].isupper():
                        base = base[1:]
                        if base in ("i", "f", "s", "b"):
                            break
                    if base[:1].isupper() and base not in self.structs \
                            and base not in self.ifaces:
                        self.error(f"interface '{name}' ke method '{mname}' "
                                   f"ka type '{t}' define nahi hai (struct)",
                                   info["node"])
        # Flatten embedded fields (composition): Dog{+Animal,breed}
        # has fields name,legs,breed in that order.
        def flatten(name, stack):
            if name in self.struct_fields:
                return self.struct_fields[name]
            if name in stack:
                self.error(f"struct cycle hai: "
                           f"{' -> '.join(stack + [name])} (struct)",
                           self.structs[name])
            stmt = self.structs[name]
            out = []
            for fname, ftype in stmt.fields:
                if fname.startswith("+"):
                    emb = fname[1:]
                    if emb not in self.structs:
                        self.error(f"struct '{name}' ka embedded '{emb}' "
                                   f"define nahi hai (struct)", stmt,
                                   hint=f"Define it first: %{emb}{{...}}")
                    out.extend(flatten(emb, stack + [name]))
                else:
                    out.append((fname, ftype))
            fnames = [f for f, _ in out]
            if len(set(fnames)) != len(fnames):
                dup = [f for f in fnames if fnames.count(f) > 1][0]
                self.error(f"struct '{name}' mein duplicate field "
                           f"'{dup}' hai (embedded field se takra raha hai)",
                           stmt)
            self.struct_fields[name] = out
            return out
        for name in self.structs:
            flatten(name, [])
        for name, stmt in self.structs.items():
            for fname, ftype in self.struct_fields[name]:
                if ftype not in TYPE_NAMES and not self.is_composite(ftype) \
                        and not self.is_result(ftype) \
                        and ftype not in self.structs \
                        and ftype not in self.ifaces:
                    self.error(f"struct '{name}' ke field '{fname}' ka type "
                               f"'{ftype}' define nahi hai (struct)", stmt)
                if ftype == "void":
                    self.error(f"struct field '{fname}' void nahi ho sakta", stmt)
        # Reject by-value struct cycles (impossible in C). Result/iface/
        # array/map fields are pointers/fixed-size, so they break cycles.
        def visit(name, stack):
            if name in stack:
                self.error(f"struct cycle hai: {' -> '.join(stack + [name])} (struct)",
                           self.structs[name])
            for _, ftype in self.struct_fields[name]:
                if ftype in self.structs:
                    visit(ftype, stack + [name])
        for name in self.structs:
            visit(name, [])
        for stmt in self.program.body:
            if isinstance(stmt, FuncDef):
                if stmt.name in BUILTINS or stmt.name in CONSTANTS \
                        or stmt.name in self.structs \
                        or stmt.name in self.ifaces:
                    self.error(f"'{stmt.name}' reserved naam hai (built-in function)", stmt)
                if stmt.name in self.functions:
                    self.error(f"function '{stmt.name}' do baar define hua hai", stmt)
                if "." in stmt.name and stmt.name.split(".")[0] not in self.structs:
                    owner = stmt.name.split(".")[0]
                    if owner in self.ifaces:
                        self.error(f"method '{stmt.name}' interface par define "
                                   f"nahi hota; concrete struct par define "
                                   f"karo (struct)", stmt)
                    self.error(f"method '{stmt.name}' ka struct "
                               f"'{owner}' define nahi hai (struct)", stmt)
                self.functions[stmt.name] = stmt
                stmt.param_types = [ann or "unknown" for _, ann in stmt.params]
                stmt.return_type = stmt.return_annotation or "unknown"
                names = [p for p, _ in stmt.params]
                if len(set(names)) != len(names):
                    self.error(f"function '{stmt.name}' mein duplicate parameter hai", stmt)
        for stmt in self.program.body:
            if not isinstance(stmt, FuncDef):
                self._collect_vars([stmt], self.main_types)
        self.global_types = dict(self.main_types)
        for stmt in self.program.body:
            if isinstance(stmt, FuncDef):
                stmt.global_names = set()
                def find_globals(body):
                    for st in body:
                        if isinstance(st, GlobalDecl):
                            stmt.global_names.update(st.names)
                        for attr in ("then_body", "else_body", "body", "default_body", "handler"):
                            if hasattr(st, attr):
                                find_globals(getattr(st, attr))
                        if isinstance(st, Match):
                            for _, b in st.cases:
                                find_globals(b)
                find_globals(stmt.body)
                for gname in stmt.global_names:
                    if gname in [p for p, _ in stmt.params]:
                        self.error(f"*global '{gname}' parameter bhi hai", stmt)
                    if gname not in self.main_types:
                        self.error(f"*global '{gname}' top level par define nahi hai", stmt)
                scope = {p: (ann or "unknown") for p, ann in stmt.params}
                self._collect_vars(stmt.body, scope, stmt.global_names)
                self.local_types[id(stmt)] = scope

    def _collect_vars(self, body, scope, skip=frozenset()):
        for stmt in body:
            if isinstance(stmt, Assign):
                if stmt.name in skip:
                    continue
                if stmt.name in scope and stmt.annotation:
                    pass
                scope[stmt.name] = unify(scope.get(stmt.name, "unknown"),
                                         stmt.annotation or "unknown")
            elif isinstance(stmt, ForRange):
                scope.setdefault(stmt.var, "int") if stmt.var not in skip else None
                self._collect_vars(stmt.body, scope, skip)
            elif isinstance(stmt, ForEach):
                scope.setdefault(stmt.var, "unknown") if stmt.var not in skip else None
                self._collect_vars(stmt.body, scope, skip)
            elif isinstance(stmt, If):
                self._collect_vars(stmt.then_body, scope, skip)
                self._collect_vars(stmt.else_body, scope, skip)
            elif isinstance(stmt, While):
                self._collect_vars(stmt.body, scope, skip)
            elif isinstance(stmt, Try):
                self._collect_vars(stmt.body, scope, skip)
                self._collect_vars(stmt.handler, scope, skip)
            elif isinstance(stmt, Match):
                for _, body in stmt.cases:
                    self._collect_vars(body, scope, skip)
                self._collect_vars(stmt.default_body, scope, skip)

    # inference -------------------------------------------------------------
    def infer(self):
        for _ in range(30):
            changed = self._infer_once()
            if not changed:
                break
        # Defaults: anything still unknown is an int (documented in SPEC).
        for scope in [self.main_types, self.global_types, *self.local_types.values()]:
            for k, v in scope.items():
                if v == "unknown":
                    scope[k] = "int"
        for fn in self.functions.values():
            fn.param_types = ["int" if t == "unknown" else t for t in fn.param_types]
            if fn.return_type == "unknown":
                fn.return_type = "void" if not self._has_value_return(fn) else "int"
            scope = self.local_types[id(fn)]
            for (pname, _), ptype in zip(fn.params, fn.param_types):
                scope[pname] = ptype

    def _has_value_return(self, fn) -> bool:
        found = []
        def walk(body):
            for s in body:
                if isinstance(s, Return) and s.value is not None:
                    found.append(s)
                for attr in ("then_body", "else_body", "body"):
                    if hasattr(s, attr):
                        walk(getattr(s, attr))
        walk(fn.body)
        return bool(found)

    def _infer_once(self) -> bool:
        changed = False
        def upd(scope, name, new_type):
            nonlocal changed
            if new_type == "unknown":
                return
            merged = unify(scope.get(name, "unknown"), new_type)
            if scope.get(name) != merged:
                scope[name] = merged
                changed = True
        for stmt in self.program.body:
            if isinstance(stmt, FuncDef):
                scope = self.local_types[id(stmt)]
                changed |= self._infer_body(stmt.body, scope, stmt, upd, stmt.global_names)
            else:
                changed |= self._infer_body([stmt], self.main_types, None, upd)
        self.global_types = {k: unify(self.global_types.get(k, "unknown"), v)
                             for k, v in self.main_types.items()}
        return changed

    def _infer_body(self, body, scope, fn, upd, skip=frozenset()) -> bool:
        changed = False
        for stmt in body:
            if isinstance(stmt, Assign) and stmt.name not in skip:
                t = self.type_of(stmt.value, scope)
                if stmt.op != "=":
                    t = self._binop_type(stmt.op[0], scope.get(stmt.name, "unknown"), t)
                before = scope.get(stmt.name)
                upd(scope, stmt.name, stmt.annotation or t)
                changed |= scope.get(stmt.name) != before
            elif isinstance(stmt, Return) and fn is not None and stmt.value is not None:
                t = self.type_of(stmt.value, scope)
                merged = unify(fn.return_type, t)
                if merged != fn.return_type:
                    fn.return_type, changed = merged, True
            elif isinstance(stmt, ForRange):
                upd(scope, stmt.var, "int")
                changed |= self._infer_body(stmt.body, scope, fn, upd, skip)
            elif isinstance(stmt, ForEach):
                it = self.type_of(stmt.iterable, scope)
                if self.is_array(it):
                    elem = self.elem_of(it)
                elif self.is_map(it):
                    elem = self.key_type(it)   # map iteration yields keys
                elif it == "string":
                    elem = "string"
                else:
                    elem = "unknown"
                upd(scope, stmt.var, elem)
                changed |= self._infer_body(stmt.body, scope, fn, upd, skip)
            elif isinstance(stmt, PushStmt) and isinstance(stmt.base, Name) \
                    and stmt.base.id not in skip:
                et = self.type_of(stmt.value, scope)
                at = self.arrtype_of(et)
                if at != "unknown":
                    upd(scope, stmt.base.id, at)
            elif isinstance(stmt, IndexAssign):
                pass  # element type comes from the array itself
            elif isinstance(stmt, If):
                changed |= self._infer_body(stmt.then_body, scope, fn, upd, skip)
                changed |= self._infer_body(stmt.else_body, scope, fn, upd, skip)
            elif isinstance(stmt, While):
                changed |= self._infer_body(stmt.body, scope, fn, upd, skip)
            elif isinstance(stmt, Try):
                changed |= self._infer_body(stmt.body, scope, fn, upd, skip)
                changed |= self._infer_body(stmt.handler, scope, fn, upd, skip)
            elif isinstance(stmt, Match):
                for _, body in stmt.cases:
                    changed |= self._infer_body(body, scope, fn, upd, skip)
                changed |= self._infer_body(stmt.default_body, scope, fn, upd, skip)
            # Call sites anywhere can pin down parameter types.
            for call in self._calls_in(stmt):
                target = self.functions.get(call.func)
                if target is None and call.func.startswith(".") and call.args:
                    bt0 = self.type_of(call.args[0], scope)
                    if self.is_result(bt0) and call.func in (".map", ".then") \
                            and len(call.args) == 2 \
                            and isinstance(call.args[1], Name):
                        # r.map(f): f ka parameter Result payload se pin karo
                        ffn = self.functions.get(call.args[1].id)
                        if ffn is not None and len(ffn.params) == 1 \
                                and not ffn.params[0][1]:
                            merged = unify(ffn.param_types[0],
                                           self.elem_of(bt0))
                            if merged != ffn.param_types[0]:
                                ffn.param_types[0] = merged
                                changed = True
                    elif bt0 in self.structs:
                        try:
                            _, target = self.resolve_method(bt0, call.func[1:])
                        except KshanaError:
                            target = None
                if target:
                    for i, arg in enumerate(call.args[:len(target.params)]):
                        if target.params[i][1]:
                            continue
                        t = self.type_of(arg, scope)
                        merged = unify(target.param_types[i], t)
                        if merged != target.param_types[i]:
                            target.param_types[i], changed = merged, True
        return changed

    def _calls_in(self, node):
        out = []
        def walk(n):
            if isinstance(n, Call):
                out.append(n)
            for v in vars(n).values() if hasattr(n, "__dict__") else []:
                if isinstance(v, Node):
                    walk(v)
                elif isinstance(v, list):
                    for item in v:
                        if isinstance(item, Node):
                            walk(item)
        walk(node)
        return out

    def _binop_type(self, op, lt, rt):
        if op == "**":
            return "float"
        if op in ("&&", "||", "==", "!=", "<", "<=", ">", ">="):
            return "bool"
        if self.is_composite(lt) or self.is_composite(rt):
            if op == "+" and self.is_composite(lt) and lt[:1] == rt[:1]:
                return unify(lt, rt)
            return "unknown"
        if self.is_result(lt) or self.is_result(rt) or self.is_iface(lt) \
                or self.is_iface(rt):
            return "unknown"
        if lt == "string" or rt == "string":
            return "string" if op == "+" else "unknown"
        if lt == "float" or rt == "float":
            return "float"
        if lt == "unknown" and rt == "unknown":
            return "unknown"
        return "int"

    def type_of(self, expr, scope) -> str:
        if isinstance(expr, Literal):
            return expr.type_name
        if isinstance(expr, Name):
            if expr.id in scope:
                return scope[expr.id]
            if expr.id in CONSTANTS and expr.id not in self.global_types:
                return "float"
            return self.global_types.get(expr.id, "unknown")
        if isinstance(expr, StructLit):
            return expr.name if expr.name in self.structs else "unknown"
        if isinstance(expr, Field):
            bt = self.type_of(expr.base, scope)
            if self.is_result(bt):
                if expr.field_name == "ok":
                    return "bool"
                if expr.field_name == "val":
                    return self.elem_of(bt)
                if expr.field_name == "err":
                    return "string"
                return "unknown"
            if bt in self.structs:
                if expr.field_name in self.embeds_of(bt):
                    return expr.field_name
                for fname, ftype in self.struct_fields[bt]:
                    if fname == expr.field_name:
                        return ftype
            return "unknown"
        if isinstance(expr, UnaryOp):
            return "bool" if expr.op == "!" else self.type_of(expr.operand, scope)
        if isinstance(expr, BinOp):
            return self._binop_type(expr.op, self.type_of(expr.left, scope),
                                    self.type_of(expr.right, scope))
        if isinstance(expr, Call):
            if expr.func in BUILTINS:
                return self._builtin_type(expr, scope)
            fn = self.functions.get(expr.func)
            if fn is None and expr.func.startswith(".") and expr.args:
                bt = self.type_of(expr.args[0], scope)
                mname = expr.func[1:]
                if self.is_result(bt):
                    elem = self.elem_of(bt)
                    if mname == "orelse":
                        return elem
                    if mname == "must":
                        return elem
                    if mname in ("map", "then") and len(expr.args) == 2 \
                            and isinstance(expr.args[1], Name):
                        ffn = self.functions.get(expr.args[1].id)
                        if ffn is None:
                            return "unknown"
                        if mname == "then":
                            return ffn.return_type
                        return self.restype_of(ffn.return_type)
                    return "unknown"
                if self.is_iface(bt):
                    for mn, _pt, ret in self.ifaces[bt]["methods"]:
                        if mn == mname:
                            return ret
                    return "unknown"
                if bt in self.structs:
                    try:
                        _, fn = self.resolve_method(bt, mname)
                    except KshanaError:
                        fn = None
            return fn.return_type if fn else "unknown"
        if isinstance(expr, ArrayLit):
            if not expr.elements:
                return "unknown"
            elem = "unknown"
            for e in expr.elements:
                elem = self._common_type(elem, self.type_of(e, scope))
            return self.arrtype_of(elem)
        if isinstance(expr, MapLit):
            if not expr.values:
                return "unknown"
            val = "unknown"
            for e in expr.values:
                val = self._common_type(val, self.type_of(e, scope))
            kt = self.type_of(expr.keys[0], scope) if expr.keys else "string"
            return self.maptype_of(val, "n" if kt in ("int", "bool") else "m")
        if isinstance(expr, Index):
            bt = self.type_of(expr.base, scope)
            if self.is_composite(bt):
                return self.elem_of(bt)
            return "string" if bt == "string" else "unknown"
        if isinstance(expr, Slice):
            return self.type_of(expr.base, scope)
        if isinstance(expr, Length):
            return "int"
        return "unknown"

    def _builtin_type(self, expr, scope) -> str:
        name, args = expr.func, expr.args
        arg_t = [self.type_of(a, scope) for a in args]
        if name == "abs":
            return arg_t[0] if arg_t and arg_t[0] in ("int", "float") else "unknown"
        if name in ("min", "max"):
            if "float" in arg_t:
                return "float"
            return "int" if arg_t else "unknown"
        if name in ("sqrt", "pow", "floor", "ceil", "rdf", "sin", "cos", "tan",
                    "asin", "acos", "atan", "atan2", "log", "log10", "exp",
                    "sinh", "cosh", "tanh", "hypot"):
            return "float"
        if name in ("sort", "rev", "push", "err", "seed", "slp", "thr", "out",
                    "lock", "unlock", "chsend", "chclose", "chsends"):
            return "void"
        if name in ("sorted", "sortcmp"):
            return arg_t[0] if arg_t else "unknown"
        if name == "jparse":
            return "int"
        if name == "jgeth":
            return "string"
        if name == "jfree":
            return "bool"
        if name == "mget":
            return self.elem_of(arg_t[0]) if arg_t else "unknown"
        if name == "mkeys":
            return "ai" if arg_t and self.is_imap(arg_t[0]) else "as"
        if name == "tcprecvb":
            return "ai"
        if name == "chrecvt":
            return "ai"
        if name == "chrecvts":
            return "as"
        if name == "fut":
            return "ui"
        if name == "futs":
            return "us"
        if name == "awaitts":
            return "as"
        if name == "futsall":
            return "as"
        if name in ("sqlquery", "sqlqueryp"):
            return "as"
        if name == "awaitt":
            return "ai"
        if name == "futall":
            return "ai"
        if name == "sum":
            return "float" if arg_t and arg_t[0] == "af" else "int"
        if name == "pop":
            return self.elem_of(arg_t[0]) if arg_t else "unknown"
        if name in ("tcprecvb", "tcprecvbt", "tlsrecvb", "tlsrecvbt", "zdef", "zinf", "zdefl", "zinfl", "csprng", "udprecvb"):
            return "ai"
        if name in ("sp", "args", "jarr", "jkeys", "ls"):
            return "as"
        if name in ("jn", "rd", "ts", "chr", "cwd", "env", "jget", "jesc",
                    "jobj", "hget", "hpost", "today", "date", "rxf", "rxr",
                    "sh", "base", "dir", "ext", "rvs", "cap", "ttl", "apth",
                    "home", "tmpd", "exe", "hhead", "sha256", "md5", "b64e",
                    "b64d", "hex", "unhex", "uuid", "ex", "padl", "padr",
                    "rpt", "hgeth", "hposth", "rln", "rdb", "chrecvs",
                    "tcprecv", "tcprecvt", "tlsrecvt", "tcperr", "uat", "uchr", "uslice", "awaits", "memstat", "tlsget", "sha1", "memcheck",
                    "futsrace", "hreq", "tlsrecv", "tlserr", "sqlerr",
                    "h2get", "h2post", "h2req", "h2ver", "h2last", "tlsalpn",
                    "csprnghex", "csprngb64", "udperr"):
            return "string"
        if name in ("rdi", "ti", "len", "ord", "sys", "pid", "hcode", "now",
                    "rndi", "shc", "cnt", "fsz", "fmtm", "sgn", "join",
                    "nproc", "spn", "lnew", "chnew", "chrecv", "chnews",
                    "tcplisten", "tcpaccept", "tcpacceptt", "tcpconnect",
                    "tcpsend", "tcpsendb", "tcpport", "ulen", "ucode", "await",
                    "futrace", "tlslisten", "tlsaccept", "tlsacceptt",
                    "tlsconnect", "tlsconnectv", "tlsconnecti", "tlslistenh2",
                    "tlsconnecth2", "tlsconnecth2i", "tlssend", "tlssendb", "tlsport",
                    "tlsstart", "tlsstarti",
                    "sqlopen", "memmark", "memreset", "udpconnect", "udpbind",
                    "udpsendb", "udpsendto"):
            return "int"
        if name in ("tf", "jnum", "clock", "rnd"):
            return "float"
        if name in ("eof", "fw", "fa", "fx", "has", "pre", "suf", "alp", "dig",
                    "aln", "spc", "js", "rxm", "mkd", "rm", "cp", "mv", "isd",
                    "tty", "mhas", "mdel", "ltry", "chsendt", "chsendts",
                    "hush", "tcpclose", "uvalid", "futdone", "assert", "assertm",
                    "tlsclose", "sqlexec", "sqlexecp", "sqlclose", "tlsset", "udpclose"):
            return "bool"
        if name in ("fr", "fe", "up", "lo", "tr", "rep"):
            return "string"
        if name == "flt":
            return arg_t[0] if arg_t and self.is_array(arg_t[0]) else "unknown"
        if name == "map":
            fn = self.functions.get(args[-1].id) if args and isinstance(args[-1], Name) else None
            if fn is None:
                return "unknown"
            return self.arrtype_of(fn.return_type)
        if name == "red":
            return arg_t[1] if len(arg_t) > 1 else "unknown"
        if name == "idx":
            return "int"
        if name == "clamp":
            return "float" if "float" in arg_t else "int"
        if name == "ok":
            return self.restype_of(arg_t[0]) if arg_t else "unknown"
        if name == "bad":
            return "unknown"   # payload type expected context se aata hai
        if name == "trace":
            return "string"
        return "unknown"

    # checking --------------------------------------------------------------
    def check(self):
        # Implements-clause: method set compile time par verify karo.
        for name, impls in self.implements.items():
            for iname in impls:
                problems = self.iface_problems(name, iname)
                if problems:
                    self.error(f"struct '{name}' interface '{iname}' ko "
                               f"satisfy nahi karta: "
                               f"{'; '.join(problems)} (struct)",
                               self.structs[name],
                               hint="Method signatures annotate karo: "
                                    f"${name}.method(args):ret{{...}}")
        for stmt in self.program.body:
            try:
                if isinstance(stmt, FuncDef):
                    self._check_body(stmt.body, self.local_types[id(stmt)], stmt, loop_depth=0)
                else:
                    self._check_body([stmt], self.main_types, None, loop_depth=0)
            except KshanaError as exc:
                self._collect_error(exc)
        if self.errors:
            raise KshanaMultiError(self.errors)
        self.compute_warnings()

    def _collect_error(self, exc):
        # v8.55: suppress cascade errors about the "unknown" type that
        # an earlier error already caused (fix the first, they vanish).
        if self.errors and (" unknown " in exc.message
                            or exc.message.startswith("unknown ")):
            return
        key = (exc.line, exc.col, exc.message)
        if len(self.errors) < 20 and key not in {
                (e.line, e.col, e.message) for e in self.errors}:
            self.errors.append(exc)

    def _compatible(self, target, source):
        if target == source or (target == "float" and source == "int") \
                or (target == "int" and source == "bool") \
                or (target == "bool" and source == "int"):
            return True
        # Dog jahan Animal chahiye (embedding conversion), aur concrete
        # struct jahan interface chahiye (boxing, method set verified).
        if target in self.structs and source in self.structs \
                and target in self.embeds_of(source):
            return True
        if target in self.ifaces and source in self.structs:
            return self.satisfies(source, target)
        return False

    def _compatible_exact(self, target, source):
        """No conversion: higher-order fn params, interface signatures."""
        return target == source or (target == "float" and source == "int") \
            or (target == "int" and source == "bool") \
            or (target == "bool" and source == "int")

    def _compatible_value(self, target, expr, scope):
        """Like _compatible, but a literal may adapt to the expected
        composite type: aaf := [[1]] and m:mf := {"k":1} are fine because
        codegen emits the literal at the expected element type."""
        if isinstance(expr, ArrayLit) and self.is_array(target):
            return all(self._compatible_value(self.elem_of(target), e, scope)
                       for e in expr.elements)
        if isinstance(expr, MapLit) and self.is_map(target):
            kt = self.key_type(target)
            return all(self.type_of(k, scope) == kt
                       or (kt == "int"
                           and self.type_of(k, scope) == "bool")
                       for k in expr.keys) and \
                all(self._compatible_value(self.elem_of(target), e, scope)
                    for e in expr.values)
        if isinstance(expr, Call) and expr.func == "ok" \
                and self.is_result(target) and len(expr.args) == 1:
            return self._compatible_value(self.elem_of(target),
                                          expr.args[0], scope)
        if isinstance(expr, Call) and expr.func == "bad" \
                and self.is_result(target) and len(expr.args) == 1:
            return self.type_of(expr.args[0], scope) == "string"
        return self._compatible(target, self.type_of(expr, scope))

    def _check_body(self, body, scope, fn, loop_depth):
        # v7 multi-error: recover at statement boundaries so one bad
        # statement does not hide errors in the following ones.
        for stmt in body:
            try:
                self._check_stmt(stmt, scope, fn, loop_depth)
            except KshanaError as exc:
                self._collect_error(exc)

    def _check_stmt(self, stmt, scope, fn, loop_depth):
        if True:
            if isinstance(stmt, (StructDef, Import, GlobalDecl)):
                return
            if isinstance(stmt, Match):
                self._check_expr(stmt.subject, scope)
                st = self.type_of(stmt.subject, scope)
                if self.is_composite(st) or self.is_struct(st) or st == "void" \
                        or self.is_result(st) or self.is_iface(st):
                    self.error("match subject sirf int/float/string/bool ho sakta hai (match pattern)", stmt)
                for patterns, body in stmt.cases:
                    for pat in patterns:
                        if not self._compatible(st, pat.type_name) \
                                and not self._compatible(pat.type_name, st):
                            self.error(f"match pattern {pat.type_name} hai, subject {st} hai", pat)
                    self._check_body(body, scope, fn, loop_depth)
                self._check_body(stmt.default_body, scope, fn, loop_depth)
            elif isinstance(stmt, FieldAssign):
                if isinstance(stmt.target, Field) and self.is_result(
                        self.type_of(stmt.target.base, scope)):
                    self.error("Result ke field (.ok/.val/.err) read-only "
                               "hain; naya ok()/bad() banao (struct)", stmt)
                self._check_expr(stmt.target, scope)
                self._check_expr(stmt.value, scope)
                ft = self.type_of(stmt.target, scope)
                vt = self.type_of(stmt.value, scope)
                if stmt.op == "%=" and ft == "float":
                    self.error("'%' sirf int par chalta hai", stmt)
                if stmt.op not in ("=", "+=") and (self.is_struct(ft)
                                                   or self.is_composite(ft)):
                    self.error("struct/array field par augmented assignment nahi chalta (struct)", stmt)
                if stmt.op == "+=" and self.is_composite(ft) \
                        and not self._compatible_value(ft, stmt.value, scope):
                    self.error(f"field {ft} hai, usme {vt} nahi jod sakte (struct)", stmt)
                elif stmt.op != "+=" or not self.is_composite(ft):
                    if not self._compatible_value(ft, stmt.value, scope):
                        self.error(f"field {ft} hai, usme {vt} nahi daal sakte (struct)", stmt)
            elif isinstance(stmt, Assign):
                # v6.9: variables may shadow builtins (mv:=5); call
                # position name(...) still resolves to the builtin.
                t = self.type_of(stmt.value, scope)
                self._check_expr(stmt.value, scope)
                cur = scope.get(stmt.name,
                                self.global_types.get(stmt.name, "unknown"))
                if isinstance(stmt.value, ArrayLit) and not stmt.value.elements \
                        and not stmt.annotation and not self.is_array(cur):
                    self.error("khaali array ka type samajh nahi aaya", stmt)
                if isinstance(stmt.value, MapLit) and not stmt.value.values \
                        and not stmt.annotation and not self.is_map(cur):
                    self.error("khaali array/map ka type samajh nahi aaya "
                               "(m:mi:={} likho)", stmt)
                target = scope.get(stmt.name, self.global_types.get(stmt.name, "int"))
                if isinstance(stmt.value, Call) and stmt.value.func == "bad" \
                        and not self.is_result(target):
                    self.error("bad() ka Result type samajh nahi aaya; "
                               "annotate karo, jaise x:ri:=bad(\"msg\")",
                               stmt)
                if stmt.op == "%=" and (target == "float" or t == "float"):
                    self.error("'%' sirf int par chalta hai", stmt)
                if stmt.op not in ("=", "+=") and self.is_composite(target):
                    self.error(f"'{stmt.name}' {target} hai, us par sirf "
                               f":= ya += (concat/merge) chalta hai", stmt)
                if t == "unknown" and isinstance(stmt.value, (ArrayLit, MapLit)) \
                        and self.is_composite(target):
                    pass
                elif not self._compatible_value(target, stmt.value, scope):
                    self.error(f"'{stmt.name}' {target} hai, usme {t} nahi daal sakte", stmt)
            elif isinstance(stmt, Print):
                for v in stmt.values:
                    _nerr = len(self.errors)
                    self._check_expr(v, scope)
                    if self.type_of(v, scope) == "void":
                        self.error("void function ka result bolo nahi kar sakte", v)
                    if self.type_of(v, scope) == "unknown" and len(self.errors) == _nerr:
                        self.error("khaali array/map ka type samajh nahi aaya", v)
            elif isinstance(stmt, If):
                self._check_cond(stmt.cond, scope)
                self._check_body(stmt.then_body, scope, fn, loop_depth)
                self._check_body(stmt.else_body, scope, fn, loop_depth)
            elif isinstance(stmt, While):
                self._check_cond(stmt.cond, scope)
                self._check_body(stmt.body, scope, fn, loop_depth + 1)
            elif isinstance(stmt, Try):
                self._check_body(stmt.body, scope, fn, loop_depth)
                self._check_body(stmt.handler, scope, fn, loop_depth)
            elif isinstance(stmt, ForRange):
                for e in (stmt.start, stmt.end, stmt.step):
                    if e is not None:
                        self._check_expr(e, scope)
                        if self.type_of(e, scope) not in ("int", "bool"):
                            self.error("dohrao range sirf int hoti hai", e)
                self._check_body(stmt.body, scope, fn, loop_depth + 1)
            elif isinstance(stmt, ForEach):
                self._check_expr(stmt.iterable, scope)
                it = self.type_of(stmt.iterable, scope)
                if not self.is_composite(it) and it != "string":
                    self.error(f"@x:... for-each sirf array/map/string par chalta hai, {it} array nahi hai", stmt)
                self._check_body(stmt.body, scope, fn, loop_depth + 1)
            elif isinstance(stmt, PushStmt):
                self._check_expr(stmt.base, scope)
                self._check_expr(stmt.value, scope)
                bt = self.type_of(stmt.base, scope)
                if not self.is_array(bt):
                    self.error(f"{bt} array nahi hai, usme << push nahi ho sakta", stmt)
                et = self.type_of(stmt.value, scope)
                if not self._compatible_value(self.elem_of(bt),
                                              stmt.value, scope):
                    self.error(f"array {bt} mein {et} nahi daal sakte", stmt)
            elif isinstance(stmt, IndexAssign):
                self._check_expr(stmt.base, scope)
                self._check_expr(stmt.index, scope)
                self._check_expr(stmt.value, scope)
                bt = self.type_of(stmt.base, scope)
                if not self.is_composite(bt):
                    self.error(f"{bt} array/map nahi hai, index assignment nahi ho sakta", stmt)
                it = self.type_of(stmt.index, scope)
                if self.is_map(bt) and it != self.key_type(bt) \
                        and not (self.key_type(bt) == "int" and it == "bool"):
                    self.error(f"map ki key sirf {self.key_type(bt)} hoti hai "
                               f"(m<val>=string key, n<val>=int key), {it} diya",
                               stmt.index)
                if self.is_array(bt) and it not in ("int", "bool"):
                    self.error(f"index sirf int hota hai, {it} diya", stmt.index)
                et = self.type_of(stmt.value, scope)
                if stmt.op == "%=" and self.elem_of(bt) == "float":
                    self.error("'%' sirf int par chalta hai", stmt)
                if stmt.op not in ("=", "+=") and \
                        self.is_composite(self.elem_of(bt)):
                    self.error(f"array {bt} ke element par sirf := ya += "
                               f"chalta hai", stmt)
                if not self._compatible_value(self.elem_of(bt),
                                              stmt.value, scope):
                    self.error(f"array {bt} ke element mein {et} nahi daal sakte", stmt)
            elif isinstance(stmt, Return):
                if fn is None:
                    self.error("'wapas' sirf kaam (function) ke andar hota hai", stmt)
                if stmt.value is not None:
                    self._check_expr(stmt.value, scope)
                    t = self.type_of(stmt.value, scope)
                    if fn.return_type == "void":
                        self.error(f"function '{fn.name}' void hai, value wapas nahi kar sakta", stmt)
                    if not self._compatible_value(fn.return_type,
                                                  stmt.value, scope):
                        self.error(f"function '{fn.name}' {fn.return_type} wapas karta hai, {t} nahi", stmt)
                elif fn.return_type != "void":
                    self.error(f"function '{fn.name}' ko {fn.return_type} value wapas karni hai", stmt)
            elif isinstance(stmt, (Break, Continue)):
                if loop_depth == 0:
                    self.error("'roko'/'jaari' sirf loop ke andar hota hai", stmt)
            elif isinstance(stmt, Exit):
                if stmt.value is not None:
                    self._check_expr(stmt.value, scope)
                    if self.type_of(stmt.value, scope) not in ("int", "bool"):
                        self.error("⇥ exit code sirf int hota hai", stmt)
            elif isinstance(stmt, ExprStmt):
                self._check_expr(stmt.value, scope)

    def _check_builtin(self, expr, scope):
        name = expr.func
        lo, hi = BUILTINS[name]
        if not lo <= len(expr.args) <= hi:
            self.error(f"builtin '{name}' ko {lo} argument chahiye, "
                       f"{len(expr.args)} diye", expr)
        check_args = expr.args
        if name in ("map", "flt", "red", "sortcmp"):
            check_args = expr.args[:-1]
        elif name in ("spn", "fut", "futs"):
            check_args = expr.args[1:]
        for a in check_args:
            self._check_expr(a, scope)
        arg_t = [self.type_of(a, scope) for a in expr.args]
        def need(cond, msg):
            if not cond:
                self.error(f"builtin '{name}': {msg}", expr)
        if name in ("abs", "sqrt", "floor", "ceil", "sin", "cos", "tan", "asin",
                    "acos", "atan", "log", "log10", "exp", "sinh", "cosh",
                    "tanh", "sgn"):
            need(arg_t[0] in ("int", "float"), "number chahiye")
        elif name in ("min", "max", "pow", "atan2", "hypot"):
            need(all(t in ("int", "float") for t in arg_t), "numbers chahiye")
        elif name in ("sort", "rev", "pop"):
            need(self.is_array(arg_t[0]), "array chahiye")
            if name == "sort":
                need(arg_t[0] in ARRAY_TYPES,
                     "sort sirf ai/af/as/ab par chalta hai (struct array nahi)")
            if name in ("sort", "rev"):
                need(isinstance(expr.args[0], Name),
                     "sort/rev sirf variable par chalta hai (in-place)")
        elif name == "sorted":
            need(arg_t[0] in ARRAY_TYPES,
                 "sorted sirf ai/af/as/ab par chalta hai (struct array nahi)")
        elif name == "sortcmp":
            need(arg_t[0] in ("ai", "af", "as"),
                 "sortcmp sirf ai/af/as par chalta hai")
            need(isinstance(expr.args[0], Name),
                 "sortcmp sirf variable par chalta hai (in-place)")
            cmp_arg = expr.args[1] if len(expr.args) > 1 else None
            cmp_fn = self.functions.get(cmp_arg.id) if isinstance(cmp_arg, Name) else None
            need(cmp_fn is not None,
                 "sortcmp(a, cmp) mein cmp ek $function ka naam ho")
            if cmp_fn is not None and arg_t[0] in ("ai", "af", "as"):
                elem = self.elem_of(arg_t[0])
                need(len(cmp_fn.params) == 2
                     and self._compatible_exact(cmp_fn.param_types[0], elem)
                     and self._compatible_exact(cmp_fn.param_types[1], elem)
                     and cmp_fn.return_type == "int",
                     f"cmp ko ({elem},{elem})->int hona chahiye")
        elif name == "jparse":
            need(arg_t == ["string"], "jparse(string) chahiye")
        elif name == "jgeth":
            need(arg_t == ["int", "string"], "jgeth(handle, path) chahiye")
        elif name == "jfree":
            need(arg_t == ["int"], "jfree(handle) chahiye")
        elif name == "memreset":
            need(arg_t == ["int"], "memreset(mark) chahiye")
        elif name == "tlsset":
            need(arg_t == ["string", "string"], "tlsset(key, value) chahiye")
        elif name == "tlsget":
            need(arg_t == ["string"], "tlsget(key) chahiye")
        elif name == "memreset":
            need(arg_t == ["int"], "memreset(mark) chahiye")
        elif name == "tlsset":
            need(arg_t == ["string", "string"], "tlsset(key, value) chahiye")
        elif name == "tlsget":
            need(arg_t == ["string"], "tlsget(key) chahiye")
        elif name == "memreset":
            need(arg_t == ["int"], "memreset(mark) chahiye")
        elif name == "tlsset":
            need(arg_t == ["string", "string"], "tlsset(key, value) chahiye")
        elif name == "tlsget":
            need(arg_t == ["string"], "tlsget(key) chahiye")
        elif name == "sum":
            need(arg_t[0] in ("ai", "af"), "ai/af array chahiye")
        elif name == "sp":
            need(arg_t == ["string", "string"], "sp(string, separator) chahiye")
        elif name == "jn":
            need(arg_t == ["as", "string"], "jn(as array, separator) chahiye")
        elif name == "len":
            need(self.is_composite(arg_t[0]) or arg_t[0] == "string",
                 "array/map/string chahiye")
        elif name == "push":
            need(self.is_array(arg_t[0]), "pehla argument array chahiye")
            need(isinstance(expr.args[0], Name), "push sirf variable par chalta hai")
            if self.is_array(arg_t[0]):
                need(self._compatible_value(self.elem_of(arg_t[0]),
                                            expr.args[1], scope),
                     f"array {arg_t[0]} mein {arg_t[1]} nahi daal sakte")
        elif name in ("ti", "tf"):
            need(arg_t[0] in ("int", "float", "bool", "string"),
                 "number/string chahiye")
        elif name == "ts":
            need(arg_t[0] != "void" and not self.is_struct(arg_t[0])
                 and not self.is_composite(arg_t[0])
                 and not self.is_result(arg_t[0])
                 and not self.is_iface(arg_t[0]),
                 "void/struct/array/map ko string nahi bana sakte")
        elif name == "ok":
            need(arg_t[0] != "void", "ok(void) nahi ho sakta")
        elif name == "bad":
            need(arg_t == ["string"], "bad(string message) chahiye")
        elif name in ("fr", "fx"):
            need(arg_t == ["string"], f"{name}(path) chahiye")
        elif name in ("fw", "fa"):
            need(arg_t == ["string", "string"], f"{name}(path, content) chahiye")
        elif name in ("up", "lo", "tr"):
            need(arg_t == ["string"], f"{name}(string) chahiye")
        elif name in ("has", "pre", "suf"):
            need(arg_t == ["string", "string"], f"{name}(string, string) chahiye")
        elif name == "rep":
            need(arg_t == ["string"] * 3, "rep(string, old, new) chahiye")
        elif name == "idx":
            need(self.is_array(arg_t[0]), "idx(array, value) chahiye")
            if self.is_array(arg_t[0]):
                need(self._compatible_value(self.elem_of(arg_t[0]),
                                            expr.args[1], scope),
                     "idx value ka type array element jaisa hona chahiye")
        elif name == "err":
            need(arg_t == ["string"], "err(string) chahiye")
        elif name == "ord":
            need(arg_t[0] == "string" and (len(arg_t) == 1 or arg_t[1] in ("int", "bool")),
                 "ord(string[, index]) chahiye")
        elif name == "chr":
            need(arg_t[0] in ("int", "bool"), "chr(int code) chahiye")
        elif name in ("alp", "dig", "aln", "spc"):
            need(arg_t[0] in ("string", "int", "bool"), f"{name}(char string ya code) chahiye")
        elif name == "sys":
            need(arg_t == ["string"], "sys(command string) chahiye")
        elif name == "env":
            need(arg_t == ["string"], "env(name) chahiye")
        elif name in ("js", "jesc", "hget", "hcode", "h2get", "h2ver", "date", "sh", "shc",
                      "ls", "mkd", "rm", "isd", "base", "dir", "ext", "rvs",
                      "cap", "ttl", "apth", "hhead", "sha256", "md5", "b64e",
                      "b64d", "hex", "unhex", "fsz", "fmtm", "thr", "out"):
            need(arg_t == ["string"], f"{name}(string) chahiye")
        elif name in ("jget", "jnum", "jarr", "hpost", "h2post", "rxm", "rxf", "cp", "mv", "cnt"):
            need(arg_t == ["string", "string"], f"{name}(string, string) chahiye")
        elif name == "jkeys":
            need(arg_t[0] == "string" and (len(arg_t) == 1 or arg_t[1] == "string"),
                 "jkeys(json[, path]) chahiye")
        elif name == "jobj":
            need(arg_t == ["as", "as"], "jobj(as keys, as values) chahiye")
        elif name == "rxr":
            need(arg_t == ["string"] * 3, "rxr(string, pattern, replacement) chahiye")
        elif name == "seed":
            need(arg_t[0] in ("int", "bool"), "seed(int) chahiye")
        elif name == "rndi":
            need(all(t in ("int", "bool") for t in arg_t), "rndi(int lo, int hi) chahiye")
        elif name in ("csprng", "csprnghex", "csprngb64"):
            need(arg_t[0] in ("int", "bool"), f"{name}(int n) chahiye")
        elif name in ("csprng", "csprnghex", "csprngb64"):
            need(arg_t[0] in ("int", "bool"), f"{name}(int n) chahiye")
        elif name in ("csprng", "csprnghex", "csprngb64"):
            need(arg_t[0] in ("int", "bool"), f"{name}(int n) chahiye")
        elif name == "clamp":
            need(all(t in ("int", "float") for t in arg_t),
                 "clamp(number, lo, hi) chahiye")
        elif name in ("padl", "padr"):
            need(arg_t[0] == "string" and arg_t[1] in ("int", "bool")
                 and arg_t[2] == "string", f"{name}(string, width, pad) chahiye")
        elif name == "rpt":
            need(arg_t[0] == "string" and arg_t[1] in ("int", "bool"),
                 "rpt(string, count) chahiye")
        elif name == "hgeth":
            need(arg_t == ["string", "as"], "hgeth(url, as headers) chahiye")
        elif name == "hposth":
            need(arg_t == ["string", "string", "as"],
                 "hposth(url, body, as headers) chahiye")
        elif name in ("slp", "join"):
            need(arg_t[0] in ("int", "bool"), f"{name}(int) chahiye")
        elif name == "spn":
            fn_arg = expr.args[0]
            if not isinstance(fn_arg, Name) or fn_arg.id not in self.functions:
                self.error("builtin 'spn' ka pehla argument $function ka naam "
                           "hona chahiye", expr,
                           hint="Define $f(x:i):i{...} first, then spn(f,arg).")
            fn = self.functions[fn_arg.id]
            need(len(fn.params) == 1
                 and self._compatible_exact(fn.param_types[0], "int")
                 and self._compatible_exact("int", fn.return_type),
                 f"spn function '{fn.name}' ko (int)->int hona chahiye")
            need(arg_t[1] in ("int", "bool"), "spn(f, int arg) chahiye")
        elif name in ("mhas", "mdel"):
            kt = self.key_type(arg_t[0]) if self.is_map(arg_t[0]) else "string"
            need(self.is_map(arg_t[0])
                 and (arg_t[1] == kt or (kt == "int" and arg_t[1] == "bool")),
                 f"{name}(map, {kt} key) chahiye")
        elif name == "mkeys":
            need(self.is_map(arg_t[0]), "mkeys(map) chahiye")
        elif name == "mget":
            kt = self.key_type(arg_t[0]) if self.is_map(arg_t[0]) else "string"
            need(self.is_map(arg_t[0])
                 and (arg_t[1] == kt or (kt == "int" and arg_t[1] == "bool")),
                 f"mget(map, {kt} key, default) chahiye")
            if self.is_map(arg_t[0]):
                need(self._compatible_value(self.elem_of(arg_t[0]),
                                            expr.args[2], scope),
                     "mget default ka type map value jaisa hona chahiye")
        elif name in ("lock", "unlock", "ltry", "chnew", "chrecv", "chclose",
                      "chnews", "chrecvs"):
            need(arg_t[0] in ("int", "bool"), f"{name}(int handle) chahiye")
        elif name == "chsend":
            need(all(t in ("int", "bool") for t in arg_t),
                 "chsend(channel, int value) chahiye")
        elif name == "chsendt":
            need(all(t in ("int", "bool") for t in arg_t),
                 "chsendt(channel, int value, int timeout_ms) chahiye")
        elif name == "chrecvt":
            need(all(t in ("int", "bool") for t in arg_t),
                 "chrecvt(channel, int timeout_ms) chahiye")
        elif name == "chsends":
            need(arg_t[0] in ("int", "bool") and arg_t[1] == "string",
                 "chsends(channel, string value) chahiye")
        elif name == "chsendts":
            need(arg_t[0] in ("int", "bool") and arg_t[1] == "string"
                 and arg_t[2] in ("int", "bool"),
                 "chsendts(channel, string value, int timeout_ms) chahiye")
        elif name == "chrecvts":
            need(all(t in ("int", "bool") for t in arg_t),
                 "chrecvts(channel, int timeout_ms) chahiye")
        elif name == "hush":
            need(arg_t[0] in ("bool", "int"), "hush(bool) chahiye")
        elif name in ("tcplisten", "tcpaccept", "tcpclose", "tcpport",
                      "uchr"):
            need(arg_t[0] in ("int", "bool"), f"{name}(int) chahiye")
        elif name in ("tcpacceptt", "tcprecv", "uat", "ucode"):
            need(arg_t[0] in ("int", "bool", "string")
                 and arg_t[1] in ("int", "bool"),
                 f"{name} ke argument type galat hain")
            if name in ("uat", "ucode"):
                need(arg_t[0] == "string", f"{name}(string, int) chahiye")
            else:
                need(arg_t[0] in ("int", "bool"),
                     f"{name}(int, int) chahiye")
        elif name == "tcpconnect":
            need(arg_t[0] == "string" and arg_t[1] in ("int", "bool"),
                 "tcpconnect(host:string, port:int) chahiye")
        elif name == "tcpsend":
            need(arg_t[0] in ("int", "bool") and arg_t[1] == "string",
                 "tcpsend(fd:int, data:string) chahiye")
        elif name == "tcpsendb":
            need(arg_t[0] in ("int", "bool") and arg_t[1] == "ai",
                 "tcpsendb(fd:int, bytes:ai) chahiye")
        elif name == "tcprecvb":
            need(arg_t[0] in ("int", "bool") and arg_t[1] == "int",
                 "tcprecvb(fd:int, max:int) chahiye")
        elif name in ("zdef", "zinf"):
            need(arg_t[0] == "ai", f"{name}(bytes:ai) chahiye")
        elif name in ("zdefl", "zinfl"):
            need(arg_t[0] == "ai" and arg_t[1] in ("int", "bool"),
                 f"{name}(bytes:ai, flag:bool) chahiye")
        elif name in ("ulen", "uvalid"):
            need(arg_t[0] == "string", f"{name}(string) chahiye")
        elif name == "uslice":
            need(arg_t[0] == "string"
                 and all(t in ("int", "bool") for t in arg_t[1:]),
                 "uslice(string, int, int) chahiye")
        elif name == "fut":
            fn_arg = expr.args[0]
            if not isinstance(fn_arg, Name) or fn_arg.id not in self.functions:
                self.error("builtin 'fut' ka pehla argument $function ka naam "
                           "hona chahiye", expr,
                           hint="Define $f(x:i):i{...} first, then fut(f,arg).")
            fn = self.functions[fn_arg.id]
            need(len(fn.params) == 1
                 and self._compatible_exact(fn.param_types[0], "int")
                 and self._compatible_exact("int", fn.return_type),
                 f"fut function '{fn.name}' ko (int)->int hona chahiye")
            need(arg_t[1] in ("int", "bool"), "fut(f, int arg) chahiye")
        elif name == "await":
            need(arg_t[0] == "ui", "await(ui future) chahiye")
        elif name == "futdone":
            need(arg_t[0] in ("ui", "us"), "futdone(ui/us future) chahiye")
        elif name == "awaitt":
            need(arg_t[0] == "ui" and arg_t[1] in ("int", "bool"),
                 "awaitt(ui future, int timeout_ms) chahiye")
        elif name in ("futall", "futrace"):
            need(arg_t[0] == "aui", f"{name}(aui futures) chahiye")
        elif name == "futs":
            fn_arg = expr.args[0]
            if not isinstance(fn_arg, Name) or fn_arg.id not in self.functions:
                self.error("builtin 'futs' ka pehla argument $function ka naam "
                           "hona chahiye", expr,
                           hint="Define $f(x:s):s{...} first, then futs(f,arg).")
            fn = self.functions[fn_arg.id]
            need(len(fn.params) == 1
                 and fn.param_types[0] == "string"
                 and fn.return_type == "string",
                 f"futs function '{fn.name}' ko (string)->string hona chahiye")
            need(arg_t[1] == "string", "futs(f, string arg) chahiye")
        elif name == "awaits":
            need(arg_t[0] == "us", "awaits(us future) chahiye")
        elif name == "awaitts":
            need(arg_t[0] == "us" and arg_t[1] in ("int", "bool"),
                 "awaitts(us future, int timeout_ms) chahiye")
        elif name in ("futsall", "futsrace"):
            need(arg_t[0] == "aus", f"{name}(aus futures) chahiye")
        elif name == "assert":
            need(arg_t[0] in ("bool", "int"), "assert(bool condition) chahiye")
        elif name == "assertm":
            need(arg_t[0] in ("bool", "int") and arg_t[1] == "string",
                 "assertm(bool condition, string message) chahiye")
        elif name in ("hreq", "h2req"):
            need(arg_t == ["string", "string", "string", "as"],
                 f"{name}(method, url, body, as headers) chahiye")
        elif name in ("tlslisten", "tlslistenh2"):
            need(arg_t[0] in ("int", "bool") and arg_t[1] == "string"
                 and arg_t[2] == "string",
                 f"{name}(port:int, cert_path, key_path) chahiye")
        elif name in ("tlsaccept", "tlsclose", "tlsport", "tlsalpn"):
            need(arg_t[0] in ("int", "bool"), f"{name}(int handle) chahiye")
        elif name in ("tlsacceptt", "tlsrecv"):
            need(arg_t[0] in ("int", "bool") and arg_t[1] in ("int", "bool"),
                 f"{name}(int, int) chahiye")
        elif name in ("tlsconnect", "tlsconnectv", "tlsconnecti",
                      "tlsconnecth2", "tlsconnecth2i"):
            need(arg_t[0] == "string" and arg_t[1] in ("int", "bool"),
                 f"{name}(host:string, port:int) chahiye")
        elif name in ("tlsstart", "tlsstarti"):
            need(arg_t[0] in ("int", "bool") and arg_t[1] == "string",
                 f"{name}(fd:int, host:string) chahiye")
        elif name == "tlssend":
            need(arg_t[0] in ("int", "bool") and arg_t[1] == "string",
                 "tlssend(handle:int, data:string) chahiye")
        elif name == "tlssendb":
            need(arg_t[0] in ("int", "bool") and arg_t[1] == "ai",
                 "tlssendb(handle:int, bytes:ai) chahiye")
        elif name == "tlsrecvb":
            need(arg_t[0] in ("int", "bool") and arg_t[1] in ("int", "bool"),
                 "tlsrecvb(handle:int, max:int) chahiye")
        elif name == "udpconnect":
            need(arg_t[0] == "string" and arg_t[1] in ("int", "bool"),
                 "udpconnect(host:string, port:int) chahiye")
        elif name in ("udpbind", "udpclose"):
            need(arg_t[0] in ("int", "bool"), f"{name}(int) chahiye")
        elif name == "udpsendb":
            need(arg_t[0] in ("int", "bool") and arg_t[1] == "ai",
                 "udpsendb(fd:int, bytes:ai) chahiye")
        elif name == "udpsendto":
            need(arg_t[0] in ("int", "bool") and arg_t[1] == "string"
                 and arg_t[2] in ("int", "bool") and arg_t[3] == "ai",
                 "udpsendto(fd:int, host:string, port:int, bytes:ai) chahiye")
        elif name == "udprecvb":
            need(arg_t[0] in ("int", "bool") and arg_t[1] in ("int", "bool")
                 and arg_t[2] in ("int", "bool"),
                 "udprecvb(fd:int, max:int, timeout_ms:int) chahiye")
        elif name in ("tcprecvt", "tlsrecvt", "tcprecvbt", "tlsrecvbt"):
            need(arg_t[0] in ("int", "bool") and arg_t[1] in ("int", "bool")
                 and arg_t[2] in ("int", "bool"),
                 f"{name}(fd/handle:int, max:int, timeout_ms:int) chahiye")
        elif name == "sqlopen":
            need(arg_t == ["string"], "sqlopen(path) chahiye")
        elif name in ("sqlexec", "sqlquery"):
            need(arg_t[0] in ("int", "bool") and arg_t[1] == "string",
                 f"{name}(db:int, sql:string) chahiye")
        elif name in ("sqlexecp", "sqlqueryp"):
            need(arg_t[0] in ("int", "bool") and arg_t[1] == "string"
                 and arg_t[2] == "as",
                 f"{name}(db:int, sql:string, params:as) chahiye -- ? placeholders")
        elif name == "sqlclose":
            need(arg_t[0] in ("int", "bool"), "sqlclose(db:int) chahiye")
        elif name in ("map", "flt", "red"):
            self._check_higher_order(expr, scope, arg_t)

    def _check_higher_order(self, expr, scope, arg_t):
        name = expr.func
        fn_arg = expr.args[-1]
        if not isinstance(fn_arg, Name) or fn_arg.id not in self.functions:
            self.error(f"builtin '{name}' ka aakhri argument $function ka naam hona chahiye",
                       expr, hint=f"Define $f(x){{...}} first, then {name}(a,f).")
        fn = self.functions[fn_arg.id]
        if not self.is_array(arg_t[0]):
            self.error(f"builtin '{name}': pehla argument array chahiye", expr)
        elem = self.elem_of(arg_t[0])
        if name in ("map", "flt"):
            if len(fn.params) != 1 or not self._compatible_exact(fn.param_types[0], elem):
                self.error(f"builtin '{name}': function '{fn.name}' ko 1 {elem} argument chahiye", expr)
            if name == "map":
                if fn.return_type == "void":
                    self.error(f"builtin 'map': function '{fn.name}' value "
                               f"wapas kare, {fn.return_type} karta hai", expr)
            elif fn.return_type not in ("bool", "int"):
                self.error(f"builtin 'flt': function '{fn.name}' bool wapas kare, "
                           f"{fn.return_type} karta hai", expr)
        else:  # red(a, init, f)
            acc = arg_t[1]
            if len(fn.params) != 2 or not self._compatible_exact(fn.param_types[0], acc) \
                    or not self._compatible_exact(fn.param_types[1], elem) \
                    or not self._compatible_exact(acc, fn.return_type):
                self.error(f"builtin 'red': function '{fn.name}' ko ({acc},{elem})->{acc} hona chahiye", expr)

    def compute_warnings(self):
        """Warnings for --strict: unused vars/functions, unreachable code,
        missing return path, shadowing globals."""
        self._warn_lint(self.program.body)
        used_names, called = set(), set()
        def walk(node, in_fn):
            if isinstance(node, Name):
                used_names.add((id(in_fn), node.id))
            if isinstance(node, Call):
                called.add(node.func)
                if node.func.startswith(".") and node.args:
                    scope = (self.local_types[id(in_fn)] if in_fn is not None
                             else self.main_types)
                    bt0 = self.type_of(node.args[0], scope)
                    called.add(bt0 + node.func)
                    if bt0 in self.structs:
                        try:
                            owner, _fn = self.resolve_method(bt0,
                                                             node.func[1:])
                        except KshanaError:
                            owner = None
                        if owner:
                            called.add(owner + node.func)
                    if node.func in (".map", ".then") and len(node.args) == 2 \
                            and isinstance(node.args[1], Name):
                        called.add(node.args[1].id)
                if node.func in ("map", "flt", "red") and node.args \
                        and isinstance(node.args[-1], Name):
                    called.add(node.args[-1].id)
                if node.func in ("spn", "fut", "futs", "sortcmp") and node.args \
                        and isinstance(node.args[-1], Name):
                    called.add(node.args[-1].id)
            for v in vars(node).values() if hasattr(node, "__dict__") else []:
                if isinstance(v, Node):
                    walk(v, in_fn)
                elif isinstance(v, list):
                    for item in v:
                        if isinstance(item, Node):
                            walk(item, in_fn)
                        elif isinstance(item, tuple):
                            for sub in item:
                                if isinstance(sub, Node):
                                    walk(sub, in_fn)
                                elif isinstance(sub, list):
                                    for s2 in sub:
                                        if isinstance(s2, Node):
                                            walk(s2, in_fn)
        for stmt in self.program.body:
            walk(stmt, stmt if isinstance(stmt, FuncDef) else None)
        top_loop_vars = set()
        def collect_loop_vars(body):
            for st in body:
                if isinstance(st, (ForRange, ForEach)):
                    top_loop_vars.add(st.var)
                for attr in ("then_body", "else_body", "body",
                             "default_body", "handler"):
                    if hasattr(st, attr):
                        collect_loop_vars(getattr(st, attr))
                if isinstance(st, Match):
                    for _, b in st.cases:
                        collect_loop_vars(b)
        collect_loop_vars([s for s in self.program.body
                           if not isinstance(s, FuncDef)])
        for stmt in self.program.body:
            if isinstance(stmt, FuncDef):
                if stmt.name not in called:
                    self.warn("W202", f"function '{stmt.name}' kabhi call nahi hua", stmt, hint="Call it, or remove it; --strict makes warnings errors.")
                for pname, _ in stmt.params:
                    if pname == "self" and "." in stmt.name:
                        continue
                    if pname != "_" and (id(stmt), pname) not in used_names:
                        self.warn("W201", f"parameter '{pname}' use nahi hua", stmt, hint="Use it or remove it from the $header and call sites.")
                for vname in self.local_types[id(stmt)]:
                    if vname != "_" and vname not in [p for p, _ in stmt.params] \
                            and (id(stmt), vname) not in used_names:
                        self.warn("W201", f"variable '{vname}' use nahi hua", stmt, hint="Use it or remove the assignment.")
                    if vname in self.global_types and vname not in top_loop_vars \
                            and vname not in [p for p, _ in stmt.params]:
                        self.warn("W205", f"local '{vname}' global ko shadow karta hai", stmt, hint="Rename the local, or declare *"+vname+" to write the global.")
                if stmt.return_type != "void" and not self._always_returns(stmt.body):
                    self.warn("W203", f"function '{stmt.name}' har path par value wapas nahi karta", stmt, hint="Add ^value on every path (missing paths return the default 0/\"\"/false); check --strict makes this an error.")
                self._warn_unreachable(stmt.body)
            else:
                self._warn_unreachable([stmt])
        for vname in self.main_types:
            if (id(None), vname) not in used_names and \
                    not any((fid, vname) in used_names for fid, _ in used_names):
                pass  # globals may be read inside functions; checked below
            read_anywhere = any(n == vname for _, n in used_names)
            if not read_anywhere and vname != "_":
                def find_decl(body):
                    for st in body:
                        if isinstance(st, Assign) and st.name == vname:
                            return st
                        if isinstance(st, (ForRange, ForEach)) and st.var == vname:
                            return st
                        for attr in ("then_body", "else_body", "body",
                                     "default_body", "handler"):
                            if hasattr(st, attr):
                                found = find_decl(getattr(st, attr))
                                if found is not None:
                                    return found
                        if isinstance(st, Match):
                            for _, b in st.cases:
                                found = find_decl(b)
                                if found is not None:
                                    return found
                    return None
                self.warn("W201", f"variable '{vname}' use nahi hua",
                          find_decl(self.program.body) or self.program,
                          hint="Use it or remove the assignment.")

    def _warn_lint(self, body):
        """v7.4 lint rules: W206 duplicate match case, W207 constant condition
        (if true/false, while false; while true is idiomatic), W208
        self-assignment, W209 no-op arithmetic (+=0/-=0/*=1)."""
        for stmt in body:
            if isinstance(stmt, If):
                if isinstance(stmt.cond, Literal) \
                        and stmt.cond.type_name == "bool":
                    self.warn("W207", "condition hamesha "
                              + ("true" if stmt.cond.value else "false")
                              + " hai (constant condition)", stmt, hint="Remove the constant branch, or use a real condition.")
            if isinstance(stmt, While):
                if isinstance(stmt.cond, Literal) \
                        and stmt.cond.type_name == "bool" \
                        and not stmt.cond.value:
                    self.warn("W207", "condition hamesha false hai "
                              "(constant condition)", stmt, hint="Remove the constant branch, or use a real condition.")
            if isinstance(stmt, Assign):
                if stmt.op in (":=", "=") and isinstance(stmt.value, Name) \
                        and stmt.value.id == stmt.name:
                    self.warn("W208", f"'{stmt.name}' ko khud se assign "
                              "kiya (self-assignment)", stmt, hint="Remove the self-assignment, or assign the intended value.")
                if isinstance(stmt.value, Literal) \
                        and stmt.value.type_name == "int" and (
                            (stmt.op in ("+=", "-=") and stmt.value.value == 0)
                            or (stmt.op == "*=" and stmt.value.value == 1)):
                    self.warn("W209", f"'{stmt.name}{stmt.op}"
                              f"{stmt.value.value}' no-op hai", stmt, hint="Remove the no-op, or use the intended amount.")
            for attr in ("then_body", "else_body", "body", "handler"):
                if hasattr(stmt, attr):
                    sub = getattr(stmt, attr)
                    if sub:
                        self._warn_lint(sub)
            if isinstance(stmt, Match):
                seen = set()
                for patterns, _b in stmt.cases:
                    for pat in patterns:
                        if isinstance(pat, Literal):
                            key = (pat.type_name, str(pat.value))
                            if key in seen:
                                self.warn("W206", "match case "
                                          f"{pat.value!r} do baar hai "
                                          "(duplicate case)", stmt, hint="Remove the duplicate case; the first matching case wins.")
                            seen.add(key)
                for _, b in stmt.cases:
                    self._warn_lint(b)
                if stmt.default_body:
                    self._warn_lint(stmt.default_body)

    def _always_returns(self, body) -> bool:
        if not body:
            return False
        last = body[-1]
        if isinstance(last, Return):
            return True
        if isinstance(last, If) and last.else_body:
            return self._always_returns(last.then_body) and \
                self._always_returns(last.else_body)
        if isinstance(last, Match) and last.default_body:
            return all(self._always_returns(b) for _, b in last.cases) and \
                self._always_returns(last.default_body)
        if isinstance(last, Try) and last.handler:
            return self._always_returns(last.body) and \
                self._always_returns(last.handler)
        return False

    def _warn_unreachable(self, body):
        terminated = False
        for stmt in body:
            if terminated:
                self.warn("W204", "ye statement kabhi nahi chalega (unreachable)", stmt, hint="Remove it, or move it before the ^/!!/~~/^^ that ends the block.")
                terminated = False
            if isinstance(stmt, (Return, Break, Continue, Exit)):
                terminated = True
            for attr in ("then_body", "else_body", "body", "default_body", "handler"):
                if hasattr(stmt, attr):
                    self._warn_unreachable(getattr(stmt, attr))
            if isinstance(stmt, Match):
                for _, b in stmt.cases:
                    self._warn_unreachable(b)

    def _check_cond(self, cond, scope):
        self._check_expr(cond, scope)
        ct = self.type_of(cond, scope)
        if ct == "string" or self.is_composite(ct) \
                or self.is_struct(ct) or self.is_result(ct) \
                or self.is_iface(ct):
            self.error(f"condition string/array nahi ho sakti "
                       f"(sach/jhooth chahiye), {ct} diya", cond)

    def _check_expr(self, expr, scope):
        if isinstance(expr, StructLit):
            sd = self.structs.get(expr.name)
            if sd is None:
                sug = difflib.get_close_matches(expr.name, list(self.structs), n=1, cutoff=0.7)
                self.error(f"struct '{expr.name}' define nahi hai",
                           expr, hint=f"Did you mean '{sug[0]}'?" if sug else
                           "Define it first: %Name{field:type,...}")
            sfields = self.struct_fields[expr.name]
            if len(expr.values) != len(sfields):
                self.error(f"struct '{expr.name}' ko {len(sfields)} argument chahiye, "
                           f"{len(expr.values)} diye", expr)
            for v, (fname, ftype) in zip(expr.values, sfields):
                self._check_expr(v, scope)
                vt = self.type_of(v, scope)
                if isinstance(v, (ArrayLit, MapLit)) and not getattr(
                        v, "elements", getattr(v, "values", [])) \
                        and self.is_composite(ftype):
                    continue
                if not self._compatible_value(ftype, v, scope):
                    self.error(f"struct '{expr.name}' ka field '{fname}' {ftype} hai, {vt} diya", v)
        elif isinstance(expr, Field):
            self._check_expr(expr.base, scope)
            bt = self.type_of(expr.base, scope)
            if self.is_result(bt):
                if expr.field_name not in ("ok", "val", "err"):
                    self.error(f"Result mein field '{expr.field_name}' nahi "
                               f"hai; .ok/.val/.err ya .orelse()/.map()/.then()/.must() "
                               f"use karo (struct)", expr)
                return
            if self.is_iface(bt):
                self.error(f"interface '{bt}' ke field nahi hote, sirf "
                           f"method hain (struct)", expr)
            if bt not in self.structs:
                self.error(f"{bt} struct nahi hai, .{expr.field_name} field nahi hai",
                           expr, hint=self._nonstruct_field_hint(
                               bt, expr.field_name))
            fnames = [f for f, _ in self.struct_fields[bt]] \
                + self.embeds_of(bt)
            if expr.field_name not in fnames:
                self.error(f"struct '{bt}' mein field '{expr.field_name}' nahi hai",
                           expr, hint=self._field_hint(
                               bt, expr.field_name, fnames))
        elif isinstance(expr, Name):
            if expr.id in CONSTANTS and expr.id not in scope \
                    and expr.id not in self.global_types:
                return
            if expr.id not in scope and expr.id not in self.global_types:
                self.error(f"variable '{expr.id}' define nahi hai "
                           f"(pehle '{expr.id} := ...' likho)", expr,
                           hint=self._var_hint(expr.id, scope))
        elif isinstance(expr, ArrayLit):
            elem = "unknown"
            for e in expr.elements:
                self._check_expr(e, scope)
                et = self.type_of(e, scope)
                if et == "void":
                    self.error("array ke andar void nahi hai", e)
                merged = self._common_type(elem, et)
                if elem != "unknown" and et != "unknown" \
                        and merged == "unknown" \
                        and not self._compatible_value(elem, e, scope):
                    self.error(f"array mein {elem} aur {et} mix nahi ho sakte", e)
                elem = merged
        elif isinstance(expr, MapLit):
            val = "unknown"
            key_kind = None
            for k, e in zip(expr.keys, expr.values):
                self._check_expr(k, scope)
                kt = self.type_of(k, scope)
                kind = "int" if kt in ("int", "bool") else kt
                if kind not in ("string", "int"):
                    self.error("map ki key sirf string ya int hoti hai", k)
                if key_kind is None:
                    key_kind = kind
                elif kind != key_kind:
                    self.error("map ki keys ek hi type ki hon "
                               "(string ya int, mix nahi)", k)
                self._check_expr(e, scope)
                et = self.type_of(e, scope)
                if et == "void":
                    self.error("map ke andar void nahi hai", e)
                merged = self._common_type(val, et)
                if val != "unknown" and et != "unknown" \
                        and merged == "unknown" \
                        and not self._compatible_value(val, e, scope):
                    self.error(f"map mein {val} aur {et} mix nahi ho sakte", e)
                val = merged
        elif isinstance(expr, Index):
            self._check_expr(expr.base, scope)
            self._check_expr(expr.index, scope)
            bt = self.type_of(expr.base, scope)
            if not self.is_composite(bt) and bt != "string":
                self.error(f"{bt} array/map nahi hai, index nahi ho sakta", expr)
            it = self.type_of(expr.index, scope)
            if self.is_map(bt) and it != self.key_type(bt) \
                    and not (self.key_type(bt) == "int" and it == "bool"):
                self.error(f"map ki key sirf {self.key_type(bt)} hoti hai "
                           f"(m<val>=string key, n<val>=int key), {it} diya",
                           expr.index)
            if not self.is_map(bt) and it not in ("int", "bool"):
                self.error(f"index sirf int hota hai, {it} diya", expr.index)
        elif isinstance(expr, Slice):
            self._check_expr(expr.base, scope)
            bt = self.type_of(expr.base, scope)
            if not self.is_array(bt) and bt != "string":
                self.error(f"{bt} array nahi hai, slice nahi ho sakta (map ka slice nahi hota)", expr)
            for bound in (expr.lo, expr.hi):
                if bound is not None:
                    self._check_expr(bound, scope)
                    if self.type_of(bound, scope) not in ("int", "bool"):
                        self.error(f"slice bound index sirf int hota hai, "
                                   f"{self.type_of(bound, scope)} diya", bound)
        elif isinstance(expr, Length):
            self._check_expr(expr.operand, scope)
            bt = self.type_of(expr.operand, scope)
            if not self.is_composite(bt) and bt != "string":
                self.error(f"|...| length sirf array/map/string ki hoti hai, {bt} array nahi hai", expr)
        elif isinstance(expr, Call):
            if expr.func in BUILTINS:
                self._check_builtin(expr, scope)
                return
            if expr.func.startswith("."):
                self._check_expr(expr.args[0], scope)
                bt = self.type_of(expr.args[0], scope)
                mname = expr.func[1:]
                if self.is_result(bt):
                    elem = self.elem_of(bt)
                    if mname == "must":
                        if len(expr.args) != 1:
                            self.error("method '.must' ko 0 argument "
                                       "chahiye (struct)", expr)
                        return
                    if mname == "orelse":
                        if len(expr.args) != 2:
                            self.error("method '.orelse' ko 1 argument "
                                       "chahiye (struct)", expr)
                        self._check_expr(expr.args[1], scope)
                        if not self._compatible_value(elem, expr.args[1],
                                                      scope):
                            self.error(f"method '.orelse' ka argument {elem} "
                                       f"hai, {self.type_of(expr.args[1], scope)} diya",
                                       expr.args[1])
                        return
                    if mname in ("map", "then"):
                        if len(expr.args) != 2 or not isinstance(
                                expr.args[1], Name) or \
                                expr.args[1].id not in self.functions:
                            self.error(f"method '.{mname}' ka argument "
                                       f"$function ka naam hona chahiye "
                                       f"(struct)", expr,
                                       hint=f"Define $f(x){{...}} first, "
                                            f"then r.{mname}(f).")
                        ffn = self.functions[expr.args[1].id]
                        if len(ffn.params) != 1 or not \
                                self._compatible_exact(ffn.param_types[0],
                                                       elem):
                            self.error(f"method '.{mname}': function "
                                       f"'{ffn.name}' ko 1 {elem} argument "
                                       f"chahiye (struct)", expr)
                        if mname == "map" and ffn.return_type == "void":
                            self.error(f"method '.map': function "
                                       f"'{ffn.name}' value wapas kare "
                                       f"(struct)", expr)
                        if mname == "then" and not \
                                self.is_result(ffn.return_type):
                            self.error(f"method '.then': function "
                                       f"'{ffn.name}' ko Result wapas karna "
                                       f"hai, {ffn.return_type} karta hai "
                                       f"(struct)", expr)
                        return
                    self.error(f"Result ka method '{mname}' nahi hai; "
                               f".orelse(d)/.map(f)/.then(f)/.must() use karo "
                               f"(struct)", expr)
                if self.is_iface(bt):
                    sig = None
                    for mn, pt, ret in self.ifaces[bt]["methods"]:
                        if mn == mname:
                            sig = (pt, ret)
                    if sig is None:
                        imethods = [mn for mn, _, _ in
                                    self.ifaces[bt]["methods"]]
                        sug = self._suggest(mname, imethods)
                        head = f"Did you mean '{sug}'? " if sug else ""
                        self.error(f"interface '{bt}' ka method '{mname}' "
                                   f"define nahi hai (struct)", expr,
                                   hint=head + f"Methods of {bt}: "
                                        f"{', '.join(imethods)}.")
                    if len(expr.args) - 1 != len(sig[0]):
                        self.error(f"method '{bt}.{mname}' ko "
                                   f"{len(sig[0])} argument chahiye, "
                                   f"{len(expr.args) - 1} diye", expr)
                    for arg, ptype in zip(expr.args[1:], sig[0]):
                        self._check_expr(arg, scope)
                        t = self.type_of(arg, scope)
                        if not self._compatible_value(ptype, arg, scope):
                            self.error(f"method '{bt}.{mname}' ka argument "
                                       f"{ptype} hai, {t} diya", arg)
                    return
                owner, fn = (None, None)
                if bt in self.structs:
                    owner, fn = self.resolve_method(bt, mname)
                if fn is None:
                    if bt in self.structs:
                        self.error(f"'{bt}' ka method '{mname}' "
                                   f"define nahi hai (struct)", expr,
                                   hint=self._method_hint(bt, mname))
                    self.error(f"'{bt}' ka method '{mname}' "
                               f"define nahi hai (struct)", expr,
                               hint=self._nonstruct_method_hint(bt, mname))
                if len(expr.args) != len(fn.params):
                    self.error(f"method '{bt}{expr.func}' ko "
                               f"{len(fn.params) - 1} argument chahiye, "
                               f"{len(expr.args) - 1} diye", expr)
                for arg, ptype in zip(expr.args[1:], fn.param_types[1:]):
                    self._check_expr(arg, scope)
                    t = self.type_of(arg, scope)
                    if not self._compatible_value(ptype, arg, scope):
                        self.error(f"method '{bt}{expr.func}' ka argument "
                                   f"{ptype} hai, {t} diya", arg)
                return
            fn = self.functions.get(expr.func)
            if fn is None:
                vt = scope.get(expr.func) or self.global_types.get(expr.func)
                if vt:
                    hint = (f"'{expr.func}' is a {vt} variable, not a "
                            f"function: remove (...) or define "
                            f"${expr.func}(...){{...}} (rename one).")
                else:
                    hint = self._fn_hint(expr.func, scope)
                self.error(f"function '{expr.func}' define nahi hai", expr, hint=hint)
            if len(expr.args) != len(fn.params):
                self.error(f"function '{expr.func}' ko {len(fn.params)} argument chahiye, "
                           f"{len(expr.args)} diye", expr)
            for arg, ptype in zip(expr.args, fn.param_types):
                self._check_expr(arg, scope)
                t = self.type_of(arg, scope)
                if not self._compatible_value(ptype, arg, scope):
                    self.error(f"function '{expr.func}' ka argument {ptype} hai, {t} diya", arg)
        elif isinstance(expr, BinOp):
            self._check_expr(expr.left, scope)
            self._check_expr(expr.right, scope)
            lt, rt = self.type_of(expr.left, scope), self.type_of(expr.right, scope)
            if expr.op == "%" and (lt == "float" or rt == "float"):
                self.error("'%' sirf int par chalta hai", expr)
            if self.is_composite(lt) or self.is_composite(rt):
                both = self.is_composite(lt) and self.is_composite(rt) \
                    and lt[:1] == rt[:1]
                lit = isinstance(expr.left, (ArrayLit, MapLit)) or \
                    isinstance(expr.right, (ArrayLit, MapLit))
                if expr.op not in ("+", "==", "!="):
                    self.error(f"array/map par '{expr.op}' nahi chalta (sirf +, ==, !=)", expr)
                elif not both:
                    self.error("array ke saath sirf array, map ke saath sirf "
                               "map jod/tulna sakte ho; ek element ke liye a<<v", expr)
                elif lt != rt and not lit:
                    self.error(f"{lt} aur {rt} array/map nahi jod sakte", expr)
                elif unify(lt, rt) not in (lt, rt):
                    self.error(f"{lt} aur {rt} array/map nahi jod sakte", expr)
            eq_ok = lt == rt or self._compatible(lt, rt) \
                or self._compatible(rt, lt) \
                or (self.is_result(lt) and isinstance(expr.right, Call)
                    and expr.right.func == "bad") \
                or (self.is_result(rt) and isinstance(expr.left, Call)
                    and expr.left.func == "bad")
            if self.is_struct(lt) or self.is_struct(rt):
                if expr.op not in ("==", "!=") or not eq_ok:
                    self.error(f"struct par sirf ==/!= chalta hai, woh bhi same struct se (struct)", expr)
            if self.is_result(lt) or self.is_result(rt) \
                    or self.is_iface(lt) or self.is_iface(rt):
                if expr.op not in ("==", "!=") or not eq_ok:
                    self.error("Result/interface par sirf ==/!= chalta hai, "
                               "woh bhi same type se (struct)", expr)
            if (lt == "string" or rt == "string") and expr.op not in (
                    "+", "==", "!=", "<", "<=", ">", ">="):
                self.error(f"string par '{expr.op}' nahi chalta", expr)
            if expr.op == "+" and (lt == "string") != (rt == "string"):
                self.error(f"string ke saath sirf string jod sakte ho, "
                           f"{rt if lt == 'string' else lt} diya", expr)
            if expr.op in ("<", "<=", ">", ">=") and (lt == "string") != (rt == "string"):
                self.error("string ki tulna sirf string se hoti hai", expr)
        elif isinstance(expr, UnaryOp):
            self._check_expr(expr.operand, scope)
            ot = self.type_of(expr.operand, scope)
            if expr.op == "-" and (ot == "string" or self.is_composite(ot)
                                   or self.is_struct(ot)
                                   or self.is_result(ot)
                                   or self.is_iface(ot)):
                self.error("string/array/map par '-' nahi chalta", expr)


# --------------------------------------------------------------------------
# C code generator
# --------------------------------------------------------------------------
def c_escape(text: str) -> str:
    out = []
    for ch in text:
        if ch == '"': out.append('\\"')
        elif ch == "\\": out.append("\\\\")
        elif ch == "\n": out.append("\\n")
        elif ch == "\t": out.append("\\t")
        elif ch == "\r": out.append("\\r")
        elif ch == "\0": out.append("\\0")
        elif ord(ch) < 32: out.append(f"\\x{ord(ch):02x}")
        else: out.append(ch)
    return "".join(out)


# v8.65: sort runtime C lines per element code (see codegen loop).
_SORT_RUNTIME = {
    'i': [
        'static int kshana_cmp_i(const void *x, const void *y) { long long a = *(const long long *)x, b = *(const long long *)y; return (a > b) - (a < b); }',
        'static void kshana_isort_i(long long *d, long long lo, long long hi) {',
        '    for (long long i = lo + 1; i < hi; i++) {',
        '        long long v = d[i]; long long j = i - 1;',
        '        while (j >= lo && d[j] > v) { d[j + 1] = d[j]; j--; }',
        '        d[j + 1] = v;',
        '    }',
        '}',
        '/* v8.65: LSD radix sort (4x16-bit passes) for int arrays: measured',
        '   ~15x faster than qsort+indirect comparator at 300k elements.',
        '   Sign bit flipped so unsigned digit order = signed order; even',
        '   pass count lands the result back in a->data. malloc failure',
        '   falls back to qsort (never OOM-exits from a sort). */',
        'static void kshana_sort_i(kshana_arr_i *a) {',
        '    if (!a || a->len < 2) return;',
        '    long long n = a->len;',
        '    if (n < 128) { kshana_isort_i(a->data, 0, n); return; }',
        '    long long *aux = (long long *)malloc(sizeof(long long) * (size_t)n);',
        '    size_t *cnt = (size_t *)malloc(sizeof(size_t) * 65536);',
        '    if (!aux || !cnt) { free(aux); free(cnt);',
        '        qsort(a->data, (size_t)n, sizeof(long long), kshana_cmp_i); return; }',
        '    long long *src = a->data, *dst = aux;',
        '    for (int pass = 0; pass < 4; pass++) {',
        '        int sh = pass * 16;',
        '        memset(cnt, 0, sizeof(size_t) * 65536);',
        '        for (long long i = 0; i < n; i++)',
        '            cnt[(((unsigned long long)src[i] ^ 0x8000000000000000ULL) >> sh) & 0xFFFF]++;',
        '        size_t sum = 0;',
        '        for (int i = 0; i < 65536; i++) { size_t c = cnt[i]; cnt[i] = sum; sum += c; }',
        '        for (long long i = 0; i < n; i++) {',
        '            unsigned long long k = (unsigned long long)src[i] ^ 0x8000000000000000ULL;',
        '            dst[cnt[(k >> sh) & 0xFFFF]++] = src[i];',
        '        }',
        '        long long *t = src; src = dst; dst = t;',
        '    }',
        '    free(aux); free(cnt);',
        '}',
    ],
    'f': [
        'static int kshana_cmp_f(const void *x, const void *y) { double a = *(const double *)x, b = *(const double *)y; return (a > b) - (a < b); }',
        'static void kshana_isort_f(double *d, long long lo, long long hi) {',
        '    for (long long i = lo + 1; i < hi; i++) {',
        '        double v = d[i]; long long j = i - 1;',
        '        while (j >= lo && d[j] > v) { d[j + 1] = d[j]; j--; }',
        '        d[j + 1] = v;',
        '    }',
        '}',
        '/* v8.65: inline introsort (median-of-3 Hoare partition, insertion',
        '   sort under 25, qsort fallback past the depth limit) instead of',
        '   qsort with an indirect comparator call per comparison. */',
        'static void kshana_qsort_f(double *d, long long lo, long long hi, int depth) {',
        '    while (hi - lo > 24) {',
        '        if (depth <= 0) { qsort(d + lo, (size_t)(hi - lo), sizeof(double), kshana_cmp_f); return; }',
        '        depth--;',
        '        long long mid = lo + (hi - lo) / 2;',
        '        double x = d[lo], y = d[mid], z = d[hi - 1];',
        '        double piv = (x < y ? (y < z ? y : (x < z ? z : x)) : (x < z ? x : (y < z ? z : y)));',
        '        long long i = lo, j = hi - 1;',
        '        for (;;) {',
        '            while (d[i] < piv) i++;',
        '            while (d[j] > piv) j--;',
        '            if (i >= j) break;',
        '            double t = d[i]; d[i] = d[j]; d[j] = t; i++; j--;',
        '        }',
        '        if (j - lo < hi - i) { kshana_qsort_f(d, lo, j + 1, depth); lo = i; }',
        '        else { kshana_qsort_f(d, i, hi, depth); hi = j + 1; }',
        '    }',
        '    kshana_isort_f(d, lo, hi);',
        '}',
        'static void kshana_sort_f(kshana_arr_f *a) {',
        '    if (!a || a->len < 2) return;',
        '    int depth = 0;',
        '    while ((1LL << depth) < a->len) depth++;',
        '    kshana_qsort_f(a->data, 0, a->len, depth * 2);',
        '}',
    ],
    's': [
        'static int kshana_cmp_s(const void *x, const void *y) { return strcmp(*(const char *const *)x, *(const char *const *)y); }',
        'static void kshana_isort_s(const char * *d, long long lo, long long hi) {',
        '    for (long long i = lo + 1; i < hi; i++) {',
        '        const char * v = d[i]; long long j = i - 1;',
        '        while (j >= lo && strcmp(d[j], v) > 0) { d[j + 1] = d[j]; j--; }',
        '        d[j + 1] = v;',
        '    }',
        '}',
        '/* v8.65: inline introsort (median-of-3 Hoare partition, insertion',
        '   sort under 25, qsort fallback past the depth limit) instead of',
        '   qsort with an indirect comparator call per comparison. */',
        'static void kshana_qsort_s(const char * *d, long long lo, long long hi, int depth) {',
        '    while (hi - lo > 24) {',
        '        if (depth <= 0) { qsort(d + lo, (size_t)(hi - lo), sizeof(const char *), kshana_cmp_s); return; }',
        '        depth--;',
        '        long long mid = lo + (hi - lo) / 2;',
        '        const char *x = d[lo]; const char *y = d[mid]; const char *z = d[hi - 1];',
        '        const char * piv = (strcmp(x, y) < 0 ? (strcmp(y, z) < 0 ? y : (strcmp(x, z) < 0 ? z : x)) : (strcmp(x, z) < 0 ? x : (strcmp(y, z) < 0 ? z : y)));',
        '        long long i = lo, j = hi - 1;',
        '        for (;;) {',
        '            while (strcmp(d[i], piv) < 0) i++;',
        '            while (strcmp(d[j], piv) > 0) j--;',
        '            if (i >= j) break;',
        '            const char * t = d[i]; d[i] = d[j]; d[j] = t; i++; j--;',
        '        }',
        '        if (j - lo < hi - i) { kshana_qsort_s(d, lo, j + 1, depth); lo = i; }',
        '        else { kshana_qsort_s(d, i, hi, depth); hi = j + 1; }',
        '    }',
        '    kshana_isort_s(d, lo, hi);',
        '}',
        'static void kshana_sort_s(kshana_arr_s *a) {',
        '    if (!a || a->len < 2) return;',
        '    int depth = 0;',
        '    while ((1LL << depth) < a->len) depth++;',
        '    kshana_qsort_s(a->data, 0, a->len, depth * 2);',
        '}',
    ],
    'b': [
        'static int kshana_cmp_b(const void *x, const void *y) { int a = *(const int *)x, b = *(const int *)y; return (a > b) - (a < b); }',
        'static void kshana_isort_b(int *d, long long lo, long long hi) {',
        '    for (long long i = lo + 1; i < hi; i++) {',
        '        int v = d[i]; long long j = i - 1;',
        '        while (j >= lo && d[j] > v) { d[j + 1] = d[j]; j--; }',
        '        d[j + 1] = v;',
        '    }',
        '}',
        '/* v8.65: inline introsort (median-of-3 Hoare partition, insertion',
        '   sort under 25, qsort fallback past the depth limit) instead of',
        '   qsort with an indirect comparator call per comparison. */',
        'static void kshana_qsort_b(int *d, long long lo, long long hi, int depth) {',
        '    while (hi - lo > 24) {',
        '        if (depth <= 0) { qsort(d + lo, (size_t)(hi - lo), sizeof(int), kshana_cmp_b); return; }',
        '        depth--;',
        '        long long mid = lo + (hi - lo) / 2;',
        '        int x = d[lo], y = d[mid], z = d[hi - 1];',
        '        int piv = (x < y ? (y < z ? y : (x < z ? z : x)) : (x < z ? x : (y < z ? z : y)));',
        '        long long i = lo, j = hi - 1;',
        '        for (;;) {',
        '            while (d[i] < piv) i++;',
        '            while (d[j] > piv) j--;',
        '            if (i >= j) break;',
        '            int t = d[i]; d[i] = d[j]; d[j] = t; i++; j--;',
        '        }',
        '        if (j - lo < hi - i) { kshana_qsort_b(d, lo, j + 1, depth); lo = i; }',
        '        else { kshana_qsort_b(d, i, hi, depth); hi = j + 1; }',
        '    }',
        '    kshana_isort_b(d, lo, hi);',
        '}',
        'static void kshana_sort_b(kshana_arr_b *a) {',
        '    if (!a || a->len < 2) return;',
        '    int depth = 0;',
        '    while ((1LL << depth) < a->len) depth++;',
        '    kshana_qsort_b(a->data, 0, a->len, depth * 2);',
        '}',
    ],
}


class CodeGen:
    def __init__(self, program: Program, analyzer: Analyzer, debug=False,
                 fast=False, prof=False, cov=False, chkof=False,
                 release=False):
        self.program, self.an = program, analyzer
        self.lines: list[str] = []
        self.scope: dict[str, str] = {}
        self.in_function = False
        self.helpers: dict[tuple, str] = {}
        self.temp_id = 0
        self.debug = debug
        # --fast (v6.6): user fns may inline / tail-call; stack traces
        # become approximate. Default keeps exact frame-walk traces.
        self.fast = fast
        # v6.8: --prof wraps each user function with call/time counters;
        # --coverage emits a hit counter per statement line. Both report
        # to stderr at exit (atexit), keeping program stdout clean.
        self.prof = prof
        self.cov = cov
        # v6.9: --check-overflow (R113 on int +,-,*), --release
        # (unchecked indexing; implies fast at the CLI layer).
        self.chkof = chkof
        self.release = release
        self.cur_fn = ""
        self.owned_str = self._owned_string_vars()
        self.prof_idx = {name: i for i, name in enumerate(analyzer.functions)}
        self.cov_lines = []
        if cov:
            seen = set()
            def cov_walk(node):
                if isinstance(node, (Assign, Print, If, While, ForRange,
                                     ForEach, Return, Break, Continue, Exit,
                                     ExprStmt, PushStmt, IndexAssign,
                                     FieldAssign, Try, Match)):
                    if node.line not in seen:
                        seen.add(node.line)
                        self.cov_lines.append(node.line)
                for v in vars(node).values() if hasattr(node, "__dict__") else []:
                    if isinstance(v, Node):
                        cov_walk(v)
                    elif isinstance(v, list):
                        for item in v:
                            if isinstance(item, Node):
                                cov_walk(item)
                            elif isinstance(item, tuple):
                                for sub in item:
                                    if isinstance(sub, Node):
                                        cov_walk(sub)
            for stmt in program.body:
                cov_walk(stmt)
            self.cov_lines.sort()
        # Stack trace is always on, but via the frame-pointer chain at
        # error time (zero per-call cost; measured fib(35) 24ms both
        # ways, vs 156ms for the old per-call tracking). The tracked
        # array is only maintained for --debug enter/line prints.
        self.track = debug
        self.try_ct = 0          # compile-time ?? nesting (for break/return)
        self.loop_try: list = []  # try_ct at each enclosing loop entry
        self.fn_has_try = False
        self.ret_type = "void"
        self.comp_types: list = []

    def c_type(self, t: str) -> str:
        if t in self.an.structs:
            return f"ks_{t}"
        if t in self.an.ifaces:
            return f"ks_iface_{t}"
        if self.an.is_array(t):
            return f"kshana_arr_{self.arr_code(t)} *"
        if self.an.is_map(t):
            return f"kshana_map_{self.arr_code(t)} *"
        if self.an.is_result(t):
            return f"ks_res_{self.arr_code(t)} *"
        return C_TYPES[t]

    def c_default(self, t: str) -> str:
        if t in self.an.structs or t in self.an.ifaces:
            return "{0}"
        if self.an.is_composite(t) or self.an.is_result(t):
            return "NULL"
        return C_DEFAULTS[t]

    def default_expr(self, t: str) -> str:
        d = self.c_default(t)
        if t in self.an.structs:
            return f"(ks_{t}){{0}}"
        if t in self.an.ifaces:
            return f"(ks_iface_{t}){{0}}"
        return d

    def arr_code(self, t: str) -> str:
        """Runtime suffix: ai->i, aTask->Task, aai->ai, mi->i, mai->ai.
        Int-key maps get an n_ prefix so ni and mni do not collide."""
        return "n_" + t[1:] if t[:1] == "n" else t[1:]

    def print_fn(self, t: str) -> str:
        if t in self.an.structs:
            return f"kshana_print_{t}"
        if t in self.an.ifaces:
            return f"kshana_print_iface_{t}"
        if self.an.is_result(t):
            return f"kshana_print_res_{self.arr_code(t)}"
        if self.an.is_map(t):
            return f"kshana_print_map_{self.arr_code(t)}"
        if t in ARRAY_TYPES:
            return f"kshana_print_{self.arr_code(t)}"
        return f"kshana_print_arr_{self.arr_code(t)}"

    def eq_fn(self, t: str) -> str:
        if t in self.an.structs:
            return f"kshana_eq_{t}"
        if t in self.an.ifaces:
            return f"kshana_eq_iface_{t}"
        if self.an.is_result(t):
            return f"kshana_eq_res_{self.arr_code(t)}"
        if self.an.is_map(t):
            return f"kshana_eq_map_{self.arr_code(t)}"
        if t in ARRAY_TYPES:
            return f"kshana_eq_{self.arr_code(t)}"
        return f"kshana_eq_arr_{self.arr_code(t)}"

    def eq_expr(self, t: str, a: str, b: str) -> str:
        if t == "string":
            return f"strcmp({a}, {b}) == 0"
        if t in self.an.structs or t in self.an.ifaces \
                or self.an.is_composite(t) or self.an.is_result(t):
            return f"{self.eq_fn(t)}({a}, {b})"
        return f"{a} == {b}"

    def cast(self, t: str, code: str) -> str:
        if t in self.an.structs or t in self.an.ifaces:
            return code
        return f"({self.c_type(t)})({code})"

    def iface_impls(self, iname) -> list:
        """Structs satisfying the interface, definition order = tags."""
        return [n for n in self.an.structs if self.an.satisfies(n, iname)]

    def collect_types(self) -> list:
        """Every composite (array/map) type the program uses, sorted by
        (length, name) so subtypes are emitted before their containers.
        Sources are exactly the ones the KSHANA-written compiler can see:
        globals, params/returns, struct fields, annotations, and the
        type of every AST node."""
        found = set()
        def add(t):
            if self.an.is_composite(t) or self.an.is_result(t):
                found.add(t)
        for t in self.an.global_types.values():
            add(t)
        for fn in self.an.functions.values():
            add(fn.return_type)
            for t in fn.param_types:
                add(t)
        for sname in self.an.structs:
            for _, ft in self.an.struct_fields[sname]:
                add(ft)
        for info in self.an.ifaces.values():
            for _mn, ptypes, ret in info["methods"]:
                add(ret)
                for t in ptypes:
                    add(t)
        def walk(node, scope):
            if isinstance(node, Assign) and node.annotation:
                add(node.annotation)
            try:
                add(self.an.type_of(node, scope))
            except Exception:
                pass
            for v in vars(node).values() if hasattr(node, "__dict__") else []:
                if isinstance(v, Node):
                    walk(v, scope)
                elif isinstance(v, list):
                    for item in v:
                        if isinstance(item, Node):
                            walk(item, scope)
                        elif isinstance(item, tuple):
                            for sub in item:
                                if isinstance(sub, Node):
                                    walk(sub, scope)
                                elif isinstance(sub, list):
                                    for s2 in sub:
                                        if isinstance(s2, Node):
                                            walk(s2, scope)
        for stmt in self.program.body:
            scope = (self.an.local_types[id(stmt)]
                     if isinstance(stmt, FuncDef) else self.an.main_types)
            walk(stmt, scope)
        changed = True
        while changed:
            changed = False
            for t in list(found):
                e = self.an.elem_of(t)
                if (self.an.is_composite(e) or self.an.is_result(e)) \
                        and e not in found:
                    found.add(e)
                    changed = True
        return sorted(found, key=lambda t: (len(t), t))

    def emit(self, text="", indent=0):
        self.lines.append("    " * indent + text)


    def _emit_runtime(self):
        """C runtime: arrays (reference semantics), bounds-checked index
        with JSON error on stderr, string ops, stdin input, conversions."""
        e = self.emit
        # Arena allocator: every runtime allocation is tracked and freed
        # at process exit (atexit in main).  No per-object free during the
        # run -- deliberate for agent-sized programs; OOM is a structured
        # R102 error instead of a NULL dereference.
        e('static char *kshana_rt_chunk = NULL; static size_t kshana_rt_chunk_left = 0;')
        e('static void **kshana_rt_chunks = NULL; static size_t kshana_rt_nchunks = 0; static size_t kshana_rt_chunks_cap = 0;')
        e('static pthread_mutex_t kshana_rt_alloc_mu = PTHREAD_MUTEX_INITIALIZER;')
        e('static long long kshana_rt_allocs = 0;')
        e('static long long kshana_rt_live_bytes = 0;')
        e('static long long kshana_rt_peak_chunks = 0;')
        e('static long long kshana_rt_resets = 0;')
        e('static long long kshana_rt_freed_bytes = 0;')
        e('static size_t *kshana_rt_chunk_sizes = NULL;')
        e('/* Chunk free-list cache (v7.7): memreset returns standard 1 MiB')
        e('   chunks here (max 8) instead of free(), so a mark/reset loop')
        e('   reuses the same pages instead of malloc/free churn. */')
        e('static void *kshana_rt_chunk_cache[8];')
        e('static int kshana_rt_chunk_cache_n = 0;')
        e('/* String length cache (v8.50): s[i]/ord(s,i)/s[a:b]/|s| each strlen()d')
        e('   the whole string, so char loops over a large input were O(n^2)')
        e('   (kjson parse of 50k strings: seconds). 64-entry thread-local cache')
        e('   keyed by pointer, VALIDATED on hit (s[n]==0 and s[n-1]!=0, strings')
        e('   carry no embedded NUL) so builder appends / pointer reuse after')
        e('   memreset are detected and recomputed; memreset and str_append also')
        e('   (v8.51: 8 slots collided constantly -- a parser alternating')
        e('   ord(bigsrc) with ord(small) evicted bigsrc every call and')
        e('   re-strlened megabytes per char; 64 slots + mixed hash fix it.)')
        e('   invalidate explicitly. Length only -- content is never cached. */')
        e('static _Thread_local const char *kshana_slen_ptr[64];')
        e('static _Thread_local long long kshana_slen_len[64];')
        e('/* Dedicated 4-slot cache for long strings (>=256 bytes) so short literals')
        e('   cannot evict a large parser input on a 64-slot hash collision. */')
        e('static _Thread_local const char *kshana_slen_big_ptr[4];')
        e('static _Thread_local long long kshana_slen_big_len[4];')
        e('static _Thread_local unsigned kshana_slen_big_next;')
        e('static long long kshana_slen(const char *s) {')
        e('    unsigned k = (unsigned)((((uintptr_t)s >> 4) ^ ((uintptr_t)s >> 10)) & 63);')
        e('    if (kshana_slen_ptr[k] == s) {')
        e('        long long n = kshana_slen_len[k];')
        e('        if (s[n] == 0 && (n == 0 || s[n - 1] != 0)) return n;')
        e('    }')
        e('    for (int j = 0; j < 4; j++) {')
        e('        if (kshana_slen_big_ptr[j] == s) {')
        e('            long long n = kshana_slen_big_len[j];')
        e('            if (s[n] == 0 && (n == 0 || s[n - 1] != 0)) return n;')
        e('        }')
        e('    }')
        e('    long long n = (long long)strlen(s);')
        e('    kshana_slen_ptr[k] = s; kshana_slen_len[k] = n;')
        e('    if (n >= 256) {')
        e('        int slot = -1;')
        e('        for (int j = 0; j < 4; j++) { if (kshana_slen_big_ptr[j] == s) { slot = j; break; } }')
        e('        if (slot < 0) { slot = (int)(kshana_slen_big_next & 3); kshana_slen_big_next++; }')
        e('        kshana_slen_big_ptr[slot] = s; kshana_slen_big_len[slot] = n;')
        e('    }')
        e('    return n;')
        e('}')
        e('static void kshana_slen_invalidate_all(void) {')
        e('    for (int k = 0; k < 64; k++) kshana_slen_ptr[k] = NULL;')
        e('    for (int j = 0; j < 4; j++) kshana_slen_big_ptr[j] = NULL;')
        e('}')
        e('static void kshana_slen_invalidate(const char *s) {')
        e('    unsigned k = (unsigned)((((uintptr_t)s >> 4) ^ ((uintptr_t)s >> 10)) & 63);')
        e('    if (kshana_slen_ptr[k] == s) kshana_slen_ptr[k] = NULL;')
        e('    for (int j = 0; j < 4; j++) { if (kshana_slen_big_ptr[j] == s) kshana_slen_big_ptr[j] = NULL; }')
        e('}')
        e('/* Arena debug (v7.4): KSHANA_MEM_DEBUG=1 enables per-allocation')
        e('   header magic + tail canary + registry, and memreset() poisons')
        e('   freed arena bytes with 0xDD so use-after-reset reads garbage')
        e('   instead of stale data. memcheck() verifies live canaries.')
        e('   Off by default: zero registry/canary cost in production. */')
        e('static int kshana_mem_debug = -1;')
        e('static long long kshana_mem_poisoned_bytes = 0;')
        e('static long long kshana_mem_poisoned_allocs = 0;')
        e('typedef struct { char *ptr; size_t n; } kshana_memreg;')
        e('static kshana_memreg *kshana_memregs = NULL;')
        e('static size_t kshana_memregs_n = 0; static size_t kshana_memregs_cap = 0;')
        e('static int kshana_memdbg(void) {')
        e('if (kshana_mem_debug < 0) { const char *v = getenv("KSHANA_MEM_DEBUG"); kshana_mem_debug = (v && v[0] && v[0] != \'0\') ? 1 : 0; }', 1)
        e('return kshana_mem_debug;', 1)
        e('}')
        e('static void kshana_oom(void) {')
        e('fprintf(stderr, "{\\"ok\\":false,\\"error\\":{\\"code\\":\\"R102\\",\\"message\\":\\"out of memory\\"}}\\n");', 1)
        e('exit(1);', 1)
        e('}')
        e('static void *kshana_alloc2(size_t n, int zero) {')
        e('if (n > (size_t)-1 / 2) kshana_oom();', 1)
        e('pthread_mutex_lock(&kshana_rt_alloc_mu);', 1)
        e('size_t need = ((n ? n : 1) + 31) & ~(size_t)15; if (kshana_memdbg()) need += 16;', 1)
        e('kshana_rt_allocs++; kshana_rt_live_bytes += (long long)need;', 1)
        e('if (need > kshana_rt_chunk_left) {', 1)
        e('        size_t cs = need > 1048576 ? need : 1048576;')
        e('        if (cs == 1048576 && kshana_rt_chunk_cache_n > 0) kshana_rt_chunk = (char *)kshana_rt_chunk_cache[--kshana_rt_chunk_cache_n];')
        e('        else { kshana_rt_chunk = (char *)malloc(cs); if (!kshana_rt_chunk) kshana_oom(); }')
        e('if (kshana_rt_nchunks == kshana_rt_chunks_cap) { kshana_rt_chunks_cap = kshana_rt_chunks_cap ? kshana_rt_chunks_cap * 2 : 64; kshana_rt_chunks = (void **)realloc(kshana_rt_chunks, sizeof(void *) * kshana_rt_chunks_cap); if (!kshana_rt_chunks) kshana_oom(); }', 2)
        e('kshana_rt_chunks[kshana_rt_nchunks] = kshana_rt_chunk; kshana_rt_chunk_sizes = (size_t *)realloc(kshana_rt_chunk_sizes, sizeof(size_t) * kshana_rt_chunks_cap); if (!kshana_rt_chunk_sizes) kshana_oom(); kshana_rt_chunk_sizes[kshana_rt_nchunks++] = cs; kshana_rt_chunk_left = cs;', 2)
        e('if ((long long)kshana_rt_nchunks > kshana_rt_peak_chunks) kshana_rt_peak_chunks = (long long)kshana_rt_nchunks;', 2)
        e('}', 1)
        e('char *raw = kshana_rt_chunk; kshana_rt_chunk += need; kshana_rt_chunk_left -= need;', 1)
        e('*(size_t *)raw = n; if (zero) memset(raw + 16, 0, n);', 1)
        e('if (kshana_mem_debug == 1) {', 1)
        e('unsigned long long magic = 0x4B5348414E414D47ULL;', 2)
        e('memcpy(raw + 8, &magic, 8);', 2)
        e('unsigned long long canary = magic ^ (unsigned long long)n;', 2)
        e('memcpy(raw + 16 + n, &canary, 8);', 2)
        e('if (kshana_memregs_n == kshana_memregs_cap) { kshana_memregs_cap = kshana_memregs_cap ? kshana_memregs_cap * 2 : 1024; kshana_memregs = (kshana_memreg *)realloc(kshana_memregs, sizeof(kshana_memreg) * kshana_memregs_cap); if (!kshana_memregs) kshana_oom(); }', 2)
        e('kshana_memregs[kshana_memregs_n].ptr = raw + 16; kshana_memregs[kshana_memregs_n].n = n; kshana_memregs_n++;', 2)
        e('}', 1)
        e('pthread_mutex_unlock(&kshana_rt_alloc_mu); return raw + 16;', 1)
        e('}')
        e('static void *kshana_realloc(void *old, size_t n) {')
        e('if (!old) return kshana_alloc(n);', 1)
        e('size_t oldn = *(size_t *)((char *)old - 16);', 1)
        e('void *ptr = kshana_alloc_raw(n);', 1)
        e('memcpy(ptr, old, oldn < n ? oldn : n); return ptr;', 1)
        e('}')
        e('/* Owned-buffer registry (v8.3): malloc buffers behind arrays')
        e('   (kshana_grow) and string builders (kshana_str_append) are')
        e('   registered with a sequence number. memmark records the')
        e('   sequence; memreset frees buffers registered after the mark')
        e('   and compacts the registry. Contract (same as arena')
        e('   pointers): a buffer first allocated after the mark must not')
        e('   be used after reset -- grow pre-mark arrays before marking')
        e('   if they must survive. Buffers registered before the mark')
        e('   are never freed by reset. */')
        e('typedef struct { char *buf; size_t len; size_t cap; } kshana_strb;')
        e('static kshana_strb kshana_strb_table[1024];')
        e('static pthread_mutex_t kshana_strb_mu = PTHREAD_MUTEX_INITIALIZER;')
        e('/* v8.51: builder table is hash-indexed by buffer pointer (open')
        e('   addressing, tombstone deletes). It was a 1024-entry linear scan')
        e('   per append/seal: once returned accumulators became builders,')
        e('   parsers doing 100k small appends paid 100M slot checks. */')
        e('#define kshana_strb_tomb ((char *)(uintptr_t)-1)')
        e('static int kshana_strb_live = 0;')
        e('static int kshana_strb_tombs = 0;')
        e('static unsigned kshana_strb_hash(const char *p) {')
        e('    return (unsigned)((((uintptr_t)p >> 4) ^ ((uintptr_t)p >> 10)) & 1023);')
        e('}')
        e('static int kshana_strb_find(const char *a) {')
        e('    unsigned h = kshana_strb_hash(a);')
        e('    for (int k = 0; k < 1024; k++) {')
        e('        char *b = kshana_strb_table[(h + k) & 1023].buf;')
        e('        if (b == a) return (int)((h + k) & 1023);')
        e('        if (!b) return -1;')
        e('    }')
        e('    return -1;')
        e('}')
        e('static void kshana_strb_insert(char *buf, size_t len, size_t cap) {')
        e('    unsigned h = kshana_strb_hash(buf);')
        e('    for (int k = 0; k < 1024; k++) {')
        e('        kshana_strb *s = &kshana_strb_table[(h + k) & 1023];')
        e('        if (!s->buf || s->buf == kshana_strb_tomb) {')
        e('            if (s->buf == kshana_strb_tomb) kshana_strb_tombs--;')
        e('            s->buf = buf; s->len = len; s->cap = cap;')
        e('            kshana_strb_live++;')
        e('            return;')
        e('        }')
        e('    }')
        e('}')
        e('static void kshana_strb_remove(const char *a) {')
        e('    int slot = kshana_strb_find(a);')
        e('    if (slot < 0) return;')
        e('    kshana_strb_table[slot].buf = kshana_strb_tomb;')
        e('    kshana_strb_table[slot].len = 0;')
        e('    kshana_strb_table[slot].cap = 0;')
        e('    kshana_strb_live--;')
        e('    kshana_strb_tombs++;')
        e('    if (kshana_strb_tombs > 512) {')
        e('        /* compact: tombstones otherwise lengthen every probe */')
        e('        kshana_strb keep[1024];')
        e('        int n = 0;')
        e('        for (int k = 0; k < 1024; k++)')
        e('            if (kshana_strb_table[k].buf && kshana_strb_table[k].buf != kshana_strb_tomb)')
        e('                keep[n++] = kshana_strb_table[k];')
        e('        for (int k = 0; k < 1024; k++) kshana_strb_table[k].buf = NULL;')
        e('        kshana_strb_live = 0;')
        e('        kshana_strb_tombs = 0;')
        e('        for (int k = 0; k < n; k++)')
        e('            kshana_strb_insert(keep[k].buf, keep[k].len, keep[k].cap);')
        e('    }')
        e('}')
        e('typedef struct { void *ptr; long long seq; size_t bytes; } kshana_owned;')
        e('static kshana_owned *kshana_owned_list = NULL;')
        e('static size_t kshana_owned_n = 0; static size_t kshana_owned_cap = 0;')
        e('static long long kshana_owned_seq = 0;')
        e('static int kshana_marks_active = 0;')
        e('/* ptr -> registry index hash (open addressing, index+1 stored,')
        e('   0 = empty). Keeps register O(1): a linear scan made compiler')
        e('   self-check quadratic (bench regression, v8.3). */')
        e('static long long *kshana_owned_hash = NULL;')
        e('static size_t kshana_owned_hash_cap = 0;')
        e('static size_t kshana_owned_hashfn(void *p) {')
        e('    unsigned long long x = (unsigned long long)(uintptr_t)p >> 4;')
        e('    x ^= x >> 30; x *= 0xbf58476d1ce4e5b9ULL; x ^= x >> 27; x *= 0x94d049bb133111ebULL; x ^= x >> 31;')
        e('    return (size_t)(x >> 32);')
        e('}')
        e('static void kshana_owned_rehash(void) {')
        e('    free(kshana_owned_hash);')
        e('    kshana_owned_hash_cap = 1024;')
        e('    while (kshana_owned_hash_cap < kshana_owned_n * 4) kshana_owned_hash_cap *= 2;')
        e('    kshana_owned_hash = (long long *)calloc(kshana_owned_hash_cap, sizeof(long long));')
        e('    if (!kshana_owned_hash) kshana_oom();')
        e('    for (size_t k = 0; k < kshana_owned_n; k++) {')
        e('        size_t h = kshana_owned_hashfn(kshana_owned_list[k].ptr) & (kshana_owned_hash_cap - 1);')
        e('        while (kshana_owned_hash[h]) h = (h + 1) & (kshana_owned_hash_cap - 1);')
        e('        kshana_owned_hash[h] = (long long)k + 1;')
        e('    }')
        e('}')
        e('/* hash slots: 0 = empty, -1 = tombstone, else index+1 */')
        e('static long long kshana_owned_find(void *p) {')
        e('    if (!kshana_owned_hash_cap) return -1;')
        e('    size_t h = kshana_owned_hashfn(p) & (kshana_owned_hash_cap - 1);')
        e('    while (kshana_owned_hash[h]) {')
        e('        if (kshana_owned_hash[h] > 0) {')
        e('            long long idx = kshana_owned_hash[h] - 1;')
        e('            if (kshana_owned_list[idx].ptr == p) return idx;')
        e('        }')
        e('        h = (h + 1) & (kshana_owned_hash_cap - 1);')
        e('    }')
        e('    return -1;')
        e('}')
        e('static void kshana_owned_hash_insert(void *p, long long idx) {')
        e('    size_t h = kshana_owned_hashfn(p) & (kshana_owned_hash_cap - 1);')
        e('    while (kshana_owned_hash[h] > 0) h = (h + 1) & (kshana_owned_hash_cap - 1);')
        e('    kshana_owned_hash[h] = idx + 1;')
        e('}')
        e('static void kshana_owned_hash_remove(void *p) {')
        e('    size_t h = kshana_owned_hashfn(p) & (kshana_owned_hash_cap - 1);')
        e('    while (kshana_owned_hash[h]) {')
        e('        if (kshana_owned_hash[h] > 0 &&')
        e('            kshana_owned_list[kshana_owned_hash[h] - 1].ptr == p) {')
        e('            kshana_owned_hash[h] = -1;')
        e('            return;')
        e('        }')
        e('        h = (h + 1) & (kshana_owned_hash_cap - 1);')
        e('    }')
        e('}')
        e('static void kshana_owned_register(void *oldp, void *newp, size_t bytes) {')
        e('    if (oldp && oldp == newp) {')
        e('        pthread_mutex_lock(&kshana_rt_alloc_mu);')
        e('        long long idx = kshana_owned_find(oldp);')
        e('        if (idx >= 0) kshana_owned_list[idx].bytes = bytes;')
        e('        pthread_mutex_unlock(&kshana_rt_alloc_mu);')
        e('        return;')
        e('    }')
        e('    if (!kshana_owned_n && !kshana_marks_active) return;')
        e('    if (!oldp && !kshana_marks_active) return;')
        e('    pthread_mutex_lock(&kshana_rt_alloc_mu);')
        e('    if (oldp) {')
        e('        long long idx = kshana_owned_find(oldp);')
        e('        if (idx < 0) { pthread_mutex_unlock(&kshana_rt_alloc_mu); return; }')
        e('        if (idx >= 0) {')
        e('            kshana_owned_hash_remove(oldp);')
        e('            kshana_owned_list[idx].ptr = newp;')
        e('            kshana_owned_list[idx].bytes = bytes;')
        e('            kshana_owned_hash_insert(newp, idx);')
        e('            pthread_mutex_unlock(&kshana_rt_alloc_mu);')
        e('            return;')
        e('        }')
        e('    }')
        e('    if (kshana_owned_n == kshana_owned_cap) {')
        e('        kshana_owned_cap = kshana_owned_cap ? kshana_owned_cap * 2 : 256;')
        e('        kshana_owned_list = (kshana_owned *)realloc(kshana_owned_list, sizeof(kshana_owned) * kshana_owned_cap);')
        e('        if (!kshana_owned_list) kshana_oom();')
        e('    }')
        e('    kshana_owned_list[kshana_owned_n].ptr = newp;')
        e('    kshana_owned_list[kshana_owned_n].seq = ++kshana_owned_seq;')
        e('    kshana_owned_list[kshana_owned_n].bytes = bytes;')
        e('    kshana_owned_n++;')
        e('    if (!kshana_owned_hash_cap || kshana_owned_n * 2 > kshana_owned_hash_cap) {')
        e('        kshana_owned_rehash();')
        e('    } else {')
        e('        size_t h = kshana_owned_hashfn(newp) & (kshana_owned_hash_cap - 1);')
        e('        while (kshana_owned_hash[h]) h = (h + 1) & (kshana_owned_hash_cap - 1);')
        e('        kshana_owned_hash[h] = (long long)kshana_owned_n;')
        e('    }')
        e('    pthread_mutex_unlock(&kshana_rt_alloc_mu);')
        e('}')
        e('static long long kshana_owned_free_after(long long seq) {')
        e('    long long freed = 0;')
        e('    size_t w = 0;')
        e('    for (size_t k = 0; k < kshana_owned_n; k++) {')
        e('        if (kshana_owned_list[k].seq > seq) {')
        e('            freed += (long long)kshana_owned_list[k].bytes;')
        e('            for (int s = 0; s < 1024; s++)')
        e('                if (kshana_strb_table[s].buf == (char *)kshana_owned_list[k].ptr) {')
        e('                    kshana_strb_table[s].buf = kshana_strb_tomb;')
        e('                    kshana_strb_live--; kshana_strb_tombs++;')
        e('                    kshana_strb_table[s].len = 0;')
        e('                    kshana_strb_table[s].cap = 0;')
        e('                }')
        e('            free(kshana_owned_list[k].ptr);')
        e('        } else {')
        e('            kshana_owned_list[w++] = kshana_owned_list[k];')
        e('        }')
        e('    }')
        e('    kshana_owned_n = w;')
        e('    kshana_owned_rehash();')
        e('    return freed;')
        e('}')
        e('/* Array backing buffers: first growth mallocs, later growths realloc')
        e('   (freeing the old buffer) instead of leaking arena copies (v6.9). */')
        e('static void *kshana_grow(void *data, int *owned, size_t elem, long long len, long long cap) {')
        e('    if (*owned) {')
        e('        void *nd = realloc(data, elem * (size_t)cap);')
        e('        if (!nd) kshana_oom();')
        e('        kshana_owned_register(data, nd, elem * (size_t)cap);')
        e('        return nd;')
        e('    }')
        e('    void *nd = malloc(elem * (size_t)cap);')
        e('    if (!nd) kshana_oom();')
        e('    if (data && len > 0) memcpy(nd, data, elem * (size_t)len);')
        e('    *owned = 1;')
        e('    kshana_owned_register(NULL, nd, elem * (size_t)cap);')
        e('    return nd;')
        e('}')
        e('static void *kshana_alloc(size_t n) { return kshana_alloc2(n, 1); }')
        e('static void *kshana_alloc_raw(size_t n) { return kshana_alloc2(n, 0); }')
        e('static void kshana_arena_free(void) {')
        e('    for (size_t k = 0; k < kshana_owned_n; k++) free(kshana_owned_list[k].ptr);')
        e('    free(kshana_owned_list); kshana_owned_list = NULL; kshana_owned_n = 0;')
        e('    for (size_t k = 0; k < kshana_rt_nchunks; k++) free(kshana_rt_chunks[k]);')
        e('    for (int k = 0; k < kshana_rt_chunk_cache_n; k++) free(kshana_rt_chunk_cache[k]); kshana_rt_chunk_cache_n = 0;')
        e('    free(kshana_rt_chunks); kshana_rt_chunks = NULL; kshana_rt_nchunks = 0; kshana_rt_chunk = NULL; kshana_rt_chunk_left = 0;')
        e('}')
        e('/* Arena scoped reset + stats (v7.3): memmark()/memreset() roll the')
        e('   arena back to a mark, freeing whole chunks allocated after it.')
        e('   Caller contract: no live arena pointer from after the mark may be')
        e('   used after reset, and no other thread may allocate or hold arena')
        e('   pointers across the reset. Owned malloc buffers (array backing')
        e('   buffers, string builders) registered after the mark are freed')
        e('   by reset too (v8.3); buffers registered before it survive. */')
        e('typedef struct { int used; long long seq; size_t nchunks; char *chunk; size_t left; long long live; long long owned_seq; } kshana_mark;')
        e('static kshana_mark kshana_marks[64];')
        e('static long long kshana_mark_seq = 0;')
        e('static long long kshana_memmark(void) {')
        e('    pthread_mutex_lock(&kshana_rt_alloc_mu);')
        e('    long long h = -1;')
        e('    for (int k = 0; k < 64; k++) if (!kshana_marks[k].used) {')
        e('        kshana_marks[k].used = 1; kshana_marks[k].seq = ++kshana_mark_seq;')
        e('        kshana_marks[k].nchunks = kshana_rt_nchunks;')
        e('        kshana_marks[k].chunk = kshana_rt_chunk;')
        e('        kshana_marks[k].left = kshana_rt_chunk_left;')
        e('        kshana_marks[k].live = kshana_rt_live_bytes;')
        e('        kshana_marks[k].owned_seq = kshana_owned_seq;')
        e('        kshana_marks_active++;')
        e('        h = k + 1; break;')
        e('    }')
        e('    pthread_mutex_unlock(&kshana_rt_alloc_mu);')
        e('    return h;')
        e('}')
        e('static long long kshana_memreset(long long h) {')
        e('    if (kshana_hush_flag) return 0;')
        e('    kshana_slen_invalidate_all();')
        e('    if (h < 1 || h > 64) return -1;')
        e('    pthread_mutex_lock(&kshana_rt_alloc_mu);')
        e('    kshana_mark *m = &kshana_marks[h - 1];')
        e('    if (!m->used) { pthread_mutex_unlock(&kshana_rt_alloc_mu); return -1; }')
        e('    long long freed = kshana_rt_live_bytes - m->live;')
        e('    if (freed < 0) freed = 0;')
        e('    if (kshana_mem_debug == 1) {')
        e('        /* poison [mark, chunk-end) of the mark chunk + whole later chunks */')
        e('        if (m->chunk) { memset(m->chunk, 0xDD, m->left); kshana_mem_poisoned_bytes += (long long)m->left; }')
        e('        for (size_t k = m->nchunks; k < kshana_rt_nchunks; k++) {')
        e('            /* the mark chunk itself is chunks[m->nchunks-1] when nchunks>0 and')
        e('               m->chunk points inside it; later chunks start at m->nchunks,')
        e('               except when the mark was taken before any chunk existed. */')
        e('            memset(kshana_rt_chunks[k], 0xDD, kshana_rt_chunk_sizes[k]);')
        e('            kshana_mem_poisoned_bytes += (long long)kshana_rt_chunk_sizes[k];')
        e('        }')
        e('        for (size_t k = 0; k < kshana_memregs_n; k++) {')
        e('            char *p = kshana_memregs[k].ptr;')
        e('            if (!p) continue;')
        e('            int dead = 0;')
        e('            if (m->chunk && p - 16 >= m->chunk && p - 16 < m->chunk + (long long)m->left) dead = 1;')
        e('            for (size_t c = m->nchunks; c < kshana_rt_nchunks && !dead; c++)')
        e('                if (p - 16 >= (char *)kshana_rt_chunks[c] && p - 16 < (char *)kshana_rt_chunks[c] + (long long)kshana_rt_chunk_sizes[c]) dead = 1;')
        e('            if (dead) { kshana_memregs[k].ptr = NULL; kshana_mem_poisoned_allocs++; }')
        e('        }')
        e('        /* compact the registry so reset loops do not grow it (v7.7) */')
        e('        size_t w = 0;')
        e('        for (size_t k = 0; k < kshana_memregs_n; k++)')
        e('            if (kshana_memregs[k].ptr) kshana_memregs[w++] = kshana_memregs[k];')
        e('        kshana_memregs_n = w;')
        e('    }')
        e('    for (size_t k = m->nchunks; k < kshana_rt_nchunks; k++) {')
        e('        if (kshana_rt_chunk_sizes[k] == 1048576 && kshana_rt_chunk_cache_n < 8)')
        e('            kshana_rt_chunk_cache[kshana_rt_chunk_cache_n++] = kshana_rt_chunks[k];')
        e('        else free(kshana_rt_chunks[k]);')
        e('    }')
        e('    freed += kshana_owned_free_after(m->owned_seq);')
        e('    kshana_rt_nchunks = m->nchunks;')
        e('    kshana_rt_chunk = m->chunk;')
        e('    kshana_rt_chunk_left = m->left;')
        e('    kshana_rt_live_bytes = m->live;')
        e('    kshana_rt_resets++;')
        e('    kshana_rt_freed_bytes += freed;')
        e('    for (int k = 0; k < 64; k++)')
        e('        if (kshana_marks[k].used && kshana_marks[k].seq >= m->seq) { kshana_marks[k].used = 0; kshana_marks_active--; }')
        e('    pthread_mutex_unlock(&kshana_rt_alloc_mu);')
        e('    return freed;')
        e('}')
        e('static const char *kshana_memstat(void) {')
        e('    pthread_mutex_lock(&kshana_rt_alloc_mu);')
        e('    long long allocs = kshana_rt_allocs, live = kshana_rt_live_bytes;')
        e('    long long chunks = (long long)kshana_rt_nchunks, peak = kshana_rt_peak_chunks;')
        e('    long long resets = kshana_rt_resets, freed = kshana_rt_freed_bytes;')
        e('    long long owned_n = (long long)kshana_owned_n, owned_bytes = 0;')
        e('    for (size_t k = 0; k < kshana_owned_n; k++) owned_bytes += (long long)kshana_owned_list[k].bytes;')
        e('    pthread_mutex_unlock(&kshana_rt_alloc_mu);')
        e('    char *r = (char *)kshana_alloc_raw(256);')
        e('    snprintf(r, 256, "{\\\"allocs\\\":%lld,\\\"live_bytes\\\":%lld,\\\"chunks\\\":%lld,\\\"peak_chunks\\\":%lld,\\\"resets\\\":%lld,\\\"freed_bytes\\\":%lld,\\\"owned_buffers\\\":%lld,\\\"owned_bytes\\\":%lld}", allocs, live, chunks, peak, resets, freed, owned_n, owned_bytes);')
        e('    return r;')
        e('}')
        e('static const char *kshana_memcheck(void) {')
        e('    long long checked = 0, violations = 0, registered = 0;')
        e('    int dbg = kshana_memdbg();')
        e('    pthread_mutex_lock(&kshana_rt_alloc_mu);')
        e('    registered = (long long)kshana_memregs_n;')
        e('    if (dbg) {')
        e('        for (size_t k = 0; k < kshana_memregs_n; k++) {')
        e('            char *p = kshana_memregs[k].ptr;')
        e('            if (!p) continue;')
        e('            checked++;')
        e('            unsigned long long magic = 0, canary = 0;')
        e('            memcpy(&magic, p - 8, 8);')
        e('            memcpy(&canary, p + kshana_memregs[k].n, 8);')
        e('            if (magic != 0x4B5348414E414D47ULL) violations++;')
        e('            else if (canary != (magic ^ (unsigned long long)kshana_memregs[k].n)) violations++;')
        e('            else if (*(size_t *)(p - 16) != kshana_memregs[k].n) violations++;')
        e('        }')
        e('    }')
        e('    long long pb = kshana_mem_poisoned_bytes, pa = kshana_mem_poisoned_allocs;')
        e('    pthread_mutex_unlock(&kshana_rt_alloc_mu);')
        e('    char *r = (char *)kshana_alloc_raw(256);')
        e('    snprintf(r, 256, "{\\\"debug\\\":%d,\\\"checked\\\":%lld,\\\"violations\\\":%lld,\\\"poisoned_bytes\\\":%lld,\\\"poisoned_allocs\\\":%lld,\\\"registered\\\":%lld}", dbg, checked, violations, pb, pa, registered);')
        e('    return r;')
        e('}')
        e('static void kshana_mem_report(void) {')
        e('    fprintf(stderr, "{\\"kshana_mem\\":%s}\\n", kshana_memstat());')
        e('}')
        e('/* Thread-local string slots (v7.3): tlsset/tlsget, 32 keys per thread.')
        e('   Values are stored by pointer (arena strings live until reset/exit). */')
        e('static _Thread_local const char *kshana_tls_keys[32];')
        e('static _Thread_local const char *kshana_tls_vals[32];')
        e('static int kshana_tlsset(const char *key, const char *val) {')
        e('    int slot = -1;')
        e('    for (int k = 0; k < 32; k++) {')
        e('        if (kshana_tls_keys[k] && strcmp(kshana_tls_keys[k], key) == 0) { slot = k; break; }')
        e('        if (!kshana_tls_keys[k] && slot < 0) slot = k;')
        e('    }')
        e('    if (slot < 0) return 0;')
        e('    kshana_tls_keys[slot] = key; kshana_tls_vals[slot] = val;')
        e('    return 1;')
        e('}')
        e('static const char *kshana_tlsget(const char *key) {')
        e('    for (int k = 0; k < 32; k++)')
        e('        if (kshana_tls_keys[k] && strcmp(kshana_tls_keys[k], key) == 0)')
        e('            return kshana_tls_vals[k] ? kshana_tls_vals[k] : "";')
        e('    return "";')
        e('}')
        e("static void kshana_rt_error(const char *code, const char *msg, int line);")
        e("static void kshana_oob(long long idx, long long len, int line) {")
        e("static char buf[160];", 1)
        e('snprintf(buf, sizeof(buf), "index %lld out of bounds (length %lld)", idx, len);', 1)
        e('kshana_rt_error("R101", buf, line);', 1)
        e("}")
        e("static int kshana_rt_unchecked = 0;")
        e("static inline long long kshana_norm(long long idx, long long len, int line) {")
        e("long long j = idx < 0 ? idx + len : idx;", 1)
        e("if ((unsigned long long)j < (unsigned long long)len) return j;", 1)
        e("if (!kshana_rt_unchecked) kshana_oob(idx, len, line);", 1)
        e("return j;", 1)
        e("}")
        e("static void kshana_slice_bounds(long long len, long long lo, int has_lo,"
          " long long hi, int has_hi, long long *out_lo, long long *out_hi) {")
        e("long long a = has_lo ? (lo < 0 ? lo + len : lo) : 0;", 1)
        e("long long b = has_hi ? (hi < 0 ? hi + len : hi) : len;", 1)
        e("if (a < 0) a = 0; if (a > len) a = len;", 1)
        e("if (b < a) b = a; if (b > len) b = len;", 1)
        e("*out_lo = a; *out_hi = b;", 1)
        e("}")
        e()
        elem_c = {"i": "long long", "f": "double", "s": "const char *", "b": "int"}
        fmt = {"i": "%lld", "f": "%.15g", "s": "%s", "b": "%s"}
        for code, ct in elem_c.items():
            arr = f"kshana_arr_{code}"
            e(f"typedef struct {arr} {{ long long len; long long cap; int owned; {ct} *data; }} {arr};")
            e(f"static {arr} *kshana_arr_{code}_new(void) {{")
            e(f"{arr} *a = ({arr} *)kshana_alloc(sizeof({arr}));", 1)
            e("a->len = 0; a->cap = 0; a->data = NULL; return a;", 1)
            e("}")
            e(f"static {arr} *kshana_push_{code}({arr} *a, {ct} v) {{")
            e(f"if (!a) a = kshana_arr_{code}_new();", 1)
            e("if (a->len == a->cap) { a->cap = a->cap ? a->cap * 2 : 8;", 1)
            e(f"a->data = ({ct} *)kshana_grow(a->data, &a->owned, sizeof({ct}), a->len, a->cap); }}", 2)
            e("a->data[a->len++] = v; return a;", 1)
            e("}")
            e(f"static {arr} *kshana_arr_{code}_of(int n, ...) {{")
            e(f"{arr} *a = kshana_arr_{code}_new(); va_list ap; va_start(ap, n);", 1)
            # variadic promotion: float->double, bool/int->int, string->const char*
            va_type = {"i": "long long", "f": "double", "s": "const char *", "b": "int"}[code]
            e(f"for (int k = 0; k < n; k++) kshana_push_{code}(a, va_arg(ap, {va_type}));", 1)
            e("va_end(ap); return a;", 1)
            e("}")
            e(f"static {ct} kshana_get_{code}({arr} *a, long long idx, int line) {{")
            e("long long len = a ? a->len : 0;", 1)
            e("return a->data[kshana_norm(idx, len, line)];", 1)
            e("}")
            e(f"static void kshana_set_{code}({arr} *a, long long idx, {ct} v, int line) {{")
            e("long long len = a ? a->len : 0;", 1)
            e("a->data[kshana_norm(idx, len, line)] = v;", 1)
            e("}")
            e(f"static {ct} kshana_pop_{code}({arr} *a, int line) {{")
            e("if (!a || a->len == 0) kshana_oob(-1, 0, line);", 1)
            e("return a->data[--a->len];", 1)
            e("}")
            e(f"static {arr} *kshana_slice_{code}({arr} *a, long long lo, int has_lo,"
              " long long hi, int has_hi) {")
            e(f"{arr} *r = kshana_arr_{code}_new(); long long len = a ? a->len : 0;", 1)
            e("long long x, y; kshana_slice_bounds(len, lo, has_lo, hi, has_hi, &x, &y);", 1)
            e(f"for (long long k = x; k < y; k++) kshana_push_{code}(r, a->data[k]);", 1)
            e("return r;", 1)
            e("}")
            e(f"static {arr} *kshana_cat_{code}({arr} *a, {arr} *b) {{")
            e(f"{arr} *r = kshana_arr_{code}_new();", 1)
            e(f"if (a) for (long long k = 0; k < a->len; k++) kshana_push_{code}(r, a->data[k]);", 1)
            e(f"if (b) for (long long k = 0; k < b->len; k++) kshana_push_{code}(r, b->data[k]);", 1)
            e("return r;", 1)
            e("}")
            eq_elem = "strcmp(a->data[k], b->data[k]) != 0" if code == "s" else "a->data[k] != b->data[k]"
            e(f"static int kshana_eq_{code}({arr} *a, {arr} *b) {{")
            e("long long la = a ? a->len : 0, lb = b ? b->len : 0;", 1)
            e("if (la != lb) return 0;", 1)
            e(f"for (long long k = 0; k < la; k++) if ({eq_elem}) return 0;", 1)
            e("return 1;", 1)
            e("}")
            # v8.65 sort runtime (radix int / introsort f,s,b); the
            # self-hosted codegen emits these exact lines.
            for _sort_line in _SORT_RUNTIME[code]:
                e(_sort_line)
            e(f"static void kshana_rev_{code}({arr} *a) {{")
            e("if (!a) return;", 1)
            e(f"for (long long k = 0; k < a->len / 2; k++) {{ {ct} t = a->data[k];", 1)
            e("a->data[k] = a->data[a->len - 1 - k]; a->data[a->len - 1 - k] = t; }", 2)
            e("}")
            e(f"static void kshana_print_{code}({arr} *a) {{")
            e('printf("[");', 1)
            e("if (a) for (long long k = 0; k < a->len; k++) {", 1)
            if code == "b":
                e('printf("%s%s", k ? ", " : "", a->data[k] ? "true" : "false");', 2)
            elif code == "s":
                e('printf("%s\\"%s\\"", k ? ", " : "", a->data[k]);', 2)
            else:
                e(f'printf("%s{fmt[code]}", k ? ", " : "", a->data[k]);', 2)
            e("}", 1)
            e('printf("]");', 1)
            e("}")
            if code in ("i", "f"):
                e(f"static {ct} kshana_sum_{code}({arr} *a) {{")
                e(f"{ct} t = 0;", 1)
                e("if (a) for (long long k = 0; k < a->len; k++) t += a->data[k];", 1)
                e("return t;", 1)
                e("}")
            e()
        # string helpers
        e("static const char *kshana_str_at(const char *s, long long idx, int line) {")
        e("long long len = kshana_slen(s);", 1)
        e("long long j = kshana_norm(idx, len, line);", 1)
        e("char *r = (char *)kshana_alloc_raw(2); r[0] = s[j]; r[1] = 0; return r;", 1)
        e("}")
        e("static const char *kshana_str_slice(const char *s, long long lo, int has_lo,"
          " long long hi, int has_hi) {")
        e("long long len = kshana_slen(s); long long x, y;", 1)
        e("kshana_slice_bounds(len, lo, has_lo, hi, has_hi, &x, &y);", 1)
        e("char *r = (char *)kshana_alloc_raw((size_t)(y - x) + 1);", 1)
        e("memcpy(r, s + x, (size_t)(y - x)); r[y - x] = 0; return r;", 1)
        e("}")
        # Split into one shared buffer (separators become NULs) instead of
        # allocating every part: strings are immutable, so sharing is safe
        # and split-heavy code avoids an arena alloc per part.
        e('static kshana_arr_s *kshana_split(const char *s, const char *sep) {')
        e('    kshana_arr_s *r = kshana_arr_s_new();')
        e('    size_t sl = strlen(sep);')
        e('    if (sl == 0) { kshana_push_s(r, s); return r; }')
        e('    size_t n = strlen(s);')
        e('    char *buf = (char *)kshana_alloc_raw(n + 1); memcpy(buf, s, n + 1);')
        e('    /* one pass, data array grows: dense separators make per-match')
        e('       memchr/strstr calls the bottleneck (measured 2x slower) */')
        e('    r->cap = (long long)(n / 8) + 16; r->len = 0;')
        e('    r->data = (const char **)kshana_alloc_raw(sizeof(const char *) * (size_t)r->cap);')
        e('    r->data[r->len++] = buf;')
        e('    if (sl == 1) {')
        e('        for (char *p = buf; p < buf + n; p++) {')
        e('            if (*p == sep[0]) {')
        e('                *p = 0;')
        e('                if (r->len == r->cap) { r->cap *= 2; r->data = (const char **)kshana_grow(r->data, &r->owned, sizeof(const char *), r->len, r->cap); }')
        e('                r->data[r->len++] = p + 1;')
        e('            }')
        e('        }')
        e('        return r;')
        e('    }')
        e('    char *w = buf;')
        e('    for (;;) { char *q = strstr(w, sep);')
        e('        if (!q) break;')
        e('        *q = 0; w = q + sl;')
        e('        if (r->len == r->cap) { r->cap *= 2; r->data = (const char **)kshana_grow(r->data, &r->owned, sizeof(const char *), r->len, r->cap); }')
        e('        r->data[r->len++] = w; }')
        e('    return r;')
        e('}')
        e("static const char *kshana_join(kshana_arr_s *a, const char *sep) {")
        e("size_t sl = strlen(sep); long long n = a ? a->len : 0; size_t total = 1 + (n > 1 ? sl * (size_t)(n - 1) : 0);", 1)
        e("for (long long k = 0; k < n; k++) total += strlen(a->data[k]);", 1)
        e("char *r = (char *)kshana_alloc_raw(total); char *w = r;", 1)
        e("for (long long k = 0; k < n; k++) { size_t m = strlen(a->data[k]);", 1)
        e("if (k) { memcpy(w, sep, sl); w += sl; } memcpy(w, a->data[k], m); w += m; }", 2)
        e("*w = 0;", 1)
        e("return r;", 1)
        e("}")
        # conversions + min/max
        e("static const char *kshana_i2s(long long v) { char *r = (char *)kshana_alloc_raw(32); char tmp[32]; int i = 0; unsigned long long u = v < 0 ? 0ULL - (unsigned long long)v : (unsigned long long)v; do { tmp[i++] = (char)('0' + (int)(u % 10)); u /= 10; } while (u); int j = 0; if (v < 0) r[j++] = '-'; while (i > 0) r[j++] = tmp[--i]; r[j] = 0; return r; }")
        e("static const char *kshana_f2s(double v) { char *r = (char *)kshana_alloc_raw(40);"
          " snprintf(r, 40, \"%.15g\", v); return r; }")
        e("static long long kshana_min_i(long long a, long long b) { return a < b ? a : b; }")
        e("static long long kshana_max_i(long long a, long long b) { return a > b ? a : b; }")
        e("static double kshana_min_f(double a, double b) { return a < b ? a : b; }")
        e("static double kshana_max_f(double a, double b) { return a > b ? a : b; }")
        # stdin input: whole stdin buffered on first read
        e("static char *kshana_rt_in_buf = NULL; static size_t kshana_rt_in_pos = 0;"
          " static size_t kshana_rt_in_len = 0;")
        e("static void kshana_in_load(void) {")
        e("if (kshana_rt_in_buf) return;", 1)
        e("size_t cap = 65536; kshana_rt_in_buf = (char *)kshana_alloc(cap);", 1)
        e("size_t got;", 1)
        e("while ((got = fread(kshana_rt_in_buf + kshana_rt_in_len, 1,"
          " cap - kshana_rt_in_len, stdin)) > 0) {", 1)
        e("kshana_rt_in_len += got;", 2)
        e("if (kshana_rt_in_len == cap) { cap *= 2;"
          " kshana_rt_in_buf = (char *)kshana_realloc(kshana_rt_in_buf, cap); } }", 2)
        e("}")
        e("static int kshana_eof(void) {")
        e("kshana_in_load();", 1)
        e("size_t p = kshana_rt_in_pos;", 1)
        e("while (p < kshana_rt_in_len && (kshana_rt_in_buf[p] == ' ' ||"
          " kshana_rt_in_buf[p] == '\\t' || kshana_rt_in_buf[p] == '\\n' ||"
          " kshana_rt_in_buf[p] == '\\r')) p++;", 1)
        e("return p >= kshana_rt_in_len;", 1)
        e("}")
        e("static const char *kshana_rd(void) {")
        e("kshana_in_load();", 1)
        e("if (kshana_rt_in_pos >= kshana_rt_in_len) return \"\";", 1)
        e("size_t start = kshana_rt_in_pos;", 1)
        e("while (kshana_rt_in_pos < kshana_rt_in_len &&"
          " kshana_rt_in_buf[kshana_rt_in_pos] != '\\n') kshana_rt_in_pos++;", 1)
        e("size_t end = kshana_rt_in_pos;", 1)
        e("if (kshana_rt_in_pos < kshana_rt_in_len) kshana_rt_in_pos++;", 1)
        e("if (end > start && kshana_rt_in_buf[end - 1] == '\\r') end--;", 1)
        e("char *r = (char *)kshana_alloc(end - start + 1);", 1)
        e("memcpy(r, kshana_rt_in_buf + start, end - start); r[end - start] = 0;", 1)
        e("return r;", 1)
        e("}")
        e("static long long kshana_rdi(void) {")
        e("kshana_in_load();", 1)
        e("while (kshana_rt_in_pos < kshana_rt_in_len &&"
          " (kshana_rt_in_buf[kshana_rt_in_pos] == ' ' || kshana_rt_in_buf[kshana_rt_in_pos] == '\\t'"
          " || kshana_rt_in_buf[kshana_rt_in_pos] == '\\n'"
          " || kshana_rt_in_buf[kshana_rt_in_pos] == '\\r')) kshana_rt_in_pos++;", 1)
        e("if (kshana_rt_in_pos >= kshana_rt_in_len) return 0;", 1)
        e("char *endp; long long v = strtoll(kshana_rt_in_buf + kshana_rt_in_pos, &endp, 10);", 1)
        e("kshana_rt_in_pos = (size_t)(endp - kshana_rt_in_buf); return v;", 1)
        e("}")
        e("static double kshana_rdf(void) {")
        e("kshana_in_load();", 1)
        e("while (kshana_rt_in_pos < kshana_rt_in_len &&"
          " (kshana_rt_in_buf[kshana_rt_in_pos] == ' ' || kshana_rt_in_buf[kshana_rt_in_pos] == '\\t'"
          " || kshana_rt_in_buf[kshana_rt_in_pos] == '\\n'"
          " || kshana_rt_in_buf[kshana_rt_in_pos] == '\\r')) kshana_rt_in_pos++;", 1)
        e("if (kshana_rt_in_pos >= kshana_rt_in_len) return 0.0;", 1)
        e("char *endp; double v = strtod(kshana_rt_in_buf + kshana_rt_in_pos, &endp);", 1)
        e("kshana_rt_in_pos = (size_t)(endp - kshana_rt_in_buf); return v;", 1)
        e("}")
        # v4 string helpers (byte-based, ASCII case mapping)
        e("static const char *kshana_up(const char *s) {")
        e("size_t n = strlen(s); char *r = (char *)kshana_alloc(n + 1);", 1)
        e("for (size_t k = 0; k < n; k++) r[k] = (s[k] >= 'a' && s[k] <= 'z')"
          " ? (char)(s[k] - 32) : s[k];", 1)
        e("r[n] = 0; return r;", 1)
        e("}")
        e("static const char *kshana_lo(const char *s) {")
        e("size_t n = strlen(s); char *r = (char *)kshana_alloc(n + 1);", 1)
        e("for (size_t k = 0; k < n; k++) r[k] = (s[k] >= 'A' && s[k] <= 'Z')"
          " ? (char)(s[k] + 32) : s[k];", 1)
        e("r[n] = 0; return r;", 1)
        e("}")
        e("static const char *kshana_tr(const char *s) {")
        e("while (*s == ' ' || *s == '\\t' || *s == '\\n' || *s == '\\r') s++;", 1)
        e("size_t n = strlen(s);", 1)
        e("while (n && (s[n-1] == ' ' || s[n-1] == '\\t' || s[n-1] == '\\n'"
          " || s[n-1] == '\\r')) n--;", 1)
        e("char *r = (char *)kshana_alloc_raw(n + 1); memcpy(r, s, n); r[n] = 0; return r;", 1)
        e("}")
        e("static int kshana_has(const char *s, const char *sub) {"
          " return strstr(s, sub) != NULL; }")
        e("static int kshana_pre(const char *s, const char *p) {"
          " return strncmp(s, p, strlen(p)) == 0; }")
        e("static int kshana_suf(const char *s, const char *p) {")
        e("size_t n = strlen(s), m = strlen(p);", 1)
        e("return m <= n && strcmp(s + n - m, p) == 0;", 1)
        e("}")
        e("static const char *kshana_rep(const char *s, const char *old_s,"
          " const char *new_s) {")
        e("size_t ol = strlen(old_s), nl = strlen(new_s);", 1)
        e("if (ol == 0) return s;", 1)
        e("size_t count = 0; const char *p = s;", 1)
        e("while ((p = strstr(p, old_s)) != NULL) { count++; p += ol; }", 1)
        e("char *r = (char *)kshana_alloc(strlen(s) + count * nl + 1);"
          " char *w = r; p = s;", 1)
        e("for (;;) { const char *q = strstr(p, old_s);", 1)
        e("if (!q) { strcpy(w, p); break; }", 2)
        e("memcpy(w, p, (size_t)(q - p)); w += q - p;", 2)
        e("memcpy(w, new_s, nl); w += nl; p = q + ol; }", 2)
        e("return r;", 1)
        e("}")
        # v4.1 self-hosting runtime: argv, stderr, char codes.
        e("static int kshana_rt_argc = 0; static char **kshana_rt_argv = NULL;")
        e("static kshana_arr_s *kshana_args(void) {")
        e("kshana_arr_s *r = kshana_arr_s_new();", 1)
        e("for (int k = 1; k < kshana_rt_argc; k++) kshana_push_s(r, kshana_rt_argv[k]);", 1)
        e("return r;", 1)
        e("}")
        e("static void kshana_err(const char *s) { if (!kshana_hush_flag) fprintf(stderr, \"%s\\n\", s); }")
        e("static long long kshana_ord(const char *s, long long idx, int line) {")
        e("long long len = kshana_slen(s);", 1)
        e("return (unsigned char)s[kshana_norm(idx, len, line)];", 1)
        e("}")
        e("static const char *kshana_chr(long long code) {")
        e("char *r = (char *)kshana_alloc_raw(2);", 1)
        e("r[0] = (char)(code & 0xff); r[1] = 0; return r;", 1)
        e("}")
        e("static long long kshana_char_code_str(const char *s) {")
        e("return s[0] ? (unsigned char)s[0] : -1;", 1)
        e("}")
        e("static int kshana_alp(long long c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_'; }")
        e("static int kshana_dig(long long c) { return c >= '0' && c <= '9'; }")
        e("static int kshana_aln(long long c) { return kshana_alp(c) || kshana_dig(c); }")
        e("static int kshana_spc(long long c) { return c == ' ' || c == '\\t' || c == '\\n' || c == '\\r'; }")
        e('static long long kshana_sys(const char *cmd) {')
        e('    if (kshana_hush_flag) return 0;')
        e('    int r = system(cmd);')
        e('    if (r == -1) return -1;')
        e('#ifdef _WIN32')
        e('    return r; /* cmd.exe: system() already returns the exit code */')
        e('#else')
        e('    if (WIFEXITED(r)) return WEXITSTATUS(r);')
        e('    return 128 + WTERMSIG(r);')
        e('#endif')
        e('}')
        e("static long long kshana_pid(void) { return (long long)getpid(); }")
        e("static const char *kshana_cwd(void) { char *b = (char *)kshana_alloc(4096);"
          " return getcwd(b, 4096) ? b : \"\"; }")
        e("static const char *kshana_env(const char *n) { const char *v = getenv(n);"
          " return v ? v : \"\"; }")
        # v4 file I/O: error-as-value.  fr -> "" + fe() message on error;
        # fw/fa -> bool; fe() returns "" when the last file op succeeded.
        e('static _Thread_local const char *kshana_rt_file_err = "";')
        e("static const char *kshana_fe(void) { return kshana_rt_file_err; }")
        e("static const char *kshana_fr(const char *path) {")
        e('FILE *f = fopen(path, "rb");', 1)
        e('if (!f) { kshana_rt_file_err = "cannot open file for reading"; return ""; }', 1)
        e("size_t cap = 65536, len = 0; char *buf = (char *)kshana_alloc(cap);", 1)
        e("size_t got;", 1)
        e("while ((got = fread(buf + len, 1, cap - len, f)) > 0) {", 1)
        e("len += got;", 2)
        e("if (len == cap) { cap *= 2; buf = (char *)kshana_realloc(buf, cap); } }", 2)
        e("fclose(f);", 1)
        e('if (len == cap) buf = (char *)kshana_realloc(buf, cap + 1);', 1)
        e('buf[len] = 0; kshana_rt_file_err = ""; return buf;', 1)
        e("}")
        e("static int kshana_fw_mode(const char *path, const char *content,"
          " const char *mode) {")
        e('    if (kshana_hush_flag) { kshana_rt_file_err = ""; return 1; }')
        e("FILE *f = fopen(path, mode);", 1)
        e('if (!f) { kshana_rt_file_err = "cannot open file for writing"; return 0; }', 1)
        e("size_t n = strlen(content);", 1)
        e('int ok = fwrite(content, 1, n, f) == n;', 1)
        e("if (fclose(f) != 0) ok = 0;", 1)
        e('kshana_rt_file_err = ok ? "" : "write failed"; return ok;', 1)
        e("}")
        e('static int kshana_fw(const char *p, const char *c) {'
          ' return kshana_fw_mode(p, c, "wb"); }')
        e('static int kshana_fa(const char *p, const char *c) {'
          ' return kshana_fw_mode(p, c, "ab"); }')
        e("static int kshana_fx(const char *path) {")
        e('FILE *f = fopen(path, "rb"); if (!f) return 0; fclose(f); return 1;', 1)
        e("}")
        e('/* v5.1 agent stdlib: JSON, HTTP via curl, time/random, POSIX regex,')
        e('   process capture, path/file utils. Error-as-value throughout:')
        e('   failure returns ""/0/false/empty and sets the fe() message. */')
        e('static const char *kshana_strdup_n(const char *s, size_t n) {')
        e('    char *r = (char *)kshana_alloc_raw(n + 1); memcpy(r, s, n); r[n] = 0; return r;')
        e('}')
        e('typedef struct { char *buf; size_t len; size_t cap; } kshana_sb;')
        e('static void kshana_sb_putn(kshana_sb *b, const char *s, size_t n) {')
        e('    if (b->len + n + 1 > b->cap) { b->cap = (b->len + n + 1) * 2;')
        e('        b->buf = (char *)kshana_realloc(b->buf, b->cap); }')
        e('    memcpy(b->buf + b->len, s, n); b->len += n; b->buf[b->len] = 0;')
        e('}')
        e('static void kshana_sb_puts(kshana_sb *b, const char *s) { kshana_sb_putn(b, s, strlen(s)); }')
        e('static void kshana_sb_putc(kshana_sb *b, char c) { kshana_sb_putn(b, &c, 1); }')
        e('static const char *kshana_sb_done(kshana_sb *b) { return b->buf ? b->buf : ""; }')
        e('/* ---- JSON: recursive-descent validator + dotted-path lookup ---- */')
        e('static const char *kshana_js_ws(const char *p) {')
        e("    while (*p == ' ' || *p == '\\t' || *p == '\\n' || *p == '\\r') p++;")
        e('    return p;')
        e('}')
        e('static const char *kshana_js_strend(const char *p) {')
        e('    p++;')
        e('    while (*p) {')
        e("        if (*p == '\\\\') { if (!p[1]) return NULL; p += 2; continue; }")
        e('        if (*p == \'"\') return p + 1;')
        e('        if ((unsigned char)*p < 0x20) return NULL;')
        e('        p++;')
        e('    }')
        e('    return NULL;')
        e('}')
        e('static const char *kshana_js_skip(const char *p, int depth) {')
        e('    if (depth > 200) return NULL;')
        e('    p = kshana_js_ws(p);')
        e('    if (*p == \'"\') return kshana_js_strend(p);')
        e("    if (*p == '{') {")
        e('        p = kshana_js_ws(p + 1);')
        e("        if (*p == '}') return p + 1;")
        e('        for (;;) {')
        e('            p = kshana_js_ws(p);')
        e('            if (*p != \'"\') return NULL;')
        e('            p = kshana_js_strend(p); if (!p) return NULL;')
        e("            p = kshana_js_ws(p); if (*p != ':') return NULL;")
        e('            p = kshana_js_skip(p + 1, depth + 1); if (!p) return NULL;')
        e('            p = kshana_js_ws(p);')
        e("            if (*p == '}') return p + 1;")
        e("            if (*p != ',') return NULL;")
        e('            p++;')
        e('        }')
        e('    }')
        e("    if (*p == '[') {")
        e('        p = kshana_js_ws(p + 1);')
        e("        if (*p == ']') return p + 1;")
        e('        for (;;) {')
        e('            p = kshana_js_skip(p, depth + 1); if (!p) return NULL;')
        e('            p = kshana_js_ws(p);')
        e("            if (*p == ']') return p + 1;")
        e("            if (*p != ',') return NULL;")
        e('            p++;')
        e('        }')
        e('    }')
        e('    if (!strncmp(p, "true", 4)) return p + 4;')
        e('    if (!strncmp(p, "false", 5)) return p + 5;')
        e('    if (!strncmp(p, "null", 4)) return p + 4;')
        e('    const char *q = p;')
        e("    if (*q == '-') q++;")
        e("    if (*q == '0') q++;")
        e("    else if (*q >= '1' && *q <= '9') { while (*q >= '0' && *q <= '9') q++; }")
        e('    else return NULL;')
        e("    if (*q == '.') { q++; if (!(*q >= '0' && *q <= '9')) return NULL;")
        e("        while (*q >= '0' && *q <= '9') q++; }")
        e("    if (*q == 'e' || *q == 'E') { q++; if (*q == '+' || *q == '-') q++;")
        e("        if (!(*q >= '0' && *q <= '9')) return NULL;")
        e("        while (*q >= '0' && *q <= '9') q++; }")
        e('    return q;')
        e('}')
        e('static int kshana_js(const char *s) {')
        e('    const char *p = kshana_js_skip(s, 0);')
        e('    if (!p) return 0;')
        e('    return *kshana_js_ws(p) == 0;')
        e('}')
        e('static void kshana_sb_utf8(kshana_sb *b, unsigned cp) {')
        e('    if (cp < 0x80) kshana_sb_putc(b, (char)cp);')
        e('    else if (cp < 0x800) { kshana_sb_putc(b, (char)(0xC0 | (cp >> 6)));')
        e('        kshana_sb_putc(b, (char)(0x80 | (cp & 0x3F))); }')
        e('    else if (cp < 0x10000) { kshana_sb_putc(b, (char)(0xE0 | (cp >> 12)));')
        e('        kshana_sb_putc(b, (char)(0x80 | ((cp >> 6) & 0x3F)));')
        e('        kshana_sb_putc(b, (char)(0x80 | (cp & 0x3F))); }')
        e('    else { kshana_sb_putc(b, (char)(0xF0 | (cp >> 18)));')
        e('        kshana_sb_putc(b, (char)(0x80 | ((cp >> 12) & 0x3F)));')
        e('        kshana_sb_putc(b, (char)(0x80 | ((cp >> 6) & 0x3F)));')
        e('        kshana_sb_putc(b, (char)(0x80 | (cp & 0x3F))); }')
        e('}')
        e('static int kshana_hex4(const char *p, unsigned *out) {')
        e('    unsigned v = 0;')
        e('    for (int k = 0; k < 4; k++) {')
        e('        char c = p[k]; v <<= 4;')
        e("        if (c >= '0' && c <= '9') v |= (unsigned)(c - '0');")
        e("        else if (c >= 'a' && c <= 'f') v |= (unsigned)(c - 'a' + 10);")
        e("        else if (c >= 'A' && c <= 'F') v |= (unsigned)(c - 'A' + 10);")
        e('        else return 0;')
        e('    }')
        e('    *out = v; return 1;')
        e('}')
        e('static const char *kshana_js_decode(const char *p) {')
        e('    /* v8.65 fast path: no escapes -> one memcpy alloc instead')
        e('       of a string-builder append (and realloc) per char. */')
        e("    const char *q = p + 1;")
        e('    while (*q && *q != \'"\' && *q != \'\\\\\') q++;')
        e('    if (*q == \'"\') return kshana_strdup_n(p + 1, (size_t)(q - p - 1));')
        e('    kshana_sb b = {0, 0, 0}; p++;')
        e('    while (*p && *p != \'"\') {')
        e("        if (*p == '\\\\') {")
        e('            p++;')
        e('            switch (*p) {')
        e("            case 'n': kshana_sb_putc(&b, '\\n'); break;")
        e("            case 't': kshana_sb_putc(&b, '\\t'); break;")
        e("            case 'r': kshana_sb_putc(&b, '\\r'); break;")
        e("            case 'b': kshana_sb_putc(&b, '\\b'); break;")
        e("            case 'f': kshana_sb_putc(&b, '\\f'); break;")
        e("            case 'u': {")
        e('                unsigned cp = 0;')
        e('                if (kshana_hex4(p + 1, &cp)) {')
        e('                    p += 4;')
        e("                    if (cp >= 0xD800 && cp <= 0xDBFF && p[1] == '\\\\' && p[2] == 'u') {")
        e('                        unsigned lo = 0;')
        e('                        if (kshana_hex4(p + 3, &lo) && lo >= 0xDC00 && lo <= 0xDFFF) {')
        e('                            cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00); p += 6;')
        e('                        }')
        e('                    }')
        e('                    kshana_sb_utf8(&b, cp);')
        e('                }')
        e('                break;')
        e('            }')
        e('            default: kshana_sb_putc(&b, *p); break;')
        e('            }')
        e('            p++;')
        e('        } else { kshana_sb_putc(&b, *p); p++; }')
        e('    }')
        e('    return kshana_sb_done(&b);')
        e('}')
        e('static const char *kshana_js_find(const char *json, const char *path) {')
        e('    if (!kshana_js(json)) return NULL;')
        e('    const char *p = kshana_js_ws(json);')
        e('    if (!path[0]) return p;')
        e('    const char *seg = path;')
        e('    for (;;) {')
        e("        const char *dot = strchr(seg, '.');")
        e('        size_t sl = dot ? (size_t)(dot - seg) : strlen(seg);')
        e('        p = kshana_js_ws(p);')
        e("        if (*p == '{') {")
        e('            p = kshana_js_ws(p + 1);')
        e('            const char *found = NULL;')
        e("            if (*p != '}') {")
        e('                for (;;) {')
        e('                    const char *ke = kshana_js_strend(p);')
        e('                    size_t kl = (size_t)(ke - p - 2);')
        e('                    const char *v = kshana_js_ws(kshana_js_ws(ke) + 1);')
        e('                    const char *ve = kshana_js_skip(v, 0);')
        e("                    /* v8.65: compare the raw key slice; decode only")
        e("                       when the key actually contains an escape. */")
        e("                    if (!memchr(p + 1, '\\\\', kl)) {")
        e('                        if (kl == sl && !strncmp(p + 1, seg, sl)) found = v;')
        e('                    } else {')
        e('                        const char *kd = kshana_js_decode(p);')
        e('                        if (strlen(kd) == sl && !strncmp(kd, seg, sl)) found = v;')
        e('                    }')
        e('                    p = kshana_js_ws(ve);')
        e("                    if (*p == '}') break;")
        e('                    p = kshana_js_ws(p + 1);')
        e('                }')
        e('            }')
        e('            if (!found) return NULL;')
        e('            p = found;')
        e("        } else if (*p == '[') {")
        e('            char *endp = NULL;')
        e('            long long want = strtoll(seg, &endp, 10);')
        e('            if (endp != seg + (long long)sl || want < 0) return NULL;')
        e('            p = kshana_js_ws(p + 1);')
        e("            if (*p == ']') return NULL;")
        e('            long long idx = 0;')
        e('            const char *found = NULL;')
        e('            for (;;) {')
        e('                const char *v = kshana_js_ws(p);')
        e('                const char *ve = kshana_js_skip(v, 0);')
        e('                if (idx == want) found = v;')
        e('                idx++;')
        e('                p = kshana_js_ws(ve);')
        e("                if (*p == ']') break;")
        e('                p++;')
        e('            }')
        e('            if (!found) return NULL;')
        e('            p = found;')
        e('        } else return NULL;')
        e('        if (!dot) break;')
        e('        seg = dot + 1;')
        e('        if (!*seg) return NULL;')
        e('    }')
        e('    return kshana_js_ws(p);')
        e('}')
        e('static const char *kshana_js_tostr(const char *p) {')
        e('    p = kshana_js_ws(p);')
        e('    if (*p == \'"\') return kshana_js_decode(p);')
        e('    const char *e = kshana_js_skip(p, 0);')
        e('    if (!e) return "";')
        e('    return kshana_strdup_n(p, (size_t)(e - p));')
        e('}')
        e('static const char *kshana_jget(const char *json, const char *key) {')
        e('    const char *p = kshana_js_find(json, key);')
        e('    if (!p) { kshana_rt_file_err = "json key not found or invalid json"; return ""; }')
        e('    kshana_rt_file_err = "";')
        e('    return kshana_js_tostr(p);')
        e('}')
        e('static double kshana_jnum(const char *json, const char *key) {')
        e('    const char *p = kshana_js_find(json, key);')
        e('    if (!p) { kshana_rt_file_err = "json key not found or invalid json"; return 0.0; }')
        e('    kshana_rt_file_err = "";')
        e('    if (*p == \'"\') return strtod(kshana_js_decode(p), NULL);')
        e('    return strtod(p, NULL);')
        e('}')
        e('static kshana_arr_s *kshana_jarr(const char *json, const char *key) {')
        e('    kshana_arr_s *r = kshana_arr_s_new();')
        e('    const char *p = kshana_js_find(json, key);')
        e('    if (!p || *p != \'[\') { kshana_rt_file_err = "json value is not an array"; return r; }')
        e('    kshana_rt_file_err = "";')
        e('    p = kshana_js_ws(p + 1);')
        e("    if (*p == ']') return r;")
        e('    for (;;) {')
        e('        const char *v = kshana_js_ws(p);')
        e('        const char *ve = kshana_js_skip(v, 0);')
        e('        kshana_push_s(r, kshana_js_tostr(v));')
        e('        p = kshana_js_ws(ve);')
        e("        if (*p == ']') break;")
        e('        p++;')
        e('    }')
        e('    return r;')
        e('}')
        e('static kshana_arr_s *kshana_jkeys(const char *json, const char *key) {')
        e('    kshana_arr_s *r = kshana_arr_s_new();')
        e('    const char *p = kshana_js_find(json, key);')
        e('    if (!p || *p != \'{\') { kshana_rt_file_err = "json value is not an object"; return r; }')
        e('    kshana_rt_file_err = "";')
        e('    p = kshana_js_ws(p + 1);')
        e("    if (*p == '}') return r;")
        e('    for (;;) {')
        e('        const char *ke = kshana_js_strend(p);')
        e('        kshana_push_s(r, kshana_js_decode(p));')
        e('        const char *v = kshana_js_ws(kshana_js_ws(ke) + 1);')
        e('        const char *ve = kshana_js_skip(v, 0);')
        e('        p = kshana_js_ws(ve);')
        e("        if (*p == '}') break;")
        e('        p = kshana_js_ws(p + 1);')
        e('    }')
        e('    return r;')
        e('}')
        e('static const char *kshana_jesc(const char *s) {')
        e('    kshana_sb b = {0, 0, 0};')
        e('    for (const unsigned char *p = (const unsigned char *)s; *p; p++) {')
        e('        switch (*p) {')
        e('        case \'"\': kshana_sb_puts(&b, "\\\\\\""); break;')
        e('        case \'\\\\\': kshana_sb_puts(&b, "\\\\\\\\"); break;')
        e('        case \'\\n\': kshana_sb_puts(&b, "\\\\n"); break;')
        e('        case \'\\t\': kshana_sb_puts(&b, "\\\\t"); break;')
        e('        case \'\\r\': kshana_sb_puts(&b, "\\\\r"); break;')
        e('        case \'\\b\': kshana_sb_puts(&b, "\\\\b"); break;')
        e('        case \'\\f\': kshana_sb_puts(&b, "\\\\f"); break;')
        e('        default:')
        e('            if (*p < 0x20) { char tmp[8]; snprintf(tmp, 8, "\\\\u%04x", *p);')
        e('                kshana_sb_puts(&b, tmp); }')
        e('            else kshana_sb_putc(&b, (char)*p);')
        e('        }')
        e('    }')
        e('    return kshana_sb_done(&b);')
        e('}')
        e('static const char *kshana_jobj(kshana_arr_s *keys, kshana_arr_s *vals) {')
        e('    kshana_sb b = {0, 0, 0};')
        e('    long long nk = keys ? keys->len : 0, nv = vals ? vals->len : 0;')
        e('    long long n = nk < nv ? nk : nv;')
        e("    kshana_sb_putc(&b, '{');")
        e('    for (long long k = 0; k < n; k++) {')
        e("        if (k) kshana_sb_putc(&b, ',');")
        e('        kshana_sb_putc(&b, \'"\'); kshana_sb_puts(&b, kshana_jesc(keys->data[k]));')
        e('        kshana_sb_puts(&b, "\\":");')
        e('        const char *v = vals->data[k];')
        e('        const char *w = kshana_js_ws(v);')
        e('        if (*w != \'"\' && kshana_js(v)) kshana_sb_puts(&b, v);')
        e('        else { kshana_sb_putc(&b, \'"\'); kshana_sb_puts(&b, kshana_jesc(v));')
        e('            kshana_sb_putc(&b, \'"\'); }')
        e('    }')
        e("    kshana_sb_putc(&b, '}');")
        e('    return kshana_sb_done(&b);')
        e('}')
        e('/* ---- process capture + HTTP (curl subprocess; curl must be installed) ---- */')
        e('static const char *kshana_shq(const char *s) {')
        e('    kshana_sb b = {0, 0, 0};')
        e("    kshana_sb_putc(&b, '\\'');")
        e('    for (const char *p = s; *p; p++) {')
        e('        if (*p == \'\\\'\') kshana_sb_puts(&b, "\'\\\\\'\'");')
        e('        else kshana_sb_putc(&b, *p);')
        e('    }')
        e("    kshana_sb_putc(&b, '\\'');")
        e('    return kshana_sb_done(&b);')
        e('}')
        e('static const char *kshana_capture(const char *cmd, long long *code) {')
        e('    FILE *f = popen(cmd, "r");')
        e('    if (!f) { kshana_rt_file_err = "cannot start process"; *code = -1; return ""; }')
        e('    kshana_sb b = {0, 0, 0};')
        e('    char tmp[8192]; size_t got;')
        e('    while ((got = fread(tmp, 1, sizeof(tmp), f)) > 0) kshana_sb_putn(&b, tmp, got);')
        e('    int r = pclose(f);')
        e('    if (r == -1) *code = -1;')
        e('#ifdef _WIN32')
        e('    else *code = r; /* _pclose returns the exit code directly */')
        e('#else')
        e('    else if (WIFEXITED(r)) *code = WEXITSTATUS(r);')
        e('    else *code = 128 + WTERMSIG(r);')
        e('#endif')
        e('    return kshana_sb_done(&b);')
        e('}')
        e('static const char *kshana_sh(const char *cmd) {')
        e('    if (kshana_hush_flag) { kshana_rt_file_err = ""; return ""; }')
        e('    long long code = 0;')
        e('    const char *out = kshana_capture(cmd, &code);')
        e('    size_t n = strlen(out);')
        e("    while (n && (out[n - 1] == '\\n' || out[n - 1] == '\\r')) n--;")
        e('    kshana_rt_file_err = code == 0 ? "" : "command exited with non-zero status";')
        e('    return kshana_strdup_n(out, n);')
        e('}')
        e('static long long kshana_shc(const char *cmd) {')
        e('    if (kshana_hush_flag) { kshana_rt_file_err = ""; return 0; }')
        e('    long long code = 0;')
        e('    kshana_capture(cmd, &code);')
        e('    kshana_rt_file_err = code == 0 ? "" : "command exited with non-zero status";')
        e('    return code;')
        e('}')
        e('static const char *kshana_capture_stdin(const char *cmd, const char *body, long long *code);')
        e('static const char *kshana_hget(const char *url) {')
        e('    kshana_sb b = {0, 0, 0};')
        e('    kshana_sb_puts(&b, "curl -g -sS -L -m 30 --proto \'=http,https\' --proto-redir \'=http,https\' -- ");')
        e('    kshana_sb_puts(&b, kshana_shq(url));')
        e('    kshana_sb_puts(&b, " 2>/dev/null");')
        e('    long long code = 0;')
        e('    const char *out = kshana_capture(kshana_sb_done(&b), &code);')
        e('    kshana_rt_file_err = code == 0 ? "" : "http request failed (curl missing or network error)";')
        e('    return out;')
        e('}')
        e('static const char *kshana_hpost(const char *url, const char *body) {')
        e('    if (kshana_hush_flag) { kshana_rt_file_err = ""; return ""; }')
        e('    kshana_sb b = {0, 0, 0};')
        e('    kshana_sb_puts(&b, "curl -g -sS -L -m 30 --proto \'=http,https\' --proto-redir \'=http,https\' -H \'Content-Type: application/json\' --data-binary @-");')
        e('    kshana_sb_puts(&b, " -- ");')
        e('    kshana_sb_puts(&b, kshana_shq(url));')
        e('    kshana_sb_puts(&b, " 2>/dev/null");')
        e('    long long code = 0;')
        e('    const char *out = kshana_capture_stdin(kshana_sb_done(&b), body, &code);')
        e('    kshana_rt_file_err = code == 0 ? "" : "http request failed (curl missing or network error)";')
        e('    return out;')
        e('}')
        e('static long long kshana_hcode(const char *url) {')
        e('    kshana_sb b = {0, 0, 0};')
        e('    kshana_sb_puts(&b, "curl -g -s -L -m 30 --proto \'=http,https\' --proto-redir \'=http,https\' -o /dev/null -w \'%{http_code}\' -- ");')
        e('    kshana_sb_puts(&b, kshana_shq(url));')
        e('    kshana_sb_puts(&b, " 2>/dev/null");')
        e('    long long code = 0;')
        e('    const char *out = kshana_capture(kshana_sb_done(&b), &code);')
        e('    long long status = strtoll(out, NULL, 10);')
        e('    kshana_rt_file_err = status > 0 ? "" : "http request failed (curl missing or network error)";')
        e('    return status;')
        e('}')
        e('/* ---- time + random (xorshift64*, seed() makes it deterministic) ---- */')
        e('static long long kshana_now(void) { return (long long)time(NULL); }')
        e('static double kshana_clock(void) {')
        e('    struct timespec ts;')
        e('    clock_gettime(CLOCK_MONOTONIC, &ts);')
        e('    return (double)ts.tv_sec + (double)ts.tv_nsec / 1000000000.0;')
        e('}')
        e('static const char *kshana_date(const char *fmt) {')
        e('    time_t t = time(NULL);')
        e('    struct tm tmv;')
        e('#ifdef _WIN32')
        e('    { struct tm *lt = localtime(&t); if (lt) tmv = *lt; }')
        e('#else')
        e('    localtime_r(&t, &tmv);')
        e('#endif')
        e('    char *b = (char *)kshana_alloc(256);')
        e('    if (!strftime(b, 256, fmt, &tmv)) return "";')
        e('    return b;')
        e('}')
        e('static const char *kshana_today(void) { return kshana_date("%Y-%m-%d"); }')
        e('static _Thread_local unsigned long long kshana_rt_rng_state = 0;')
        e('static void kshana_seed(long long n) {')
        e('    kshana_rt_rng_state = n ? (unsigned long long)n * 2685821657736338717ULL')
        e('                         : 88172645463325252ULL;')
        e('}')
        e('static unsigned long long kshana_rng_next(void) {')
        e('    if (!kshana_rt_rng_state)')
        e('        kshana_rt_rng_state = (unsigned long long)time(NULL) * 2685821657736338717ULL')
        e('            ^ ((unsigned long long)getpid() << 32) ^ 88172645463325252ULL;')
        e('    unsigned long long x = kshana_rt_rng_state;')
        e('    x ^= x >> 12; x ^= x << 25; x ^= x >> 27;')
        e('    kshana_rt_rng_state = x;')
        e('    return x * 2685821657736338717ULL;')
        e('}')
        e('static double kshana_rnd(void) {')
        e('    return (double)(kshana_rng_next() >> 11) * (1.0 / 9007199254740992.0);')
        e('}')
        e('static long long kshana_rndi(long long lo, long long hi) {')
        e('    if (hi < lo) { long long t = lo; lo = hi; hi = t; }')
        e('    unsigned long long span = (unsigned long long)(hi - lo) + 1;')
        e('    return lo + (long long)(kshana_rng_next() % span);')
        e('}')
        e('/* ---- CSPRNG (v8.49): OS secure random, NO weak fallback ---- */')
        e('/* csprng(n):ai / csprnghex(n):s / csprngb64(n):s, n in 1..1048576.')
        e('   Linux/Android: getrandom(2) syscall, /dev/urandom if the')
        e('   syscall is unavailable. macOS/BSD: getentropy(2), then')
        e('   /dev/urandom. Other POSIX: /dev/urandom. Windows:')
        e('   BCryptGenRandom from bcrypt.dll (loaded at runtime, system-')
        e('   preferred RNG, no link dependency). WASI: random_get.')
        e('   Failure is error-as-value ([]/"" + fe()); rand/time/xorshift')
        e('   are NEVER substituted. hush(true) suppresses (dry-run). */')
        e('#if defined(__wasi__)')
        e('__attribute__((import_module("wasi_snapshot_preview1"), import_name("random_get"))) int kshana_wasi_random_get(void *buf, size_t len);')
        e('#endif')
        e('static int kshana_csprng_fill(unsigned char *buf, size_t n) {')
        e('#ifdef _WIN32')
        e('    typedef long (*kshana_bcrypt_fn)(void *, unsigned char *, unsigned long, unsigned long);')
        e('    static kshana_bcrypt_fn fn = NULL;')
        e('    static int tried = 0;')
        e('    if (!tried) {')
        e('        tried = 1;')
        e('        HMODULE h = LoadLibraryA("bcrypt.dll");')
        e('        if (h) fn = (kshana_bcrypt_fn)(void *)GetProcAddress(h, "BCryptGenRandom");')
        e('    }')
        e('    if (!fn) return 0;')
        e('    return fn(NULL, buf, (unsigned long)n, 2) == 0;')
        e('#elif defined(__wasi__)')
        e('    return kshana_wasi_random_get(buf, n) == 0;')
        e('#else')
        e('    size_t done = 0;')
        e('#if defined(__linux__) || defined(__ANDROID__)')
        e('    while (done < n) {')
        e('        long r = syscall(SYS_getrandom, buf + done, n - done, 0);')
        e('        if (r > 0) { done += (size_t)r; continue; }')
        e('        if (r < 0 && errno == EINTR) continue;')
        e('        break;')
        e('    }')
        e('    if (done == n) return 1;')
        e('    done = 0;')
        e('#elif defined(__APPLE__) || defined(__FreeBSD__) || defined(__OpenBSD__) || defined(__NetBSD__)')
        e('    while (done < n) {')
        e('        size_t chunk = n - done;')
        e('        if (chunk > 256) chunk = 256;')
        e('        if (getentropy(buf + done, chunk) != 0) break;')
        e('        done += chunk;')
        e('    }')
        e('    if (done == n) return 1;')
        e('    done = 0;')
        e('#endif')
        e('    {')
        e('        int fd = open("/dev/urandom", O_RDONLY')
        e('#ifdef O_CLOEXEC')
        e('            | O_CLOEXEC')
        e('#endif')
        e('        );')
        e('        if (fd < 0) return 0;')
        e('        while (done < n) {')
        e('            ssize_t r = read(fd, buf + done, n - done);')
        e('            if (r > 0) { done += (size_t)r; continue; }')
        e('            if (r < 0 && errno == EINTR) continue;')
        e('            close(fd);')
        e('            return 0;')
        e('        }')
        e('        close(fd);')
        e('        return 1;')
        e('    }')
        e('#endif')
        e('}')
        e('static unsigned char *kshana_csprng_bytes(long long n) {')
        e('    if (kshana_hush_flag) {')
        e('        kshana_rt_file_err = "hush: csprng suppressed (dry-run)";')
        e('        return NULL;')
        e('    }')
        e('    if (n < 1 || n > 1048576) {')
        e('        kshana_rt_file_err = "csprng: n must be 1..1048576";')
        e('        return NULL;')
        e('    }')
        e('    unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)n);')
        e('    if (!kshana_csprng_fill(buf, (size_t)n)) {')
        e('        memset(buf, 0, (size_t)n);')
        e('        kshana_rt_file_err = "csprng: OS secure random source unavailable";')
        e('        return NULL;')
        e('    }')
        e('    kshana_rt_file_err = "";')
        e('    return buf;')
        e('}')
        e('static kshana_arr_i *kshana_csprng(long long n) {')
        e('    kshana_arr_i *out = kshana_arr_i_new();')
        e('    unsigned char *b = kshana_csprng_bytes(n);')
        e('    if (!b) return out;')
        e('    for (long long k = 0; k < n; k++) kshana_push_i(out, (long long)b[k]);')
        e('    return out;')
        e('}')
        e('static const char *kshana_csprnghex(long long n) {')
        e('    unsigned char *b = kshana_csprng_bytes(n);')
        e('    if (!b) return "";')
        e('    static const char *hd = "0123456789abcdef";')
        e('    char *r = (char *)kshana_alloc_raw((size_t)n * 2 + 1);')
        e('    for (long long k = 0; k < n; k++) {')
        e('        r[2 * k] = hd[b[k] >> 4];')
        e('        r[2 * k + 1] = hd[b[k] & 15];')
        e('    }')
        e('    r[2 * n] = 0;')
        e('    return r;')
        e('}')
        e('static const char *kshana_csprngb64(long long n) {')
        e('    unsigned char *b = kshana_csprng_bytes(n);')
        e('    if (!b) return "";')
        e('    static const char *bd = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";')
        e('    size_t olen = ((size_t)n + 2) / 3 * 4;')
        e('    char *r = (char *)kshana_alloc_raw(olen + 1);')
        e('    size_t o = 0;')
        e('    for (long long k = 0; k < n; k += 3) {')
        e('        unsigned int v = (unsigned int)b[k] << 16;')
        e('        int rem = (int)(n - k);')
        e('        if (rem > 1) v |= (unsigned int)b[k + 1] << 8;')
        e('        if (rem > 2) v |= (unsigned int)b[k + 2];')
        e('        r[o++] = bd[(v >> 18) & 63];')
        e('        r[o++] = bd[(v >> 12) & 63];')
        e('        r[o++] = rem > 1 ? bd[(v >> 6) & 63] : 61;')
        e('        r[o++] = rem > 2 ? bd[v & 63] : 61;')
        e('    }')
        e('    r[o] = 0;')
        e('    return r;')
        e('}')
        e('/* ---- Regex: POSIX ERE via regcomp, own engine on Windows (v7.7) ---- */')
        e('#if !defined(_WIN32) && !defined(__wasi__) && !defined(KSHANA_OWN_REGEX)')
        e('static int kshana_rx_compile(regex_t *re, const char *pat) {')
        e('    if (regcomp(re, pat, REG_EXTENDED | REG_NEWLINE) != 0) {')
        e('        kshana_rt_file_err = "invalid regex pattern";')
        e('        return 0;')
        e('    }')
        e('    kshana_rt_file_err = "";')
        e('    return 1;')
        e('}')
        e('static int kshana_rxm(const char *s, const char *pat) {')
        e('    regex_t re;')
        e('    if (!kshana_rx_compile(&re, pat)) return 0;')
        e('    int ok = regexec(&re, s, 0, NULL, 0) == 0;')
        e('    regfree(&re);')
        e('    return ok;')
        e('}')
        e('static const char *kshana_rxf(const char *s, const char *pat) {')
        e('    regex_t re;')
        e('    if (!kshana_rx_compile(&re, pat)) return "";')
        e('    regmatch_t m;')
        e('    const char *r = "";')
        e('    if (regexec(&re, s, 1, &m, 0) == 0)')
        e('        r = kshana_strdup_n(s + m.rm_so, (size_t)(m.rm_eo - m.rm_so));')
        e('    regfree(&re);')
        e('    return r;')
        e('}')
        e('static const char *kshana_rxr(const char *s, const char *pat, const char *repl) {')
        e('    regex_t re;')
        e('    if (!kshana_rx_compile(&re, pat)) return s;')
        e('    kshana_sb b = {0, 0, 0};')
        e('    size_t off = 0, len = strlen(s);')
        e('    for (;;) {')
        e('        regmatch_t m;')
        e("        int flags = (off > 0 && s[off - 1] != '\\n') ? REG_NOTBOL : 0;")
        e('        if (regexec(&re, s + off, 1, &m, flags) != 0) break;')
        e('        kshana_sb_putn(&b, s + off, (size_t)m.rm_so);')
        e('        for (const char *p = repl; *p; p++) {')
        e("            if (*p == '&') kshana_sb_putn(&b, s + off + m.rm_so,")
        e('                                           (size_t)(m.rm_eo - m.rm_so));')
        e("            else if (*p == '\\\\' && p[1] == '&') { kshana_sb_putc(&b, '&'); p++; }")
        e('            else kshana_sb_putc(&b, *p);')
        e('        }')
        e('        off += (size_t)m.rm_eo;')
        e('        if (m.rm_eo == m.rm_so) {')
        e('            if (off >= len) break;')
        e('            kshana_sb_putc(&b, s[off]);')
        e('            off++;')
        e('        }')
        e('    }')
        e('    kshana_sb_puts(&b, s + off);')
        e('    regfree(&re);')
        e('    return kshana_sb_done(&b);')
        e('}')
        e('#else')
        e('/* Own ERE regex engine (v7.7): Windows has no POSIX regex.h, so')
        e('   rxm/rxf/rxr run on this Thompson NFA (Pike VM) there instead of')
        e('   the old stub. Leftmost-longest like POSIX, REG_NEWLINE semantics')
        e('   (. and [^...] skip \\n, ^/$ match at line bounds). Supported:')
        e('   literals . ^ $ [...] [^...] ranges [:class:] * + ? {m,n} | ()')
        e('   backslash escapes of punctuation plus \\n \\t \\r, and the GNU')
        e('   extensions \\s \\S \\w \\W \\b \\B \\< \\> that glibc regcomp')
        e('   accepts. No backreferences (\\1 is a literal \'1\' here, unlike')
        e('   glibc); unknown escapes are the literal char, POSIX-style.')
        e('   Pattern caps: 16384 AST nodes / 32768 NFA instructions. KSHANA_OWN_REGEX forces it on POSIX too')
        e('   (used by the parity tests against regcomp). */')
        e('typedef struct { int op; int c; int x; int y; unsigned char cls[32]; } kshana_rx_inst;')
        e('typedef struct { int type; int c; int l; int r; unsigned char cls[32]; } kshana_rx_node;')
        e('static kshana_rx_node *kshana_rx_nodes = NULL;')
        e('static int kshana_rx_nnodes = 0;')
        e('static kshana_rx_inst *kshana_rx_prog = NULL;')
        e('static int kshana_rx_nprog = 0;')
        e('static const char *kshana_rx_pat = NULL;')
        e('static int kshana_rx_pos = 0;')
        e('static int kshana_rx_err = 0;')
        e('static int kshana_rx_newnode(int type, int c, int l, int r) {')
        e('    if (kshana_rx_nnodes >= 16384) { kshana_rx_err = 1; return 0; }')
        e('    int id = kshana_rx_nnodes++;')
        e('    kshana_rx_nodes[id].type = type;')
        e('    kshana_rx_nodes[id].c = c;')
        e('    kshana_rx_nodes[id].l = l;')
        e('    kshana_rx_nodes[id].r = r;')
        e('    memset(kshana_rx_nodes[id].cls, 0, 32);')
        e('    return id;')
        e('}')
        e('static int kshana_rx_copy(int id) {')
        e('    if (id < 0) return -1;')
        e('    int l = kshana_rx_nodes[id].l >= 0 ? kshana_rx_copy(kshana_rx_nodes[id].l) : -1;')
        e('    int r = kshana_rx_nodes[id].r >= 0 ? kshana_rx_copy(kshana_rx_nodes[id].r) : -1;')
        e('    int nid = kshana_rx_newnode(kshana_rx_nodes[id].type, kshana_rx_nodes[id].c, l, r);')
        e('    memcpy(kshana_rx_nodes[nid].cls, kshana_rx_nodes[id].cls, 32);')
        e('    return nid;')
        e('}')
        e('static void kshana_rx_class_set(unsigned char *cls, int lo, int hi) {')
        e('    for (int c = lo; c <= hi; c++) cls[c >> 3] |= (unsigned char)(1 << (c & 7));')
        e('}')
        e('static int kshana_rx_posix_class(const char *name, unsigned char *cls) {')
        e('    if (!strcmp(name, "alpha")) { kshana_rx_class_set(cls, \'a\', \'z\'); kshana_rx_class_set(cls, \'A\', \'Z\'); }')
        e('    else if (!strcmp(name, "digit")) kshana_rx_class_set(cls, \'0\', \'9\');')
        e('    else if (!strcmp(name, "alnum")) { kshana_rx_posix_class("alpha", cls); kshana_rx_class_set(cls, \'0\', \'9\'); }')
        e('    else if (!strcmp(name, "space")) { kshana_rx_class_set(cls, 9, 13); kshana_rx_class_set(cls, 32, 32); }')
        e('    else if (!strcmp(name, "upper")) kshana_rx_class_set(cls, \'A\', \'Z\');')
        e('    else if (!strcmp(name, "lower")) kshana_rx_class_set(cls, \'a\', \'z\');')
        e('    else if (!strcmp(name, "xdigit")) { kshana_rx_class_set(cls, \'0\', \'9\'); kshana_rx_class_set(cls, \'a\', \'f\'); kshana_rx_class_set(cls, \'A\', \'F\'); }')
        e('    else if (!strcmp(name, "punct")) { kshana_rx_class_set(cls, 33, 47); kshana_rx_class_set(cls, 58, 64); kshana_rx_class_set(cls, 91, 96); kshana_rx_class_set(cls, 123, 126); }')
        e('    else if (!strcmp(name, "cntrl")) { kshana_rx_class_set(cls, 0, 31); kshana_rx_class_set(cls, 127, 127); }')
        e('    else if (!strcmp(name, "print")) kshana_rx_class_set(cls, 32, 126);')
        e('    else if (!strcmp(name, "graph")) kshana_rx_class_set(cls, 33, 126);')
        e('    else if (!strcmp(name, "blank")) { kshana_rx_class_set(cls, 9, 9); kshana_rx_class_set(cls, 32, 32); }')
        e('    else return 0;')
        e('    return 1;')
        e('}')
        e('static int kshana_rx_escape_char(int c) {')
        e('    if (c == \'n\') return 10;')
        e('    if (c == \'t\') return 9;')
        e('    if (c == \'r\') return 13;')
        e('    return c;')
        e('}')
        e('static int kshana_rx_parse_alt(void);')
        e('static int kshana_rx_parse_class(void) {')
        e('    int id = kshana_rx_newnode(2, 0, -1, -1);')
        e('    unsigned char *cls = kshana_rx_nodes[id].cls;')
        e('    int negate = 0;')
        e('    if (kshana_rx_pat[kshana_rx_pos] == \'^\') { negate = 1; kshana_rx_pos++; }')
        e('    int first = 1;')
        e('    while (kshana_rx_pat[kshana_rx_pos] && (first || kshana_rx_pat[kshana_rx_pos] != \']\')) {')
        e('        first = 0;')
        e('        if (kshana_rx_pat[kshana_rx_pos] == \'[\' && kshana_rx_pat[kshana_rx_pos + 1] == \':\') {')
        e('            const char *end = strstr(kshana_rx_pat + kshana_rx_pos + 2, ":]");')
        e('            if (end && end - (kshana_rx_pat + kshana_rx_pos + 2) < 16) {')
        e('                char name[16];')
        e('                size_t nl = (size_t)(end - (kshana_rx_pat + kshana_rx_pos + 2));')
        e('                memcpy(name, kshana_rx_pat + kshana_rx_pos + 2, nl);')
        e('                name[nl] = 0;')
        e('                if (kshana_rx_posix_class(name, cls)) {')
        e('                    kshana_rx_pos = (int)(end - kshana_rx_pat) + 2;')
        e('                    continue;')
        e('                }')
        e('                kshana_rx_err = 1;')
        e('                return id;')
        e('            }')
        e('        }')
        e('        if (kshana_rx_pat[kshana_rx_pos] == \'\\\\\' &&')
        e('            (kshana_rx_pat[kshana_rx_pos + 1] == \'s\' || kshana_rx_pat[kshana_rx_pos + 1] == \'w\' ||')
        e('             kshana_rx_pat[kshana_rx_pos + 1] == \'S\' || kshana_rx_pat[kshana_rx_pos + 1] == \'W\')) {')
        e('            unsigned char tmp[32];')
        e('            memset(tmp, 0, 32);')
        e('            kshana_rx_posix_class(kshana_rx_pat[kshana_rx_pos + 1] == \'s\' ||')
        e('                                  kshana_rx_pat[kshana_rx_pos + 1] == \'S\' ? "space" : "alnum", tmp);')
        e('            if (kshana_rx_pat[kshana_rx_pos + 1] == \'w\' || kshana_rx_pat[kshana_rx_pos + 1] == \'W\')')
        e('                kshana_rx_class_set(tmp, \'_\', \'_\');')
        e('            int neg = kshana_rx_pat[kshana_rx_pos + 1] == \'S\' || kshana_rx_pat[kshana_rx_pos + 1] == \'W\';')
        e('            for (int k = 0; k < 32; k++) cls[k] |= neg ? (unsigned char)~tmp[k] : tmp[k];')
        e('            kshana_rx_pos += 2;')
        e('            continue;')
        e('        }')
        e('        int lo;')
        e('        if (kshana_rx_pat[kshana_rx_pos] == \'\\\\\' && kshana_rx_pat[kshana_rx_pos + 1]) {')
        e('            int ec = (unsigned char)kshana_rx_pat[kshana_rx_pos + 1];')
        e('            if ((ec >= \'a\' && ec <= \'z\') || (ec >= \'A\' && ec <= \'Z\')) {')
        e('                if (ec != \'n\' && ec != \'t\' && ec != \'r\') { kshana_rx_err = 1; return id; }')
        e('            }')
        e('            lo = kshana_rx_escape_char(ec);')
        e('            kshana_rx_pos += 2;')
        e('        } else {')
        e('            lo = (unsigned char)kshana_rx_pat[kshana_rx_pos++];')
        e('        }')
        e('        if (kshana_rx_pat[kshana_rx_pos] == \'-\' && kshana_rx_pat[kshana_rx_pos + 1] &&')
        e('            kshana_rx_pat[kshana_rx_pos + 1] != \']\') {')
        e('            kshana_rx_pos++;')
        e('            int hi;')
        e('            if (kshana_rx_pat[kshana_rx_pos] == \'\\\\\' && kshana_rx_pat[kshana_rx_pos + 1]) {')
        e('                hi = kshana_rx_escape_char((unsigned char)kshana_rx_pat[kshana_rx_pos + 1]);')
        e('                kshana_rx_pos += 2;')
        e('            } else {')
        e('                hi = (unsigned char)kshana_rx_pat[kshana_rx_pos++];')
        e('            }')
        e('            if (hi < lo) { kshana_rx_err = 1; return id; }')
        e('            kshana_rx_class_set(cls, lo, hi);')
        e('        } else {')
        e('            kshana_rx_class_set(cls, lo, lo);')
        e('        }')
        e('    }')
        e('    if (kshana_rx_pat[kshana_rx_pos] != \']\') { kshana_rx_err = 1; return id; }')
        e('    kshana_rx_pos++;')
        e('    if (negate) {')
        e('        for (int k = 0; k < 32; k++) cls[k] = (unsigned char)~cls[k];')
        e('        cls[10 >> 3] &= (unsigned char)~(1 << (10 & 7));')
        e('    }')
        e('    return id;')
        e('}')
        e('static int kshana_rx_parse_atom(void) {')
        e('    char c = kshana_rx_pat[kshana_rx_pos];')
        e('    if (c == \'(\') {')
        e('        kshana_rx_pos++;')
        e('        int inner = kshana_rx_parse_alt();')
        e('        if (kshana_rx_pat[kshana_rx_pos] != \')\') { kshana_rx_err = 1; return inner; }')
        e('        kshana_rx_pos++;')
        e('        return inner;')
        e('    }')
        e('    if (c == \'[\') { kshana_rx_pos++; return kshana_rx_parse_class(); }')
        e('    if (c == \'.\') { kshana_rx_pos++; return kshana_rx_newnode(1, 0, -1, -1); }')
        e('    if (c == \'^\') { kshana_rx_pos++; return kshana_rx_newnode(5, 0, -1, -1); }')
        e('    if (c == \'$\') { kshana_rx_pos++; return kshana_rx_newnode(6, 0, -1, -1); }')
        e('    if (c == \'\\\\\') {')
        e('        int e = (unsigned char)kshana_rx_pat[kshana_rx_pos + 1];')
        e('        if (!e) { kshana_rx_err = 1; return kshana_rx_newnode(0, \'\\\\\', -1, -1); }')
        e('        kshana_rx_pos += 2;')
        e('        if (e == \'s\' || e == \'S\' || e == \'w\' || e == \'W\') {')
        e('            int id = kshana_rx_newnode(2, 0, -1, -1);')
        e('            kshana_rx_posix_class(e == \'s\' || e == \'S\' ? "space" : "alnum",')
        e('                                  kshana_rx_nodes[id].cls);')
        e('            if (e == \'w\' || e == \'W\')')
        e('                kshana_rx_class_set(kshana_rx_nodes[id].cls, \'_\', \'_\');')
        e('            if (e == \'S\' || e == \'W\') {')
        e('                for (int k = 0; k < 32; k++)')
        e('                    kshana_rx_nodes[id].cls[k] = (unsigned char)~kshana_rx_nodes[id].cls[k];')
        e('                if (e == \'S\')')
        e('                    kshana_rx_nodes[id].cls[10 >> 3] &= (unsigned char)~(1 << (10 & 7));')
        e('            }')
        e('            return id;')
        e('        }')
        e('        if (e == \'b\') return kshana_rx_newnode(11, 0, -1, -1);')
        e('        if (e == \'B\') return kshana_rx_newnode(12, 0, -1, -1);')
        e('        if (e == \'<\') return kshana_rx_newnode(13, 0, -1, -1);')
        e('        if (e == \'>\') return kshana_rx_newnode(14, 0, -1, -1);')
        e('        return kshana_rx_newnode(0, kshana_rx_escape_char(e), -1, -1);')
        e('    }')
        e('    kshana_rx_pos++;')
        e('    return kshana_rx_newnode(0, (unsigned char)c, -1, -1);')
        e('}')
        e('static int kshana_rx_parse_repeat(void) {')
        e('    char c0 = kshana_rx_pat[kshana_rx_pos];')
        e('    if (c0 == \'*\' || c0 == \'+\' || c0 == \'?\' || c0 == \'{\') {')
        e('        kshana_rx_err = 1;')
        e('        return kshana_rx_newnode(10, 0, -1, -1);')
        e('    }')
        e('    int atom = kshana_rx_parse_atom();')
        e('    for (;;) {')
        e('        char c = kshana_rx_pat[kshana_rx_pos];')
        e('        if (c == \'*\') { kshana_rx_pos++; atom = kshana_rx_newnode(7, 0, atom, -1); }')
        e('        else if (c == \'+\') { kshana_rx_pos++; atom = kshana_rx_newnode(8, 0, atom, -1); }')
        e('        else if (c == \'?\') { kshana_rx_pos++; atom = kshana_rx_newnode(9, 0, atom, -1); }')
        e('        else if (c == \'{\') {')
        e('            const char *p = kshana_rx_pat + kshana_rx_pos + 1;')
        e('            if (*p < \'0\' || *p > \'9\') { kshana_rx_err = 1; return atom; }')
        e('            long mn = strtol(p, (char **)&p, 10);')
        e('            long mx = mn;')
        e('            if (*p == \',\') {')
        e('                p++;')
        e('                if (*p >= \'0\' && *p <= \'9\') mx = strtol(p, (char **)&p, 10);')
        e('                else mx = -1;')
        e('            }')
        e('            if (*p != \'}\' || mn > 100000 || mx > 100000 || (mx >= 0 && mx < mn)) {')
        e('                kshana_rx_err = 1;')
        e('                return atom;')
        e('            }')
        e('            kshana_rx_pos = (int)(p - kshana_rx_pat) + 1;')
        e('            int out = -1;')
        e('            for (long k = 0; k < mn; k++) {')
        e('                int piece = k == 0 ? atom : kshana_rx_copy(atom);')
        e('                out = out < 0 ? piece : kshana_rx_newnode(3, 0, out, piece);')
        e('            }')
        e('            if (mx < 0) {')
        e('                int star = kshana_rx_newnode(7, 0, kshana_rx_copy(atom), -1);')
        e('                out = out < 0 ? star : kshana_rx_newnode(3, 0, out, star);')
        e('            } else {')
        e('                for (long k = mn; k < mx; k++) {')
        e('                    int q = kshana_rx_newnode(9, 0, kshana_rx_copy(atom), -1);')
        e('                    out = out < 0 ? q : kshana_rx_newnode(3, 0, out, q);')
        e('                }')
        e('            }')
        e('            if (out < 0) out = kshana_rx_newnode(10, 0, -1, -1);')
        e('            atom = out;')
        e('        }')
        e('        else break;')
        e('    }')
        e('    return atom;')
        e('}')
        e('static int kshana_rx_parse_concat(void) {')
        e('    int out = -1;')
        e('    while (kshana_rx_pat[kshana_rx_pos] && kshana_rx_pat[kshana_rx_pos] != \'|\' &&')
        e('           kshana_rx_pat[kshana_rx_pos] != \')\') {')
        e('        int piece = kshana_rx_parse_repeat();')
        e('        out = out < 0 ? piece : kshana_rx_newnode(3, 0, out, piece);')
        e('        if (kshana_rx_err) return out;')
        e('    }')
        e('    if (out < 0) out = kshana_rx_newnode(10, 0, -1, -1);')
        e('    return out;')
        e('}')
        e('static int kshana_rx_parse_alt(void) {')
        e('    int left = kshana_rx_parse_concat();')
        e('    while (kshana_rx_pat[kshana_rx_pos] == \'|\') {')
        e('        kshana_rx_pos++;')
        e('        int right = kshana_rx_parse_concat();')
        e('        left = kshana_rx_newnode(4, 0, left, right);')
        e('    }')
        e('    return left;')
        e('}')
        e('static int kshana_rx_emit_inst(int op, int c, int x, int y) {')
        e('    if (kshana_rx_nprog >= 32768) { kshana_rx_err = 1; return 0; }')
        e('    int pc = kshana_rx_nprog++;')
        e('    kshana_rx_prog[pc].op = op;')
        e('    kshana_rx_prog[pc].c = c;')
        e('    kshana_rx_prog[pc].x = x;')
        e('    kshana_rx_prog[pc].y = y;')
        e('    memset(kshana_rx_prog[pc].cls, 0, 32);')
        e('    return pc;')
        e('}')
        e('static int kshana_rx_emit(int id, int next) {')
        e('    kshana_rx_node *n = &kshana_rx_nodes[id];')
        e('    if (n->type == 0) return kshana_rx_emit_inst(0, n->c, next, 0);')
        e('    if (n->type == 1) return kshana_rx_emit_inst(1, 0, next, 0);')
        e('    if (n->type == 2) {')
        e('        int pc = kshana_rx_emit_inst(2, 0, next, 0);')
        e('        memcpy(kshana_rx_prog[pc].cls, n->cls, 32);')
        e('        return pc;')
        e('    }')
        e('    if (n->type == 5) return kshana_rx_emit_inst(5, 0, next, 0);')
        e('    if (n->type == 6) return kshana_rx_emit_inst(6, 0, next, 0);')
        e('    if (n->type >= 11 && n->type <= 14)')
        e('        return kshana_rx_emit_inst(n->type - 3, 0, next, 0);')
        e('    if (n->type == 10) return next;')
        e('    if (n->type == 3) {')
        e('        int right = kshana_rx_emit(n->r, next);')
        e('        return kshana_rx_emit(n->l, right);')
        e('    }')
        e('    if (n->type == 4) {')
        e('        int l = kshana_rx_emit(n->l, next);')
        e('        int r = kshana_rx_emit(n->r, next);')
        e('        return kshana_rx_emit_inst(3, 0, l, r);')
        e('    }')
        e('    if (n->type == 7) {')
        e('        int pc = kshana_rx_emit_inst(3, 0, 0, next);')
        e('        kshana_rx_prog[pc].x = kshana_rx_emit(n->l, pc);')
        e('        return pc;')
        e('    }')
        e('    if (n->type == 8) {')
        e('        int pc = kshana_rx_emit_inst(3, 0, 0, next);')
        e('        int body = kshana_rx_emit(n->l, pc);')
        e('        kshana_rx_prog[pc].x = body;')
        e('        return body;')
        e('    }')
        e('    if (n->type == 9) {')
        e('        int body = kshana_rx_emit(n->l, next);')
        e('        return kshana_rx_emit_inst(3, 0, body, next);')
        e('    }')
        e('    kshana_rx_err = 1;')
        e('    return next;')
        e('}')
        e('static int kshana_rx_compile_own(const char *pat) {')
        e('    kshana_rx_nodes = (kshana_rx_node *)kshana_alloc_raw(sizeof(kshana_rx_node) * 16384);')
        e('    kshana_rx_prog = (kshana_rx_inst *)kshana_alloc_raw(sizeof(kshana_rx_inst) * 32768);')
        e('    kshana_rx_nnodes = 0;')
        e('    kshana_rx_nprog = 0;')
        e('    kshana_rx_pat = pat;')
        e('    kshana_rx_pos = 0;')
        e('    kshana_rx_err = 0;')
        e('    int root = kshana_rx_parse_alt();')
        e('    while (kshana_rx_pat[kshana_rx_pos] == \')\') {')
        e('        kshana_rx_pos++;')
        e('        int lit = kshana_rx_newnode(0, \')\', -1, -1);')
        e('        int rest = kshana_rx_parse_alt();')
        e('        root = kshana_rx_newnode(3, 0, kshana_rx_newnode(3, 0, root, lit), rest);')
        e('    }')
        e('    if (kshana_rx_pat[kshana_rx_pos]) kshana_rx_err = 1;')
        e('    if (kshana_rx_err) {')
        e('        kshana_rt_file_err = "invalid regex pattern";')
        e('        return -1;')
        e('    }')
        e('    int match = kshana_rx_emit_inst(7, 0, 0, 0);')
        e('    int start = kshana_rx_emit(root, match);')
        e('    if (kshana_rx_err) {')
        e('        kshana_rt_file_err = "invalid regex pattern";')
        e('        return -1;')
        e('    }')
        e('    kshana_rt_file_err = "";')
        e('    return start;')
        e('}')
        e('static void kshana_rx_addthread(int *list, int *nlist, int pc, const char *s, long long pos, int *seen, int gen) {')
        e('    if (pc < 0 || seen[pc] == gen) return;')
        e('    seen[pc] = gen;')
        e('    kshana_rx_inst *in = &kshana_rx_prog[pc];')
        e('    if (in->op == 3) {')
        e('        kshana_rx_addthread(list, nlist, in->x, s, pos, seen, gen);')
        e('        kshana_rx_addthread(list, nlist, in->y, s, pos, seen, gen);')
        e('    } else if (in->op == 5) {')
        e('        if (pos == 0 || s[pos - 1] == \'\\n\')')
        e('            kshana_rx_addthread(list, nlist, in->x, s, pos, seen, gen);')
        e('    } else if (in->op == 6) {')
        e('        if (s[pos] == 0 || s[pos] == \'\\n\')')
        e('            kshana_rx_addthread(list, nlist, in->x, s, pos, seen, gen);')
        e('    } else if (in->op >= 8 && in->op <= 11) {')
        e('        int before = pos > 0 && ((s[pos - 1] >= \'a\' && s[pos - 1] <= \'z\') ||')
        e('                     (s[pos - 1] >= \'A\' && s[pos - 1] <= \'Z\') ||')
        e('                     (s[pos - 1] >= \'0\' && s[pos - 1] <= \'9\') || s[pos - 1] == \'_\');')
        e('        int after = s[pos] && ((s[pos] >= \'a\' && s[pos] <= \'z\') ||')
        e('                    (s[pos] >= \'A\' && s[pos] <= \'Z\') ||')
        e('                    (s[pos] >= \'0\' && s[pos] <= \'9\') || s[pos] == \'_\');')
        e('        int ok = in->op == 8 ? (before != after) :')
        e('                 in->op == 9 ? (before == after) :')
        e('                 in->op == 10 ? (!before && after) : (before && !after);')
        e('        if (ok) kshana_rx_addthread(list, nlist, in->x, s, pos, seen, gen);')
        e('    } else {')
        e('        list[(*nlist)++] = pc;')
        e('    }')
        e('}')
        e('static long long kshana_rx_run_at(int start, const char *s, long long pos) {')
        e('    long long len = (long long)strlen(s);')
        e('    int *clist = (int *)kshana_alloc_raw(sizeof(int) * 32768);')
        e('    int *nlist = (int *)kshana_alloc_raw(sizeof(int) * 32768);')
        e('    int *seen = (int *)kshana_alloc_raw(sizeof(int) * 32768);')
        e('    memset(seen, 0, sizeof(int) * 32768);')
        e('    int gen = 1;')
        e('    int nc = 0;')
        e('    kshana_rx_addthread(clist, &nc, start, s, pos, seen, gen);')
        e('    long long best = -1;')
        e('    for (long long p = pos;; p++) {')
        e('        for (int k = 0; k < nc; k++)')
        e('            if (kshana_rx_prog[clist[k]].op == 7) best = p;')
        e('        if (p >= len || nc == 0) break;')
        e('        unsigned char ch = (unsigned char)s[p];')
        e('        int nn = 0;')
        e('        gen++;')
        e('        for (int k = 0; k < nc; k++) {')
        e('            kshana_rx_inst *in = &kshana_rx_prog[clist[k]];')
        e('            int take = 0;')
        e('            if (in->op == 0 && in->c == ch) take = 1;')
        e('            else if (in->op == 1 && ch != \'\\n\') take = 1;')
        e('            else if (in->op == 2 && (in->cls[ch >> 3] & (1 << (ch & 7)))) take = 1;')
        e('            if (take) kshana_rx_addthread(nlist, &nn, in->x, s, p + 1, seen, gen);')
        e('        }')
        e('        int *tmp = clist; clist = nlist; nlist = tmp;')
        e('        nc = nn;')
        e('    }')
        e('    return best;')
        e('}')
        e('static int kshana_rx_search(const char *s, const char *pat, long long from, long long *mso, long long *meo) {')
        e('    int start = kshana_rx_compile_own(pat);')
        e('    if (start < 0) return -1;')
        e('    long long len = (long long)strlen(s);')
        e('    for (long long pos = from; pos <= len; pos++) {')
        e('        long long end = kshana_rx_run_at(start, s, pos);')
        e('        if (end >= 0) { *mso = pos; *meo = end; return 1; }')
        e('    }')
        e('    return 0;')
        e('}')
        e('static int kshana_rxm(const char *s, const char *pat) {')
        e('    long long so, eo;')
        e('    return kshana_rx_search(s, pat, 0, &so, &eo) == 1;')
        e('}')
        e('static const char *kshana_rxf(const char *s, const char *pat) {')
        e('    long long so, eo;')
        e('    if (kshana_rx_search(s, pat, 0, &so, &eo) != 1) return "";')
        e('    return kshana_strdup_n(s + so, (size_t)(eo - so));')
        e('}')
        e('static const char *kshana_rxr(const char *s, const char *pat, const char *repl) {')
        e('    int start = kshana_rx_compile_own(pat);')
        e('    if (start < 0) return s;')
        e('    kshana_sb b = {0, 0, 0};')
        e('    long long len = (long long)strlen(s);')
        e('    long long off = 0;')
        e('    for (;;) {')
        e('        long long so = -1, eo = -1;')
        e('        for (long long pos = off; pos <= len; pos++) {')
        e('            long long end = kshana_rx_run_at(start, s, pos);')
        e('            if (end >= 0) { so = pos; eo = end; break; }')
        e('        }')
        e('        if (so < 0) break;')
        e('        kshana_sb_putn(&b, s + off, (size_t)(so - off));')
        e('        for (const char *p = repl; *p; p++) {')
        e('            if (*p == \'&\') kshana_sb_putn(&b, s + so, (size_t)(eo - so));')
        e('            else if (*p == \'\\\\\' && p[1] == \'&\') { kshana_sb_putc(&b, \'&\'); p++; }')
        e('            else kshana_sb_putc(&b, *p);')
        e('        }')
        e('        off = eo;')
        e('        if (eo == so) {')
        e('            if (off >= len) break;')
        e('            kshana_sb_putc(&b, s[off]);')
        e('            off++;')
        e('        }')
        e('    }')
        e('    kshana_sb_puts(&b, s + off);')
        e('    return kshana_sb_done(&b);')
        e('}')
        e('#endif')
        e('/* ---- path / file utils ---- */')
        e('static int kshana_isd(const char *path) {')
        e('    struct stat st;')
        e('    return stat(path, &st) == 0 && S_ISDIR(st.st_mode);')
        e('}')
        e('static kshana_arr_s *kshana_ls(const char *dir) {')
        e('    kshana_arr_s *r = kshana_arr_s_new();')
        e('    DIR *d = opendir(dir[0] ? dir : ".");')
        e('    if (!d) { kshana_rt_file_err = "cannot open directory"; return r; }')
        e('    kshana_rt_file_err = "";')
        e('    struct dirent *ent;')
        e('    while ((ent = readdir(d)) != NULL) {')
        e('        if (!strcmp(ent->d_name, ".") || !strcmp(ent->d_name, "..")) continue;')
        e('        kshana_push_s(r, kshana_strdup_n(ent->d_name, strlen(ent->d_name)));')
        e('    }')
        e('    closedir(d);')
        e('    kshana_sort_s(r);')
        e('    return r;')
        e('}')
        e('static int kshana_mkdir1(const char *path) {')
        e('#ifdef _WIN32')
        e('    return mkdir(path);')
        e('#else')
        e('    return mkdir(path, 0777);')
        e('#endif')
        e('}')
        e('static int kshana_mkd(const char *path) {')
        e('    if (kshana_hush_flag) { kshana_rt_file_err = ""; return 1; }')
        e('    if (!path[0]) { kshana_rt_file_err = "empty path"; return 0; }')
        e('    char *tmp = (char *)kshana_strdup_n(path, strlen(path));')
        e('    size_t n = strlen(tmp);')
        e("    while (n > 1 && tmp[n - 1] == '/') tmp[--n] = 0;")
        e('    for (size_t k = 1; k < n; k++) {')
        e("        if (tmp[k] == '/') { tmp[k] = 0; kshana_mkdir1(tmp); tmp[k] = '/'; }")
        e('    }')
        e('    kshana_mkdir1(tmp);')
        e('    int ok = kshana_isd(tmp);')
        e('    kshana_rt_file_err = ok ? "" : "cannot create directory";')
        e('    return ok;')
        e('}')
        e('static int kshana_rm(const char *path) {')
        e('    if (kshana_hush_flag) { kshana_rt_file_err = ""; return 1; }')
        e('    int ok = kshana_isd(path) ? rmdir(path) == 0 : unlink(path) == 0;')
        e('    kshana_rt_file_err = ok ? "" : "cannot remove (missing, or non-empty directory)";')
        e('    return ok;')
        e('}')
        e('static int kshana_cp(const char *src, const char *dst) {')
        e('    if (kshana_hush_flag) { kshana_rt_file_err = ""; return 1; }')
        e('    FILE *in = fopen(src, "rb");')
        e('    if (!in) { kshana_rt_file_err = "cannot open source file"; return 0; }')
        e('    FILE *out = fopen(dst, "wb");')
        e('    if (!out) { fclose(in); kshana_rt_file_err = "cannot open destination file"; return 0; }')
        e('    char tmp[8192]; size_t got; int ok = 1;')
        e('    while ((got = fread(tmp, 1, sizeof(tmp), in)) > 0)')
        e('        if (fwrite(tmp, 1, got, out) != got) { ok = 0; break; }')
        e('    if (ferror(in)) ok = 0;')
        e('    fclose(in);')
        e('    if (fclose(out) != 0) ok = 0;')
        e('    if (ok) { struct stat st; if (stat(src, &st) == 0) chmod(dst, st.st_mode & 0777); }')
        e('    kshana_rt_file_err = ok ? "" : "copy failed";')
        e('    return ok;')
        e('}')
        e('static int kshana_mv(const char *src, const char *dst) {')
        e('    if (kshana_hush_flag) { kshana_rt_file_err = ""; return 1; }')
        e('    if (rename(src, dst) == 0) { kshana_rt_file_err = ""; return 1; }')
        e('    if (kshana_cp(src, dst) && unlink(src) == 0) { kshana_rt_file_err = ""; return 1; }')
        e('    kshana_rt_file_err = "cannot move file";')
        e('    return 0;')
        e('}')
        e('static const char *kshana_base(const char *path) {')
        e('    size_t n = strlen(path);')
        e("    while (n > 1 && path[n - 1] == '/') n--;")
        e('    if (n == 0) return "";')
        e('    size_t k = n;')
        e("    while (k > 0 && path[k - 1] != '/') k--;")
        e('    return kshana_strdup_n(path + k, n - k);')
        e('}')
        e('static const char *kshana_dir(const char *path) {')
        e('    size_t n = strlen(path);')
        e("    while (n > 1 && path[n - 1] == '/') n--;")
        e('    size_t k = n;')
        e("    while (k > 0 && path[k - 1] != '/') k--;")
        e('    if (k == 0) return ".";')
        e('    size_t e = k - 1;')
        e("    while (e > 1 && path[e - 1] == '/') e--;")
        e('    if (e == 0) return "/";')
        e('    return kshana_strdup_n(path, e);')
        e('}')
        e('static const char *kshana_ext(const char *path) {')
        e('    const char *b = kshana_base(path);')
        e("    const char *dot = strrchr(b, '.');")
        e('    if (!dot || dot == b || !dot[1]) return "";')
        e('    return dot + 1;')
        e('}')
        e('/* ---- v6.2: always-on stack trace (frame-pointer walk), try/catch ---- */')
        e('static _Thread_local const char *kshana_rt_stack_fn[256];')
        e('static _Thread_local int kshana_rt_stack_line[256];')
        e('static _Thread_local int kshana_rt_stack_depth = 0;')
        e('static int kshana_rt_debug = -1;')
        e('static _Thread_local const char *kshana_rt_ex = "";')
        e('static _Thread_local const char *kshana_rt_ex_stack = "";')
        e('static _Thread_local jmp_buf kshana_try_stack[64];')
        e('static _Thread_local int kshana_try_depth = 0;')
        e('static _Thread_local int kshana_rt_stack_at_try[64];')
        e('typedef struct { const void *addr; const char *name; int line; } kshana_fn_ent;')
        e('static const kshana_fn_ent *kshana_fn_table = 0;')
        e('static int kshana_fn_count = 0;')
        e('static void *kshana_box(const void *p, size_t n) {')
        e('    void *r = kshana_alloc(n);')
        e('    memcpy(r, p, n);')
        e('    return r;')
        e('}')
        e('static void kshana_trace_enter(const char *fn, int line) {')
        e('    fprintf(stderr, "DBG enter %s (line %d) depth %d\\n", fn, line, kshana_rt_stack_depth);')
        e('}')
        e('static void kshana_trace_pop(void) {')
        e('    if (kshana_rt_stack_depth > 0) kshana_rt_stack_depth--;')
        e('}')
        e('/* ---- v6.3 interactive debugger (compiled into --debug builds) ----')
        e('   Activated by KSHANA_DBG=1 or KSHANA_BREAK=line,fn,... (the CLI sets')
        e('   these for `kshana debug` / `--break`). Stops at program entry, then')
        e('   at breakpoints; commands come from stdin, prompt/output on stderr:')
        e('   b <line|fn>  clear <line|fn>  info  c  s (step)  n (next, over calls)')
        e('   p <var>  vars  bt  q  help. EOF on stdin disables the debugger and')
        e('   the program runs on. Variable tables are registered per frame by')
        e('   codegen (params+locals; globals in the main frame). */')
        e('typedef struct { const char *name; const char *type; void *ptr; } kshana_dbg_var;')
        e('typedef struct { const char *fn; int line; const kshana_dbg_var *vars; int nvars; } kshana_dbg_frame;')
        e('static _Thread_local kshana_dbg_frame kshana_dbg_frames[256];')
        e('static _Thread_local int kshana_dbg_depth = 0;')
        e('static _Thread_local int kshana_dbg_mode = 0;')
        e('static _Thread_local int kshana_dbg_next_depth = 0;')
        e('static _Thread_local int kshana_dbg_started = 0;')
        e('static int kshana_dbg_on = -1;')
        e('static int kshana_dbg_bp_line[256];')
        e('static int kshana_dbg_bp_nline = 0;')
        e('static char kshana_dbg_bp_fn[64][128];')
        e('static int kshana_dbg_bp_nfn = 0;')
        e('static int kshana_dbg_isnum(const char *s) {')
        e('    if (!s[0]) return 0;')
        e("    for (int k = 0; s[k]; k++) if (s[k] < '0' || s[k] > '9') return 0;")
        e('    return 1;')
        e('}')
        e('static void kshana_dbg_add_bp(const char *s) {')
        e('    if (kshana_dbg_isnum(s)) {')
        e('        int line = atoi(s);')
        e('        for (int k = 0; k < kshana_dbg_bp_nline; k++) if (kshana_dbg_bp_line[k] == line) return;')
        e('        if (kshana_dbg_bp_nline < 256) kshana_dbg_bp_line[kshana_dbg_bp_nline++] = line;')
        e('    } else if (s[0]) {')
        e('        for (int k = 0; k < kshana_dbg_bp_nfn; k++) if (!strcmp(kshana_dbg_bp_fn[k], s)) return;')
        e('        if (kshana_dbg_bp_nfn < 64) {')
        e('            snprintf(kshana_dbg_bp_fn[kshana_dbg_bp_nfn], 128, "%s", s);')
        e('            kshana_dbg_bp_nfn++;')
        e('        }')
        e('    }')
        e('}')
        e('static void kshana_dbg_clear_bp(const char *s) {')
        e('    if (kshana_dbg_isnum(s)) {')
        e('        int line = atoi(s);')
        e('        for (int k = 0; k < kshana_dbg_bp_nline; k++)')
        e('            if (kshana_dbg_bp_line[k] == line) { kshana_dbg_bp_line[k] = kshana_dbg_bp_line[--kshana_dbg_bp_nline]; return; }')
        e('    } else {')
        e('        for (int k = 0; k < kshana_dbg_bp_nfn; k++)')
        e('            if (!strcmp(kshana_dbg_bp_fn[k], s)) {')
        e('                kshana_dbg_bp_nfn--;')
        e('                if (k != kshana_dbg_bp_nfn) memcpy(kshana_dbg_bp_fn[k], kshana_dbg_bp_fn[kshana_dbg_bp_nfn], 128);')
        e('                return;')
        e('            }')
        e('    }')
        e('}')
        e('static void kshana_dbg_init(void) {')
        e('    if (kshana_dbg_on >= 0) return;')
        e('    const char *e = getenv("KSHANA_DBG");')
        e('    kshana_dbg_on = (e && e[0] && strcmp(e, "0")) ? 1 : 0;')
        e('    if (kshana_dbg_on && !getenv("KSHANA_DEBUG")) kshana_rt_debug = 0;')
        e('    const char *b = getenv("KSHANA_BREAK");')
        e('    if (b && b[0]) {')
        e('        kshana_dbg_on = 1;')
        e('        char buf[1024];')
        e('        snprintf(buf, sizeof buf, "%s", b);')
        e('        char *p = buf;')
        e('        while (*p) {')
        e("            char *comma = strchr(p, ',');")
        e('            if (comma) *comma = 0;')
        e("            while (*p == ' ') p++;")
        e('            char *end = p + strlen(p);')
        e("            while (end > p && end[-1] == ' ') *--end = 0;")
        e('            if (*p) kshana_dbg_add_bp(p);')
        e('            if (!comma) break;')
        e('            p = comma + 1;')
        e('        }')
        e('    }')
        e('    if (kshana_dbg_on && !getenv("KSHANA_DEBUG")) kshana_rt_debug = 0;')
        e('}')
        e('static void kshana_dbg_push(const char *fn, const kshana_dbg_var *vars, int nvars) {')
        e('    kshana_dbg_init();')
        e('    if (kshana_dbg_depth < 256) {')
        e('        kshana_dbg_frames[kshana_dbg_depth].fn = fn;')
        e('        kshana_dbg_frames[kshana_dbg_depth].line = 0;')
        e('        kshana_dbg_frames[kshana_dbg_depth].vars = vars;')
        e('        kshana_dbg_frames[kshana_dbg_depth].nvars = nvars;')
        e('        kshana_dbg_depth++;')
        e('    }')
        e('}')
        e('static void kshana_dbg_pop(void) {')
        e('    if (kshana_dbg_depth > 0) kshana_dbg_depth--;')
        e('}')
        e('static void kshana_dbg_print_var(const kshana_dbg_var *v) {')
        e('    fprintf(stderr, "%s:%s = ", v->name, v->type);')
        e('    if (!strcmp(v->type, "i")) fprintf(stderr, "%lld\\n", *(long long *)v->ptr);')
        e('    else if (!strcmp(v->type, "f")) fprintf(stderr, "%g\\n", *(double *)v->ptr);')
        e('    else if (!strcmp(v->type, "b")) fprintf(stderr, "%s\\n", *(int *)v->ptr ? "true" : "false");')
        e('    else if (!strcmp(v->type, "s")) {')
        e('        const char *s = *(const char **)v->ptr;')
        e('        fprintf(stderr, "\\"%s\\"\\n", s ? s : "");')
        e("    } else if (v->type[0] == 'a' || v->type[0] == 'm') {")
        e('        void *p = *(void **)v->ptr;')
        e('        if (p) fprintf(stderr, "<%s len=%lld>\\n", v->type, *(long long *)p);')
        e('        else fprintf(stderr, "<%s null>\\n", v->type);')
        e('    } else fprintf(stderr, "<%s>\\n", v->type);')
        e('}')
        e('static int kshana_dbg_show(const char *name) {')
        e('    for (int f = kshana_dbg_depth - 1; f >= 0; f--)')
        e('        for (int k = 0; k < kshana_dbg_frames[f].nvars; k++)')
        e('            if (!strcmp(kshana_dbg_frames[f].vars[k].name, name)) {')
        e('                kshana_dbg_print_var(&kshana_dbg_frames[f].vars[k]);')
        e('                return 1;')
        e('            }')
        e('    return 0;')
        e('}')
        e('static void kshana_dbg_prompt(int line, const char *fn) {')
        e('    fprintf(stderr, "kdbg: stopped at line %d in %s\\n", line, fn);')
        e('    for (;;) {')
        e('        fprintf(stderr, "(kdbg) ");')
        e('        fflush(stderr);')
        e('        char buf[512];')
        e('        if (!fgets(buf, sizeof buf, stdin)) {')
        e('            fprintf(stderr, "\\nkdbg: stdin EOF, continuing\\n");')
        e('            kshana_dbg_on = 0;')
        e('            kshana_dbg_mode = 0;')
        e('            return;')
        e('        }')
        e('        char *p = buf;')
        e("        while (*p == ' ' || *p == '\\t') p++;")
        e('        char *end = p + strlen(p);')
        e("        while (end > p && (end[-1] == '\\n' || end[-1] == '\\r' || end[-1] == ' ' || end[-1] == '\\t')) *--end = 0;")
        e('        if (!*p) continue;')
        e('        char *arg = p;')
        e("        while (*arg && *arg != ' ' && *arg != '\\t') arg++;")
        e("        if (*arg) { *arg = 0; arg++; while (*arg == ' ' || *arg == '\\t') arg++; }")
        e('        if (!strcmp(p, "c") || !strcmp(p, "continue")) { kshana_dbg_mode = 0; return; }')
        e('        if (!strcmp(p, "s") || !strcmp(p, "step")) { kshana_dbg_mode = 1; return; }')
        e('        if (!strcmp(p, "n") || !strcmp(p, "next")) {')
        e('            kshana_dbg_mode = 2;')
        e('            kshana_dbg_next_depth = kshana_rt_stack_depth;')
        e('            return;')
        e('        }')
        e('        if (!strcmp(p, "q") || !strcmp(p, "quit")) {')
        e('            fprintf(stderr, "kdbg: quit\\n");')
        e('            exit(0);')
        e('        }')
        e('        if (!strcmp(p, "b") || !strcmp(p, "break")) {')
        e('            if (*arg) { kshana_dbg_add_bp(arg); fprintf(stderr, "kdbg: breakpoint set: %s\\n", arg); }')
        e('            else fprintf(stderr, "kdbg: usage: b <line|function>\\n");')
        e('            continue;')
        e('        }')
        e('        if (!strcmp(p, "clear") || !strcmp(p, "delete")) {')
        e('            if (*arg) { kshana_dbg_clear_bp(arg); fprintf(stderr, "kdbg: breakpoint cleared: %s\\n", arg); }')
        e('            else fprintf(stderr, "kdbg: usage: clear <line|function>\\n");')
        e('            continue;')
        e('        }')
        e('        if (!strcmp(p, "info")) {')
        e('            for (int k = 0; k < kshana_dbg_bp_nline; k++)')
        e('                fprintf(stderr, "kdbg: breakpoint line %d\\n", kshana_dbg_bp_line[k]);')
        e('            for (int k = 0; k < kshana_dbg_bp_nfn; k++)')
        e('                fprintf(stderr, "kdbg: breakpoint function %s\\n", kshana_dbg_bp_fn[k]);')
        e('            if (!kshana_dbg_bp_nline && !kshana_dbg_bp_nfn)')
        e('                fprintf(stderr, "kdbg: no breakpoints\\n");')
        e('            continue;')
        e('        }')
        e('        if (!strcmp(p, "p") || !strcmp(p, "print")) {')
        e('            if (!*arg) fprintf(stderr, "kdbg: usage: p <variable>\\n");')
        e('            else if (!kshana_dbg_show(arg))')
        e('                fprintf(stderr, "kdbg: no variable \'%s\' in scope\\n", arg);')
        e('            continue;')
        e('        }')
        e('        if (!strcmp(p, "vars") || !strcmp(p, "locals")) {')
        e('            if (kshana_dbg_depth > 0) {')
        e('                kshana_dbg_frame *fr = &kshana_dbg_frames[kshana_dbg_depth - 1];')
        e('                for (int k = 0; k < fr->nvars; k++) kshana_dbg_print_var(&fr->vars[k]);')
        e('                if (!fr->nvars) fprintf(stderr, "kdbg: no variables in %s\\n", fr->fn);')
        e('            }')
        e('            continue;')
        e('        }')
        e('        if (!strcmp(p, "bt") || !strcmp(p, "backtrace") || !strcmp(p, "where")) {')
        e('            for (int f = kshana_dbg_depth - 1; f >= 0; f--)')
        e('                fprintf(stderr, "#%d %s line %d\\n", kshana_dbg_depth - 1 - f,')
        e('                        kshana_dbg_frames[f].fn, kshana_dbg_frames[f].line);')
        e('            continue;')
        e('        }')
        e('        if (!strcmp(p, "h") || !strcmp(p, "help")) {')
        e('            fprintf(stderr, "kdbg: b <line|fn> | clear <line|fn> | info | c | s | n | p <var> | vars | bt | q\\n");')
        e('            continue;')
        e('        }')
        e('        fprintf(stderr, "kdbg: unknown command \'%s\' (help)\\n", p);')
        e('    }')
        e('}')
        e('static void kshana_dbg_enter(const char *fn, int line) {')
        e('    kshana_dbg_init();')
        e('    if (!kshana_dbg_on) return;')
        e('    if (kshana_dbg_depth > 0) kshana_dbg_frames[kshana_dbg_depth - 1].line = line;')
        e('    if (!kshana_dbg_started) {')
        e('        kshana_dbg_started = 1;')
        e('        kshana_dbg_prompt(line, fn);')
        e('        return;')
        e('    }')
        e('    for (int k = 0; k < kshana_dbg_bp_nfn; k++)')
        e('        if (!strcmp(kshana_dbg_bp_fn[k], fn)) { kshana_dbg_prompt(line, fn); return; }')
        e('}')
        e('static void kshana_trace_line(int line) {')
        e('    if (kshana_rt_debug > 0) fprintf(stderr, "DBG line %d\\n", line);')
        e('    kshana_dbg_init();')
        e('    if (!kshana_dbg_on) return;')
        e('    while (kshana_dbg_depth > kshana_rt_stack_depth && kshana_dbg_depth > 0) kshana_dbg_depth--;')
        e('    if (kshana_dbg_depth > 0) kshana_dbg_frames[kshana_dbg_depth - 1].line = line;')
        e('    const char *fn = kshana_dbg_depth > 0 ? kshana_dbg_frames[kshana_dbg_depth - 1].fn : "main";')
        e('    if (kshana_dbg_mode == 1) { kshana_dbg_mode = 0; kshana_dbg_prompt(line, fn); return; }')
        e('    if (kshana_dbg_mode == 2 && kshana_rt_stack_depth <= kshana_dbg_next_depth) {')
        e('        kshana_dbg_mode = 0; kshana_dbg_prompt(line, fn); return;')
        e('    }')
        e('    for (int k = 0; k < kshana_dbg_bp_nline; k++)')
        e('        if (kshana_dbg_bp_line[k] == line) { kshana_dbg_prompt(line, fn); return; }')
        e('}')
        e('static const char *kshana_fn_name(const void *ret, int *line) {')
        e('    const kshana_fn_ent *best = 0;')
        e('    int k;')
        e('    if (!kshana_fn_table) return 0;')
        e('    for (k = 0; k < kshana_fn_count; k++) {')
        e('        if (kshana_fn_table[k].addr <= ret && (!best || kshana_fn_table[k].addr > best->addr)) best = &kshana_fn_table[k];')
        e('    }')
        e('    if (!best || !best->name[0]) return 0;')
        e('    if ((const char *)ret - (const char *)best->addr > 4194304) return 0;')
        e('    *line = best->line;')
        e('    return best->name;')
        e('}')
        e('static int kshana_collect_stack(const char **names, int *lines, int max) {')
        e('    int n = 0;')
        e('#if defined(__GNUC__) || defined(__clang__)')
        e('    void **fp = (void **)__builtin_frame_address(0);')
        e('    int depth;')
        e('    for (depth = 0; fp && depth < 512 && n < max; depth++) {')
        e('        void *ret;')
        e('        void **next;')
        e('        int line = 0;')
        e('        const char *name;')
        e('        if (((unsigned long)fp & 7) != 0) break;')
        e('        ret = fp[1];')
        e('        next = (void **)fp[0];')
        e('        name = ret ? kshana_fn_name((const char *)ret - 1, &line) : 0;')
        e('        if (name) { names[n] = name; lines[n] = line; n++; if (strcmp(name, "main") == 0) break; }')
        e('        if (!next || next <= fp) break;')
        e('        if ((char *)next - (char *)fp > 16777216) break;')
        e('        fp = next;')
        e('    }')
        e('#endif')
        e('    if (n == 0 && kshana_rt_stack_depth > 0) {')
        e('        int k;')
        e('        for (k = kshana_rt_stack_depth - 1; k >= 0 && n < max; k--) { names[n] = kshana_rt_stack_fn[k]; lines[n] = kshana_rt_stack_line[k]; n++; }')
        e('    }')
        e('    return n;')
        e('}')
        e('static const char *kshana_stack_str(void) {')
        e('    const char *names[256];')
        e('    int lines[256];')
        e('    int n = kshana_collect_stack(names, lines, 256);')
        e('    kshana_sb b = {0, 0, 0};')
        e('    char tmp[64];')
        e('    int k;')
        e('    for (k = n - 1; k >= 0; k--) {')
        e('        if (k < n - 1) kshana_sb_puts(&b, " > ");')
        e('        kshana_sb_puts(&b, names[k]);')
        e('        snprintf(tmp, sizeof(tmp), ":%d", lines[k]);')
        e('        kshana_sb_puts(&b, tmp);')
        e('    }')
        e('    return kshana_sb_done(&b);')
        e('}')
        e('static const char *kshana_trace(void) {')
        e('    if (kshana_rt_ex_stack[0]) return kshana_rt_ex_stack;')
        e('    return kshana_stack_str();')
        e('}')
        e('static const char *kshana_stack_json(void) {')
        e('    const char *names[256];')
        e('    int lines[256];')
        e('    int n = kshana_collect_stack(names, lines, 256);')
        e('    kshana_sb b = {0, 0, 0};')
        e('    char tmp[64];')
        e('    int k;')
        e("    kshana_sb_putc(&b, '[');")
        e('    for (k = n - 1; k >= 0; k--) {')
        e("        if (k < n - 1) kshana_sb_putc(&b, ',');")
        e('        kshana_sb_putc(&b, \'"\');')
        e('        kshana_sb_puts(&b, names[k]);')
        e('        snprintf(tmp, sizeof(tmp), ":%d", lines[k]);')
        e('        kshana_sb_puts(&b, tmp);')
        e('        kshana_sb_putc(&b, \'"\');')
        e('    }')
        e("    kshana_sb_putc(&b, ']');")
        e('    return kshana_sb_done(&b);')
        e('}')
        e('static void kshana_rt_error(const char *code, const char *msg, int line) {')
        e('    kshana_rt_ex = msg;')
        e('    kshana_rt_ex_stack = kshana_stack_str();')
        e('    if (kshana_try_depth > 0) {')
        e('        kshana_try_depth--;')
        e('        kshana_rt_stack_depth = kshana_rt_stack_at_try[kshana_try_depth];')
        e('        longjmp(kshana_try_stack[kshana_try_depth], 1);')
        e('    }')
        e('    fprintf(stderr, "{\\"ok\\":false,\\"error\\":{\\"code\\":\\"%s\\",\\"severity\\":\\"error\\",\\"message\\":\\"%s\\",\\"line\\":%d,\\"stack\\":%s}}\\n",')
        e('            code, kshana_jesc(msg), line, kshana_stack_json());')
        e('    exit(1);')
        e('}')
        e('static void kshana_thr(const char *msg) { kshana_rt_error("R199", msg, 0); }')
        e('static const char *kshana_ex(void) { return kshana_rt_ex; }')
        e('/* ---- v6.6 stack guard: deep recursion -> structured R110, not SIGSEGV.')
        e('   Handler runs on an alternate signal stack (the real stack is full).')
        e('   POSIX only; Windows keeps the OS default. --fast tail calls avoid')
        e('   the overflow entirely for tail-recursive functions. */')
        e('#if !defined(_WIN32) && !defined(__wasi__)')
        e('static void kshana_segv_handler(int sig) {')
        e('    (void)sig;')
        e('    static const char msg[] = "{\\"ok\\":false,\\"error\\":{\\"code\\":\\"R110\\",\\"severity\\":\\"error\\",\\"message\\":\\"stack overflow (deep recursion) or invalid memory access; tail-recursive code can use --fast\\",\\"line\\":0,\\"stack\\":[]}}\\n";')
        e('    ssize_t w = write(2, msg, sizeof(msg) - 1); (void)w;')
        e('    _exit(1);')
        e('}')
        e('static char kshana_altstack[65536];')
        e('#endif')
        e('static void kshana_guard_install(void) {')
        e('#if !defined(_WIN32) && !defined(__wasi__)')
        e('    stack_t ss; ss.ss_sp = kshana_altstack; ss.ss_size = sizeof(kshana_altstack); ss.ss_flags = 0;')
        e('    sigaltstack(&ss, NULL);')
        e('    struct sigaction sa; memset(&sa, 0, sizeof(sa));')
        e('    sa.sa_handler = kshana_segv_handler; sa.sa_flags = SA_ONSTACK;')
        e('    sigaction(SIGSEGV, &sa, NULL);')
        e('    sigaction(SIGBUS, &sa, NULL);')
        e('#endif')
        e('}')
        e('static long long kshana_idiv(long long a, long long b, int line) {')
        e('    if (!b) kshana_rt_error("R103", "division by zero", line);')
        e('    if (a == LLONG_MIN && b == -1) return a;')
        e('    return a / b;')
        e('}')
        e('static long long kshana_imod(long long a, long long b, int line) {')
        e('    if (!b) kshana_rt_error("R103", "modulo by zero", line);')
        e('    if (a == LLONG_MIN && b == -1) return 0;')
        e('    return a % b;')
        e('}')
        e('/* ---- v6 math ---- */')
        e('static double kshana_sin(double x) { return sin(x); }')
        e('static double kshana_cos(double x) { return cos(x); }')
        e('static double kshana_tan(double x) { return tan(x); }')
        e('static double kshana_asin(double x) { return asin(x); }')
        e('static double kshana_acos(double x) { return acos(x); }')
        e('static double kshana_atan(double x) { return atan(x); }')
        e('static double kshana_atan2(double y, double x) { return atan2(y, x); }')
        e('static double kshana_log(double x) { return log(x); }')
        e('static double kshana_log10(double x) { return log10(x); }')
        e('static double kshana_exp(double x) { return exp(x); }')
        e('static double kshana_sinh(double x) { return sinh(x); }')
        e('static double kshana_cosh(double x) { return cosh(x); }')
        e('static double kshana_tanh(double x) { return tanh(x); }')
        e('static double kshana_hypot(double x, double y) { return hypot(x, y); }')
        e('static long long kshana_sgn(double x) { return (x > 0) - (x < 0); }')
        e('static long long kshana_clamp_i(long long x, long long lo, long long hi) {')
        e('    if (hi < lo) { long long t = lo; lo = hi; hi = t; }')
        e('    return x < lo ? lo : (x > hi ? hi : x);')
        e('}')
        e('static double kshana_clamp_f(double x, double lo, double hi) {')
        e('    if (hi < lo) { double t = lo; lo = hi; hi = t; }')
        e('    return x < lo ? lo : (x > hi ? hi : x);')
        e('}')
        e('/* ---- v6 strings ---- */')
        e('static const char *kshana_padl(const char *s, long long w, const char *c) {')
        e('    long long n = (long long)strlen(s);')
        e('    if (w <= n) return s;')
        e('    if (w > (long long)((size_t)-1 / 2)) kshana_oom();')
        e("    char ch = c[0] ? c[0] : ' ';")
        e('    char *r = (char *)kshana_alloc((size_t)w + 1);')
        e('    memset(r, ch, (size_t)(w - n));')
        e('    memcpy(r + (w - n), s, (size_t)n + 1);')
        e('    return r;')
        e('}')
        e('static const char *kshana_padr(const char *s, long long w, const char *c) {')
        e('    long long n = (long long)strlen(s);')
        e('    if (w <= n) return s;')
        e('    if (w > (long long)((size_t)-1 / 2)) kshana_oom();')
        e("    char ch = c[0] ? c[0] : ' ';")
        e('    char *r = (char *)kshana_alloc((size_t)w + 1);')
        e('    memcpy(r, s, (size_t)n);')
        e('    memset(r + n, ch, (size_t)(w - n));')
        e('    r[w] = 0;')
        e('    return r;')
        e('}')
        e('static const char *kshana_rpt(const char *s, long long count) {')
        e('    if (count <= 0) return "";')
        e('    size_t n = strlen(s);')
        e('    if (n && (size_t)count > ((size_t)-1 / 2) / n) kshana_oom();')
        e('    char *r = (char *)kshana_alloc(n * (size_t)count + 1);')
        e('    for (long long k = 0; k < count; k++) memcpy(r + (size_t)k * n, s, n);')
        e('    r[n * (size_t)count] = 0;')
        e('    return r;')
        e('}')
        e('static const char *kshana_rvs(const char *s) {')
        e('    size_t n = strlen(s);')
        e('    char *r = (char *)kshana_alloc(n + 1);')
        e('    for (size_t k = 0; k < n; k++) r[k] = s[n - 1 - k];')
        e('    r[n] = 0;')
        e('    return r;')
        e('}')
        e('static long long kshana_cnt(const char *s, const char *sub) {')
        e('    size_t m = strlen(sub);')
        e('    if (!m) return 0;')
        e('    long long count = 0;')
        e('    size_t n = strlen(s);')
        e('    const char *p = s;')
        e('    if (m == 1) {')
        e('        while ((p = (const char *)memchr(p, sub[0], (size_t)(s + n - p))) != NULL) { count++; p++; }')
        e('        return count;')
        e('    }')
        e('    /* first-byte scan + memcmp beats strstr/memchr when matches are')
        e('       dense (measured ~2-4x on the string benchmark) */')
        e('    for (p = s; p + m <= s + n; p++) {')
        e('        if (p[0] == sub[0] && memcmp(p, sub, m) == 0) { count++; p += m - 1; }')
        e('    }')
        e('    return count;')
        e('}')
        e('static const char *kshana_cap(const char *s) {')
        e('    char *r = (char *)kshana_strdup_n(s, strlen(s));')
        e("    if (r[0] >= 'a' && r[0] <= 'z') r[0] = (char)(r[0] - 32);")
        e('    return r;')
        e('}')
        e('static const char *kshana_ttl(const char *s) {')
        e('    char *r = (char *)kshana_strdup_n(s, strlen(s));')
        e('    int start = 1;')
        e('    for (size_t k = 0; r[k]; k++) {')
        e("        if (r[k] == ' ' || r[k] == '\\t' || r[k] == '\\n') { start = 1; continue; }")
        e("        if (start && r[k] >= 'a' && r[k] <= 'z') r[k] = (char)(r[k] - 32);")
        e("        else if (!start && r[k] >= 'A' && r[k] <= 'Z') r[k] = (char)(r[k] + 32);")
        e('        start = 0;')
        e('    }')
        e('    return r;')
        e('}')
        e('/* ---- v6 files / paths / process ---- */')
        e('static long long kshana_fsz(const char *path) {')
        e('    struct stat st;')
        e('    if (stat(path, &st) != 0) { kshana_rt_file_err = "cannot stat file"; return -1; }')
        e('    kshana_rt_file_err = "";')
        e('    return (long long)st.st_size;')
        e('}')
        e('static long long kshana_fmtm(const char *path) {')
        e('    struct stat st;')
        e('    if (stat(path, &st) != 0) { kshana_rt_file_err = "cannot stat file"; return -1; }')
        e('    kshana_rt_file_err = "";')
        e('    return (long long)st.st_mtime;')
        e('}')
        e('static const char *kshana_apth(const char *path) {')
        e('#ifdef _WIN32')
        e('    char full[4096];')
        e('    if (_fullpath(full, path, sizeof full)) {')
        e('        kshana_rt_file_err = "";')
        e('        return kshana_strdup_n(full, strlen(full));')
        e('    }')
        e('#else')
        e('    char *rp = realpath(path, NULL);')
        e('    if (rp) {')
        e('        const char *r = kshana_strdup_n(rp, strlen(rp));')
        e('        free(rp);')
        e('        kshana_rt_file_err = "";')
        e('        return r;')
        e('    }')
        e('#endif')
        e('    kshana_rt_file_err = "path does not exist";')
        e("    if (path[0] == '/') return path;")
        e('    kshana_sb b = {0, 0, 0};')
        e('    kshana_sb_puts(&b, kshana_cwd());')
        e("    kshana_sb_putc(&b, '/');")
        e('    kshana_sb_puts(&b, path);')
        e('    return kshana_sb_done(&b);')
        e('}')
        e('static const char *kshana_home(void) {')
        e('    const char *v = getenv("HOME");')
        e('#ifdef _WIN32')
        e('    if (!v || !v[0]) v = getenv("USERPROFILE");')
        e('#endif')
        e('    return v ? v : "";')
        e('}')
        e('static const char *kshana_tmpd(void) {')
        e('    const char *v = getenv("TMPDIR");')
        e('#ifdef _WIN32')
        e('    if (!v || !v[0]) v = getenv("TEMP");')
        e('    if (!v || !v[0]) v = getenv("TMP");')
        e('#endif')
        e('    return (v && v[0]) ? v : "/tmp";')
        e('}')
        e('static const char *kshana_exe(void) {')
        e('    return kshana_rt_argc > 0 ? kshana_rt_argv[0] : "";')
        e('}')
        e('static void kshana_slp(long long ms) {')
        e('    if (ms <= 0 || kshana_hush_flag) return;')
        e('    struct timespec ts;')
        e('    ts.tv_sec = (time_t)(ms / 1000);')
        e('    ts.tv_nsec = (long)(ms % 1000) * 1000000L;')
        e('    nanosleep(&ts, NULL);')
        e('}')
        e('static long long kshana_nproc(void) {')
        e('#ifdef _WIN32')
        e('    const char *v = getenv("NUMBER_OF_PROCESSORS");')
        e('    long n = v ? atol(v) : 1;')
        e('#else')
        e('    long n = sysconf(_SC_NPROCESSORS_ONLN);')
        e('#endif')
        e('    return n > 0 ? (long long)n : 1;')
        e('}')
        e('static const char *kshana_uuid(void) {')
        e('    unsigned long long a = kshana_rng_next();')
        e('    unsigned long long b = kshana_rng_next();')
        e('    char *r = (char *)kshana_alloc(37);')
        e('    snprintf(r, 37, "%08llx-%04llx-4%03llx-%llx%03llx-%012llx",')
        e('             a >> 32, (a >> 16) & 0xffffULL, a & 0xfffULL,')
        e('             8ULL | ((b >> 60) & 3ULL), (b >> 48) & 0xfffULL,')
        e('             b & 0xffffffffffffULL);')
        e('    return r;')
        e('}')
        e('/* ---- v6 HTTP with headers (curl subprocess) ---- */')
        e('static const char *kshana_http_h(const char *url, const char *body, int is_post, kshana_arr_s *headers, int head_only) {')
        e('    if (kshana_hush_flag && is_post) { kshana_rt_file_err = ""; return ""; }')
        e('    kshana_sb b = {0, 0, 0};')
        e('    kshana_sb_puts(&b, "curl -g -sS -L -m 30 --proto \'=http,https\' --proto-redir \'=http,https\'");')
        e('    if (head_only) kshana_sb_puts(&b, " -I");')
        e('    if (headers) {')
        e('        for (long long k = 0; k < headers->len; k++) {')
        e('            if (strchr(headers->data[k], 13) || strchr(headers->data[k], 10)) {')
        e('                kshana_rt_file_err = "invalid header (CR/LF)"; return ""; }')
        e('            kshana_sb_puts(&b, " -H ");')
        e('            kshana_sb_puts(&b, kshana_shq(headers->data[k]));')
        e('        }')
        e('    }')
        e('    if (is_post) {')
        e('        kshana_sb_puts(&b, " --data-binary @-");')
        e('    }')
        e('    kshana_sb_puts(&b, " -- ");')
        e('    kshana_sb_puts(&b, kshana_shq(url));')
        e('    kshana_sb_puts(&b, " 2>/dev/null");')
        e('    long long code = 0;')
        e('    const char *out = kshana_capture_stdin(kshana_sb_done(&b), body, &code);')
        e('    kshana_rt_file_err = code == 0 ? "" : "http request failed (curl missing or network error)";')
        e('    return out;')
        e('}')
        e('static const char *kshana_hgeth(const char *url, kshana_arr_s *headers) {')
        e('    return kshana_http_h(url, "", 0, headers, 0);')
        e('}')
        e('static const char *kshana_hposth(const char *url, const char *body, kshana_arr_s *headers) {')
        e('    return kshana_http_h(url, body, 1, headers, 0);')
        e('}')
        e('static const char *kshana_hhead(const char *url) {')
        e('    return kshana_http_h(url, "", 0, NULL, 1);')
        e('}')
        e('/* ---- v6 crypto: SHA-256 + MD5 (own implementation, no OpenSSL) ---- */')
        e('static const unsigned int kshana_sha_k[64] = {0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};')
        e('static unsigned int kshana_rotr(unsigned int x, int n) { return (x >> n) | (x << (32 - n)); }')
        e('static const char *kshana_sha256(const char *s) {')
        e('    unsigned int h[8] = {0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};')
        e('    size_t len = strlen(s);')
        e('    size_t total = ((len + 9 + 63) / 64) * 64;')
        e('    unsigned char *msg = (unsigned char *)kshana_alloc(total);')
        e('    memcpy(msg, s, len);')
        e('    msg[len] = 0x80;')
        e('    memset(msg + len + 1, 0, total - len - 1);')
        e('    unsigned long long bits = (unsigned long long)len * 8;')
        e('    for (int k = 0; k < 8; k++) msg[total - 1 - k] = (unsigned char)(bits >> (8 * k));')
        e('    for (size_t off = 0; off < total; off += 64) {')
        e('        unsigned int w[64];')
        e('        for (int k = 0; k < 16; k++)')
        e('            w[k] = ((unsigned int)msg[off + 4*k] << 24) | ((unsigned int)msg[off + 4*k + 1] << 16) | ((unsigned int)msg[off + 4*k + 2] << 8) | (unsigned int)msg[off + 4*k + 3];')
        e('        for (int k = 16; k < 64; k++) {')
        e('            unsigned int s0 = kshana_rotr(w[k-15], 7) ^ kshana_rotr(w[k-15], 18) ^ (w[k-15] >> 3);')
        e('            unsigned int s1 = kshana_rotr(w[k-2], 17) ^ kshana_rotr(w[k-2], 19) ^ (w[k-2] >> 10);')
        e('            w[k] = w[k-16] + s0 + w[k-7] + s1;')
        e('        }')
        e('        unsigned int a=h[0],bb=h[1],c=h[2],d=h[3],e=h[4],f=h[5],g=h[6],hh=h[7];')
        e('        for (int k = 0; k < 64; k++) {')
        e('            unsigned int s1 = kshana_rotr(e, 6) ^ kshana_rotr(e, 11) ^ kshana_rotr(e, 25);')
        e('            unsigned int ch = (e & f) ^ (~e & g);')
        e('            unsigned int t1 = hh + s1 + ch + kshana_sha_k[k] + w[k];')
        e('            unsigned int s0 = kshana_rotr(a, 2) ^ kshana_rotr(a, 13) ^ kshana_rotr(a, 22);')
        e('            unsigned int maj = (a & bb) ^ (a & c) ^ (bb & c);')
        e('            unsigned int t2 = s0 + maj;')
        e('            hh=g; g=f; f=e; e=d+t1; d=c; c=bb; bb=a; a=t1+t2;')
        e('        }')
        e('        h[0]+=a; h[1]+=bb; h[2]+=c; h[3]+=d; h[4]+=e; h[5]+=f; h[6]+=g; h[7]+=hh;')
        e('    }')
        e('    char *r = (char *)kshana_alloc(65);')
        e('    for (int k = 0; k < 8; k++) snprintf(r + 8*k, 9, "%08x", h[k]);')
        e('    return r;')
        e('}')
        e('/* SHA-1 (v7.4): websocket Sec-WebSocket-Accept + general digest.')
        e('   Legacy hash -- collision-broken, do not use for security. */')
        e('static const char *kshana_sha1(const char *s) {')
        e('    unsigned int h[5] = {0x67452301,0xEFCDAB89,0x98BADCFE,0x10325476,0xC3D2E1F0};')
        e('    size_t len = strlen(s);')
        e('    size_t total = ((len + 9 + 63) / 64) * 64;')
        e('    unsigned char *msg = (unsigned char *)kshana_alloc(total);')
        e('    memcpy(msg, s, len); msg[len] = 0x80;')
        e('    memset(msg + len + 1, 0, total - len - 1);')
        e('    unsigned long long bits = (unsigned long long)len * 8;')
        e('    for (int k = 0; k < 8; k++) msg[total - 1 - k] = (unsigned char)(bits >> (8 * k));')
        e('    for (size_t off = 0; off < total; off += 64) {')
        e('        unsigned int w[80];')
        e('        for (int k = 0; k < 16; k++)')
        e('            w[k] = ((unsigned int)msg[off + 4*k] << 24) | ((unsigned int)msg[off + 4*k + 1] << 16) | ((unsigned int)msg[off + 4*k + 2] << 8) | (unsigned int)msg[off + 4*k + 3];')
        e('        for (int k = 16; k < 80; k++) { unsigned int x = w[k-3] ^ w[k-8] ^ w[k-14] ^ w[k-16]; w[k] = (x << 1) | (x >> 31); }')
        e('        unsigned int a=h[0],b=h[1],c=h[2],d=h[3],e=h[4];')
        e('        for (int k = 0; k < 80; k++) {')
        e('            unsigned int f, kk;')
        e('            if (k < 20) { f = (b & c) | (~b & d); kk = 0x5A827999; }')
        e('            else if (k < 40) { f = b ^ c ^ d; kk = 0x6ED9EBA1; }')
        e('            else if (k < 60) { f = (b & c) | (b & d) | (c & d); kk = 0x8F1BBCDC; }')
        e('            else { f = b ^ c ^ d; kk = 0xCA62C1D6; }')
        e('            unsigned int tmp = ((a << 5) | (a >> 27)) + f + e + kk + w[k];')
        e('            e = d; d = c; c = (b << 30) | (b >> 2); b = a; a = tmp;')
        e('        }')
        e('        h[0]+=a; h[1]+=b; h[2]+=c; h[3]+=d; h[4]+=e;')
        e('    }')
        e('    char *r = (char *)kshana_alloc(41);')
        e('    for (int k = 0; k < 5; k++) snprintf(r + 8*k, 9, "%08x", h[k]);')
        e('    return r;')
        e('}')
        e('static const unsigned int kshana_md5_k[64] = {0xd76aa478,0xe8c7b756,0x242070db,0xc1bdceee,0xf57c0faf,0x4787c62a,0xa8304613,0xfd469501,0x698098d8,0x8b44f7af,0xffff5bb1,0x895cd7be,0x6b901122,0xfd987193,0xa679438e,0x49b40821,0xf61e2562,0xc040b340,0x265e5a51,0xe9b6c7aa,0xd62f105d,0x02441453,0xd8a1e681,0xe7d3fbc8,0x21e1cde6,0xc33707d6,0xf4d50d87,0x455a14ed,0xa9e3e905,0xfcefa3f8,0x676f02d9,0x8d2a4c8a,0xfffa3942,0x8771f681,0x6d9d6122,0xfde5380c,0xa4beea44,0x4bdecfa9,0xf6bb4b60,0xbebfbc70,0x289b7ec6,0xeaa127fa,0xd4ef3085,0x04881d05,0xd9d4d039,0xe6db99e5,0x1fa27cf8,0xc4ac5665,0xf4292244,0x432aff97,0xab9423a7,0xfc93a039,0x655b59c3,0x8f0ccc92,0xffeff47d,0x85845dd1,0x6fa87e4f,0xfe2ce6e0,0xa3014314,0x4e0811a1,0xf7537e82,0xbd3af235,0x2ad7d2bb,0xeb86d391};')
        e('static const int kshana_md5_s[64] = {7,12,17,22,7,12,17,22,7,12,17,22,7,12,17,22,5,9,14,20,5,9,14,20,5,9,14,20,5,9,14,20,4,11,16,23,4,11,16,23,4,11,16,23,4,11,16,23,6,10,15,21,6,10,15,21,6,10,15,21,6,10,15,21};')
        e('static const char *kshana_md5(const char *s) {')
        e('    unsigned int a0=0x67452301,b0=0xefcdab89,c0=0x98badcfe,d0=0x10325476;')
        e('    size_t len = strlen(s);')
        e('    size_t total = ((len + 9 + 63) / 64) * 64;')
        e('    unsigned char *msg = (unsigned char *)kshana_alloc(total);')
        e('    memcpy(msg, s, len);')
        e('    msg[len] = 0x80;')
        e('    memset(msg + len + 1, 0, total - len - 1);')
        e('    unsigned long long bits = (unsigned long long)len * 8;')
        e('    for (int k = 0; k < 8; k++) msg[total - 8 + k] = (unsigned char)(bits >> (8 * k));')
        e('    for (size_t off = 0; off < total; off += 64) {')
        e('        unsigned int m[16];')
        e('        for (int k = 0; k < 16; k++)')
        e('            m[k] = (unsigned int)msg[off + 4*k] | ((unsigned int)msg[off + 4*k + 1] << 8) | ((unsigned int)msg[off + 4*k + 2] << 16) | ((unsigned int)msg[off + 4*k + 3] << 24);')
        e('        unsigned int a=a0,b=b0,c=c0,d=d0;')
        e('        for (int k = 0; k < 64; k++) {')
        e('            unsigned int f; int g;')
        e('            if (k < 16) { f = (b & c) | (~b & d); g = k; }')
        e('            else if (k < 32) { f = (d & b) | (~d & c); g = (5*k + 1) % 16; }')
        e('            else if (k < 48) { f = b ^ c ^ d; g = (3*k + 5) % 16; }')
        e('            else { f = c ^ (b | ~d); g = (7*k) % 16; }')
        e('            f = f + a + kshana_md5_k[k] + m[g];')
        e('            a = d; d = c; c = b;')
        e('            b = b + ((f << kshana_md5_s[k]) | (f >> (32 - kshana_md5_s[k])));')
        e('        }')
        e('        a0+=a; b0+=b; c0+=c; d0+=d;')
        e('    }')
        e('    unsigned int h[4] = {a0, b0, c0, d0};')
        e('    char *r = (char *)kshana_alloc(33);')
        e('    for (int k = 0; k < 4; k++)')
        e('        snprintf(r + 8*k, 9, "%02x%02x%02x%02x", h[k] & 0xff, (h[k] >> 8) & 0xff, (h[k] >> 16) & 0xff, (h[k] >> 24) & 0xff);')
        e('    return r;')
        e('}')
        e('/* ---- v6 base64 + hex ---- */')
        e('static const char *kshana_b64e(const char *s) {')
        e('    static const char *tab = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";')
        e('    size_t n = strlen(s);')
        e('    char *r = (char *)kshana_alloc(((n + 2) / 3) * 4 + 1);')
        e('    size_t o = 0;')
        e('    for (size_t k = 0; k < n; k += 3) {')
        e('        unsigned int v = (unsigned char)s[k] << 16;')
        e('        if (k + 1 < n) v |= (unsigned char)s[k + 1] << 8;')
        e('        if (k + 2 < n) v |= (unsigned char)s[k + 2];')
        e('        r[o++] = tab[(v >> 18) & 63];')
        e('        r[o++] = tab[(v >> 12) & 63];')
        e("        r[o++] = k + 1 < n ? tab[(v >> 6) & 63] : '=';")
        e("        r[o++] = k + 2 < n ? tab[v & 63] : '=';")
        e('    }')
        e('    r[o] = 0;')
        e('    kshana_rt_file_err = "";')
        e('    return r;')
        e('}')
        e('static int kshana_b64val(char c) {')
        e("    if (c >= 'A' && c <= 'Z') return c - 'A';")
        e("    if (c >= 'a' && c <= 'z') return c - 'a' + 26;")
        e("    if (c >= '0' && c <= '9') return c - '0' + 52;")
        e("    if (c == '+') return 62;")
        e("    if (c == '/') return 63;")
        e('    return -1;')
        e('}')
        e('static const char *kshana_b64d(const char *s) {')
        e('    size_t n = strlen(s);')
        e('    char *r = (char *)kshana_alloc(n + 1);')
        e('    size_t o = 0;')
        e('    unsigned int acc = 0;')
        e('    int nbits = 0;')
        e('    for (size_t k = 0; k < n; k++) {')
        e("        if (s[k] == '=' || s[k] == ' ' || s[k] == '\\n' || s[k] == '\\r' || s[k] == '\\t') continue;")
        e('        int v = kshana_b64val(s[k]);')
        e('        if (v < 0) { kshana_rt_file_err = "invalid base64"; return ""; }')
        e('        acc = (acc << 6) | (unsigned int)v;')
        e('        nbits += 6;')
        e('        if (nbits >= 8) {')
        e('            nbits -= 8;')
        e('            r[o++] = (char)((acc >> nbits) & 0xff);')
        e('        }')
        e('    }')
        e('    r[o] = 0;')
        e('    kshana_rt_file_err = "";')
        e('    return r;')
        e('}')
        e('static const char *kshana_hex(const char *s) {')
        e('    size_t n = strlen(s);')
        e('    char *r = (char *)kshana_alloc(n * 2 + 1);')
        e('    for (size_t k = 0; k < n; k++) snprintf(r + 2*k, 3, "%02x", (unsigned char)s[k]);')
        e('    r[n * 2] = 0;')
        e('    kshana_rt_file_err = "";')
        e('    return r;')
        e('}')
        e('static int kshana_hexval(char c) {')
        e("    if (c >= '0' && c <= '9') return c - '0';")
        e("    if (c >= 'a' && c <= 'f') return c - 'a' + 10;")
        e("    if (c >= 'A' && c <= 'F') return c - 'A' + 10;")
        e('    return -1;')
        e('}')
        e('static const char *kshana_unhex(const char *s) {')
        e('    size_t n = strlen(s);')
        e('    if (n % 2) { kshana_rt_file_err = "invalid hex (odd length)"; return ""; }')
        e('    char *r = (char *)kshana_alloc(n / 2 + 1);')
        e('    for (size_t k = 0; k < n; k += 2) {')
        e('        int hi = kshana_hexval(s[k]), lo = kshana_hexval(s[k + 1]);')
        e('        if (hi < 0 || lo < 0) { kshana_rt_file_err = "invalid hex"; return ""; }')
        e('        r[k / 2] = (char)(hi * 16 + lo);')
        e('    }')
        e('    r[n / 2] = 0;')
        e('    kshana_rt_file_err = "";')
        e('    return r;')
        e('}')
        e('/* ---- v6 interactive I/O (REPL) ---- */')
        e('static const char *kshana_rln(void) {')
        e('    size_t cap = 256, len = 0;')
        e('    char *line = (char *)malloc(cap);')
        e('    if (!line) { kshana_rt_file_err = "eof"; return ""; }')
        e('    for (;;) {')
        e('        if (!fgets(line + len, (int)(cap - len), stdin)) {')
        e('            if (len == 0) { free(line); kshana_rt_file_err = "eof"; return ""; }')
        e('            break;')
        e('        }')
        e('        len += strlen(line + len);')
        e("        if (len > 0 && line[len - 1] == '\\n') break;")
        e('        if (len + 1 < cap) break;')
        e('        cap *= 2;')
        e('        char *nl2 = (char *)realloc(line, cap);')
        e('        if (!nl2) break;')
        e('        line = nl2;')
        e('    }')
        e("    while (len > 0 && (line[len - 1] == '\\n' || line[len - 1] == '\\r')) line[--len] = 0;")
        e('    const char *r = kshana_strdup_n(line, len);')
        e('    free(line);')
        e('    kshana_rt_file_err = "";')
        e('    return r;')
        e('}')
        e('static const char *kshana_rdb(long long n) {')
        e('    if (n <= 0) { kshana_rt_file_err = ""; return ""; }')
        e('    char *buf = (char *)malloc((size_t)n + 1);')
        e('    if (!buf) { kshana_rt_file_err = "eof"; return ""; }')
        e('    size_t got = 0;')
        e('    while (got < (size_t)n) {')
        e('        size_t r = fread(buf + got, 1, (size_t)n - got, stdin);')
        e('        if (r == 0) break;')
        e('        got += r;')
        e('    }')
        e('    buf[got] = 0;')
        e('    kshana_rt_file_err = got < (size_t)n ? "eof" : "";')
        e('    const char *r = kshana_strdup_n(buf, got);')
        e('    free(buf);')
        e('    return r;')
        e('}')
        e('static int kshana_tty(void) { return isatty(0) ? 1 : 0; }')
        e('static void kshana_out(const char *s) { if (kshana_hush_flag) return; fputs(s, stdout); fflush(stdout); }')
        e('/* ---- v6 concurrency: pthread spawn/join, $f(i):i functions ---- */')
        e('typedef struct kshana_spn_slot { pthread_t th; long long (*fn)(long long); long long arg; long long result; int used; volatile int done; } kshana_spn_slot;')
        e('static kshana_spn_slot kshana_spn_slots[256];')
        e('static void *kshana_spn_run(void *p) {')
        e('    kshana_spn_slot *slot = (kshana_spn_slot *)p;')
        e('    slot->result = slot->fn(slot->arg);')
        e('    slot->done = 1;')
        e('    return NULL;')
        e('}')
        e('static long long kshana_spn(void *fn, long long arg) {')
        e('    for (int k = 0; k < 256; k++) {')
        e('        if (!kshana_spn_slots[k].used) {')
        e('            kshana_spn_slots[k].used = 1;')
        e('            kshana_spn_slots[k].fn = (long long (*)(long long))fn;')
        e('            kshana_spn_slots[k].arg = arg;')
        e('            kshana_spn_slots[k].result = 0;')
        e('            kshana_spn_slots[k].done = 0;')
        e('            if (pthread_create(&kshana_spn_slots[k].th, NULL, kshana_spn_run, &kshana_spn_slots[k]) != 0) {')
        e('                kshana_spn_slots[k].used = 0;')
        e('                kshana_rt_file_err = "cannot start thread";')
        e('                return -1;')
        e('            }')
        e('            kshana_rt_file_err = "";')
        e('            return k;')
        e('        }')
        e('    }')
        e('    kshana_rt_file_err = "too many threads (max 256 live)";')
        e('    return -1;')
        e('}')
        e('static long long kshana_thr_join(long long id) {')
        e('    if (id < 0 || id >= 256 || !kshana_spn_slots[id].used) {')
        e('        kshana_rt_file_err = "invalid thread handle";')
        e('        return 0;')
        e('    }')
        e('    pthread_join(kshana_spn_slots[id].th, NULL);')
        e('    kshana_spn_slots[id].used = 0;')
        e('    kshana_rt_file_err = "";')
        e('    return kshana_spn_slots[id].result;')
        e('}')
        e('/* ---- v6.1 locks + channels (pthreads) ----')
        e('   Locks are ERRORCHECK mutexes: recursive lock / foreign unlock is a')
        e('   structured R106 instead of a silent deadlock. Channels are bounded')
        e('   (cap > 0) or rendezvous (cap == 0), int values, close wakes everyone:')
        e('   blocked/future senders get R107, receivers drain then get R107.')
        e('   Timeout variants return false / [0,0] with fe() set instead. */')
        e('static pthread_mutex_t kshana_sync_mu = PTHREAD_MUTEX_INITIALIZER;')
        e('typedef struct { pthread_mutex_t mu; int used; } kshana_lock_slot;')
        e('static kshana_lock_slot kshana_locks[256];')
        e('static long long kshana_lnew(void) {')
        e('    pthread_mutex_lock(&kshana_sync_mu);')
        e('    for (int k = 0; k < 256; k++) if (!kshana_locks[k].used) {')
        e('        pthread_mutexattr_t at; pthread_mutexattr_init(&at);')
        e('        pthread_mutexattr_settype(&at, PTHREAD_MUTEX_ERRORCHECK);')
        e('        pthread_mutex_init(&kshana_locks[k].mu, &at);')
        e('        pthread_mutexattr_destroy(&at);')
        e('        kshana_locks[k].used = 1;')
        e('        pthread_mutex_unlock(&kshana_sync_mu);')
        e('        kshana_rt_file_err = ""; return k;')
        e('    }')
        e('    pthread_mutex_unlock(&kshana_sync_mu);')
        e('    kshana_rt_file_err = "too many locks (max 256)"; return -1;')
        e('}')
        e('static kshana_lock_slot *kshana_lock_at(long long id, int line) {')
        e('    if (id < 0 || id >= 256 || !kshana_locks[id].used)')
        e('        kshana_rt_error("R105", "invalid lock handle", line);')
        e('    return &kshana_locks[id];')
        e('}')
        e('static void kshana_lock(long long id, int line) {')
        e('    if (pthread_mutex_lock(&kshana_lock_at(id, line)->mu) != 0)')
        e('        kshana_rt_error("R106", "deadlock: lock already held by this thread", line);')
        e('}')
        e('static void kshana_unlock(long long id, int line) {')
        e('    if (pthread_mutex_unlock(&kshana_lock_at(id, line)->mu) != 0)')
        e('        kshana_rt_error("R106", "unlock of a lock not held by this thread", line);')
        e('}')
        e('static int kshana_ltry(long long id) {')
        e('    if (id < 0 || id >= 256 || !kshana_locks[id].used) {')
        e('        kshana_rt_file_err = "invalid lock handle"; return 0;')
        e('    }')
        e('    if (pthread_mutex_trylock(&kshana_locks[id].mu) == 0) {')
        e('        kshana_rt_file_err = ""; return 1;')
        e('    }')
        e('    kshana_rt_file_err = "lock is held"; return 0;')
        e('}')
        e('typedef struct { pthread_mutex_t mu; pthread_cond_t not_full; pthread_cond_t not_empty; long long *buf; long long cap; long long head; long long len; long long slot; long long gen; int has_slot; int used; int closed; int is_str; } kshana_chan;')
        e('static kshana_chan kshana_chans[256];')
        e('static long long kshana_chnew(long long cap, int line) {')
        e('    if (cap < 0 || cap > 1000000)')
        e('        kshana_rt_error("R105", "channel capacity must be between 0 and 1000000", line);')
        e('    pthread_mutex_lock(&kshana_sync_mu);')
        e('    for (int k = 0; k < 256; k++) if (!kshana_chans[k].used) {')
        e('        kshana_chan *c = &kshana_chans[k];')
        e('        pthread_mutex_init(&c->mu, NULL);')
        e('        pthread_cond_init(&c->not_full, NULL);')
        e('        pthread_cond_init(&c->not_empty, NULL);')
        e('        c->buf = cap ? (long long *)kshana_alloc(sizeof(long long) * (size_t)cap) : NULL;')
        e('        c->cap = cap; c->head = 0; c->len = 0; c->slot = 0; c->gen = 0;')
        e('        c->has_slot = 0; c->closed = 0; c->used = 1; c->is_str = 0;')
        e('        pthread_mutex_unlock(&kshana_sync_mu);')
        e('        kshana_rt_file_err = ""; return k;')
        e('    }')
        e('    pthread_mutex_unlock(&kshana_sync_mu);')
        e('    kshana_rt_file_err = "too many channels (max 256)"; return -1;')
        e('}')
        e('static kshana_chan *kshana_chan_at(long long id, int line) {')
        e('    if (id < 0 || id >= 256 || !kshana_chans[id].used)')
        e('        kshana_rt_error("R105", "invalid channel handle", line);')
        e('    return &kshana_chans[id];')
        e('}')
        e('static struct timespec kshana_deadline(long long ms) {')
        e('    struct timespec ts; clock_gettime(CLOCK_REALTIME, &ts);')
        e('    if (ms < 0) ms = 0;')
        e('    ts.tv_sec += ms / 1000;')
        e('    ts.tv_nsec += (ms % 1000) * 1000000L;')
        e('    if (ts.tv_nsec >= 1000000000L) { ts.tv_sec++; ts.tv_nsec -= 1000000000L; }')
        e('    return ts;')
        e('}')
        e('static int kshana_chsend2(long long id, long long v, long long ms, int timed, int line) {')
        e('    kshana_chan *c = kshana_chan_at(id, line);')
        e('    struct timespec dl = kshana_deadline(ms);')
        e('    pthread_mutex_lock(&c->mu);')
        e('    if (c->cap > 0) {')
        e('        while (c->len == c->cap && !c->closed) {')
        e('            int r = timed ? pthread_cond_timedwait(&c->not_full, &c->mu, &dl)')
        e('                          : pthread_cond_wait(&c->not_full, &c->mu);')
        e('            if (timed && r == ETIMEDOUT && c->len == c->cap && !c->closed) {')
        e('                pthread_mutex_unlock(&c->mu);')
        e('                kshana_rt_file_err = "channel send timed out"; return 0;')
        e('            }')
        e('        }')
        e('        if (c->closed) {')
        e('            pthread_mutex_unlock(&c->mu);')
        e('            kshana_rt_file_err = "send on closed channel";')
        e('            if (timed) return 0;')
        e('            kshana_rt_error("R107", "send on closed channel", line);')
        e('        }')
        e('        c->buf[(c->head + c->len) % c->cap] = v; c->len++;')
        e('        pthread_cond_signal(&c->not_empty);')
        e('        pthread_mutex_unlock(&c->mu);')
        e('        kshana_rt_file_err = ""; return 1;')
        e('    }')
        e('    while (c->has_slot && !c->closed) {')
        e('        int r = timed ? pthread_cond_timedwait(&c->not_full, &c->mu, &dl)')
        e('                      : pthread_cond_wait(&c->not_full, &c->mu);')
        e('        if (timed && r == ETIMEDOUT && c->has_slot && !c->closed) {')
        e('            pthread_mutex_unlock(&c->mu);')
        e('            kshana_rt_file_err = "channel send timed out"; return 0;')
        e('        }')
        e('    }')
        e('    if (c->closed) {')
        e('        pthread_mutex_unlock(&c->mu);')
        e('        kshana_rt_file_err = "send on closed channel";')
        e('        if (timed) return 0;')
        e('        kshana_rt_error("R107", "send on closed channel", line);')
        e('    }')
        e('    c->slot = v; c->has_slot = 1; long long mygen = ++c->gen;')
        e('    pthread_cond_signal(&c->not_empty);')
        e('    while (c->has_slot && c->gen == mygen && !c->closed) {')
        e('        int r = timed ? pthread_cond_timedwait(&c->not_full, &c->mu, &dl)')
        e('                      : pthread_cond_wait(&c->not_full, &c->mu);')
        e('        if (timed && r == ETIMEDOUT && c->has_slot && c->gen == mygen && !c->closed) {')
        e('            c->has_slot = 0;')
        e('            pthread_cond_broadcast(&c->not_empty);')
        e('            pthread_mutex_unlock(&c->mu);')
        e('            kshana_rt_file_err = "channel send timed out"; return 0;')
        e('        }')
        e('    }')
        e('    if (c->has_slot && c->gen == mygen) {')
        e('        c->has_slot = 0;')
        e('        pthread_mutex_unlock(&c->mu);')
        e('        kshana_rt_file_err = "send on closed channel";')
        e('        if (timed) return 0;')
        e('        kshana_rt_error("R107", "send on closed channel", line);')
        e('    }')
        e('    pthread_mutex_unlock(&c->mu);')
        e('    kshana_rt_file_err = ""; return 1;')
        e('}')
        e('static int kshana_chrecv2(long long id, long long ms, int timed, int line, long long *out) {')
        e('    kshana_chan *c = kshana_chan_at(id, line);')
        e('    struct timespec dl = kshana_deadline(ms);')
        e('    pthread_mutex_lock(&c->mu);')
        e('    if (c->cap > 0) {')
        e('        while (c->len == 0 && !c->closed) {')
        e('            int r = timed ? pthread_cond_timedwait(&c->not_empty, &c->mu, &dl)')
        e('                          : pthread_cond_wait(&c->not_empty, &c->mu);')
        e('            if (timed && r == ETIMEDOUT && c->len == 0 && !c->closed) {')
        e('                pthread_mutex_unlock(&c->mu);')
        e('                kshana_rt_file_err = "channel receive timed out"; return 0;')
        e('            }')
        e('        }')
        e('        if (c->len == 0) {')
        e('            pthread_mutex_unlock(&c->mu);')
        e('            kshana_rt_file_err = "receive on closed channel";')
        e('            if (timed) return 0;')
        e('            kshana_rt_error("R107", "receive on closed channel", line);')
        e('        }')
        e('        *out = c->buf[c->head]; c->head = (c->head + 1) % c->cap; c->len--;')
        e('        pthread_cond_signal(&c->not_full);')
        e('        pthread_mutex_unlock(&c->mu);')
        e('        kshana_rt_file_err = ""; return 1;')
        e('    }')
        e('    while (!c->has_slot && !c->closed) {')
        e('        int r = timed ? pthread_cond_timedwait(&c->not_empty, &c->mu, &dl)')
        e('                      : pthread_cond_wait(&c->not_empty, &c->mu);')
        e('        if (timed && r == ETIMEDOUT && !c->has_slot && !c->closed) {')
        e('            pthread_mutex_unlock(&c->mu);')
        e('            kshana_rt_file_err = "channel receive timed out"; return 0;')
        e('        }')
        e('    }')
        e('    if (!c->has_slot) {')
        e('        pthread_mutex_unlock(&c->mu);')
        e('        kshana_rt_file_err = "receive on closed channel";')
        e('        if (timed) return 0;')
        e('        kshana_rt_error("R107", "receive on closed channel", line);')
        e('    }')
        e('    *out = c->slot; c->has_slot = 0;')
        e('    pthread_cond_signal(&c->not_full);')
        e('    pthread_mutex_unlock(&c->mu);')
        e('    kshana_rt_file_err = ""; return 1;')
        e('}')
        e('/* ---- v6.6 string channels: same queue, pointer stored in the slot.')
        e('   Kind is fixed at creation; mixing int/string ops is R111. */')
        e('static void kshana_chan_kind(long long id, int line, int is_str) {')
        e('    kshana_chan *c = kshana_chan_at(id, line);')
        e('    if (c->is_str != is_str)')
        e('        kshana_rt_error("R111", is_str ? "string channel operation on an int channel (use chnews)" : "int channel operation on a string channel (use chnew)", line);')
        e('}')
        e('static long long kshana_chnews(long long cap, int line) {')
        e('    long long id = kshana_chnew(cap, line);')
        e('    if (id >= 0) kshana_chans[id].is_str = 1;')
        e('    return id;')
        e('}')
        e('static void kshana_chsends(long long id, const char *v, int line) {')
        e('    kshana_chan_kind(id, line, 1);')
        e('    kshana_chsend2(id, (long long)(size_t)v, 0, 0, line);')
        e('}')
        e('static int kshana_chsendts(long long id, const char *v, long long ms, int line) {')
        e('    kshana_chan_kind(id, line, 1);')
        e('    return kshana_chsend2(id, (long long)(size_t)v, ms, 1, line);')
        e('}')
        e('static const char *kshana_chrecvs(long long id, int line) {')
        e('    kshana_chan_kind(id, line, 1);')
        e('    long long v = 0; kshana_chrecv2(id, 0, 0, line, &v);')
        e('    return (const char *)(size_t)v;')
        e('}')
        e('static kshana_arr_s *kshana_chrecvts(long long id, long long ms, int line) {')
        e('    kshana_chan_kind(id, line, 1);')
        e('    long long v = 0;')
        e('    int ok = kshana_chrecv2(id, ms, 1, line, &v);')
        e('    return kshana_arr_s_of(2, ok ? "1" : "0", ok ? (const char *)(size_t)v : "");')
        e('}')
        e('static void kshana_chsend(long long id, long long v, int line) {')
        e('    kshana_chan_kind(id, line, 0);')
        e('    kshana_chsend2(id, v, 0, 0, line);')
        e('}')
        e('static int kshana_chsendt(long long id, long long v, long long ms, int line) {')
        e('    kshana_chan_kind(id, line, 0);')
        e('    return kshana_chsend2(id, v, ms, 1, line);')
        e('}')
        e('static long long kshana_chrecv(long long id, int line) {')
        e('    kshana_chan_kind(id, line, 0);')
        e('    long long v = 0; kshana_chrecv2(id, 0, 0, line, &v); return v;')
        e('}')
        e('static kshana_arr_i *kshana_chrecvt(long long id, long long ms, int line) {')
        e('    kshana_chan_kind(id, line, 0);')
        e('    long long v = 0;')
        e('    int ok = kshana_chrecv2(id, ms, 1, line, &v);')
        e('    return kshana_arr_i_of(2, (long long)ok, v);')
        e('}')
        e('static void kshana_chclose(long long id, int line) {')
        e('    kshana_chan *c = kshana_chan_at(id, line);')
        e('    pthread_mutex_lock(&c->mu);')
        e('    c->closed = 1;')
        e('    pthread_cond_broadcast(&c->not_full);')
        e('    pthread_cond_broadcast(&c->not_empty);')
        e('    pthread_mutex_unlock(&c->mu);')
        e('    kshana_rt_file_err = "";')
        e('}')
        e('/* ---- v6.7 futures: ui handle over the spn thread slots. fut() starts')
        e('   $f(i):i on a thread; await() joins (consumes the future), awaitt()')
        e('   polls with a timeout ([1,value] / [0,0]), futdone() peeks, futall()')
        e('   joins an aui in order, futrace() joins the first to finish (the')
        e('   others keep running and stay awaitable). Single-await: awaiting a')
        e('   consumed/invalid future returns 0 with fe() set. ---- */')
        e('static void kshana_fut_sleep(long long ms) {')
        e('    struct timespec ts;')
        e('    ts.tv_sec = (time_t)(ms / 1000);')
        e('    ts.tv_nsec = (long)(ms % 1000) * 1000000L;')
        e('    nanosleep(&ts, NULL);')
        e('}')
        e('static long long kshana_fut(void *fn, long long arg) {')
        e('    if (kshana_hush_flag) { kshana_rt_file_err = "hush: future not started"; return -1; }')
        e('    return kshana_spn(fn, arg);')
        e('}')
        e('static int kshana_futsdone(long long id);')
        e('static int kshana_futdone(long long id) {')
        e('    if (id >= 1000000) return kshana_futsdone(id);')
        e('    if (id < 0 || id >= 256 || !kshana_spn_slots[id].used) return 0;')
        e('    return kshana_spn_slots[id].done ? 1 : 0;')
        e('}')
        e('static long long kshana_await(long long id) {')
        e('    if (id < 0) { kshana_rt_file_err = "invalid future"; return 0; }')
        e('    return kshana_thr_join(id);')
        e('}')
        e('static kshana_arr_i *kshana_awaitt(long long id, long long ms) {')
        e('    long long waited = 0;')
        e('    while (!kshana_futdone(id)) {')
        e('        if (id < 0 || id >= 256 || !kshana_spn_slots[id].used) {')
        e('            kshana_rt_file_err = "invalid future";')
        e('            return kshana_arr_i_of(2, 0LL, 0LL);')
        e('        }')
        e('        if (waited >= ms) {')
        e('            kshana_rt_file_err = "timeout";')
        e('            return kshana_arr_i_of(2, 0LL, 0LL);')
        e('        }')
        e('        kshana_fut_sleep(1);')
        e('        waited++;')
        e('    }')
        e('    kshana_rt_file_err = "";')
        e('    return kshana_arr_i_of(2, 1LL, kshana_thr_join(id));')
        e('}')
        e('typedef struct { long long len; long long cap; int owned; long long *data; } kshana_arr_ll;')
        e('static kshana_arr_i *kshana_futall(void *vp) {')
        e('    kshana_arr_ll *a = (kshana_arr_ll *)vp;')
        e('    kshana_arr_i *r = kshana_arr_i_new();')
        e('    long long n = a ? a->len : 0;')
        e('    for (long long k = 0; k < n; k++)')
        e('        kshana_push_i(r, kshana_await(a->data[k]));')
        e('    return r;')
        e('}')
        e('static long long kshana_futrace(void *vp) {')
        e('    kshana_arr_ll *a = (kshana_arr_ll *)vp;')
        e('    long long n = a ? a->len : 0;')
        e('    if (n == 0) { kshana_rt_file_err = "futrace: empty futures"; return 0; }')
        e('    for (;;) {')
        e('        int any = 0;')
        e('        for (long long k = 0; k < n; k++) {')
        e('            long long id = a->data[k];')
        e('            if (id >= 0 && id < 256 && kshana_spn_slots[id].used) {')
        e('                any = 1;')
        e('                if (kshana_spn_slots[id].done) return kshana_thr_join(id);')
        e('            }')
        e('        }')
        e('        if (!any) { kshana_rt_file_err = "invalid future"; return 0; }')
        e('        kshana_fut_sleep(1);')
        e('    }')
        e('}')
        e('/* ---- v6.7 UTF-8 codepoint strings. Strings stay byte strings; these')
        e('   builtins decode UTF-8 (Hindi/Devanagari text = 3 bytes per codepoint).')
        e('   Invalid bytes decode as one U+FFFD-sized step of 1 byte so ulen/uat')
        e('   never crash; uvalid() reports strict validity. Indices are codepoint')
        e('   indices, negative counts from the end (uat/ucode), uslice clamps. ---- */')
        e('static long long kshana_u8_decode(const unsigned char *s, long long *cp) {')
        e('    unsigned char c = s[0];')
        e('    if (c < 0x80) { *cp = c; return 1; }')
        e('    if ((c & 0xE0) == 0xC0 && (s[1] & 0xC0) == 0x80) {')
        e('        long long v = ((long long)(c & 0x1F) << 6) | (s[1] & 0x3F);')
        e('        if (v >= 0x80) { *cp = v; return 2; }')
        e('    }')
        e('    if ((c & 0xF0) == 0xE0 && (s[1] & 0xC0) == 0x80 && (s[2] & 0xC0) == 0x80) {')
        e('        long long v = ((long long)(c & 0x0F) << 12) | ((long long)(s[1] & 0x3F) << 6) | (s[2] & 0x3F);')
        e('        if (v >= 0x800 && !(v >= 0xD800 && v <= 0xDFFF)) { *cp = v; return 3; }')
        e('    }')
        e('    if ((c & 0xF8) == 0xF0 && (s[1] & 0xC0) == 0x80 && (s[2] & 0xC0) == 0x80 && (s[3] & 0xC0) == 0x80) {')
        e('        long long v = ((long long)(c & 0x07) << 18) | ((long long)(s[1] & 0x3F) << 12) | ((long long)(s[2] & 0x3F) << 6) | (s[3] & 0x3F);')
        e('        if (v >= 0x10000 && v <= 0x10FFFF) { *cp = v; return 4; }')
        e('    }')
        e('    *cp = 0xFFFD;')
        e('    return -1;')
        e('}')
        e('static long long kshana_ulen(const char *s) {')
        e('    const unsigned char *p = (const unsigned char *)s;')
        e('    long long n = 0;')
        e('    while (*p) { long long cp; long long w = kshana_u8_decode(p, &cp); p += w > 0 ? w : 1; n++; }')
        e('    return n;')
        e('}')
        e('static int kshana_uvalid(const char *s) {')
        e('    const unsigned char *p = (const unsigned char *)s;')
        e('    while (*p) { long long cp; long long w = kshana_u8_decode(p, &cp); if (w < 0) return 0; p += w; }')
        e('    return 1;')
        e('}')
        e('static const unsigned char *kshana_u8_at(const char *s, long long idx, long long *w) {')
        e('    long long n = kshana_ulen(s);')
        e('    long long j = idx < 0 ? idx + n : idx;')
        e('    if (j < 0 || j >= n) return NULL;')
        e('    const unsigned char *p = (const unsigned char *)s;')
        e('    for (long long k = 0; k < j; k++) { long long cp; long long d = kshana_u8_decode(p, &cp); p += d > 0 ? d : 1; }')
        e('    long long cp; long long d = kshana_u8_decode(p, &cp);')
        e('    *w = d > 0 ? d : 1;')
        e('    return p;')
        e('}')
        e('static const char *kshana_uat(const char *s, long long idx) {')
        e('    long long w = 0;')
        e('    const unsigned char *p = kshana_u8_at(s, idx, &w);')
        e('    if (!p) return "";')
        e('    return kshana_strdup_n((const char *)p, (size_t)w);')
        e('}')
        e('static long long kshana_ucode(const char *s, long long idx) {')
        e('    long long w = 0;')
        e('    const unsigned char *p = kshana_u8_at(s, idx, &w);')
        e('    if (!p) return -1;')
        e('    long long cp; kshana_u8_decode(p, &cp);')
        e('    return cp;')
        e('}')
        e('static const char *kshana_uchr(long long cp) {')
        e('    char buf[8]; int n = 0;')
        e('    if (cp < 0 || cp > 0x10FFFF || (cp >= 0xD800 && cp <= 0xDFFF)) return "";')
        e('    if (cp < 0x80) buf[n++] = (char)cp;')
        e('    else if (cp < 0x800) { buf[n++] = (char)(0xC0 | (cp >> 6)); buf[n++] = (char)(0x80 | (cp & 0x3F)); }')
        e('    else if (cp < 0x10000) { buf[n++] = (char)(0xE0 | (cp >> 12)); buf[n++] = (char)(0x80 | ((cp >> 6) & 0x3F)); buf[n++] = (char)(0x80 | (cp & 0x3F)); }')
        e('    else { buf[n++] = (char)(0xF0 | (cp >> 18)); buf[n++] = (char)(0x80 | ((cp >> 12) & 0x3F)); buf[n++] = (char)(0x80 | ((cp >> 6) & 0x3F)); buf[n++] = (char)(0x80 | (cp & 0x3F)); }')
        e('    buf[n] = 0;')
        e('    return kshana_strdup_n(buf, (size_t)n);')
        e('}')
        e('static const char *kshana_uslice(const char *s, long long lo, long long hi) {')
        e('    long long n = kshana_ulen(s);')
        e('    long long a = lo < 0 ? lo + n : lo;')
        e('    long long b = hi < 0 ? hi + n : hi;')
        e('    if (a < 0) a = 0;')
        e('    if (b > n) b = n;')
        e('    if (b <= a) return "";')
        e('    const unsigned char *p = (const unsigned char *)s;')
        e('    const unsigned char *start = p;')
        e('    const unsigned char *end = p;')
        e('    for (long long k = 0; k < n; k++) {')
        e('        if (k == a) start = p;')
        e('        long long cp; long long d = kshana_u8_decode(p, &cp);')
        e('        p += d > 0 ? d : 1;')
        e('        if (k == b - 1) end = p;')
        e('    }')
        e('    return kshana_strdup_n((const char *)start, (size_t)(end - start));')
        e('}')
        e('/* ---- v6.7 TCP sockets (POSIX + Winsock2 since v7.5). Error-as-value:')
        e('   tcplisten/tcpaccept/tcpconnect return fd >= 0 or -1, tcpsend returns')
        e('   bytes sent or -1, tcprecv returns "" on close/error, tcperr() gives')
        e('   the last socket error ("" when ok), tcpport(fd) reads the bound port')
        e('   (listen on port 0 for an ephemeral port). hush: no real sockets. ---- */')
        e('static _Thread_local const char *kshana_rt_tcp_err = "";')
        e('static const char *kshana_tcperr(void) { return kshana_rt_tcp_err; }')
        e('static const char *kshana_udperr(void) { return kshana_rt_tcp_err; }')
        e('#if !defined(_WIN32) && !defined(__wasi__)')
        e('static long long kshana_tcp_fail(void) {')
        e('    const char *m = strerror(errno);')
        e('    kshana_rt_tcp_err = kshana_strdup_n(m, strlen(m));')
        e('    kshana_rt_file_err = kshana_rt_tcp_err;')
        e('    return -1;')
        e('}')
        e('static long long kshana_tcplisten(long long port) {')
        e('    if (kshana_hush_flag) { kshana_rt_tcp_err = "hush: socket not opened"; return -1; }')
        e('    signal(SIGPIPE, SIG_IGN);')
        e('    int fd = socket(AF_INET, SOCK_STREAM, 0);')
        e('    if (fd < 0) return kshana_tcp_fail();')
        e('    int one = 1;')
        e('    setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));')
        e('    struct sockaddr_in addr;')
        e('    memset(&addr, 0, sizeof(addr));')
        e('    addr.sin_family = AF_INET;')
        e('    addr.sin_addr.s_addr = htonl(INADDR_ANY);')
        e('    addr.sin_port = htons((unsigned short)port);')
        e('    if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) != 0 || listen(fd, 128) != 0) {')
        e('        long long r = kshana_tcp_fail();')
        e('        close(fd);')
        e('        return r;')
        e('    }')
        e('    kshana_rt_tcp_err = "";')
        e('    return fd;')
        e('}')
        e('static long long kshana_tcpport(long long fd) {')
        e('    struct sockaddr_in addr;')
        e('    socklen_t len = sizeof(addr);')
        e('    if (fd < 0 || getsockname((int)fd, (struct sockaddr *)&addr, &len) != 0)')
        e('        return kshana_tcp_fail();')
        e('    kshana_rt_tcp_err = "";')
        e('    return ntohs(addr.sin_port);')
        e('}')
        e('static long long kshana_tcpaccept(long long srv) {')
        e('    if (kshana_hush_flag) { kshana_rt_tcp_err = "hush: socket not opened"; return -1; }')
        e('    int fd = accept((int)srv, NULL, NULL);')
        e('    if (fd < 0) return kshana_tcp_fail();')
        e('    kshana_rt_tcp_err = "";')
        e('    return fd;')
        e('}')
        e('static long long kshana_tcpacceptt(long long srv, long long ms) {')
        e('    if (kshana_hush_flag) { kshana_rt_tcp_err = "hush: socket not opened"; return -1; }')
        e('    struct pollfd pfd;')
        e('    pfd.fd = (int)srv; pfd.events = POLLIN; pfd.revents = 0;')
        e('    int r = poll(&pfd, 1, (int)ms);')
        e('    if (r == 0) { kshana_rt_tcp_err = "timeout"; kshana_rt_file_err = "timeout"; return -1; }')
        e('    if (r < 0) return kshana_tcp_fail();')
        e('    return kshana_tcpaccept(srv);')
        e('}')
        e('static long long kshana_tcpconnect(const char *host, long long port) {')
        e('    if (kshana_hush_flag) { kshana_rt_tcp_err = "hush: socket not opened"; return -1; }')
        e('    char portbuf[16];')
        e('    snprintf(portbuf, sizeof(portbuf), "%lld", port);')
        e('    struct addrinfo hints;')
        e('    memset(&hints, 0, sizeof(hints));')
        e('    hints.ai_family = AF_UNSPEC;')
        e('    hints.ai_socktype = SOCK_STREAM;')
        e('    struct addrinfo *res = NULL;')
        e('    if (getaddrinfo(host, portbuf, &hints, &res) != 0) {')
        e('        kshana_rt_tcp_err = "cannot resolve host";')
        e('        kshana_rt_file_err = kshana_rt_tcp_err;')
        e('        return -1;')
        e('    }')
        e('    int fd = -1;')
        e('    for (struct addrinfo *ai = res; ai; ai = ai->ai_next) {')
        e('        fd = socket(ai->ai_family, ai->ai_socktype, ai->ai_protocol);')
        e('        if (fd < 0) continue;')
        e('        if (connect(fd, ai->ai_addr, ai->ai_addrlen) == 0) break;')
        e('        close(fd);')
        e('        fd = -1;')
        e('    }')
        e('    freeaddrinfo(res);')
        e('    if (fd < 0) return kshana_tcp_fail();')
        e('    kshana_rt_tcp_err = "";')
        e('    return fd;')
        e('}')
        e('static long long kshana_tcpsend(long long fd, const char *data) {')
        e('    if (kshana_hush_flag) return (long long)strlen(data);')
        e('    size_t n = strlen(data);')
        e('    size_t sent = 0;')
        e('    while (sent < n) {')
        e('        ssize_t r = send((int)fd, data + sent, n - sent, 0);')
        e('        if (r <= 0) return kshana_tcp_fail();')
        e('        sent += (size_t)r;')
        e('    }')
        e('    kshana_rt_tcp_err = "";')
        e('    return (long long)sent;')
        e('}')
        e('static const char *kshana_tcprecv(long long fd, long long max) {')
        e('    if (max <= 0) max = 65536;')
        e('    char *buf = (char *)kshana_alloc_raw((size_t)max + 1);')
        e('    ssize_t r = recv((int)fd, buf, (size_t)max, 0);')
        e('    if (r < 0) { kshana_tcp_fail(); return ""; }')
        e('    if (r == 0) { kshana_rt_tcp_err = "closed"; kshana_rt_file_err = "closed"; return ""; }')
        e('    buf[r] = 0;')
        e('    kshana_rt_tcp_err = "";')
        e('    return kshana_strdup_n(buf, (size_t)r);')
        e('}')
        e('/* Receive with timeout (v7.9): poll first; "" + tcperr()="timeout". */')
        e('static const char *kshana_tcprecvt(long long fd, long long max, long long ms) {')
        e('    if (ms >= 0) {')
        e('        struct pollfd pfd;')
        e('        pfd.fd = (int)fd; pfd.events = POLLIN; pfd.revents = 0;')
        e('        int r = poll(&pfd, 1, (int)ms);')
        e('        if (r == 0) { kshana_rt_tcp_err = "timeout"; kshana_rt_file_err = "timeout"; return ""; }')
        e('        if (r < 0) { kshana_tcp_fail(); return ""; }')
        e('    }')
        e('    return kshana_tcprecv(fd, max);')
        e('}')
        e('/* Raw byte socket IO (v7.4): ai of 0-255, NUL-safe (websocket frames). */')
        e('static long long kshana_tcpsendb(long long fd, kshana_arr_i *bytes) {')
        e('    if (!bytes) return 0;')
        e('    if (kshana_hush_flag) return bytes->len;')
        e('    unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)(bytes->len ? bytes->len : 1));')
        e('    for (long long k = 0; k < bytes->len; k++) buf[k] = (unsigned char)(bytes->data[k] & 255);')
        e('    size_t sent = 0;')
        e('    while (sent < (size_t)bytes->len) {')
        e('        ssize_t r = send((int)fd, buf + sent, (size_t)bytes->len - sent, 0);')
        e('        if (r <= 0) return kshana_tcp_fail();')
        e('        sent += (size_t)r;')
        e('    }')
        e('    kshana_rt_tcp_err = "";')
        e('    return (long long)sent;')
        e('}')
        e('static kshana_arr_i *kshana_tcprecvb(long long fd, long long max) {')
        e('    if (max <= 0) max = 65536;')
        e('    unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)max);')
        e('    ssize_t r = recv((int)fd, buf, (size_t)max, 0);')
        e('    kshana_arr_i *out = kshana_arr_i_new();')
        e('    if (r < 0) { kshana_tcp_fail(); return out; }')
        e('    if (r == 0) { kshana_rt_tcp_err = "closed"; kshana_rt_file_err = "closed"; return out; }')
        e('    for (ssize_t k = 0; k < r; k++) kshana_push_i(out, (long long)buf[k]);')
        e('    kshana_rt_tcp_err = "";')
        e('    return out;')
        e('}')
        e('/* Raw byte receive with timeout (v8.58): poll first; [] + tcperr()="timeout". */')
        e('static kshana_arr_i *kshana_tcprecvbt(long long fd, long long max, long long ms) {')
        e('    if (ms >= 0) {')
        e('        struct pollfd pfd;')
        e('        pfd.fd = (int)fd; pfd.events = POLLIN; pfd.revents = 0;')
        e('        int r = poll(&pfd, 1, (int)ms);')
        e('        if (r == 0) { kshana_rt_tcp_err = "timeout"; kshana_rt_file_err = "timeout"; return kshana_arr_i_new(); }')
        e('        if (r < 0) { kshana_tcp_fail(); return kshana_arr_i_new(); }')
        e('    }')
        e('    return kshana_tcprecvb(fd, max);')
        e('}')
        e('static int kshana_tcpclose(long long fd) {')
        e('    if (fd < 0) return 0;')
        e('    if (close((int)fd) != 0) { kshana_tcp_fail(); return 0; }')
        e('    kshana_rt_tcp_err = "";')
        e('    return 1;')
        e('}')
        e('/* UDP datagrams (v8.57): connected client + bound server socket.')
        e('   One send = one datagram (no partial-send loop); udprecvb polls')
        e('   for ms (ms<0 blocks), [] + udperr()="timeout" on timeout; an')
        e('   empty datagram is [] with udperr()=="". hush: no sockets. */')
        e('static long long kshana_udpconnect(const char *host, long long port) {')
        e('    if (kshana_hush_flag) { kshana_rt_tcp_err = "hush: socket not opened"; return -1; }')
        e('    char portbuf[16];')
        e('    snprintf(portbuf, sizeof(portbuf), "%lld", port);')
        e('    struct addrinfo hints;')
        e('    memset(&hints, 0, sizeof(hints));')
        e('    hints.ai_family = AF_UNSPEC;')
        e('    hints.ai_socktype = SOCK_DGRAM;')
        e('    struct addrinfo *res = NULL;')
        e('    if (getaddrinfo(host, portbuf, &hints, &res) != 0) {')
        e('        kshana_rt_tcp_err = "cannot resolve host";')
        e('        kshana_rt_file_err = kshana_rt_tcp_err;')
        e('        return -1;')
        e('    }')
        e('    int fd = -1;')
        e('    for (struct addrinfo *ai = res; ai; ai = ai->ai_next) {')
        e('        fd = socket(ai->ai_family, ai->ai_socktype, ai->ai_protocol);')
        e('        if (fd < 0) continue;')
        e('        if (connect(fd, ai->ai_addr, ai->ai_addrlen) == 0) break;')
        e('        close(fd);')
        e('        fd = -1;')
        e('    }')
        e('    freeaddrinfo(res);')
        e('    if (fd < 0) return kshana_tcp_fail();')
        e('    kshana_rt_tcp_err = "";')
        e('    return fd;')
        e('}')
        e('static long long kshana_udpbind(long long port) {')
        e('    if (kshana_hush_flag) { kshana_rt_tcp_err = "hush: socket not opened"; return -1; }')
        e('    int fd = socket(AF_INET, SOCK_DGRAM, 0);')
        e('    if (fd < 0) return kshana_tcp_fail();')
        e('    int one = 1;')
        e('    setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));')
        e('    struct sockaddr_in addr;')
        e('    memset(&addr, 0, sizeof(addr));')
        e('    addr.sin_family = AF_INET;')
        e('    addr.sin_addr.s_addr = htonl(INADDR_ANY);')
        e('    addr.sin_port = htons((unsigned short)port);')
        e('    if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) != 0) {')
        e('        long long r = kshana_tcp_fail();')
        e('        close(fd);')
        e('        return r;')
        e('    }')
        e('    kshana_rt_tcp_err = "";')
        e('    return fd;')
        e('}')
        e('static long long kshana_udpsendb(long long fd, kshana_arr_i *bytes) {')
        e('    if (!bytes) return 0;')
        e('    if (kshana_hush_flag) return bytes->len;')
        e('    unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)(bytes->len ? bytes->len : 1));')
        e('    for (long long k = 0; k < bytes->len; k++) buf[k] = (unsigned char)(bytes->data[k] & 255);')
        e('    ssize_t r = send((int)fd, buf, (size_t)bytes->len, 0);')
        e('    if (r < 0) return kshana_tcp_fail();')
        e('    kshana_rt_tcp_err = "";')
        e('    return (long long)r;')
        e('}')
        e('static long long kshana_udpsendto(long long fd, const char *host, long long port, kshana_arr_i *bytes) {')
        e('    if (!bytes) return 0;')
        e('    if (kshana_hush_flag) return bytes->len;')
        e('    char portbuf[16];')
        e('    snprintf(portbuf, sizeof(portbuf), "%lld", port);')
        e('    struct addrinfo hints;')
        e('    memset(&hints, 0, sizeof(hints));')
        e('    hints.ai_family = AF_UNSPEC;')
        e('    hints.ai_socktype = SOCK_DGRAM;')
        e('    struct addrinfo *res = NULL;')
        e('    if (getaddrinfo(host, portbuf, &hints, &res) != 0) {')
        e('        kshana_rt_tcp_err = "cannot resolve host";')
        e('        kshana_rt_file_err = kshana_rt_tcp_err;')
        e('        return -1;')
        e('    }')
        e('    unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)(bytes->len ? bytes->len : 1));')
        e('    for (long long k = 0; k < bytes->len; k++) buf[k] = (unsigned char)(bytes->data[k] & 255);')
        e('    ssize_t r = -1;')
        e('    for (struct addrinfo *ai = res; ai; ai = ai->ai_next) {')
        e('        r = sendto((int)fd, buf, (size_t)bytes->len, 0, ai->ai_addr, ai->ai_addrlen);')
        e('        if (r >= 0) break;')
        e('    }')
        e('    freeaddrinfo(res);')
        e('    if (r < 0) return kshana_tcp_fail();')
        e('    kshana_rt_tcp_err = "";')
        e('    return (long long)r;')
        e('}')
        e('static kshana_arr_i *kshana_udprecvb(long long fd, long long max, long long ms) {')
        e('    if (max <= 0) max = 65536;')
        e('    kshana_arr_i *out = kshana_arr_i_new();')
        e('    if (ms >= 0) {')
        e('        struct pollfd pfd;')
        e('        pfd.fd = (int)fd; pfd.events = POLLIN; pfd.revents = 0;')
        e('        int pr = poll(&pfd, 1, (int)ms);')
        e('        if (pr == 0) { kshana_rt_tcp_err = "timeout"; kshana_rt_file_err = "timeout"; return out; }')
        e('        if (pr < 0) { kshana_tcp_fail(); return out; }')
        e('    }')
        e('    unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)max);')
        e('    ssize_t r = recv((int)fd, buf, (size_t)max, 0);')
        e('    if (r < 0) { kshana_tcp_fail(); return out; }')
        e('    for (ssize_t k = 0; k < r; k++) kshana_push_i(out, (long long)buf[k]);')
        e('    kshana_rt_tcp_err = "";')
        e('    return out;')
        e('}')
        e('static int kshana_udpclose(long long fd) { return kshana_tcpclose(fd); }')
        e('#elif defined(_WIN32)')
        e('/* Windows sockets (v7.5): real Winsock2 implementation. Handles are')
        e('   SOCKET values carried in long long; WSAStartup is lazy + once.')
        e('   Link: -lws2_32 (compiler adds it on Windows; pragma above for')
        e('   MSVC/clang-cl). Compile-verified with zig cc x86_64-windows-gnu;')
        e('   not yet run on a real Windows machine. */')
        e('static int kshana_wsa_started = 0;')
        e('static int kshana_wsa_init(void) {')
        e('if (kshana_wsa_started) return 1;', 1)
        e('WSADATA wsa;', 1)
        e('if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) {', 1)
        e('kshana_rt_tcp_err = "WSAStartup failed";', 2)
        e('kshana_rt_file_err = kshana_rt_tcp_err;', 2)
        e('return 0;', 2)
        e('}', 1)
        e('kshana_wsa_started = 1;', 1)
        e('return 1;', 1)
        e('}')
        e('static long long kshana_tcp_fail(void) {')
        e('int code = WSAGetLastError();', 1)
        e('char buf[256];', 1)
        e('DWORD n = FormatMessageA(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS,', 1)
        e('NULL, (DWORD)code, 0, buf, sizeof(buf), NULL);', 2)
        e('if (n == 0) snprintf(buf, sizeof(buf), "winsock error %d", code);', 1)
        e('while (n > 0 && (buf[n-1] == 13 || buf[n-1] == 10)) buf[--n] = 0;', 1)
        e('kshana_rt_tcp_err = kshana_strdup_n(buf, strlen(buf));', 1)
        e('kshana_rt_file_err = kshana_rt_tcp_err;', 1)
        e('return -1;', 1)
        e('}')
        e('static long long kshana_tcplisten(long long port) {')
        e('if (kshana_hush_flag) { kshana_rt_tcp_err = "hush: socket not opened"; return -1; }', 1)
        e('if (!kshana_wsa_init()) return -1;', 1)
        e('SOCKET fd = socket(AF_INET, SOCK_STREAM, 0);', 1)
        e('if (fd == INVALID_SOCKET) return kshana_tcp_fail();', 1)
        e('int one = 1;', 1)
        e('setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, (const char *)&one, sizeof(one));', 1)
        e('struct sockaddr_in addr;', 1)
        e('memset(&addr, 0, sizeof(addr));', 1)
        e('addr.sin_family = AF_INET;', 1)
        e('addr.sin_addr.s_addr = htonl(INADDR_ANY);', 1)
        e('addr.sin_port = htons((unsigned short)port);', 1)
        e('if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) != 0 || listen(fd, 128) != 0) {', 1)
        e('long long r = kshana_tcp_fail();', 2)
        e('closesocket(fd);', 2)
        e('return r;', 2)
        e('}', 1)
        e('kshana_rt_tcp_err = "";', 1)
        e('return (long long)(uintptr_t)fd;', 1)
        e('}')
        e('static long long kshana_tcpport(long long fd) {')
        e('if (!kshana_wsa_init()) return -1;', 1)
        e('struct sockaddr_in addr;', 1)
        e('int len = sizeof(addr);', 1)
        e('if (fd < 0 || getsockname((SOCKET)(uintptr_t)fd, (struct sockaddr *)&addr, &len) != 0)', 1)
        e('return kshana_tcp_fail();', 2)
        e('kshana_rt_tcp_err = "";', 1)
        e('return ntohs(addr.sin_port);', 1)
        e('}')
        e('static long long kshana_tcpaccept(long long srv) {')
        e('if (kshana_hush_flag) { kshana_rt_tcp_err = "hush: socket not opened"; return -1; }', 1)
        e('if (!kshana_wsa_init()) return -1;', 1)
        e('SOCKET fd = accept((SOCKET)(uintptr_t)srv, NULL, NULL);', 1)
        e('if (fd == INVALID_SOCKET) return kshana_tcp_fail();', 1)
        e('kshana_rt_tcp_err = "";', 1)
        e('return (long long)(uintptr_t)fd;', 1)
        e('}')
        e('static long long kshana_tcpacceptt(long long srv, long long ms) {')
        e('if (kshana_hush_flag) { kshana_rt_tcp_err = "hush: socket not opened"; return -1; }', 1)
        e('if (!kshana_wsa_init()) return -1;', 1)
        e('fd_set rfds;', 1)
        e('FD_ZERO(&rfds);', 1)
        e('FD_SET((SOCKET)(uintptr_t)srv, &rfds);', 1)
        e('struct timeval tv;', 1)
        e('tv.tv_sec = (long)(ms / 1000);', 1)
        e('tv.tv_usec = (long)((ms % 1000) * 1000);', 1)
        e('int r = select(0, &rfds, NULL, NULL, ms < 0 ? NULL : &tv);', 1)
        e('if (r == 0) { kshana_rt_tcp_err = "timeout"; kshana_rt_file_err = "timeout"; return -1; }', 1)
        e('if (r < 0) return kshana_tcp_fail();', 1)
        e('return kshana_tcpaccept(srv);', 1)
        e('}')
        e('static long long kshana_tcpconnect(const char *host, long long port) {')
        e('if (kshana_hush_flag) { kshana_rt_tcp_err = "hush: socket not opened"; return -1; }', 1)
        e('if (!kshana_wsa_init()) return -1;', 1)
        e('char portbuf[16];', 1)
        e('snprintf(portbuf, sizeof(portbuf), "%lld", port);', 1)
        e('struct addrinfo hints;', 1)
        e('memset(&hints, 0, sizeof(hints));', 1)
        e('hints.ai_family = AF_UNSPEC;', 1)
        e('hints.ai_socktype = SOCK_STREAM;', 1)
        e('struct addrinfo *res = NULL;', 1)
        e('if (getaddrinfo(host, portbuf, &hints, &res) != 0) {', 1)
        e('kshana_rt_tcp_err = "cannot resolve host";', 2)
        e('kshana_rt_file_err = kshana_rt_tcp_err;', 2)
        e('return -1;', 2)
        e('}', 1)
        e('SOCKET fd = INVALID_SOCKET;', 1)
        e('for (struct addrinfo *ai = res; ai; ai = ai->ai_next) {', 1)
        e('fd = socket(ai->ai_family, ai->ai_socktype, ai->ai_protocol);', 2)
        e('if (fd == INVALID_SOCKET) continue;', 2)
        e('if (connect(fd, ai->ai_addr, (int)ai->ai_addrlen) == 0) break;', 2)
        e('closesocket(fd);', 2)
        e('fd = INVALID_SOCKET;', 2)
        e('}', 1)
        e('freeaddrinfo(res);', 1)
        e('if (fd == INVALID_SOCKET) return kshana_tcp_fail();', 1)
        e('kshana_rt_tcp_err = "";', 1)
        e('return (long long)(uintptr_t)fd;', 1)
        e('}')
        e('static long long kshana_tcpsend(long long fd, const char *data) {')
        e('if (kshana_hush_flag) return (long long)strlen(data);', 1)
        e('size_t n = strlen(data);', 1)
        e('size_t sent = 0;', 1)
        e('while (sent < n) {', 1)
        e('int r = send((SOCKET)(uintptr_t)fd, data + sent, (int)(n - sent), 0);', 2)
        e('if (r <= 0) return kshana_tcp_fail();', 2)
        e('sent += (size_t)r;', 2)
        e('}', 1)
        e('kshana_rt_tcp_err = "";', 1)
        e('return (long long)sent;', 1)
        e('}')
        e('static const char *kshana_tcprecv(long long fd, long long max) {')
        e('if (max <= 0) max = 65536;', 1)
        e('char *buf = (char *)kshana_alloc_raw((size_t)max + 1);', 1)
        e('int r = recv((SOCKET)(uintptr_t)fd, buf, (int)max, 0);', 1)
        e('if (r < 0) { kshana_tcp_fail(); return ""; }', 1)
        e('if (r == 0) { kshana_rt_tcp_err = "closed"; kshana_rt_file_err = "closed"; return ""; }', 1)
        e('buf[r] = 0;', 1)
        e('kshana_rt_tcp_err = "";', 1)
        e('return kshana_strdup_n(buf, (size_t)r);', 1)
        e('}')
        e('static const char *kshana_tcprecvt(long long fd, long long max, long long ms) {')
        e('if (ms >= 0) {')
        e('fd_set rf; FD_ZERO(&rf); FD_SET((SOCKET)(uintptr_t)fd, &rf);')
        e('struct timeval tv; tv.tv_sec = (long)(ms / 1000); tv.tv_usec = (long)((ms % 1000) * 1000);')
        e('int r = select(0, &rf, NULL, NULL, &tv);')
        e('if (r == 0) { kshana_rt_tcp_err = "timeout"; kshana_rt_file_err = "timeout"; return ""; }')
        e('if (r < 0) { kshana_tcp_fail(); return ""; }')
        e('}')
        e('return kshana_tcprecv(fd, max);')
        e('}')
        e('static long long kshana_tcpsendb(long long fd, kshana_arr_i *bytes) {')
        e('if (!bytes) return 0;', 1)
        e('if (kshana_hush_flag) return bytes->len;', 1)
        e('unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)(bytes->len ? bytes->len : 1));', 1)
        e('for (long long k = 0; k < bytes->len; k++) buf[k] = (unsigned char)(bytes->data[k] & 255);', 1)
        e('size_t sent = 0;', 1)
        e('while (sent < (size_t)bytes->len) {', 1)
        e('int r = send((SOCKET)(uintptr_t)fd, (const char *)buf + sent, (int)((size_t)bytes->len - sent), 0);', 2)
        e('if (r <= 0) return kshana_tcp_fail();', 2)
        e('sent += (size_t)r;', 2)
        e('}', 1)
        e('kshana_rt_tcp_err = "";', 1)
        e('return (long long)sent;', 1)
        e('}')
        e('static kshana_arr_i *kshana_tcprecvb(long long fd, long long max) {')
        e('if (max <= 0) max = 65536;', 1)
        e('unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)max);', 1)
        e('int r = recv((SOCKET)(uintptr_t)fd, (char *)buf, (int)max, 0);', 1)
        e('kshana_arr_i *out = kshana_arr_i_new();', 1)
        e('if (r < 0) { kshana_tcp_fail(); return out; }', 1)
        e('if (r == 0) { kshana_rt_tcp_err = "closed"; kshana_rt_file_err = "closed"; return out; }', 1)
        e('for (int k = 0; k < r; k++) kshana_push_i(out, (long long)buf[k]);', 1)
        e('kshana_rt_tcp_err = "";', 1)
        e('return out;', 1)
        e('}')
        e('static kshana_arr_i *kshana_tcprecvbt(long long fd, long long max, long long ms) {')
        e('if (ms >= 0) {')
        e('fd_set rf; FD_ZERO(&rf); FD_SET((SOCKET)(uintptr_t)fd, &rf);')
        e('struct timeval tv; tv.tv_sec = (long)(ms / 1000); tv.tv_usec = (long)((ms % 1000) * 1000);')
        e('int r = select(0, &rf, NULL, NULL, &tv);')
        e('if (r == 0) { kshana_rt_tcp_err = "timeout"; kshana_rt_file_err = "timeout"; return kshana_arr_i_new(); }')
        e('if (r < 0) { kshana_tcp_fail(); return kshana_arr_i_new(); }')
        e('}')
        e('return kshana_tcprecvb(fd, max);')
        e('}')
        e('static int kshana_tcpclose(long long fd) {')
        e('if (fd < 0) return 0;', 1)
        e('if (closesocket((SOCKET)(uintptr_t)fd) != 0) { kshana_tcp_fail(); return 0; }', 1)
        e('kshana_rt_tcp_err = "";', 1)
        e('return 1;', 1)
        e('}')
        e('/* UDP datagrams (v8.57): Winsock2 mirror of the POSIX block. */')
        e('static long long kshana_udpconnect(const char *host, long long port) {')
        e('if (kshana_hush_flag) { kshana_rt_tcp_err = "hush: socket not opened"; return -1; }', 1)
        e('if (!kshana_wsa_init()) return -1;', 1)
        e('char portbuf[16];', 1)
        e('snprintf(portbuf, sizeof(portbuf), "%lld", port);', 1)
        e('struct addrinfo hints;', 1)
        e('memset(&hints, 0, sizeof(hints));', 1)
        e('hints.ai_family = AF_UNSPEC;', 1)
        e('hints.ai_socktype = SOCK_DGRAM;', 1)
        e('struct addrinfo *res = NULL;', 1)
        e('if (getaddrinfo(host, portbuf, &hints, &res) != 0) {', 1)
        e('kshana_rt_tcp_err = "cannot resolve host";', 2)
        e('kshana_rt_file_err = kshana_rt_tcp_err;', 2)
        e('return -1;', 2)
        e('}', 1)
        e('SOCKET fd = INVALID_SOCKET;', 1)
        e('for (struct addrinfo *ai = res; ai; ai = ai->ai_next) {', 1)
        e('fd = socket(ai->ai_family, ai->ai_socktype, ai->ai_protocol);', 2)
        e('if (fd == INVALID_SOCKET) continue;', 2)
        e('if (connect(fd, ai->ai_addr, (int)ai->ai_addrlen) == 0) break;', 2)
        e('closesocket(fd);', 2)
        e('fd = INVALID_SOCKET;', 2)
        e('}', 1)
        e('freeaddrinfo(res);', 1)
        e('if (fd == INVALID_SOCKET) return kshana_tcp_fail();', 1)
        e('kshana_rt_tcp_err = "";', 1)
        e('return (long long)(uintptr_t)fd;', 1)
        e('}')
        e('static long long kshana_udpbind(long long port) {')
        e('if (kshana_hush_flag) { kshana_rt_tcp_err = "hush: socket not opened"; return -1; }', 1)
        e('if (!kshana_wsa_init()) return -1;', 1)
        e('SOCKET fd = socket(AF_INET, SOCK_DGRAM, 0);', 1)
        e('if (fd == INVALID_SOCKET) return kshana_tcp_fail();', 1)
        e('int one = 1;', 1)
        e('setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, (const char *)&one, sizeof(one));', 1)
        e('struct sockaddr_in addr;', 1)
        e('memset(&addr, 0, sizeof(addr));', 1)
        e('addr.sin_family = AF_INET;', 1)
        e('addr.sin_addr.s_addr = htonl(INADDR_ANY);', 1)
        e('addr.sin_port = htons((unsigned short)port);', 1)
        e('if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) != 0) {', 1)
        e('long long r = kshana_tcp_fail();', 2)
        e('closesocket(fd);', 2)
        e('return r;', 2)
        e('}', 1)
        e('kshana_rt_tcp_err = "";', 1)
        e('return (long long)(uintptr_t)fd;', 1)
        e('}')
        e('static long long kshana_udpsendb(long long fd, kshana_arr_i *bytes) {')
        e('if (!bytes) return 0;', 1)
        e('if (kshana_hush_flag) return bytes->len;', 1)
        e('unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)(bytes->len ? bytes->len : 1));', 1)
        e('for (long long k = 0; k < bytes->len; k++) buf[k] = (unsigned char)(bytes->data[k] & 255);', 1)
        e('int r = send((SOCKET)(uintptr_t)fd, (const char *)buf, (int)bytes->len, 0);', 1)
        e('if (r < 0) return kshana_tcp_fail();', 1)
        e('kshana_rt_tcp_err = "";', 1)
        e('return (long long)r;', 1)
        e('}')
        e('static long long kshana_udpsendto(long long fd, const char *host, long long port, kshana_arr_i *bytes) {')
        e('if (!bytes) return 0;', 1)
        e('if (kshana_hush_flag) return bytes->len;', 1)
        e('if (!kshana_wsa_init()) return -1;', 1)
        e('char portbuf[16];', 1)
        e('snprintf(portbuf, sizeof(portbuf), "%lld", port);', 1)
        e('struct addrinfo hints;', 1)
        e('memset(&hints, 0, sizeof(hints));', 1)
        e('hints.ai_family = AF_UNSPEC;', 1)
        e('hints.ai_socktype = SOCK_DGRAM;', 1)
        e('struct addrinfo *res = NULL;', 1)
        e('if (getaddrinfo(host, portbuf, &hints, &res) != 0) {', 1)
        e('kshana_rt_tcp_err = "cannot resolve host";', 2)
        e('kshana_rt_file_err = kshana_rt_tcp_err;', 2)
        e('return -1;', 2)
        e('}', 1)
        e('unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)(bytes->len ? bytes->len : 1));', 1)
        e('for (long long k = 0; k < bytes->len; k++) buf[k] = (unsigned char)(bytes->data[k] & 255);', 1)
        e('int r = -1;', 1)
        e('for (struct addrinfo *ai = res; ai; ai = ai->ai_next) {', 1)
        e('r = sendto((SOCKET)(uintptr_t)fd, (const char *)buf, (int)bytes->len, 0, ai->ai_addr, (int)ai->ai_addrlen);', 2)
        e('if (r >= 0) break;', 2)
        e('}', 1)
        e('freeaddrinfo(res);', 1)
        e('if (r < 0) return kshana_tcp_fail();', 1)
        e('kshana_rt_tcp_err = "";', 1)
        e('return (long long)r;', 1)
        e('}')
        e('static kshana_arr_i *kshana_udprecvb(long long fd, long long max, long long ms) {')
        e('if (max <= 0) max = 65536;', 1)
        e('kshana_arr_i *out = kshana_arr_i_new();', 1)
        e('if (ms >= 0) {', 1)
        e('fd_set rf; FD_ZERO(&rf); FD_SET((SOCKET)(uintptr_t)fd, &rf);', 2)
        e('struct timeval tv; tv.tv_sec = (long)(ms / 1000); tv.tv_usec = (long)((ms % 1000) * 1000);', 2)
        e('int pr = select(0, &rf, NULL, NULL, &tv);', 2)
        e('if (pr == 0) { kshana_rt_tcp_err = "timeout"; kshana_rt_file_err = "timeout"; return out; }', 2)
        e('if (pr < 0) { kshana_tcp_fail(); return out; }', 2)
        e('}', 1)
        e('unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)max);', 1)
        e('int r = recv((SOCKET)(uintptr_t)fd, (char *)buf, (int)max, 0);', 1)
        e('if (r < 0) { kshana_tcp_fail(); return out; }', 1)
        e('for (int k = 0; k < r; k++) kshana_push_i(out, (long long)buf[k]);', 1)
        e('kshana_rt_tcp_err = "";', 1)
        e('return out;', 1)
        e('}')
        e('static int kshana_udpclose(long long fd) { return kshana_tcpclose(fd); }')
        e('#else /* __wasi__: no sockets in WASI preview1, error-as-value */')
        e('static long long kshana_tcp_fail(void) { kshana_rt_tcp_err = "sockets unavailable on WASI build"; kshana_rt_file_err = kshana_rt_tcp_err; return -1; }')
        e('static long long kshana_tcplisten(long long port) { (void)port; return kshana_tcp_fail(); }')
        e('static long long kshana_tcpport(long long fd) { (void)fd; return kshana_tcp_fail(); }')
        e('static long long kshana_tcpaccept(long long srv) { (void)srv; return kshana_tcp_fail(); }')
        e('static long long kshana_tcpacceptt(long long srv, long long ms) { (void)srv; (void)ms; return kshana_tcp_fail(); }')
        e('static long long kshana_tcpconnect(const char *host, long long port) { (void)host; (void)port; return kshana_tcp_fail(); }')
        e('static long long kshana_tcpsend(long long fd, const char *data) { (void)fd; (void)data; return kshana_tcp_fail(); }')
        e('static const char *kshana_tcprecv(long long fd, long long max) { (void)fd; (void)max; kshana_tcp_fail(); return ""; }')
        e('static const char *kshana_tcprecvt(long long fd, long long max, long long ms) { (void)fd; (void)max; (void)ms; kshana_tcp_fail(); return ""; }')
        e('static long long kshana_tcpsendb(long long fd, kshana_arr_i *bytes) { (void)fd; (void)bytes; return kshana_tcp_fail(); }')
        e('static kshana_arr_i *kshana_tcprecvb(long long fd, long long max) { (void)fd; (void)max; kshana_tcp_fail(); kshana_arr_i *out = (kshana_arr_i *)kshana_alloc(sizeof(kshana_arr_i)); return out; }')
        e('static kshana_arr_i *kshana_tcprecvbt(long long fd, long long max, long long ms) { (void)fd; (void)max; (void)ms; kshana_tcp_fail(); kshana_arr_i *out = (kshana_arr_i *)kshana_alloc(sizeof(kshana_arr_i)); return out; }')
        e('static int kshana_tcpclose(long long fd) { (void)fd; return 0; }')
        e('static long long kshana_udpconnect(const char *host, long long port) { (void)host; (void)port; return kshana_tcp_fail(); }')
        e('static long long kshana_udpbind(long long port) { (void)port; return kshana_tcp_fail(); }')
        e('static long long kshana_udpsendb(long long fd, kshana_arr_i *bytes) { (void)fd; (void)bytes; return kshana_tcp_fail(); }')
        e('static long long kshana_udpsendto(long long fd, const char *host, long long port, kshana_arr_i *bytes) { (void)fd; (void)host; (void)port; (void)bytes; return kshana_tcp_fail(); }')
        e('static kshana_arr_i *kshana_udprecvb(long long fd, long long max, long long ms) { (void)fd; (void)max; (void)ms; kshana_tcp_fail(); kshana_arr_i *out = (kshana_arr_i *)kshana_alloc(sizeof(kshana_arr_i)); return out; }')
        e('static int kshana_udpclose(long long fd) { (void)fd; return 0; }')
        e('#endif')
        e('/* ---- v6.8: assert, string futures (us), generic HTTP request, TLS via')
        e('   dlopen(libssl), SQLite via dlopen(libsqlite3), profiling + coverage.')
        e('   dlopen keeps the generated binary free of link-time -lssl/-lsqlite3:')
        e('   the libraries are loaded only when a tls/sql builtin is first used,')
        e('   and a missing library is an error-as-value (-1/false + tlserr/sqlerr),')
        e('   never a link failure. hush: no threads/sockets/db/http side effects. ---- */')
        e('static long long kshana_assert_count = 0;')
        e('static int kshana_assert(long long cond, int line) {')
        e('    if (kshana_hush_flag) return 1;')
        e('    if (!cond) kshana_rt_error("R112", "assert failed", line);')
        e('    kshana_assert_count++;')
        e('    return 1;')
        e('}')
        e('static int kshana_assertm(long long cond, const char *msg, int line) {')
        e('    if (kshana_hush_flag) return 1;')
        e('    if (!cond) kshana_rt_error("R112", msg && msg[0] ? msg : "assert failed", line);')
        e('    kshana_assert_count++;')
        e('    return 1;')
        e('}')
        e('static const char *kshana_hreq(const char *method, const char *url, const char *body, kshana_arr_s *headers) {')
        e('    if (kshana_hush_flag) { kshana_rt_file_err = ""; return ""; }')
        e('    for (const char *p = method; *p; p++) {')
        e('        int ok = (*p >= \'A\' && *p <= \'Z\') || (*p >= \'a\' && *p <= \'z\') || *p == \'-\';')
        e('        if (!ok) { kshana_rt_file_err = "invalid HTTP method"; return ""; }')
        e('    }')
        e('    if (!method[0]) { kshana_rt_file_err = "invalid HTTP method"; return ""; }')
        e('    kshana_sb b = {0, 0, 0};')
        e('    kshana_sb_puts(&b, "curl -g -sS -L -m 30 --proto \'=http,https\' --proto-redir \'=http,https\' -X ");')
        e('    kshana_sb_puts(&b, method);')
        e('    if (headers) {')
        e('        for (long long k = 0; k < headers->len; k++) {')
        e('            if (strchr(headers->data[k], 13) || strchr(headers->data[k], 10)) {')
        e('                kshana_rt_file_err = "invalid header (CR/LF)"; return ""; }')
        e('            kshana_sb_puts(&b, " -H ");')
        e('            kshana_sb_puts(&b, kshana_shq(headers->data[k]));')
        e('        }')
        e('    }')
        e('    if (body && body[0]) {')
        e('        kshana_sb_puts(&b, " --data-binary @-");')
        e('    }')
        e('    kshana_sb_puts(&b, " -- ");')
        e('    kshana_sb_puts(&b, kshana_shq(url));')
        e('    kshana_sb_puts(&b, " 2>/dev/null");')
        e('    long long code = 0;')
        e('    const char *out = kshana_capture_stdin(kshana_sb_done(&b), body, &code);')
        e('    kshana_rt_file_err = code == 0 ? "" : "http request failed (curl missing or network error)";')
        e('    return out;')
        e('}')
        e('/* ---- v8.42: HTTP/2 client (curl --http2). Strict: h2get/h2post/')
        e('   h2req return the body ONLY when HTTP/2 was actually negotiated;')
        e('   if the server falls back to HTTP/1.1/1.0 they return "" and')
        e('   fe() says so (use hget/hpost/hreq for the 1.1 fallback).')
        e('   h2ver(url) probes and returns the negotiated version')
        e('   ("2"/"1.1"/"1.0", "" on failure); h2last() is the version of')
        e('   the last h2* request on this thread ("" = none/failed).')
        e('   https: ALPN h2. http: h2c Upgrade (curl --http2). ---- */')
        e('static _Thread_local char kshana_h2_last_buf[16] = "";')
        e('static const char *kshana_h2last(void) {')
        e('    return kshana_strdup_n(kshana_h2_last_buf, strlen(kshana_h2_last_buf));')
        e('}')
        e('static void kshana_h2_set_last(const char *ver) {')
        e('    const char *v = ver ? ver : "";')
        e('    if (strcmp(v, "1") == 0) v = "1.0";')
        e('    size_t n = strlen(v);')
        e('    if (n > 15) n = 15;')
        e('    memcpy(kshana_h2_last_buf, v, n);')
        e('    kshana_h2_last_buf[n] = 0;')
        e('}')
        e('static const char *kshana_h2_core(const char *method, const char *url, const char *body, kshana_arr_s *headers, int send_body, int json_ct) {')
        e('    if (method) {')
        e('        for (const char *p = method; *p; p++) {')
        e("            int ok = (*p >= 'A' && *p <= 'Z') || (*p >= 'a' && *p <= 'z') || *p == '-';")
        e('            if (!ok) { kshana_h2_set_last(""); kshana_rt_file_err = "invalid HTTP method"; return ""; }')
        e('        }')
        e('        if (!method[0]) { kshana_h2_set_last(""); kshana_rt_file_err = "invalid HTTP method"; return ""; }')
        e('    }')
        e('    kshana_sb b = {0, 0, 0};')
        e('    kshana_sb_puts(&b, "curl -g -sS -L -m 30 --http2 --proto \'=http,https\' --proto-redir \'=http,https\'");')
        e('    if (method) { kshana_sb_puts(&b, " -X "); kshana_sb_puts(&b, method); }')
        e('    if (json_ct) kshana_sb_puts(&b, " -H \'Content-Type: application/json\'");')
        e('    if (headers) {')
        e('        for (long long k = 0; k < headers->len; k++) {')
        e('            if (strchr(headers->data[k], 13) || strchr(headers->data[k], 10)) {')
        e('                kshana_h2_set_last("");')
        e('                kshana_rt_file_err = "invalid header (CR/LF)"; return ""; }')
        e('            kshana_sb_puts(&b, " -H ");')
        e('            kshana_sb_puts(&b, kshana_shq(headers->data[k]));')
        e('        }')
        e('    }')
        e('    if (send_body) kshana_sb_puts(&b, " --data-binary @-");')
        e('    kshana_sb_puts(&b, " -w \'\\n__KSHANA_H2VER__%{http_version}\' -- ");')
        e('    kshana_sb_puts(&b, kshana_shq(url));')
        e('    kshana_sb_puts(&b, " 2>/dev/null");')
        e('    long long code = 0;')
        e('    const char *out = kshana_capture_stdin(kshana_sb_done(&b), body, &code);')
        e('    const char *mark = NULL;')
        e('    for (const char *p = out; (p = strstr(p, "\\n__KSHANA_H2VER__")) != NULL; p++) mark = p;')
        e('    if (code != 0 || !mark) {')
        e('        kshana_h2_set_last("");')
        e('        kshana_rt_file_err = "http/2 request failed (curl missing, built without HTTP/2, or network error)";')
        e('        return "";')
        e('    }')
        e('    const char *ver = mark + 17;')
        e('    char vbuf[16];')
        e('    size_t vn = 0;')
        e("    while (ver[vn] && ver[vn] != '\\n' && ver[vn] != '\\r' && ver[vn] != ' ' && vn < 15) { vbuf[vn] = ver[vn]; vn++; }")
        e('    vbuf[vn] = 0;')
        e('    kshana_h2_set_last(vbuf);')
        e('    if (strcmp(vbuf, "2") != 0) {')
        e('        char *msg = (char *)kshana_alloc(160);')
        e('        snprintf(msg, 160, "http/2 not negotiated: server used HTTP/%s (use hget/hpost/hreq for HTTP/1.1 fallback)", kshana_h2_last_buf[0] ? kshana_h2_last_buf : "?");')
        e('        kshana_rt_file_err = msg;')
        e('        return "";')
        e('    }')
        e('    kshana_rt_file_err = "";')
        e('    return kshana_strdup_n(out, (size_t)(mark - out));')
        e('}')
        e('static const char *kshana_h2get(const char *url) {')
        e('    return kshana_h2_core(NULL, url, "", NULL, 0, 0);')
        e('}')
        e('static const char *kshana_h2post(const char *url, const char *body) {')
        e('    if (kshana_hush_flag) { kshana_rt_file_err = ""; return ""; }')
        e('    return kshana_h2_core(NULL, url, body, NULL, 1, 1);')
        e('}')
        e('static const char *kshana_h2req(const char *method, const char *url, const char *body, kshana_arr_s *headers) {')
        e('    if (kshana_hush_flag) { kshana_rt_file_err = ""; return ""; }')
        e('    return kshana_h2_core(method, url, body, headers, body && body[0] ? 1 : 0, 0);')
        e('}')
        e('static const char *kshana_h2ver(const char *url) {')
        e('    kshana_sb b = {0, 0, 0};')
        e('    kshana_sb_puts(&b, "curl -g -s -L -m 30 --http2 --proto \'=http,https\' --proto-redir \'=http,https\' -o /dev/null -w \'%{http_version}\' -- ");')
        e('    kshana_sb_puts(&b, kshana_shq(url));')
        e('    kshana_sb_puts(&b, " 2>/dev/null");')
        e('    long long code = 0;')
        e('    const char *out = kshana_capture(kshana_sb_done(&b), &code);')
        e('    char vbuf[16];')
        e('    size_t vn = 0;')
        e("    while (out[vn] && out[vn] != '\\n' && out[vn] != '\\r' && out[vn] != ' ' && vn < 15) { vbuf[vn] = out[vn]; vn++; }")
        e('    vbuf[vn] = 0;')
        e('    if (code != 0 || vn == 0 || strcmp(vbuf, "0") == 0) {')
        e('        kshana_h2_set_last("");')
        e('        kshana_rt_file_err = "http/2 probe failed (curl missing, built without HTTP/2, or network error)";')
        e('        return "";')
        e('    }')
        e('    kshana_h2_set_last(vbuf);')
        e('    kshana_rt_file_err = "";')
        e('    return kshana_h2last();')
        e('}')
        e('typedef const char *(*kshana_strfn)(const char *);')
        e('typedef struct { pthread_t th; int used; volatile int done; kshana_strfn fn; const char *arg; const char *result; } kshana_futs_slot;')
        e('static kshana_futs_slot kshana_futs_slots[256];')
        e('static pthread_mutex_t kshana_futs_mu = PTHREAD_MUTEX_INITIALIZER;')
        e('static void *kshana_futs_run(void *vp) {')
        e('    kshana_futs_slot *s = (kshana_futs_slot *)vp;')
        e('    s->result = s->fn(s->arg);')
        e('    s->done = 1;')
        e('    return NULL;')
        e('}')
        e('static long long kshana_futs(void *fn, const char *arg) {')
        e('    if (kshana_hush_flag) { kshana_rt_file_err = "hush: future not started"; return -1; }')
        e('    pthread_mutex_lock(&kshana_futs_mu);')
        e('    long long id = -1;')
        e('    for (long long k = 0; k < 256; k++) {')
        e('        if (!kshana_futs_slots[k].used) { id = k; break; }')
        e('    }')
        e('    if (id < 0) {')
        e('        pthread_mutex_unlock(&kshana_futs_mu);')
        e('        kshana_rt_file_err = "too many string futures (256)";')
        e('        return -1;')
        e('    }')
        e('    kshana_futs_slot *s = &kshana_futs_slots[id];')
        e('    s->used = 1; s->done = 0; s->fn = (kshana_strfn)fn; s->arg = arg; s->result = "";')
        e('    pthread_mutex_unlock(&kshana_futs_mu);')
        e('    if (pthread_create(&s->th, NULL, kshana_futs_run, s) != 0) {')
        e('        s->used = 0;')
        e('        kshana_rt_file_err = "cannot start thread";')
        e('        return -1;')
        e('    }')
        e('    kshana_rt_file_err = "";')
        e('    return id + 1000000;')
        e('}')
        e('static int kshana_futsdone(long long id) {')
        e('    long long k = id - 1000000;')
        e('    if (k < 0 || k >= 256 || !kshana_futs_slots[k].used) return 0;')
        e('    return kshana_futs_slots[k].done ? 1 : 0;')
        e('}')
        e('static const char *kshana_awaits(long long id) {')
        e('    long long k = id - 1000000;')
        e('    if (k < 0 || k >= 256 || !kshana_futs_slots[k].used) {')
        e('        kshana_rt_file_err = "invalid future";')
        e('        return "";')
        e('    }')
        e('    pthread_join(kshana_futs_slots[k].th, NULL);')
        e('    const char *r = kshana_futs_slots[k].result;')
        e('    kshana_futs_slots[k].used = 0;')
        e('    kshana_rt_file_err = "";')
        e('    return r ? r : "";')
        e('}')
        e('static kshana_arr_s *kshana_awaitts(long long id, long long ms) {')
        e('    long long waited = 0;')
        e('    while (!kshana_futsdone(id)) {')
        e('        long long k = id - 1000000;')
        e('        if (k < 0 || k >= 256 || !kshana_futs_slots[k].used) {')
        e('            kshana_rt_file_err = "invalid future";')
        e('            kshana_arr_s *r = kshana_arr_s_new();')
        e('            kshana_push_s(r, "0"); kshana_push_s(r, "");')
        e('            return r;')
        e('        }')
        e('        if (waited >= ms) {')
        e('            kshana_rt_file_err = "timeout";')
        e('            kshana_arr_s *r = kshana_arr_s_new();')
        e('            kshana_push_s(r, "0"); kshana_push_s(r, "");')
        e('            return r;')
        e('        }')
        e('        kshana_fut_sleep(1);')
        e('        waited++;')
        e('    }')
        e('    kshana_arr_s *r = kshana_arr_s_new();')
        e('    kshana_push_s(r, "1");')
        e('    kshana_push_s(r, kshana_awaits(id));')
        e('    return r;')
        e('}')
        e('static kshana_arr_s *kshana_futsall(void *vp) {')
        e('    kshana_arr_ll *a = (kshana_arr_ll *)vp;')
        e('    kshana_arr_s *r = kshana_arr_s_new();')
        e('    long long n = a ? a->len : 0;')
        e('    for (long long k = 0; k < n; k++)')
        e('        kshana_push_s(r, kshana_awaits(a->data[k]));')
        e('    return r;')
        e('}')
        e('static const char *kshana_futsrace(void *vp) {')
        e('    kshana_arr_ll *a = (kshana_arr_ll *)vp;')
        e('    long long n = a ? a->len : 0;')
        e('    if (n == 0) { kshana_rt_file_err = "futsrace: empty futures"; return ""; }')
        e('    for (;;) {')
        e('        int any = 0;')
        e('        for (long long k = 0; k < n; k++) {')
        e('            long long id = a->data[k];')
        e('            long long j = id - 1000000;')
        e('            if (j >= 0 && j < 256 && kshana_futs_slots[j].used) {')
        e('                any = 1;')
        e('                if (kshana_futs_slots[j].done) return kshana_awaits(id);')
        e('            }')
        e('        }')
        e('        if (!any) { kshana_rt_file_err = "invalid future"; return ""; }')
        e('        kshana_fut_sleep(1);')
        e('    }')
        e('}')
        e('static const char *kshana_prof_names[1024];')
        e('static long long kshana_prof_calls[1024];')
        e('static long long kshana_prof_ns[1024];')
        e('static int kshana_prof_n = 0;')
        e('static long long kshana_prof_now_ns(void) {')
        e('    struct timespec ts;')
        e('    clock_gettime(CLOCK_MONOTONIC, &ts);')
        e('    return (long long)ts.tv_sec * 1000000000LL + (long long)ts.tv_nsec;')
        e('}')
        e('static void kshana_prof_name(long long idx, const char *name) {')
        e('    if (idx < 0 || idx >= 1024) return;')
        e('    kshana_prof_names[idx] = name;')
        e('    if (idx >= kshana_prof_n) kshana_prof_n = (int)idx + 1;')
        e('}')
        e('static long long kshana_prof_enter(long long idx) {')
        e('    if (idx < 0 || idx >= 1024) return 0;')
        e('    kshana_prof_calls[idx]++;')
        e('    return kshana_prof_now_ns();')
        e('}')
        e('static void kshana_prof_exit(long long idx, long long start) {')
        e('    if (idx < 0 || idx >= 1024 || start <= 0) return;')
        e('    kshana_prof_ns[idx] += kshana_prof_now_ns() - start;')
        e('}')
        e('static void kshana_prof_report(void) {')
        e('    int order[1024];')
        e('    int m = 0;')
        e('    for (int k = 0; k < kshana_prof_n; k++)')
        e('        if (kshana_prof_names[k]) order[m++] = k;')
        e('    for (int a = 0; a < m; a++)')
        e('        for (int b = a + 1; b < m; b++)')
        e('            if (kshana_prof_ns[order[b]] > kshana_prof_ns[order[a]]) {')
        e('                int t = order[a]; order[a] = order[b]; order[b] = t;')
        e('            }')
        e('    fprintf(stderr, "prof: function calls total_ms (inclusive)\\n");')
        e('    for (int k = 0; k < m; k++) {')
        e('        int j = order[k];')
        e('        fprintf(stderr, "prof: %s calls=%lld total_ms=%.3f\\n",')
        e('                kshana_prof_names[j], kshana_prof_calls[j],')
        e('                (double)kshana_prof_ns[j] / 1000000.0);')
        e('    }')
        e('}')
        e('static unsigned char kshana_cov_reg[100000];')
        e('static unsigned char kshana_cov_hit_map[100000];')
        e('static void kshana_cov_add(long long line) {')
        e('    if (line > 0 && line < 100000) kshana_cov_reg[line] = 1;')
        e('}')
        e('static void kshana_cov_hit(long long line) {')
        e('    if (line > 0 && line < 100000) kshana_cov_hit_map[line] = 1;')
        e('}')
        e('static void kshana_cov_report(void) {')
        e('    long long total = 0;')
        e('    long long hit = 0;')
        e('    for (long long k = 1; k < 100000; k++) {')
        e('        if (kshana_cov_reg[k]) {')
        e('            total++;')
        e('            if (kshana_cov_hit_map[k]) hit++;')
        e('        }')
        e('    }')
        e('    double pct = total ? 100.0 * (double)hit / (double)total : 100.0;')
        e('    fprintf(stderr, "coverage: %lld/%lld lines (%.1f%%)\\n", hit, total, pct);')
        e('    if (hit < total) {')
        e('        fprintf(stderr, "coverage: uncovered lines:");')
        e('        long long shown = 0;')
        e('        for (long long k = 1; k < 100000 && shown < 50; k++) {')
        e('            if (kshana_cov_reg[k] && !kshana_cov_hit_map[k]) {')
        e('                fprintf(stderr, " %lld", k);')
        e('                shown++;')
        e('            }')
        e('        }')
        e('        if (total - hit > shown) fprintf(stderr, " ...");')
        e('        fprintf(stderr, "\\n");')
        e('    }')
        e('}')
        e('static _Thread_local const char *kshana_rt_tls_err = "";')
        e('static _Thread_local const char *kshana_rt_sql_err = "";')
        e('static const char *kshana_tlserr(void) { return kshana_rt_tls_err; }')
        e('static const char *kshana_sqlerr(void) { return kshana_rt_sql_err; }')
        e('/* Dynamic loading (v7.5 Windows too): dlopen/dlsym on POSIX,')
        e('   LoadLibraryA/GetProcAddress on Windows. libssl/sqlite3 DLLs are')
        e('   loaded only when a tls/sql builtin is first used; missing DLL =')
        e('   error-as-value, never a link failure. */')
        e('#ifdef _WIN32')
        e('#define ks_dlopen(n) ((void *)LoadLibraryA(n))')
        e('#define ks_dlsym(h, n) ((void *)GetProcAddress((HMODULE)(h), n))')
        e('#elif defined(__wasi__)')
        e('#define ks_dlopen(n) ((void *)0)')
        e('#define ks_dlsym(h, n) ((void *)0)')
        e('#else')
        e('#define ks_dlopen(n) dlopen(n, RTLD_NOW)')
        e('#define ks_dlsym(h, n) dlsym(h, n)')
        e('#endif')
        e('/* zlib raw DEFLATE (v7.6): zdef/zinf via dlopen(libz), error-as-value.')
        e('   Raw stream (windowBits -15) so websocket permessage-deflate')
        e('   (RFC 7692) can use it directly; missing libz = [] + fe(). */')
        e('typedef struct { const unsigned char *next_in; unsigned int avail_in; unsigned long total_in; unsigned char *next_out; unsigned int avail_out; unsigned long total_out; char *msg; void *state; void *zalloc; void *zfree; void *opaque; int data_type; unsigned long adler; unsigned long reserved; } kshana_zstream;')
        e('typedef const char *(*kshana_zver_fn)(void);')
        e('typedef int (*kshana_zinit_fn)(kshana_zstream *, int, int, int, int, int, const char *, int);')
        e('typedef int (*kshana_zinflate_init_fn)(kshana_zstream *, int, const char *, int);')
        e('typedef int (*kshana_zrun_fn)(kshana_zstream *, int);')
        e('typedef int (*kshana_zend_fn)(kshana_zstream *);')
        e('static void *kshana_z_lib = NULL;')
        e('static int kshana_z_tried = 0;')
        e('static kshana_zver_fn ks_zlibVersion = NULL;')
        e('static kshana_zinit_fn ks_deflateInit2 = NULL;')
        e('static kshana_zinflate_init_fn ks_inflateInit2 = NULL;')
        e('static kshana_zrun_fn ks_deflate = NULL;')
        e('static kshana_zrun_fn ks_inflate = NULL;')
        e('static kshana_zend_fn ks_deflateEnd = NULL;')
        e('static kshana_zend_fn ks_inflateEnd = NULL;')
        e('static int kshana_z_load(void) {')
        e('    if (kshana_z_lib) return 1;')
        e('    if (kshana_z_tried) return 0;')
        e('    kshana_z_tried = 1;')
        e('#ifdef _WIN32')
        e('    const char *names[4] = {"zlib1.dll", "libzlib.dll", "zlib.dll", "libz.dll"};')
        e('#else')
        e('    const char *names[4] = {"libz.so.1", "libz.so", "libz.dylib", "libz.1.dylib"};')
        e('#endif')
        e('    for (int k = 0; k < 4 && !kshana_z_lib; k++)')
        e('        kshana_z_lib = ks_dlopen(names[k]);')
        e('    if (!kshana_z_lib) {')
        e('        kshana_rt_file_err = "libz not found (install zlib runtime)";')
        e('        return 0;')
        e('    }')
        e('    ks_zlibVersion = (kshana_zver_fn)ks_dlsym(kshana_z_lib, "zlibVersion");')
        e('    ks_deflateInit2 = (kshana_zinit_fn)ks_dlsym(kshana_z_lib, "deflateInit2_");')
        e('    ks_inflateInit2 = (kshana_zinflate_init_fn)ks_dlsym(kshana_z_lib, "inflateInit2_");')
        e('    ks_deflate = (kshana_zrun_fn)ks_dlsym(kshana_z_lib, "deflate");')
        e('    ks_inflate = (kshana_zrun_fn)ks_dlsym(kshana_z_lib, "inflate");')
        e('    ks_deflateEnd = (kshana_zend_fn)ks_dlsym(kshana_z_lib, "deflateEnd");')
        e('    ks_inflateEnd = (kshana_zend_fn)ks_dlsym(kshana_z_lib, "inflateEnd");')
        e('    if (!ks_zlibVersion || !ks_deflateInit2 || !ks_inflateInit2 ||')
        e('        !ks_deflate || !ks_inflate || !ks_deflateEnd || !ks_inflateEnd) {')
        e('        kshana_rt_file_err = "libz symbols missing";')
        e('        kshana_z_lib = NULL;')
        e('        return 0;')
        e('    }')
        e('    return 1;')
        e('}')
        e('static kshana_arr_i *kshana_z_bytes(const unsigned char *buf, size_t n) {')
        e('    kshana_arr_i *out = kshana_arr_i_new();')
        e('    for (size_t k = 0; k < n; k++) kshana_push_i(out, (long long)buf[k]);')
        e('    return out;')
        e('}')
        e('static unsigned char *kshana_z_inbuf(kshana_arr_i *bytes, size_t *n) {')
        e('    *n = bytes ? (size_t)bytes->len : 0;')
        e('    unsigned char *buf = (unsigned char *)kshana_alloc_raw(*n ? *n : 1);')
        e('    for (size_t k = 0; k < *n; k++) buf[k] = (unsigned char)(bytes->data[k] & 255);')
        e('    return buf;')
        e('}')
        e('static kshana_arr_i *kshana_zdefl(kshana_arr_i *bytes, long long sync) {')
        e('    kshana_arr_i *empty = kshana_arr_i_new();')
        e('    if (!kshana_z_load()) return empty;')
        e('    size_t n = 0;')
        e('    unsigned char *in = kshana_z_inbuf(bytes, &n);')
        e('    size_t cap = n + n / 8 + 64;')
        e('    unsigned char *out = (unsigned char *)kshana_alloc_raw(cap);')
        e('    kshana_zstream zs;')
        e('    memset(&zs, 0, sizeof(zs));')
        e('    zs.next_in = in;')
        e('    zs.avail_in = (unsigned int)n;')
        e('    zs.next_out = out;')
        e('    zs.avail_out = (unsigned int)cap;')
        e('    if (ks_deflateInit2(&zs, 6, 8, -15, 8, 0, ks_zlibVersion(), (int)sizeof(zs)) != 0) {')
        e('        kshana_rt_file_err = "deflateInit2 failed";')
        e('        return empty;')
        e('    }')
        e('    int rc = ks_deflate(&zs, sync ? 2 : 4);')
        e('    size_t produced = zs.total_out;')
        e('    ks_deflateEnd(&zs);')
        e('    if (sync ? (rc != 0) : (rc != 1)) {')
        e('        kshana_rt_file_err = "deflate failed";')
        e('        return empty;')
        e('    }')
        e('    kshana_rt_file_err = "";')
        e('    return kshana_z_bytes(out, produced);')
        e('}')
        e('static kshana_arr_i *kshana_zinfl(kshana_arr_i *bytes, long long partial) {')
        e('    kshana_arr_i *empty = kshana_arr_i_new();')
        e('    if (!kshana_z_load()) return empty;')
        e('    size_t n = 0;')
        e('    unsigned char *in = kshana_z_inbuf(bytes, &n);')
        e('    size_t cap = n * 4 + 1024;')
        e('    unsigned char *out = (unsigned char *)kshana_alloc_raw(cap);')
        e('    kshana_zstream zs;')
        e('    memset(&zs, 0, sizeof(zs));')
        e('    zs.next_in = in;')
        e('    zs.avail_in = (unsigned int)n;')
        e('    zs.next_out = out;')
        e('    zs.avail_out = (unsigned int)cap;')
        e('    if (ks_inflateInit2(&zs, -15, ks_zlibVersion(), (int)sizeof(zs)) != 0) {')
        e('        kshana_rt_file_err = "inflateInit2 failed";')
        e('        return empty;')
        e('    }')
        e('    int rc = 0;')
        e('    for (;;) {')
        e('        rc = ks_inflate(&zs, 0);')
        e('        if (rc != 0) break;')
        e('        if (zs.avail_out != 0) break;')
        e('        {')
        e('            size_t used = zs.total_out;')
        e('            if (cap > (size_t)134217728) {')
        e('                ks_inflateEnd(&zs);')
        e('                kshana_rt_file_err = "inflate output too large (256 MiB cap)";')
        e('                return empty;')
        e('            }')
        e('            size_t ncap = cap * 2;')
        e('            unsigned char *nout = (unsigned char *)kshana_alloc_raw(ncap);')
        e('            memcpy(nout, out, used);')
        e('            out = nout;')
        e('            zs.next_out = out + used;')
        e('            zs.avail_out = (unsigned int)(ncap - used);')
        e('            cap = ncap;')
        e('            if (cap > (size_t)268435456) {')
        e('                ks_inflateEnd(&zs);')
        e('                kshana_rt_file_err = "inflate output too large (256 MiB cap)";')
        e('                return empty;')
        e('            }')
        e('        }')
        e('    }')
        e('    size_t produced = zs.total_out;')
        e('    ks_inflateEnd(&zs);')
        e('    if (rc != 1 && !(partial && rc == 0 && zs.avail_in == 0)) {')
        e('        kshana_rt_file_err = "inflate failed (corrupt deflate data)";')
        e('        return empty;')
        e('    }')
        e('    kshana_rt_file_err = "";')
        e('    return kshana_z_bytes(out, produced);')
        e('}')
        e('static kshana_arr_i *kshana_zdef(kshana_arr_i *bytes) { return kshana_zdefl(bytes, 0); }')
        e('static kshana_arr_i *kshana_zinf(kshana_arr_i *bytes) { return kshana_zinfl(bytes, 0); }')
        e('typedef void *(*kshana_ssl_method_fn)(void);')
        e('typedef void *(*kshana_ssl_ctx_new_fn)(void *);')
        e('typedef int (*kshana_ssl_ctx_file_fn)(void *, const char *, int);')
        e('typedef int (*kshana_ssl_ctx_check_fn)(void *);')
        e('typedef void *(*kshana_ssl_new_fn)(void *);')
        e('typedef int (*kshana_ssl_setfd_fn)(void *, int);')
        e('typedef int (*kshana_ssl_io_fn)(void *);')
        e('typedef int (*kshana_ssl_write_fn)(void *, const void *, int);')
        e('typedef int (*kshana_ssl_read_fn)(void *, void *, int);')
        e('typedef void (*kshana_ssl_free_fn)(void *);')
        e('typedef long (*kshana_ssl_ctrl_fn)(void *, int, long, void *);')
        e('typedef int (*kshana_ssl_host_fn)(void *, const char *);')
        e('typedef long (*kshana_ssl_verify_fn)(void *);')
        e('typedef int (*kshana_ssl_ctx_paths_fn)(void *);')
        e('typedef void (*kshana_ssl_ctx_verify_fn)(void *, int, void *);')
        e('typedef int (*kshana_ssl_alpn_cb_fn)(void *, const unsigned char **, unsigned char *, const unsigned char *, unsigned int, void *);')
        e('typedef void (*kshana_ssl_ctx_alpn_fn)(void *, kshana_ssl_alpn_cb_fn, void *);')
        e('typedef int (*kshana_ssl_set_alpn_fn)(void *, const unsigned char *, unsigned int);')
        e('typedef void (*kshana_ssl_get_alpn_fn)(void *, const unsigned char **, unsigned int *);')
        e('typedef unsigned long (*kshana_err_get_fn)(void);')
        e('typedef void (*kshana_err_str_fn)(unsigned long, char *, size_t);')
        e('static void *kshana_ssl_lib = NULL;')
        e('static int kshana_ssl_tried = 0;')
        e('static kshana_ssl_method_fn ks_TLS_server_method = NULL;')
        e('static kshana_ssl_method_fn ks_TLS_client_method = NULL;')
        e('static kshana_ssl_ctx_new_fn ks_SSL_CTX_new = NULL;')
        e('static kshana_ssl_ctx_file_fn ks_SSL_CTX_use_certificate_file = NULL;')
        e('static kshana_ssl_ctx_file_fn ks_SSL_CTX_use_PrivateKey_file = NULL;')
        e('static kshana_ssl_ctx_check_fn ks_SSL_CTX_check_private_key = NULL;')
        e('static kshana_ssl_new_fn ks_SSL_new = NULL;')
        e('static kshana_ssl_setfd_fn ks_SSL_set_fd = NULL;')
        e('static kshana_ssl_io_fn ks_SSL_accept = NULL;')
        e('static kshana_ssl_io_fn ks_SSL_connect = NULL;')
        e('static kshana_ssl_io_fn ks_SSL_shutdown = NULL;')
        e('static kshana_ssl_write_fn ks_SSL_write = NULL;')
        e('static kshana_ssl_read_fn ks_SSL_read = NULL;')
        e('static kshana_ssl_free_fn ks_SSL_free = NULL;')
        e('static kshana_ssl_free_fn ks_SSL_CTX_free = NULL;')
        e('static kshana_ssl_ctrl_fn ks_SSL_ctrl = NULL;')
        e('static kshana_ssl_host_fn ks_SSL_set1_host = NULL;')
        e('static kshana_ssl_verify_fn ks_SSL_get_verify_result = NULL;')
        e('static kshana_ssl_ctx_paths_fn ks_SSL_CTX_set_default_verify_paths = NULL;')
        e('static kshana_ssl_ctx_verify_fn ks_SSL_CTX_set_verify = NULL;')
        e('static kshana_ssl_ctx_alpn_fn ks_SSL_CTX_set_alpn_select_cb = NULL;')
        e('static kshana_ssl_set_alpn_fn ks_SSL_set_alpn_protos = NULL;')
        e('static kshana_ssl_get_alpn_fn ks_SSL_get0_alpn_selected = NULL;')
        e('static kshana_err_get_fn ks_ERR_get_error = NULL;')
        e('static kshana_err_str_fn ks_ERR_error_string_n = NULL;')
        e('static int kshana_tls_load(void) {')
        e('    if (kshana_ssl_lib) return 1;')
        e('    if (kshana_ssl_tried) return 0;')
        e('    kshana_ssl_tried = 1;')
        e('#ifdef _WIN32')
        e('const char *names[4] = {"libssl-3-x64.dll", "libssl-3.dll", "libssl-1_1-x64.dll", "libssl.dll"};', 1)
        e('#else')
        e('const char *names[4] = {"libssl.so.3", "libssl.so", "libssl.so.1.1", "libssl.dylib"};', 1)
        e('#endif')
        e('    for (int k = 0; k < 4 && !kshana_ssl_lib; k++)')
        e('        kshana_ssl_lib = ks_dlopen(names[k]);')
        e('    if (!kshana_ssl_lib) {')
        e('        kshana_rt_tls_err = "libssl not found (install OpenSSL runtime)";')
        e('        kshana_rt_file_err = kshana_rt_tls_err;')
        e('        return 0;')
        e('    }')
        e('    ks_TLS_server_method = (kshana_ssl_method_fn)ks_dlsym(kshana_ssl_lib, "TLS_server_method");')
        e('    ks_TLS_client_method = (kshana_ssl_method_fn)ks_dlsym(kshana_ssl_lib, "TLS_client_method");')
        e('    ks_SSL_CTX_new = (kshana_ssl_ctx_new_fn)ks_dlsym(kshana_ssl_lib, "SSL_CTX_new");')
        e('    ks_SSL_CTX_use_certificate_file = (kshana_ssl_ctx_file_fn)ks_dlsym(kshana_ssl_lib, "SSL_CTX_use_certificate_file");')
        e('    ks_SSL_CTX_use_PrivateKey_file = (kshana_ssl_ctx_file_fn)ks_dlsym(kshana_ssl_lib, "SSL_CTX_use_PrivateKey_file");')
        e('    ks_SSL_CTX_check_private_key = (kshana_ssl_ctx_check_fn)ks_dlsym(kshana_ssl_lib, "SSL_CTX_check_private_key");')
        e('    ks_SSL_new = (kshana_ssl_new_fn)ks_dlsym(kshana_ssl_lib, "SSL_new");')
        e('    ks_SSL_set_fd = (kshana_ssl_setfd_fn)ks_dlsym(kshana_ssl_lib, "SSL_set_fd");')
        e('    ks_SSL_accept = (kshana_ssl_io_fn)ks_dlsym(kshana_ssl_lib, "SSL_accept");')
        e('    ks_SSL_connect = (kshana_ssl_io_fn)ks_dlsym(kshana_ssl_lib, "SSL_connect");')
        e('    ks_SSL_shutdown = (kshana_ssl_io_fn)ks_dlsym(kshana_ssl_lib, "SSL_shutdown");')
        e('    ks_SSL_write = (kshana_ssl_write_fn)ks_dlsym(kshana_ssl_lib, "SSL_write");')
        e('    ks_SSL_read = (kshana_ssl_read_fn)ks_dlsym(kshana_ssl_lib, "SSL_read");')
        e('    ks_SSL_free = (kshana_ssl_free_fn)ks_dlsym(kshana_ssl_lib, "SSL_free");')
        e('    ks_SSL_CTX_free = (kshana_ssl_free_fn)ks_dlsym(kshana_ssl_lib, "SSL_CTX_free");')
        e('    ks_SSL_ctrl = (kshana_ssl_ctrl_fn)ks_dlsym(kshana_ssl_lib, "SSL_ctrl");')
        e('    ks_SSL_set1_host = (kshana_ssl_host_fn)ks_dlsym(kshana_ssl_lib, "SSL_set1_host");')
        e('    ks_SSL_get_verify_result = (kshana_ssl_verify_fn)ks_dlsym(kshana_ssl_lib, "SSL_get_verify_result");')
        e('    ks_SSL_CTX_set_default_verify_paths = (kshana_ssl_ctx_paths_fn)ks_dlsym(kshana_ssl_lib, "SSL_CTX_set_default_verify_paths");')
        e('    ks_SSL_CTX_set_verify = (kshana_ssl_ctx_verify_fn)ks_dlsym(kshana_ssl_lib, "SSL_CTX_set_verify");')
        e('    ks_SSL_CTX_set_alpn_select_cb = (kshana_ssl_ctx_alpn_fn)ks_dlsym(kshana_ssl_lib, "SSL_CTX_set_alpn_select_cb");')
        e('    ks_SSL_set_alpn_protos = (kshana_ssl_set_alpn_fn)ks_dlsym(kshana_ssl_lib, "SSL_set_alpn_protos");')
        e('    ks_SSL_get0_alpn_selected = (kshana_ssl_get_alpn_fn)ks_dlsym(kshana_ssl_lib, "SSL_get0_alpn_selected");')
        e('    ks_ERR_get_error = (kshana_err_get_fn)ks_dlsym(kshana_ssl_lib, "ERR_get_error");')
        e('    ks_ERR_error_string_n = (kshana_err_str_fn)ks_dlsym(kshana_ssl_lib, "ERR_error_string_n");')
        e('    if (!ks_TLS_server_method || !ks_TLS_client_method || !ks_SSL_CTX_new || !ks_SSL_new || !ks_SSL_accept || !ks_SSL_connect) {')
        e('        kshana_rt_tls_err = "libssl symbols missing (OpenSSL 1.1+ chahiye)";')
        e('        kshana_rt_file_err = kshana_rt_tls_err;')
        e('        return 0;')
        e('    }')
        e('    return 1;')
        e('}')
        e('static long long kshana_tls_fail(const char *fallback) {')
        e('    char buf[256];')
        e('    buf[0] = 0;')
        e('    if (ks_ERR_get_error && ks_ERR_error_string_n) {')
        e('        unsigned long e = ks_ERR_get_error();')
        e('        if (e) ks_ERR_error_string_n(e, buf, sizeof(buf));')
        e('    }')
        e('    if (!buf[0]) snprintf(buf, sizeof(buf), "%s", fallback);')
        e('    kshana_rt_tls_err = kshana_strdup_n(buf, strlen(buf));')
        e('    kshana_rt_file_err = kshana_rt_tls_err;')
        e('    return -1;')
        e('}')
        e('typedef struct { void *ssl; void *ctx; long long fd; int used; } kshana_tls_slot;')
        e('static kshana_tls_slot kshana_tls_slots[64];')
        e('static long long kshana_tls_slot_new(void *ssl, void *ctx, long long fd) {')
        e('    for (long long k = 0; k < 64; k++) {')
        e('        if (!kshana_tls_slots[k].used) {')
        e('            kshana_tls_slots[k].ssl = ssl;')
        e('            kshana_tls_slots[k].ctx = ctx;')
        e('            kshana_tls_slots[k].fd = fd;')
        e('            kshana_tls_slots[k].used = 1;')
        e('            return k;')
        e('        }')
        e('    }')
        e('    kshana_rt_tls_err = "too many TLS handles (64)";')
        e('    kshana_rt_file_err = kshana_rt_tls_err;')
        e('    return -1;')
        e('}')
        e('static kshana_tls_slot *kshana_tls_at(long long h) {')
        e('    if (h < 0 || h >= 64 || !kshana_tls_slots[h].used) return NULL;')
        e('    return &kshana_tls_slots[h];')
        e('}')
        e('/* ALPN (v8.44): server prefers h2, then http/1.1; no overlap =')
        e('   SSL_TLSEXT_ERR_NOACK (3), so the connection falls back to')
        e('   HTTP/1.1 instead of failing the handshake. Opt-in only:')
        e('   tlslisten/tlsconnect stay ALPN-free so krservetls/wss clients')
        e('   that would negotiate h2 and then speak 1.1/ws never break. */')
        e('static const unsigned char kshana_alpn_wire[12] = {2, \'h\', \'2\', 8, \'h\', \'t\', \'t\', \'p\', \'/\', \'1\', \'.\', \'1\'};')
        e('static int kshana_alpn_select(void *ssl, const unsigned char **out, unsigned char *outlen, const unsigned char *in, unsigned int inlen, void *arg) {')
        e('    (void)ssl; (void)arg;')
        e('    const char *want[2] = {"h2", "http/1.1"};')
        e('    for (int w = 0; w < 2; w++) {')
        e('        unsigned int pos = 0;')
        e('        while (pos < inlen) {')
        e('            unsigned int n = in[pos];')
        e('            if (pos + 1 + n > inlen) break;')
        e('            if (n == strlen(want[w]) && memcmp(in + pos + 1, want[w], n) == 0) {')
        e('                *out = in + pos + 1;')
        e('                *outlen = (unsigned char)n;')
        e('                return 0;')
        e('            }')
        e('            pos += 1 + n;')
        e('        }')
        e('    }')
        e('    return 3;')
        e('}')
        e('static long long kshana_tlslisten2(long long port, const char *cert, const char *key, int alpn) {')
        e('    if (kshana_hush_flag) { kshana_rt_tls_err = "hush: TLS not opened"; return -1; }')
        e('    if (!kshana_tls_load()) return -1;')
        e('    void *ctx = ks_SSL_CTX_new(ks_TLS_server_method());')
        e('    if (!ctx) return kshana_tls_fail("SSL_CTX_new failed");')
        e('    if (ks_SSL_CTX_use_certificate_file(ctx, cert, 1) != 1 ||')
        e('        ks_SSL_CTX_use_PrivateKey_file(ctx, key, 1) != 1 ||')
        e('        ks_SSL_CTX_check_private_key(ctx) != 1) {')
        e('        long long r = kshana_tls_fail("TLS certificate/key load failed (PEM paths check karo)");')
        e('        ks_SSL_CTX_free(ctx);')
        e('        return r;')
        e('    }')
        e('    if (alpn) {')
        e('        if (!ks_SSL_CTX_set_alpn_select_cb) {')
        e('            kshana_rt_tls_err = "libssl ALPN symbols missing (OpenSSL 1.0.2+ chahiye)";')
        e('            kshana_rt_file_err = kshana_rt_tls_err;')
        e('            ks_SSL_CTX_free(ctx);')
        e('            return -1;')
        e('        }')
        e('        ks_SSL_CTX_set_alpn_select_cb(ctx, kshana_alpn_select, NULL);')
        e('    }')
        e('    long long fd = kshana_tcplisten(port);')
        e('    if (fd < 0) {')
        e('        kshana_rt_tls_err = kshana_rt_tcp_err;')
        e('        ks_SSL_CTX_free(ctx);')
        e('        return -1;')
        e('    }')
        e('    long long h = kshana_tls_slot_new(NULL, ctx, fd);')
        e('    if (h < 0) { kshana_tcpclose(fd); ks_SSL_CTX_free(ctx); return -1; }')
        e('    kshana_rt_tls_err = "";')
        e('    return h;')
        e('}')
        e('static long long kshana_tlslisten(long long port, const char *cert, const char *key) {')
        e('    return kshana_tlslisten2(port, cert, key, 0);')
        e('}')
        e('/* ALPN listener (v8.44): offers h2 first, http/1.1 second; read the')
        e('   negotiated protocol per connection with tlsalpn(cli). */')
        e('static long long kshana_tlslistenh2(long long port, const char *cert, const char *key) {')
        e('    return kshana_tlslisten2(port, cert, key, 1);')
        e('}')
        e('static long long kshana_tlsport(long long h) {')
        e('    kshana_tls_slot *s = kshana_tls_at(h);')
        e('    if (!s) { kshana_rt_tls_err = "invalid TLS handle"; return -1; }')
        e('    long long p = kshana_tcpport(s->fd);')
        e('    kshana_rt_tls_err = p < 0 ? kshana_rt_tcp_err : "";')
        e('    return p;')
        e('}')
        e('static long long kshana_tlsacceptt(long long h, long long ms) {')
        e('    if (kshana_hush_flag) { kshana_rt_tls_err = "hush: TLS not opened"; return -1; }')
        e('    kshana_tls_slot *srv = kshana_tls_at(h);')
        e('    if (!srv || !srv->ctx) { kshana_rt_tls_err = "invalid TLS server handle"; return -1; }')
        e('    long long fd = ms < 0 ? kshana_tcpaccept(srv->fd) : kshana_tcpacceptt(srv->fd, ms);')
        e('    if (fd < 0) { kshana_rt_tls_err = kshana_rt_tcp_err; return -1; }')
        e('    void *ssl = ks_SSL_new(srv->ctx);')
        e('    if (!ssl) { kshana_tcpclose(fd); return kshana_tls_fail("SSL_new failed"); }')
        e('    ks_SSL_set_fd(ssl, (int)fd);')
        e('    if (ks_SSL_accept(ssl) != 1) {')
        e('        long long r = kshana_tls_fail("TLS handshake failed (accept)");')
        e('        ks_SSL_free(ssl);')
        e('        kshana_tcpclose(fd);')
        e('        return r;')
        e('    }')
        e('    long long nh = kshana_tls_slot_new(ssl, NULL, fd);')
        e('    if (nh < 0) { ks_SSL_free(ssl); kshana_tcpclose(fd); return -1; }')
        e('    kshana_rt_tls_err = "";')
        e('    return nh;')
        e('}')
        e('static long long kshana_tlsaccept(long long h) { return kshana_tlsacceptt(h, -1); }')
        e('static long long kshana_tlsconnect2(const char *host, long long port, int verify, int alpn) {')
        e('    if (kshana_hush_flag) { kshana_rt_tls_err = "hush: TLS not opened"; return -1; }')
        e('    if (!kshana_tls_load()) return -1;')
        e('    long long fd = kshana_tcpconnect(host, port);')
        e('    if (fd < 0) { kshana_rt_tls_err = kshana_rt_tcp_err; return -1; }')
        e('    void *ctx = ks_SSL_CTX_new(ks_TLS_client_method());')
        e('    if (!ctx) { kshana_tcpclose(fd); return kshana_tls_fail("SSL_CTX_new failed"); }')
        e('    if (verify) {')
        e('        if (ks_SSL_CTX_set_default_verify_paths) ks_SSL_CTX_set_default_verify_paths(ctx);')
        e('        if (ks_SSL_CTX_set_verify) ks_SSL_CTX_set_verify(ctx, 1, NULL);')
        e('    }')
        e('    void *ssl = ks_SSL_new(ctx);')
        e('    if (!ssl) { kshana_tcpclose(fd); ks_SSL_CTX_free(ctx); return kshana_tls_fail("SSL_new failed"); }')
        e('    ks_SSL_set_fd(ssl, (int)fd);')
        e('    if (alpn) {')
        e('        if (!ks_SSL_set_alpn_protos || ks_SSL_set_alpn_protos(ssl, kshana_alpn_wire, 12) != 0) {')
        e('            kshana_rt_tls_err = "libssl ALPN symbols missing (OpenSSL 1.0.2+ chahiye)";')
        e('            kshana_rt_file_err = kshana_rt_tls_err;')
        e('            ks_SSL_free(ssl);')
        e('            ks_SSL_CTX_free(ctx);')
        e('            kshana_tcpclose(fd);')
        e('            return -1;')
        e('        }')
        e('    }')
        e('    if (ks_SSL_ctrl) ks_SSL_ctrl(ssl, 55, 0, (void *)host);')
        e('    if (verify && ks_SSL_set1_host) ks_SSL_set1_host(ssl, host);')
        e('    if (ks_SSL_connect(ssl) != 1) {')
        e('        long long r = kshana_tls_fail("TLS handshake failed (connect)");')
        e('        ks_SSL_free(ssl);')
        e('        ks_SSL_CTX_free(ctx);')
        e('        kshana_tcpclose(fd);')
        e('        return r;')
        e('    }')
        e('    if (verify && ks_SSL_get_verify_result && ks_SSL_get_verify_result(ssl) != 0) {')
        e('        kshana_rt_tls_err = "TLS certificate verification failed";')
        e('        kshana_rt_file_err = kshana_rt_tls_err;')
        e('        ks_SSL_free(ssl);')
        e('        ks_SSL_CTX_free(ctx);')
        e('        kshana_tcpclose(fd);')
        e('        return -1;')
        e('    }')
        e('    long long h = kshana_tls_slot_new(ssl, ctx, fd);')
        e('    if (h < 0) { ks_SSL_free(ssl); ks_SSL_CTX_free(ctx); kshana_tcpclose(fd); return -1; }')
        e('    kshana_rt_tls_err = "";')
        e('    return h;')
        e('}')
        e('static long long kshana_tlsconnect(const char *host, long long port) {')
        e('    return kshana_tlsconnect2(host, port, 1, 0);')
        e('}')
        e('static long long kshana_tlsconnectv(const char *host, long long port) {')
        e('    return kshana_tlsconnect2(host, port, 1, 0);')
        e('}')
        e('/* Explicit insecure opt-out (self-signed dev servers only). */')
        e('static long long kshana_tlsconnecti(const char *host, long long port) {')
        e('    return kshana_tlsconnect2(host, port, 0, 0);')
        e('}')
        e('/* ALPN client (v8.44): offers h2 + http/1.1; tlsalpn(h) tells what')
        e('   the server picked. Verify-by-default like tlsconnect. */')
        e('static long long kshana_tlsconnecth2(const char *host, long long port) {')
        e('    return kshana_tlsconnect2(host, port, 1, 1);')
        e('}')
        e('/* Explicit insecure ALPN opt-out (self-signed dev servers only). */')
        e('static long long kshana_tlsconnecth2i(const char *host, long long port) {')
        e('    return kshana_tlsconnect2(host, port, 0, 1);')
        e('}')
        e('/* STARTTLS upgrade (v8.59): wrap an already-connected TCP fd in')
        e('   client TLS (SMTP/IMAP/POP3 STARTTLS). Ownership of fd moves to')
        e('   the TLS handle; on failure the fd is closed. tlsstart verifies')
        e('   CA+hostname against host, tlsstarti is the insecure opt-out. */')
        e('static long long kshana_tlsstart2(long long fd, const char *host, int verify) {')
        e('    if (kshana_hush_flag) { kshana_rt_tls_err = "hush: TLS not opened"; return -1; }')
        e('    if (fd < 0) { kshana_rt_tls_err = "invalid TCP fd"; return -1; }')
        e('    if (!kshana_tls_load()) { kshana_tcpclose(fd); return -1; }')
        e('    void *ctx = ks_SSL_CTX_new(ks_TLS_client_method());')
        e('    if (!ctx) { kshana_tcpclose(fd); return kshana_tls_fail("SSL_CTX_new failed"); }')
        e('    if (verify) {')
        e('        if (ks_SSL_CTX_set_default_verify_paths) ks_SSL_CTX_set_default_verify_paths(ctx);')
        e('        if (ks_SSL_CTX_set_verify) ks_SSL_CTX_set_verify(ctx, 1, NULL);')
        e('    }')
        e('    void *ssl = ks_SSL_new(ctx);')
        e('    if (!ssl) { kshana_tcpclose(fd); ks_SSL_CTX_free(ctx); return kshana_tls_fail("SSL_new failed"); }')
        e('    ks_SSL_set_fd(ssl, (int)fd);')
        e('    if (ks_SSL_ctrl) ks_SSL_ctrl(ssl, 55, 0, (void *)host);')
        e('    if (verify && ks_SSL_set1_host) ks_SSL_set1_host(ssl, host);')
        e('    if (ks_SSL_connect(ssl) != 1) {')
        e('        long long r = kshana_tls_fail("TLS handshake failed (starttls)");')
        e('        ks_SSL_free(ssl);')
        e('        ks_SSL_CTX_free(ctx);')
        e('        kshana_tcpclose(fd);')
        e('        return r;')
        e('    }')
        e('    if (verify && ks_SSL_get_verify_result && ks_SSL_get_verify_result(ssl) != 0) {')
        e('        kshana_rt_tls_err = "TLS certificate verification failed";')
        e('        kshana_rt_file_err = kshana_rt_tls_err;')
        e('        ks_SSL_free(ssl);')
        e('        ks_SSL_CTX_free(ctx);')
        e('        kshana_tcpclose(fd);')
        e('        return -1;')
        e('    }')
        e('    long long h = kshana_tls_slot_new(ssl, ctx, fd);')
        e('    if (h < 0) { ks_SSL_free(ssl); ks_SSL_CTX_free(ctx); kshana_tcpclose(fd); return -1; }')
        e('    kshana_rt_tls_err = "";')
        e('    return h;')
        e('}')
        e('static long long kshana_tlsstart(long long fd, const char *host) {')
        e('    return kshana_tlsstart2(fd, host, 1);')
        e('}')
        e('/* Explicit insecure STARTTLS opt-out (self-signed dev servers). */')
        e('static long long kshana_tlsstarti(long long fd, const char *host) {')
        e('    return kshana_tlsstart2(fd, host, 0);')
        e('}')
        e('/* Negotiated ALPN protocol (v8.44): "h2" / "http/1.1" / "" when the')
        e('   peer offered none (or the handle is a listener/invalid). */')
        e('static const char *kshana_tlsalpn(long long h) {')
        e('    kshana_tls_slot *s = kshana_tls_at(h);')
        e('    if (!s || !s->ssl) { kshana_rt_tls_err = "invalid TLS handle"; return ""; }')
        e('    if (!ks_SSL_get0_alpn_selected) { kshana_rt_tls_err = "libssl ALPN symbols missing (OpenSSL 1.0.2+ chahiye)"; return ""; }')
        e('    const unsigned char *data = NULL;')
        e('    unsigned int len = 0;')
        e('    ks_SSL_get0_alpn_selected(s->ssl, &data, &len);')
        e('    kshana_rt_tls_err = "";')
        e('    if (!data || len == 0) return "";')
        e('    return kshana_strdup_n((const char *)data, (size_t)len);')
        e('}')
        e('static long long kshana_tlssend(long long h, const char *data) {')
        e('    if (kshana_hush_flag) return (long long)strlen(data);')
        e('    kshana_tls_slot *s = kshana_tls_at(h);')
        e('    if (!s || !s->ssl) { kshana_rt_tls_err = "invalid TLS handle"; return -1; }')
        e('    size_t n = strlen(data);')
        e('    size_t sent = 0;')
        e('    while (sent < n) {')
        e('        int r = ks_SSL_write(s->ssl, data + sent, (int)(n - sent));')
        e('        if (r <= 0) return kshana_tls_fail("TLS write failed");')
        e('        sent += (size_t)r;')
        e('    }')
        e('    kshana_rt_tls_err = "";')
        e('    return (long long)sent;')
        e('}')
        e('static const char *kshana_tlsrecv(long long h, long long max) {')
        e('    kshana_tls_slot *s = kshana_tls_at(h);')
        e('    if (!s || !s->ssl) { kshana_rt_tls_err = "invalid TLS handle"; return ""; }')
        e('    if (max <= 0) max = 65536;')
        e('    char *buf = (char *)kshana_alloc_raw((size_t)max + 1);')
        e('    int r = ks_SSL_read(s->ssl, buf, (int)max);')
        e('    if (r <= 0) {')
        e('        kshana_rt_tls_err = "closed";')
        e('        kshana_rt_file_err = "closed";')
        e('        return "";')
        e('    }')
        e('    buf[r] = 0;')
        e('    kshana_rt_tls_err = "";')
        e('    return kshana_strdup_n(buf, (size_t)r);')
        e('}')
        e('/* TLS receive with timeout (v7.9): socket-level poll/select on the')
        e('   underlying fd, then SSL_read. Plaintext already buffered inside')
        e('   OpenSSL is not visible to poll, so a timeout can fire while a')
        e('   buffered record waits; call again to drain it. */')
        e('static const char *kshana_tlsrecvt(long long h, long long max, long long ms) {')
        e('    kshana_tls_slot *s = kshana_tls_at(h);')
        e('    if (!s || !s->ssl) { kshana_rt_tls_err = "invalid TLS handle"; return ""; }')
        e('    if (ms >= 0) {')
        e('#ifdef _WIN32')
        e('        fd_set rf; FD_ZERO(&rf); FD_SET((SOCKET)(uintptr_t)s->fd, &rf);')
        e('        struct timeval tv; tv.tv_sec = (long)(ms / 1000); tv.tv_usec = (long)((ms % 1000) * 1000);')
        e('        int r = select(0, &rf, NULL, NULL, &tv);')
        e('#elif defined(__wasi__)')
        e('        int r = 1;')
        e('#else')
        e('        struct pollfd pfd;')
        e('        pfd.fd = (int)s->fd; pfd.events = POLLIN; pfd.revents = 0;')
        e('        int r = poll(&pfd, 1, (int)ms);')
        e('#endif')
        e('        if (r == 0) { kshana_rt_tls_err = "timeout"; kshana_rt_file_err = "timeout"; return ""; }')
        e('        if (r < 0) { kshana_rt_tls_err = "poll failed"; kshana_rt_file_err = "poll failed"; return ""; }')
        e('    }')
        e('    return kshana_tlsrecv(h, max);')
        e('}')
        e('/* Raw TLS byte IO (v7.5): ai of 0-255, NUL-safe (wss frames). */')
        e('static long long kshana_tlssendb(long long h, kshana_arr_i *bytes) {')
        e('if (!bytes) return 0;', 1)
        e('if (kshana_hush_flag) return bytes->len;', 1)
        e('kshana_tls_slot *s = kshana_tls_at(h);', 1)
        e('if (!s || !s->ssl) { kshana_rt_tls_err = "invalid TLS handle"; return -1; }', 1)
        e('unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)(bytes->len ? bytes->len : 1));', 1)
        e('for (long long k = 0; k < bytes->len; k++) buf[k] = (unsigned char)(bytes->data[k] & 255);', 1)
        e('size_t sent = 0;', 1)
        e('while (sent < (size_t)bytes->len) {', 1)
        e('int r = ks_SSL_write(s->ssl, buf + sent, (int)((size_t)bytes->len - sent));', 2)
        e('if (r <= 0) return kshana_tls_fail("TLS write failed");', 2)
        e('sent += (size_t)r;', 2)
        e('}', 1)
        e('kshana_rt_tls_err = "";', 1)
        e('return (long long)sent;', 1)
        e('}')
        e('static kshana_arr_i *kshana_tlsrecvb(long long h, long long max) {')
        e('kshana_arr_i *out = kshana_arr_i_new();', 1)
        e('kshana_tls_slot *s = kshana_tls_at(h);', 1)
        e('if (!s || !s->ssl) { kshana_rt_tls_err = "invalid TLS handle"; return out; }', 1)
        e('if (max <= 0) max = 65536;', 1)
        e('unsigned char *buf = (unsigned char *)kshana_alloc_raw((size_t)max);', 1)
        e('int r = ks_SSL_read(s->ssl, buf, (int)max);', 1)
        e('if (r <= 0) {', 1)
        e('kshana_rt_tls_err = "closed";', 2)
        e('kshana_rt_file_err = "closed";', 2)
        e('return out;', 2)
        e('}', 1)
        e('for (int k = 0; k < r; k++) kshana_push_i(out, (long long)buf[k]);', 1)
        e('kshana_rt_tls_err = "";', 1)
        e('return out;', 1)
        e('}')
        e('/* Raw TLS byte receive with timeout (v8.63): socket-level')
        e('   poll/select on the underlying fd, then SSL_read via')
        e('   kshana_tlsrecvb. Same buffered-plaintext caveat as')
        e('   kshana_tlsrecvt: a timeout can fire while a buffered')
        e('   record waits; call again to drain it. */')
        e('static kshana_arr_i *kshana_tlsrecvbt(long long h, long long max, long long ms) {')
        e('    kshana_tls_slot *s = kshana_tls_at(h);')
        e('    if (!s || !s->ssl) { kshana_rt_tls_err = "invalid TLS handle"; return kshana_arr_i_new(); }')
        e('    if (ms >= 0) {')
        e('#ifdef _WIN32')
        e('        fd_set rf; FD_ZERO(&rf); FD_SET((SOCKET)(uintptr_t)s->fd, &rf);')
        e('        struct timeval tv; tv.tv_sec = (long)(ms / 1000); tv.tv_usec = (long)((ms % 1000) * 1000);')
        e('        int r = select(0, &rf, NULL, NULL, &tv);')
        e('#elif defined(__wasi__)')
        e('        int r = 1;')
        e('#else')
        e('        struct pollfd pfd;')
        e('        pfd.fd = (int)s->fd; pfd.events = POLLIN; pfd.revents = 0;')
        e('        int r = poll(&pfd, 1, (int)ms);')
        e('#endif')
        e('        if (r == 0) { kshana_rt_tls_err = "timeout"; kshana_rt_file_err = "timeout"; return kshana_arr_i_new(); }')
        e('        if (r < 0) { kshana_rt_tls_err = "poll failed"; kshana_rt_file_err = "poll failed"; return kshana_arr_i_new(); }')
        e('    }')
        e('    return kshana_tlsrecvb(h, max);')
        e('}')
        e('static int kshana_tlsclose(long long h) {')
        e('    kshana_tls_slot *s = kshana_tls_at(h);')
        e('    if (!s) return 0;')
        e('    if (s->ssl) {')
        e('        if (ks_SSL_shutdown) ks_SSL_shutdown(s->ssl);')
        e('        ks_SSL_free(s->ssl);')
        e('    }')
        e('    if (s->fd >= 0) kshana_tcpclose(s->fd);')
        e('    if (s->ctx) ks_SSL_CTX_free(s->ctx);')
        e('    s->ssl = NULL; s->ctx = NULL; s->fd = -1; s->used = 0;')
        e('    kshana_rt_tls_err = "";')
        e('    return 1;')
        e('}')
        e('typedef int (*kshana_sql_open_fn)(const char *, void **);')
        e('typedef int (*kshana_sql_close_fn)(void *);')
        e('typedef int (*kshana_sql_exec_fn)(void *, const char *, void *, void *, char **);')
        e('typedef int (*kshana_sql_prepare_fn)(void *, const char *, int, void **, const char **);')
        e('typedef int (*kshana_sql_step_fn)(void *);')
        e('typedef int (*kshana_sql_cols_fn)(void *);')
        e('typedef const unsigned char *(*kshana_sql_text_fn)(void *, int);')
        e('typedef int (*kshana_sql_finalize_fn)(void *);')
        e('typedef const char *(*kshana_sql_errmsg_fn)(void *);')
        e('typedef void (*kshana_sql_free_fn)(void *);')
        e('typedef int (*kshana_sql_bind_fn)(void *, int, const char *, int, void *);')
        e('typedef int (*kshana_sql_bcount_fn)(void *);')
        e('static void *kshana_sql_lib = NULL;')
        e('static int kshana_sql_tried = 0;')
        e('static kshana_sql_open_fn ks_sqlite3_open = NULL;')
        e('static kshana_sql_close_fn ks_sqlite3_close = NULL;')
        e('static kshana_sql_exec_fn ks_sqlite3_exec = NULL;')
        e('static kshana_sql_prepare_fn ks_sqlite3_prepare_v2 = NULL;')
        e('static kshana_sql_step_fn ks_sqlite3_step = NULL;')
        e('static kshana_sql_cols_fn ks_sqlite3_column_count = NULL;')
        e('static kshana_sql_text_fn ks_sqlite3_column_text = NULL;')
        e('static kshana_sql_finalize_fn ks_sqlite3_finalize = NULL;')
        e('static kshana_sql_errmsg_fn ks_sqlite3_errmsg = NULL;')
        e('static kshana_sql_free_fn ks_sqlite3_free = NULL;')
        e('static kshana_sql_bind_fn ks_sqlite3_bind_text = NULL;')
        e('static kshana_sql_bcount_fn ks_sqlite3_bind_parameter_count = NULL;')
        e('static void *kshana_sql_dbs[64];')
        e('static int kshana_sql_load(void) {')
        e('    if (kshana_sql_lib) return 1;')
        e('    if (kshana_sql_tried) return 0;')
        e('    kshana_sql_tried = 1;')
        e('#ifdef _WIN32')
        e('const char *names[4] = {"sqlite3.dll", "libsqlite3-0.dll", "libsqlite3.dll", "winsqlite3.dll"};', 1)
        e('#else')
        e('const char *names[4] = {"libsqlite3.so.0", "libsqlite3.so", "libsqlite3.dylib", "/usr/lib/libsqlite3.dylib"};', 1)
        e('#endif')
        e('    for (int k = 0; k < 4 && !kshana_sql_lib; k++)')
        e('        kshana_sql_lib = ks_dlopen(names[k]);')
        e('    if (!kshana_sql_lib) {')
        e('        kshana_rt_sql_err = "libsqlite3 not found (install SQLite runtime)";')
        e('        kshana_rt_file_err = kshana_rt_sql_err;')
        e('        return 0;')
        e('    }')
        e('    ks_sqlite3_open = (kshana_sql_open_fn)ks_dlsym(kshana_sql_lib, "sqlite3_open");')
        e('    ks_sqlite3_close = (kshana_sql_close_fn)ks_dlsym(kshana_sql_lib, "sqlite3_close");')
        e('    ks_sqlite3_exec = (kshana_sql_exec_fn)ks_dlsym(kshana_sql_lib, "sqlite3_exec");')
        e('    ks_sqlite3_prepare_v2 = (kshana_sql_prepare_fn)ks_dlsym(kshana_sql_lib, "sqlite3_prepare_v2");')
        e('    ks_sqlite3_step = (kshana_sql_step_fn)ks_dlsym(kshana_sql_lib, "sqlite3_step");')
        e('    ks_sqlite3_column_count = (kshana_sql_cols_fn)ks_dlsym(kshana_sql_lib, "sqlite3_column_count");')
        e('    ks_sqlite3_column_text = (kshana_sql_text_fn)ks_dlsym(kshana_sql_lib, "sqlite3_column_text");')
        e('    ks_sqlite3_finalize = (kshana_sql_finalize_fn)ks_dlsym(kshana_sql_lib, "sqlite3_finalize");')
        e('    ks_sqlite3_errmsg = (kshana_sql_errmsg_fn)ks_dlsym(kshana_sql_lib, "sqlite3_errmsg");')
        e('    ks_sqlite3_free = (kshana_sql_free_fn)ks_dlsym(kshana_sql_lib, "sqlite3_free");')
        e('    ks_sqlite3_bind_text = (kshana_sql_bind_fn)ks_dlsym(kshana_sql_lib, "sqlite3_bind_text");')
        e('    ks_sqlite3_bind_parameter_count = (kshana_sql_bcount_fn)ks_dlsym(kshana_sql_lib, "sqlite3_bind_parameter_count");')
        e('    if (!ks_sqlite3_open || !ks_sqlite3_exec || !ks_sqlite3_prepare_v2) {')
        e('        kshana_rt_sql_err = "libsqlite3 symbols missing";')
        e('        kshana_rt_file_err = kshana_rt_sql_err;')
        e('        return 0;')
        e('    }')
        e('    return 1;')
        e('}')
        e('static void kshana_sql_seterr(void *db) {')
        e('    const char *m = db && ks_sqlite3_errmsg ? ks_sqlite3_errmsg(db) : "sqlite error";')
        e('    if (!m) m = "sqlite error";')
        e('    kshana_rt_sql_err = kshana_strdup_n(m, strlen(m));')
        e('    kshana_rt_file_err = kshana_rt_sql_err;')
        e('}')
        e('static long long kshana_sqlopen(const char *path) {')
        e('    if (kshana_hush_flag) { kshana_rt_sql_err = "hush: database not opened"; return -1; }')
        e('    if (!kshana_sql_load()) return -1;')
        e('    void *db = NULL;')
        e('    int rc = ks_sqlite3_open(path, &db);')
        e('    if (rc != 0 || !db) {')
        e('        kshana_sql_seterr(db);')
        e('        if (db && ks_sqlite3_close) ks_sqlite3_close(db);')
        e('        return -1;')
        e('    }')
        e('    for (long long k = 0; k < 64; k++) {')
        e('        if (!kshana_sql_dbs[k]) {')
        e('            kshana_sql_dbs[k] = db;')
        e('            kshana_rt_sql_err = "";')
        e('            return k;')
        e('        }')
        e('    }')
        e('    ks_sqlite3_close(db);')
        e('    kshana_rt_sql_err = "too many open databases (64)";')
        e('    return -1;')
        e('}')
        e('static void *kshana_sql_at(long long h) {')
        e('    if (h < 0 || h >= 64) return NULL;')
        e('    return kshana_sql_dbs[h];')
        e('}')
        e('static int kshana_sqlexec(long long h, const char *sql) {')
        e('    if (kshana_hush_flag) return 1;')
        e('    void *db = kshana_sql_at(h);')
        e('    if (!db) { kshana_rt_sql_err = "invalid database handle"; return 0; }')
        e('    char *emsg = NULL;')
        e('    int rc = ks_sqlite3_exec(db, sql, NULL, NULL, &emsg);')
        e('    if (rc != 0) {')
        e('        if (emsg) {')
        e('            kshana_rt_sql_err = kshana_strdup_n(emsg, strlen(emsg));')
        e('            kshana_rt_file_err = kshana_rt_sql_err;')
        e('            if (ks_sqlite3_free) ks_sqlite3_free(emsg);')
        e('        } else kshana_sql_seterr(db);')
        e('        return 0;')
        e('    }')
        e('    kshana_rt_sql_err = "";')
        e('    return 1;')
        e('}')
        e('static kshana_arr_s *kshana_sqlquery(long long h, const char *sql) {')
        e('    kshana_arr_s *rows = kshana_arr_s_new();')
        e('    void *db = kshana_sql_at(h);')
        e('    if (!db) { kshana_rt_sql_err = "invalid database handle"; return rows; }')
        e('    void *stmt = NULL;')
        e('    int rc = ks_sqlite3_prepare_v2(db, sql, -1, &stmt, NULL);')
        e('    if (rc != 0 || !stmt) {')
        e('        kshana_sql_seterr(db);')
        e('        if (stmt) ks_sqlite3_finalize(stmt);')
        e('        return rows;')
        e('    }')
        e('    while ((rc = ks_sqlite3_step(stmt)) == 100) {')
        e('        int cols = ks_sqlite3_column_count(stmt);')
        e('        kshana_sb b = {0, 0, 0};')
        e('        for (int c = 0; c < cols; c++) {')
        e('            if (c) kshana_sb_putc(&b, 9);')
        e('            const unsigned char *t = ks_sqlite3_column_text(stmt, c);')
        e('            if (t) kshana_sb_puts(&b, (const char *)t);')
        e('        }')
        e('        kshana_push_s(rows, kshana_sb_done(&b));')
        e('    }')
        e('    ks_sqlite3_finalize(stmt);')
        e('    if (rc != 101) {')
        e('        kshana_sql_seterr(db);')
        e('        return kshana_arr_s_new();')
        e('    }')
        e('    kshana_rt_sql_err = "";')
        e('    return rows;')
        e('}')
        e('/* Parameter binding: ? placeholders bound as TEXT via sqlite3_bind_text')
        e('   (values never spliced into SQL -- injection-safe by construction). */')
        e('static void *kshana_sql_prepare_p(void *db, const char *sql, kshana_arr_s *params) {')
        e('    if (!ks_sqlite3_bind_text || !ks_sqlite3_bind_parameter_count) {')
        e('        kshana_rt_sql_err = "libsqlite3 bind symbols missing"; return NULL;')
        e('    }')
        e('    void *stmt = NULL;')
        e('    int rc = ks_sqlite3_prepare_v2(db, sql, -1, &stmt, NULL);')
        e('    if (rc != 0 || !stmt) { kshana_sql_seterr(db); if (stmt) ks_sqlite3_finalize(stmt); return NULL; }')
        e('    long long want = ks_sqlite3_bind_parameter_count(stmt);')
        e('    long long have = params ? params->len : 0;')
        e('    if (want != have) {')
        e('        kshana_rt_sql_err = "sql params count mismatch (? placeholders vs params array)";')
        e('        kshana_rt_file_err = kshana_rt_sql_err;')
        e('        ks_sqlite3_finalize(stmt); return NULL;')
        e('    }')
        e('    for (long long k = 0; k < have; k++) {')
        e('        const char *v = params->data[k] ? params->data[k] : "";')
        e('        rc = ks_sqlite3_bind_text(stmt, (int)(k + 1), v, -1, (void *)-1);')
        e('        if (rc != 0) { kshana_sql_seterr(db); ks_sqlite3_finalize(stmt); return NULL; }')
        e('    }')
        e('    return stmt;')
        e('}')
        e('static int kshana_sqlexecp(long long h, const char *sql, kshana_arr_s *params) {')
        e('    if (kshana_hush_flag) return 1;')
        e('    void *db = kshana_sql_at(h);')
        e('    if (!db) { kshana_rt_sql_err = "invalid database handle"; return 0; }')
        e('    void *stmt = kshana_sql_prepare_p(db, sql, params);')
        e('    if (!stmt) return 0;')
        e('    int rc;')
        e('    while ((rc = ks_sqlite3_step(stmt)) == 100) { }')
        e('    ks_sqlite3_finalize(stmt);')
        e('    if (rc != 101) { kshana_sql_seterr(db); return 0; }')
        e('    kshana_rt_sql_err = "";')
        e('    return 1;')
        e('}')
        e('static kshana_arr_s *kshana_sqlqueryp(long long h, const char *sql, kshana_arr_s *params) {')
        e('    kshana_arr_s *rows = kshana_arr_s_new();')
        e('    void *db = kshana_sql_at(h);')
        e('    if (!db) { kshana_rt_sql_err = "invalid database handle"; return rows; }')
        e('    void *stmt = kshana_sql_prepare_p(db, sql, params);')
        e('    if (!stmt) return rows;')
        e('    int rc;')
        e('    while ((rc = ks_sqlite3_step(stmt)) == 100) {')
        e('        int cols = ks_sqlite3_column_count(stmt);')
        e('        kshana_sb b = {0, 0, 0};')
        e('        for (int c = 0; c < cols; c++) {')
        e('            if (c) kshana_sb_putc(&b, 9);')
        e('            const unsigned char *t = ks_sqlite3_column_text(stmt, c);')
        e('            if (t) kshana_sb_puts(&b, (const char *)t);')
        e('        }')
        e('        kshana_push_s(rows, kshana_sb_done(&b));')
        e('    }')
        e('    ks_sqlite3_finalize(stmt);')
        e('    if (rc != 101) { kshana_sql_seterr(db); return kshana_arr_s_new(); }')
        e('    kshana_rt_sql_err = "";')
        e('    return rows;')
        e('}')
        e('static int kshana_sqlclose(long long h) {')
        e('    void *db = kshana_sql_at(h);')
        e('    if (!db) return 0;')
        e('    kshana_sql_dbs[h] = NULL;')
        e('    if (ks_sqlite3_close) ks_sqlite3_close(db);')
        e('    kshana_rt_sql_err = "";')
        e('    return 1;')
        e('}')
        e('/* ---- v6.9: string builder append, overflow checks, sorted/sortcmp,')
        e('   JSON parsed handle, stdin capture for HTTP bodies ---- */')
        e('/* Capacity-doubling append for owned string vars (codegen only emits')
        e('   this when the variable provably does not alias). Buffers are malloc\'d')
        e('   and tracked in a table; growth frees the old buffer. */')
        e('/* strb table defined with the owned-buffer registry (v8.3) */')
        e('static const char *kshana_str_append(const char *a, const char *b) {')
        e('    kshana_slen_invalidate(a);')
        e('    size_t bl = strlen(b);')
        e('    pthread_mutex_lock(&kshana_strb_mu);')
        e('    int slot = kshana_strb_find(a);')
        e('    if (slot >= 0) {')
        e('        kshana_strb *s = &kshana_strb_table[slot];')
        e('        if (s->len + bl + 1 > s->cap) {')
        e('            size_t ncap = s->cap ? s->cap : 64;')
        e('            while (ncap < s->len + bl + 1) ncap *= 2;')
        e('            char *nb = (char *)malloc(ncap);')
        e('            if (!nb) { pthread_mutex_unlock(&kshana_strb_mu); kshana_oom(); }')
        e('            memcpy(nb, s->buf, s->len + 1);')
        e('            kshana_owned_register(s->buf, nb, ncap);')
        e('            free(s->buf);')
        e('            size_t len = s->len;')
        e('            s->buf = kshana_strb_tomb; s->len = 0; s->cap = 0;')
        e('            kshana_strb_live--; kshana_strb_tombs++;')
        e('            kshana_strb_insert(nb, len, ncap);')
        e('            slot = kshana_strb_find(nb);')
        e('            s = slot >= 0 ? &kshana_strb_table[slot] : NULL;')
        e('            if (!s) {')
        e('                memcpy(nb + len, b, bl + 1);')
        e('                pthread_mutex_unlock(&kshana_strb_mu);')
        e('                return nb;')
        e('            }')
        e('        }')
        e('        memcpy(s->buf + s->len, b, bl + 1);')
        e('        s->len += bl;')
        e('        const char *r = s->buf;')
        e('        pthread_mutex_unlock(&kshana_strb_mu);')
        e('        return r;')
        e('    }')
        e('    size_t al = strlen(a);')
        e('    size_t cap = 64;')
        e('    while (cap < al + bl + 1) cap *= 2;')
        e('    char *buf = (char *)malloc(cap);')
        e('    if (!buf) { pthread_mutex_unlock(&kshana_strb_mu); kshana_oom(); }')
        e('    memcpy(buf, a, al);')
        e('    memcpy(buf + al, b, bl + 1);')
        e('    kshana_owned_register(NULL, buf, cap);')
        e('    kshana_strb_insert(buf, al + bl, cap);')
        e('    pthread_mutex_unlock(&kshana_strb_mu);')
        e('    return buf;')
        e('}')
        e('/* v8.51: seal a builder buffer on return: drop its table entry so')
        e('   the caller treats it as foreign and copies on first append --')
        e('   the returned string can never be mutated through an alias, and')
        e('   the table slot is freed for the next accumulator. */')
        e('static void kshana_str_seal(const char *a) {')
        e('    if (!a) return;')
        e('    pthread_mutex_lock(&kshana_strb_mu);')
        e('    kshana_strb_remove(a);')
        e('    pthread_mutex_unlock(&kshana_strb_mu);')
        e('}')
        e('static long long kshana_add_chk(long long a, long long b, int line) {')
        e('    long long r;')
        e('#if defined(__GNUC__) || defined(__clang__)')
        e('    if (__builtin_add_overflow(a, b, &r)) kshana_rt_error("R113", "integer overflow", line);')
        e('#else')
        e('    r = a + b;')
        e('#endif')
        e('    return r;')
        e('}')
        e('static long long kshana_sub_chk(long long a, long long b, int line) {')
        e('    long long r;')
        e('#if defined(__GNUC__) || defined(__clang__)')
        e('    if (__builtin_sub_overflow(a, b, &r)) kshana_rt_error("R113", "integer overflow", line);')
        e('#else')
        e('    r = a - b;')
        e('#endif')
        e('    return r;')
        e('}')
        e('static long long kshana_mul_chk(long long a, long long b, int line) {')
        e('    long long r;')
        e('#if defined(__GNUC__) || defined(__clang__)')
        e('    if (__builtin_mul_overflow(a, b, &r)) kshana_rt_error("R113", "integer overflow", line);')
        e('#else')
        e('    r = a * b;')
        e('#endif')
        e('    return r;')
        e('}')
        e('static kshana_arr_i *kshana_sorted_i(kshana_arr_i *a) {')
        e('    kshana_arr_i *r = kshana_arr_i_new();')
        e('    if (a) for (long long k = 0; k < a->len; k++) kshana_push_i(r, a->data[k]);')
        e('    kshana_sort_i(r);')
        e('    return r;')
        e('}')
        e('static kshana_arr_f *kshana_sorted_f(kshana_arr_f *a) {')
        e('    kshana_arr_f *r = kshana_arr_f_new();')
        e('    if (a) for (long long k = 0; k < a->len; k++) kshana_push_f(r, a->data[k]);')
        e('    kshana_sort_f(r);')
        e('    return r;')
        e('}')
        e('static kshana_arr_s *kshana_sorted_s(kshana_arr_s *a) {')
        e('    kshana_arr_s *r = kshana_arr_s_new();')
        e('    if (a) for (long long k = 0; k < a->len; k++) kshana_push_s(r, a->data[k]);')
        e('    kshana_sort_s(r);')
        e('    return r;')
        e('}')
        e('static kshana_arr_b *kshana_sorted_b(kshana_arr_b *a) {')
        e('    kshana_arr_b *r = kshana_arr_b_new();')
        e('    if (a) for (long long k = 0; k < a->len; k++) kshana_push_b(r, a->data[k]);')
        e('    kshana_sort_b(r);')
        e('    return r;')
        e('}')
        e('typedef long long (*kshana_cmp_i_fn)(long long, long long);')
        e('typedef long long (*kshana_cmp_s_fn)(const char *, const char *);')
        e('typedef long long (*kshana_cmp_f_fn)(double, double);')
        e('/* Stable merge sort O(n log n) comparator calls (v7; was insertion). */')
        e('static void kshana_msort_i(long long *d, long long *tmp, long long lo, long long hi, kshana_cmp_i_fn cmp) {')
        e('    if (hi - lo < 2) return;')
        e('    long long mid = lo + (hi - lo) / 2;')
        e('    kshana_msort_i(d, tmp, lo, mid, cmp);')
        e('    kshana_msort_i(d, tmp, mid, hi, cmp);')
        e('    long long a = lo, b = mid, k = lo;')
        e('    while (a < mid && b < hi) tmp[k++] = cmp(d[a], d[b]) <= 0 ? d[a++] : d[b++];')
        e('    while (a < mid) tmp[k++] = d[a++];')
        e('    while (b < hi) tmp[k++] = d[b++];')
        e('    for (long long j = lo; j < hi; j++) d[j] = tmp[j];')
        e('}')
        e('static kshana_arr_i *kshana_sortcmp_i(kshana_arr_i *a, kshana_cmp_i_fn cmp) {')
        e('    if (!a || a->len < 2) return a;')
        e('    long long *tmp = (long long *)malloc(sizeof(long long) * (size_t)a->len);')
        e('    if (!tmp) return a;')
        e('    kshana_msort_i(a->data, tmp, 0, a->len, cmp);')
        e('    free(tmp);')
        e('    return a;')
        e('}')
        e('/* Stable merge sort O(n log n) comparator calls (v7; was insertion). */')
        e('static void kshana_msort_s(const char * *d, const char * *tmp, long long lo, long long hi, kshana_cmp_s_fn cmp) {')
        e('    if (hi - lo < 2) return;')
        e('    long long mid = lo + (hi - lo) / 2;')
        e('    kshana_msort_s(d, tmp, lo, mid, cmp);')
        e('    kshana_msort_s(d, tmp, mid, hi, cmp);')
        e('    long long a = lo, b = mid, k = lo;')
        e('    while (a < mid && b < hi) tmp[k++] = cmp(d[a], d[b]) <= 0 ? d[a++] : d[b++];')
        e('    while (a < mid) tmp[k++] = d[a++];')
        e('    while (b < hi) tmp[k++] = d[b++];')
        e('    for (long long j = lo; j < hi; j++) d[j] = tmp[j];')
        e('}')
        e('static kshana_arr_s *kshana_sortcmp_s(kshana_arr_s *a, kshana_cmp_s_fn cmp) {')
        e('    if (!a || a->len < 2) return a;')
        e('    const char * *tmp = (const char * *)malloc(sizeof(const char *) * (size_t)a->len);')
        e('    if (!tmp) return a;')
        e('    kshana_msort_s(a->data, tmp, 0, a->len, cmp);')
        e('    free(tmp);')
        e('    return a;')
        e('}')
        e('/* Stable merge sort O(n log n) comparator calls (v7; was insertion). */')
        e('static void kshana_msort_f(double *d, double *tmp, long long lo, long long hi, kshana_cmp_f_fn cmp) {')
        e('    if (hi - lo < 2) return;')
        e('    long long mid = lo + (hi - lo) / 2;')
        e('    kshana_msort_f(d, tmp, lo, mid, cmp);')
        e('    kshana_msort_f(d, tmp, mid, hi, cmp);')
        e('    long long a = lo, b = mid, k = lo;')
        e('    while (a < mid && b < hi) tmp[k++] = cmp(d[a], d[b]) <= 0 ? d[a++] : d[b++];')
        e('    while (a < mid) tmp[k++] = d[a++];')
        e('    while (b < hi) tmp[k++] = d[b++];')
        e('    for (long long j = lo; j < hi; j++) d[j] = tmp[j];')
        e('}')
        e('static kshana_arr_f *kshana_sortcmp_f(kshana_arr_f *a, kshana_cmp_f_fn cmp) {')
        e('    if (!a || a->len < 2) return a;')
        e('    double *tmp = (double *)malloc(sizeof(double) * (size_t)a->len);')
        e('    if (!tmp) return a;')
        e('    kshana_msort_f(a->data, tmp, 0, a->len, cmp);')
        e('    free(tmp);')
        e('    return a;')
        e('}')
        e('/* JSON parsed handle: validate once, look up many times. */')
        e('static const char *kshana_jdocs[256];')
        e('static long long kshana_jparse(const char *json) {')
        e('    if (!kshana_js(json)) { kshana_rt_file_err = "invalid json"; return -1; }')
        e('    for (int k = 0; k < 256; k++) {')
        e('        if (!kshana_jdocs[k]) {')
        e('            kshana_jdocs[k] = kshana_strdup_n(json, strlen(json));')
        e('            kshana_rt_file_err = "";')
        e('            return k;')
        e('        }')
        e('    }')
        e('    kshana_rt_file_err = "too many json handles";')
        e('    return -1;')
        e('}')
        e('static const char *kshana_jgeth(long long h, const char *key) {')
        e('    if (h < 0 || h >= 256 || !kshana_jdocs[h]) {')
        e('        kshana_rt_file_err = "invalid json handle";')
        e('        return "";')
        e('    }')
        e('    return kshana_jget(kshana_jdocs[h], key);')
        e('}')
        e('static int kshana_jfree(long long h) {')
        e('    if (h < 0 || h >= 256 || !kshana_jdocs[h]) return 0;')
        e('    kshana_jdocs[h] = NULL;')
        e('    return 1;')
        e('}')
        e('/* Run cmd feeding body on stdin (HTTP bodies must not ride argv). */')
        e('static const char *kshana_capture_stdin(const char *cmd, const char *body, long long *code) {')
        e('#if defined(_WIN32) || defined(__wasi__)')
        e('    (void)body;')
        e('    return kshana_capture(cmd, code);')
        e('#else')
        e('    int inpipe[2]; int outpipe[2];')
        e('    if (pipe(inpipe) != 0 || pipe(outpipe) != 0) {')
        e('        kshana_rt_file_err = "cannot start process"; *code = -1; return "";')
        e('    }')
        e('    pid_t pid = fork();')
        e('    if (pid == 0) {')
        e('        dup2(inpipe[0], 0);')
        e('        dup2(outpipe[1], 1);')
        e('        close(inpipe[0]); close(inpipe[1]);')
        e('        close(outpipe[0]); close(outpipe[1]);')
        e('        execl("/bin/sh", "sh", "-c", cmd, (char *)NULL);')
        e('        _exit(127);')
        e('    }')
        e('    close(inpipe[0]); close(outpipe[1]);')
        e('    size_t bl = strlen(body); size_t sent = 0;')
        e('    kshana_sb b = {0, 0, 0};')
        e('    int infd = inpipe[1]; int outfd = outpipe[0];')
        e('    while (infd >= 0 || outfd >= 0) {')
        e('        struct pollfd pf[2];')
        e('        pf[0].fd = infd; pf[0].events = POLLOUT; pf[0].revents = 0;')
        e('        pf[1].fd = outfd; pf[1].events = POLLIN; pf[1].revents = 0;')
        e('        if (poll(pf, 2, 30000) < 0) break;')
        e('        if (infd >= 0 && (pf[0].revents & (POLLOUT | POLLERR | POLLHUP))) {')
        e('            ssize_t w = write(infd, body + sent, bl - sent > 8192 ? 8192 : bl - sent);')
        e('            if (w > 0) sent += (size_t)w;')
        e('            if (w <= 0 || sent >= bl) { close(infd); infd = -1; }')
        e('        }')
        e('        if (outfd >= 0 && (pf[1].revents & (POLLIN | POLLERR | POLLHUP))) {')
        e('            char tmp[8192];')
        e('            ssize_t got = read(outfd, tmp, sizeof(tmp));')
        e('            if (got > 0) kshana_sb_putn(&b, tmp, (size_t)got);')
        e('            else { close(outfd); outfd = -1; }')
        e('        }')
        e('    }')
        e('    if (infd >= 0) close(infd);')
        e('    if (outfd >= 0) close(outfd);')
        e('    int status = 0;')
        e('    waitpid(pid, &status, 0);')
        e('    if (WIFEXITED(status)) *code = WEXITSTATUS(status);')
        e('    else if (WIFSIGNALED(status)) *code = 128 + WTERMSIG(status);')
        e('    else *code = -1;')
        e('    return kshana_sb_done(&b);')
        e('#endif')
        e('}')
        e('static void kshana_rt_end(void) { }')
        e()
        e('/* kshana:runtime-end */')

    def generate(self) -> str:
        self.emit("/* Generated by Kshana compiler v" + VERSION + " - do not edit */")
        self.emit('#ifndef _WIN32')
        self.emit('#define _POSIX_C_SOURCE 200809L')
        self.emit('#define _XOPEN_SOURCE 700')
        self.emit('#define _DEFAULT_SOURCE 1')
        self.emit('#endif')
        self.emit('#ifdef __APPLE__')
        self.emit('#define _DARWIN_C_SOURCE 1')
        self.emit('#endif')
        if self.fast:
            self.emit("#define KS_NOINLINE")
        else:
            self.emit("#if defined(__GNUC__) || defined(__clang__)")
            self.emit("#define KS_NOINLINE __attribute__((noinline))")
            self.emit("#else")
            self.emit("#define KS_NOINLINE")
            self.emit("#endif")
        self.emit("#include <stdio.h>")
        self.emit("#include <stdint.h>")
        self.emit("#include <stdlib.h>")
        self.emit("#include <string.h>")
        self.emit("#include <math.h>")
        self.emit("#include <stdarg.h>")
        self.emit('#include <unistd.h>')
        self.emit('#if !defined(_WIN32) && !defined(__wasi__)')
        self.emit('#include <sys/wait.h>')
        self.emit('#endif')
        self.emit('#include <time.h>')
        self.emit('#if !defined(_WIN32) && !defined(__wasi__)')
        self.emit('#include <regex.h>')
        self.emit('#endif')
        self.emit('#include <dirent.h>')
        self.emit("#include <sys/stat.h>")
        self.emit("#include <errno.h>")
        self.emit("#include <limits.h>")
        self.emit("#ifndef __wasi__")
        self.emit("#include <setjmp.h>")
        self.emit("#endif")
        self.emit("#include <pthread.h>")
        self.emit("#include <signal.h>")
        self.emit("#if !defined(_WIN32)")
        self.emit("#include <fcntl.h>")
        self.emit("#endif")
        self.emit("#if defined(__linux__) || defined(__ANDROID__)")
        self.emit("#include <sys/syscall.h>")
        self.emit("#endif")
        self.emit("#if defined(__APPLE__) || defined(__FreeBSD__) || defined(__OpenBSD__) || defined(__NetBSD__)")
        self.emit("#include <sys/random.h>")
        self.emit("#endif")
        self.emit("/* WASI (v7.8): browser/playground build. No subprocesses, sockets,")
        self.emit("   signals or dlopen in WASI preview1; those builtins degrade to")
        self.emit("   error-as-value. setjmp/longjmp has no zig-musl runtime, so")
        self.emit("   try/catch cannot catch here: thr() exits with a structured")
        self.emit("   R110 instead (the compiler itself does not use try). Regex")
        self.emit("   uses the own NFA engine. check/fmt/emit-c/lsp work fully. */")
        self.emit("#ifdef __wasi__")
        self.emit("typedef int jmp_buf[1];")
        self.emit("#define setjmp(b) 0")
        self.emit("static void kshana_wasi_longjmp(jmp_buf b, int v) { (void)b; (void)v; fprintf(stderr, \"{\\\"ok\\\":false,\\\"error\\\":{\\\"code\\\":\\\"R110\\\",\\\"message\\\":\\\"try/catch unavailable on WASI build\\\"}}\\n\"); exit(1); }")
        self.emit("#define longjmp(b, v) kshana_wasi_longjmp(b, v)")
        self.emit("#define WIFEXITED(s) 1")
        self.emit("#define WEXITSTATUS(s) (s)")
        self.emit("#define WTERMSIG(s) 0")
        self.emit("#define WIFSIGNALED(s) 0")
        self.emit("static FILE *popen(const char *cmd, const char *mode) { (void)cmd; (void)mode; return NULL; }")
        self.emit("static int pclose(FILE *f) { (void)f; return -1; }")
        self.emit("int system(const char *cmd) { (void)cmd; return -1; }")
        self.emit("#endif")
        self.emit('#ifdef _WIN32')
        self.emit('#ifndef WIN32_LEAN_AND_MEAN')
        self.emit('#define WIN32_LEAN_AND_MEAN')
        self.emit('#endif')
        self.emit('#include <winsock2.h>')
        self.emit('#include <ws2tcpip.h>')
        self.emit('#include <windows.h>')
        self.emit('#pragma comment(lib, "ws2_32.lib")')
        self.emit('#elif !defined(__wasi__)')
        self.emit('#include <sys/socket.h>')
        self.emit('#include <netinet/in.h>')
        self.emit('#include <arpa/inet.h>')
        self.emit('#include <netdb.h>')
        self.emit('#include <poll.h>')
        self.emit('#include <dlfcn.h>')
        self.emit('#endif')
        self.emit()
        self.emit("static void kshana_rt_begin(void) { }")
        self.emit("static void *kshana_alloc(size_t n);")
        self.emit("static void *kshana_alloc_raw(size_t n);")
        self.emit("static void *kshana_realloc(void *old, size_t n);")
        # hush (v6.6): dry-run mode. printf is routed through a wrapper
        # so print arguments still evaluate but produce no output; the
        # REPL replays the session under hush(true) (see run_repl).
        self.emit("static int kshana_hush_flag = 0;")
        self.emit("static int kshana_sethush(long long on) { int prev = kshana_hush_flag; kshana_hush_flag = on ? 1 : 0; return prev; }")
        self.emit("static int kshana_printf(const char *fmt, ...) {")
        self.emit("if (kshana_hush_flag) return 0;", 1)
        self.emit("va_list ap; va_start(ap, fmt);", 1)
        self.emit("int r = vprintf(fmt, ap); va_end(ap); return r;", 1)
        self.emit("}")
        self.emit("#define printf kshana_printf")
        self.emit("static const char *kshana_concat(const char *a, const char *b) {")
        self.emit("size_t la = strlen(a), lb = strlen(b);", 1)
        self.emit("char *r = (char *)kshana_alloc_raw(la + lb + 1);", 1)
        self.emit("memcpy(r, a, la); memcpy(r + la, b, lb + 1);", 1)
        self.emit("return r;", 1)
        self.emit("}")
        self.emit()
        self._emit_runtime()
        self.comp_types = self.collect_types()
        forwards = [t for t in self.comp_types if t not in ARRAY_TYPES]
        for t in forwards:
            if self.an.is_result(t):
                self.emit(f"typedef struct ks_res_{self.arr_code(t)} "
                          f"ks_res_{self.arr_code(t)};")
            else:
                kind = "map" if self.an.is_map(t) else "arr"
                self.emit(f"typedef struct kshana_{kind}_{self.arr_code(t)} "
                          f"kshana_{kind}_{self.arr_code(t)};")
        for iname in self.an.ifaces:
            self.emit(f"typedef struct ks_iface_{iname} "
                      f"{{ int tag; void *data; }} ks_iface_{iname};")
            self.emit(f"static void kshana_print_iface_{iname}"
                      f"(ks_iface_{iname} v);")
            self.emit(f"static int kshana_eq_iface_{iname}"
                      f"(ks_iface_{iname} a, ks_iface_{iname} b);")
        if forwards or self.an.ifaces:
            self.emit()
        self._emit_structs()
        self._emit_composites()
        # Globals (top-level variables)
        for name, t in self.an.global_types.items():
            self.emit(f"static {self.c_type(t)} ku_{name} = {self.c_default(t)};")
        if self.an.global_types:
            self.emit()
        # Prototypes (enables recursion / mutual recursion)
        for fn in self.an.functions.values():
            params = ", ".join(f"{self.c_type(t)} ku_{p}"
                               for (p, _), t in zip(fn.params, fn.param_types)) or "void"
            self.emit(f"static {self.c_type(fn.return_type)} "
                      f"kf_{fn.name.replace('.', '_')}({params});")
        if self.an.functions:
            self.emit()
        self._emit_iface_dispatch()
        # Function table for always-on stack traces (frame-pointer walk
        # maps return addresses to the nearest user function start).
        self.emit("int main(int argc, char **argv);")
        self.emit("static void kshana_user_begin(void);")
        entries = ['{(const void *)kshana_rt_begin, "", 0}',
                   '{(const void *)kshana_rt_end, "", 0}',
                   '{(const void *)kshana_user_begin, "", 0}']
        for fn in self.an.functions.values():
            entries.append(f'{{(const void *)kf_{fn.name.replace(".", "_")}, '
                           f'"{fn.name}", {fn.line}}}')
        entries.append('{(const void *)main, "main", 1}')
        self.emit("static const kshana_fn_ent kshana_fn_table_data[] = {"
                  + ", ".join(entries) + "};")
        self.emit()
        self._emit_helpers()
        self.emit("static void kshana_user_begin(void) { }")
        self.emit()
        for stmt in self.program.body:
            if isinstance(stmt, FuncDef):
                self.gen_function(stmt)
        self.gen_main()
        return "\n".join(self.lines) + "\n"

    def _struct_order(self):
        order, seen = [], set()
        def visit(name):
            if name in seen:
                return
            seen.add(name)
            for _, ftype in self.an.struct_fields[name]:
                if ftype in self.an.structs:
                    visit(ftype)
            order.append(name)
        for name in self.an.structs:
            visit(name)
        return order

    def _emit_structs(self):
        for name in self._struct_order():
            fields = " ".join(f"{self.c_type(ft)} f_{fn};"
                              for fn, ft in self.an.struct_fields[name])
            self.emit(f"typedef struct ks_{name} {{ {fields} }} ks_{name};")
        if self.an.structs:
            self.emit()
        # Prototypes: struct print/eq may reference array/map helpers
        # that are defined below (aPoint/aai/mi fields).
        for name in self._struct_order():
            self.emit(f"static void kshana_print_{name}(ks_{name} v);")
            self.emit(f"static int kshana_eq_{name}(ks_{name} a, ks_{name} b);")
        for t in self.comp_types:
            if t in ARRAY_TYPES:
                continue
            self.emit(f"static void {self.print_fn(t)}({self.c_type(t)} v);")
            self.emit(f"static int {self.eq_fn(t)}"
                      f"({self.c_type(t)} a, {self.c_type(t)} b);")
        if self.an.structs:
            self.emit()
        for name in self._struct_order():
            self.emit(f"static void kshana_print_{name}(ks_{name} v) {{")
            self.emit(f'printf("{name}{{");', 1)
            for i, (fname, ftype) in enumerate(self.an.struct_fields[name]):
                sep = ", " if i else ""
                self.emit(f'printf("{sep}{fname}=");', 1)
                self._emit_print_value(ftype, f"v.f_{fname}", 1)
            self.emit('printf("}");', 1)
            self.emit("}")
            conds = []
            for fname, ftype in self.an.struct_fields[name]:
                conds.append(self.eq_expr(ftype, f"a.f_{fname}",
                                          f"b.f_{fname}"))
            self.emit(f"static int kshana_eq_{name}(ks_{name} a, ks_{name} b) {{")
            self.emit(f"return {' && '.join(conds)};", 1)
            self.emit("}")
        # Array-of-struct runtime (aName), same shape as primitive arrays.
        for name in self._struct_order():
            arr, ct = f"kshana_arr_{name}", f"ks_{name}"
            self.emit(f"typedef struct {arr} {{ long long len; long long cap; int owned;"
                      f" {ct} *data; }} {arr};")
            self.emit(f"static {arr} *kshana_arr_{name}_new(void) {{")
            self.emit(f"{arr} *a = ({arr} *)kshana_alloc(sizeof({arr}));", 1)
            self.emit("a->len = 0; a->cap = 0; a->data = NULL; return a;", 1)
            self.emit("}")
            self.emit(f"static {arr} *kshana_push_{name}({arr} *a, {ct} v) {{")
            self.emit(f"if (!a) a = kshana_arr_{name}_new();", 1)
            self.emit("if (a->len == a->cap) { a->cap = a->cap ? a->cap * 2 : 8;", 1)
            self.emit(f"a->data = ({ct} *)kshana_grow(a->data, &a->owned,"
                      f" sizeof({ct}), a->len, a->cap); }}", 2)
            self.emit("a->data[a->len++] = v; return a;", 1)
            self.emit("}")
            self.emit(f"static {arr} *kshana_arr_{name}_of(int n, ...) {{")
            self.emit(f"{arr} *a = kshana_arr_{name}_new();"
                      " va_list ap; va_start(ap, n);", 1)
            self.emit(f"for (int k = 0; k < n; k++)"
                      f" kshana_push_{name}(a, va_arg(ap, {ct}));", 1)
            self.emit("va_end(ap); return a;", 1)
            self.emit("}")
            self.emit(f"static {ct} kshana_get_{name}({arr} *a, long long idx, int line) {{")
            self.emit("long long len = a ? a->len : 0;", 1)
            self.emit("return a->data[kshana_norm(idx, len, line)];", 1)
            self.emit("}")
            self.emit(f"static void kshana_set_{name}({arr} *a, long long idx,"
                      f" {ct} v, int line) {{")
            self.emit("long long len = a ? a->len : 0;", 1)
            self.emit("a->data[kshana_norm(idx, len, line)] = v;", 1)
            self.emit("}")
            self.emit(f"static {ct} kshana_pop_{name}({arr} *a, int line) {{")
            self.emit("if (!a || a->len == 0) kshana_oob(-1, 0, line);", 1)
            self.emit("return a->data[--a->len];", 1)
            self.emit("}")
            self.emit(f"static {arr} *kshana_slice_{name}({arr} *a, long long lo,"
                      " int has_lo, long long hi, int has_hi) {")
            self.emit(f"{arr} *r = kshana_arr_{name}_new();"
                      " long long len = a ? a->len : 0;", 1)
            self.emit("long long x, y;"
                      " kshana_slice_bounds(len, lo, has_lo, hi, has_hi, &x, &y);", 1)
            self.emit(f"for (long long k = x; k < y; k++)"
                      f" kshana_push_{name}(r, a->data[k]);", 1)
            self.emit("return r;", 1)
            self.emit("}")
            self.emit(f"static {arr} *kshana_cat_{name}({arr} *a, {arr} *b) {{")
            self.emit(f"{arr} *r = kshana_arr_{name}_new();", 1)
            self.emit(f"if (a) for (long long k = 0; k < a->len; k++)"
                      f" kshana_push_{name}(r, a->data[k]);", 1)
            self.emit(f"if (b) for (long long k = 0; k < b->len; k++)"
                      f" kshana_push_{name}(r, b->data[k]);", 1)
            self.emit("return r;", 1)
            self.emit("}")
            self.emit(f"static int kshana_eq_arr_{name}({arr} *a, {arr} *b) {{")
            self.emit("long long la = a ? a->len : 0, lb = b ? b->len : 0;", 1)
            self.emit("if (la != lb) return 0;", 1)
            self.emit(f"for (long long k = 0; k < la; k++)"
                      f" if (!kshana_eq_{name}(a->data[k], b->data[k])) return 0;", 1)
            self.emit("return 1;", 1)
            self.emit("}")
            self.emit(f"static void kshana_rev_{name}({arr} *a) {{")
            self.emit("if (!a) return;", 1)
            self.emit(f"for (long long k = 0; k < a->len / 2; k++)"
                      f" {{ {ct} t = a->data[k];", 1)
            self.emit("a->data[k] = a->data[a->len - 1 - k];"
                      " a->data[a->len - 1 - k] = t; }", 2)
            self.emit("}")
            self.emit(f"static void kshana_print_arr_{name}({arr} *a) {{")
            self.emit('printf("[");', 1)
            self.emit("if (a) for (long long k = 0; k < a->len; k++) {", 1)
            self.emit('if (k) printf(", ");', 2)
            self.emit(f"kshana_print_{name}(a->data[k]);", 2)
            self.emit("}", 1)
            self.emit('printf("]");', 1)
            self.emit("}")
        if self.an.structs:
            self.emit()

    def _emit_composites(self):
        """Runtime for nested arrays (aai/aaPoint/ami...) and maps
        (mi/mai/mPoint...), one block per used type. Primitive arrays
        live in the fixed runtime; aStruct in _emit_structs."""
        todo = [t for t in self.comp_types
                if t not in ARRAY_TYPES
                and not (self.an.is_array(t)
                         and self.an.elem_of(t) in self.an.structs)]
        for t in todo:
            if self.an.is_result(t):
                self._emit_result(t)
            elif self.an.is_array(t):
                self._emit_nested_array(t)
            else:
                self._emit_map(t)
        if todo:
            self.emit()

    def _emit_result(self, t):
        code = self.arr_code(t)
        elem = self.an.elem_of(t)
        ect = self.c_type(elem)
        e = self.emit
        e(f"struct ks_res_{code} {{ int ok; {ect} val; const char *err; }};")
        e(f"static void kshana_print_res_{code}(ks_res_{code} *v) {{")
        e('if (!v) { printf("bad(\\"nil\\")"); return; }', 1)
        e('if (!v->ok) { printf("bad(\\"%s\\")", v->err); return; }', 1)
        e('printf("ok(");', 1)
        if elem == "string":
            e('printf("\\"%s\\"", v->val);', 1)
        else:
            self._emit_print_value(elem, "v->val", 1)
        e('printf(")");', 1)
        e("}")
        e(f"static int kshana_eq_res_{code}(ks_res_{code} *a, "
          f"ks_res_{code} *b) {{")
        e("if (!a || !b) return a == b;", 1)
        e("if (a->ok != b->ok) return 0;", 1)
        eq = self.eq_expr(elem, "a->val", "b->val")
        e(f"return a->ok ? ({eq}) : strcmp(a->err, b->err) == 0;", 1)
        e("}")

    def _emit_iface_dispatch(self):
        for iname, info in self.an.ifaces.items():
            impls = self.iface_impls(iname)
            for mname, ptypes, ret in info["methods"]:
                params = ", ".join(
                    [f"ks_iface_{iname} self"]
                    + [f"{self.c_type(t)} a{k}"
                       for k, t in enumerate(ptypes)])
                args = "".join(f", a{k}" for k in range(len(ptypes)))
                self.emit(f"static {self.c_type(ret)} "
                          f"ks_iface_{iname}_{mname}({params}) {{")
                self.emit("switch (self.tag) {", 1)
                for tag, sname in enumerate(impls, 1):
                    owner, _fn = self.an.resolve_method(sname, mname)
                    call = (f"kf_{owner}_{mname}"
                            f"(*(ks_{sname} *)self.data{args})")
                    if owner != sname:
                        # promoted: build embedded value from flattened
                        fields = ", ".join(
                            f"(*(ks_{sname} *)self.data).f_{f}"
                            for f, _t in self.an.struct_fields[owner])
                        call = (f"kf_{owner}_{mname}"
                                f"((ks_{owner}){{{fields}}}{args})")
                    if ret == "void":
                        self.emit(f"case {tag}: {call}; return;", 1)
                    else:
                        self.emit(f"case {tag}: return {call};", 1)
                self.emit("default:", 1)
                self.emit(f'kshana_rt_error("R109", "interface {iname} '
                          f'value is empty (nil), method {mname} call '
                          f'hua", 0);', 2)
                if ret != "void":
                    self.emit(f"return {self.default_expr(ret)};", 2)
                self.emit("}", 1)
                self.emit("}")
            self.emit(f"static void kshana_print_iface_{iname}"
                      f"(ks_iface_{iname} v) {{")
            self.emit("switch (v.tag) {", 1)
            for tag, sname in enumerate(impls, 1):
                self.emit(f"case {tag}: kshana_print_{sname}"
                          f"(*(ks_{sname} *)v.data); return;", 1)
            self.emit('default: printf("nil"); return;', 1)
            self.emit("}", 1)
            self.emit("}")
            self.emit(f"static int kshana_eq_iface_{iname}"
                      f"(ks_iface_{iname} a, ks_iface_{iname} b) {{")
            self.emit("if (a.tag != b.tag) return 0;", 1)
            self.emit("switch (a.tag) {", 1)
            for tag, sname in enumerate(impls, 1):
                self.emit(f"case {tag}: return kshana_eq_{sname}"
                          f"(*(ks_{sname} *)a.data, "
                          f"*(ks_{sname} *)b.data);", 1)
            self.emit("default: return 1;", 1)
            self.emit("}", 1)
            self.emit("}")
        if self.an.ifaces:
            self.emit()

    def _emit_nested_array(self, t):
        code = self.arr_code(t)
        elem = self.an.elem_of(t)
        arr = f"kshana_arr_{code}"
        ect = self.c_type(elem)
        e = self.emit
        e(f"typedef struct {arr} {{ long long len; long long cap; int owned; {ect} *data; }} {arr};")
        e(f"static {arr} *kshana_arr_{code}_new(void) {{")
        e(f"{arr} *a = ({arr} *)kshana_alloc(sizeof({arr}));", 1)
        e("a->len = 0; a->cap = 0; a->data = NULL; return a;", 1)
        e("}")
        e(f"static {arr} *kshana_push_{code}({arr} *a, {ect} v) {{")
        e(f"if (!a) a = kshana_arr_{code}_new();", 1)
        e("if (a->len == a->cap) { a->cap = a->cap ? a->cap * 2 : 8;", 1)
        e(f"a->data = ({ect} *)kshana_grow(a->data, &a->owned, sizeof({ect}), a->len, a->cap); }}", 2)
        e("a->data[a->len++] = v; return a;", 1)
        e("}")
        e(f"static {arr} *kshana_arr_{code}_of(int n, ...) {{")
        e(f"{arr} *a = kshana_arr_{code}_new(); va_list ap; va_start(ap, n);", 1)
        e(f"for (int k = 0; k < n; k++) kshana_push_{code}(a, va_arg(ap, {ect}));", 1)
        e("va_end(ap); return a;", 1)
        e("}")
        e(f"static {ect} kshana_get_{code}({arr} *a, long long idx, int line) {{")
        e("long long len = a ? a->len : 0;", 1)
        e("return a->data[kshana_norm(idx, len, line)];", 1)
        e("}")
        e(f"static void kshana_set_{code}({arr} *a, long long idx, {ect} v, int line) {{")
        e("long long len = a ? a->len : 0;", 1)
        e("a->data[kshana_norm(idx, len, line)] = v;", 1)
        e("}")
        e(f"static {ect} kshana_pop_{code}({arr} *a, int line) {{")
        e("if (!a || a->len == 0) kshana_oob(-1, 0, line);", 1)
        e("return a->data[--a->len];", 1)
        e("}")
        e(f"static {arr} *kshana_slice_{code}({arr} *a, long long lo, int has_lo, long long hi, int has_hi) {{")
        e(f"{arr} *r = kshana_arr_{code}_new(); long long len = a ? a->len : 0;", 1)
        e("long long x, y; kshana_slice_bounds(len, lo, has_lo, hi, has_hi, &x, &y);", 1)
        e(f"for (long long k = x; k < y; k++) kshana_push_{code}(r, a->data[k]);", 1)
        e("return r;", 1)
        e("}")
        e(f"static {arr} *kshana_cat_{code}({arr} *a, {arr} *b) {{")
        e(f"{arr} *r = kshana_arr_{code}_new();", 1)
        e(f"if (a) for (long long k = 0; k < a->len; k++) kshana_push_{code}(r, a->data[k]);", 1)
        e(f"if (b) for (long long k = 0; k < b->len; k++) kshana_push_{code}(r, b->data[k]);", 1)
        e("return r;", 1)
        e("}")
        e(f"static int kshana_eq_arr_{code}({arr} *a, {arr} *b) {{")
        e("long long la = a ? a->len : 0, lb = b ? b->len : 0;", 1)
        e("if (la != lb) return 0;", 1)
        eq = self.eq_expr(elem, "a->data[k]", "b->data[k]")
        e(f"for (long long k = 0; k < la; k++) if (!({eq})) return 0;", 1)
        e("return 1;", 1)
        e("}")
        e(f"static void kshana_rev_{code}({arr} *a) {{")
        e("if (!a) return;", 1)
        e(f"for (long long k = 0; k < a->len / 2; k++) {{ {ect} t = a->data[k];", 1)
        e("a->data[k] = a->data[a->len - 1 - k]; a->data[a->len - 1 - k] = t; }", 2)
        e("}")
        e(f"static void kshana_print_arr_{code}({arr} *a) {{")
        e('printf("[");', 1)
        e("if (a) for (long long k = 0; k < a->len; k++) {", 1)
        e('if (k) printf(", ");', 2)
        self._emit_print_value(elem, "a->data[k]", 2)
        e("}", 1)
        e('printf("]");', 1)
        e("}")

    def _emit_map(self, t):
        # v7.2: open-addressing hash index over the insertion-ordered
        # keys/vals arrays (iteration/print order unchanged; mfind is
        # O(1) amortized instead of a linear strcmp scan). htab stores
        # index+1, 0 = empty; delete rebuilds the index (rare).
        code = self.arr_code(t)
        val = self.an.elem_of(t)
        mp = f"kshana_map_{code}"
        vct = self.c_type(val)
        ikey = self.an.is_imap(t)   # n<val>: int keys; m<val>: string keys
        kct = "long long" if ikey else "const char *"
        e = self.emit
        e(f"typedef struct {mp} {{ long long len; long long cap; {kct} *keys; {vct} *vals; long long *htab; long long hcap; }} {mp};")
        e(f"static {mp} *kshana_map_{code}_new(void) {{")
        e(f"{mp} *m = ({mp} *)kshana_alloc(sizeof({mp}));", 1)
        e("m->len = 0; m->cap = 0; m->keys = NULL; m->vals = NULL; m->htab = NULL; m->hcap = 0; return m;", 1)
        e("}")
        e(f"static unsigned long long kshana_mhash_{code}({kct} k) {{")
        if ikey:
            e("unsigned long long h = (unsigned long long)k * 11400714819323198485ULL;", 1)
            e("return h ^ (h >> 32);", 1)
        else:
            e("unsigned long long h = 1469598103934665603ULL;", 1)
            e("for (const unsigned char *p = (const unsigned char *)k; *p; p++) { h ^= *p; h *= 1099511628211ULL; }", 1)
            e("return h;", 1)
        e("}")
        e(f"static void kshana_mrehash_{code}({mp} *m, long long ncap) {{")
        e("long long *nt = (long long *)kshana_alloc(sizeof(long long) * (size_t)ncap);", 1)
        e("for (long long i = 0; i < ncap; i++) nt[i] = 0;", 1)
        e("for (long long i = 0; i < m->len; i++) {", 1)
        e(f"unsigned long long h = kshana_mhash_{code}(m->keys[i]) & (unsigned long long)(ncap - 1);", 2)
        e("while (nt[h]) h = (h + 1) & (unsigned long long)(ncap - 1);", 2)
        e("nt[h] = i + 1;", 2)
        e("}", 1)
        e("m->htab = nt; m->hcap = ncap;", 1)
        e("}")
        e(f"static long long kshana_mfind_{code}({mp} *m, {kct} k) {{")
        e("if (!m || m->hcap == 0) return -1;", 1)
        e(f"unsigned long long h = kshana_mhash_{code}(k) & (unsigned long long)(m->hcap - 1);", 1)
        e("while (m->htab[h]) {", 1)
        e("long long i = m->htab[h] - 1;", 2)
        if ikey:
            e("if (m->keys[i] == k) return i;", 2)
        else:
            e("if (strcmp(m->keys[i], k) == 0) return i;", 2)
        e("h = (h + 1) & (unsigned long long)(m->hcap - 1);", 2)
        e("}", 1)
        e("return -1;", 1)
        e("}")
        e(f"static {vct} kshana_mget_{code}({mp} *m, {kct} k, int line) {{")
        e(f"long long i = kshana_mfind_{code}(m, k);", 1)
        e("if (i < 0) {", 1)
        e("static _Thread_local char buf[256];", 2)
        if ikey:
            e('snprintf(buf, sizeof(buf), "map key not found: %lld", k);', 2)
        else:
            e('snprintf(buf, sizeof(buf), "map key not found: %s", k);', 2)
        e('kshana_rt_error("R104", buf, line);', 2)
        e("}", 1)
        e("return m->vals[i];", 1)
        e("}")
        e(f"static {vct} kshana_mgetd_{code}({mp} *m, {kct} k, {vct} dflt) {{")
        e(f"long long i = kshana_mfind_{code}(m, k);", 1)
        e("return i < 0 ? dflt : m->vals[i];", 1)
        e("}")
        e(f"static {mp} *kshana_mset_{code}({mp} *m, {kct} k, {vct} v) {{")
        e(f"if (!m) m = kshana_map_{code}_new();", 1)
        e(f"long long i = kshana_mfind_{code}(m, k);", 1)
        e("if (i >= 0) { m->vals[i] = v; return m; }", 1)
        e("if (m->len == m->cap) { m->cap = m->cap ? m->cap * 2 : 8;", 1)
        e(f"m->keys = ({kct} *)kshana_realloc(m->keys, sizeof({kct}) * (size_t)m->cap);", 2)
        e(f"m->vals = ({vct} *)kshana_realloc(m->vals, sizeof({vct}) * (size_t)m->cap); }}", 2)
        e("m->keys[m->len] = k; m->vals[m->len] = v; m->len++;", 1)
        e(f"if (m->len * 2 > m->hcap) kshana_mrehash_{code}(m, m->hcap ? m->hcap * 2 : 16);", 1)
        e("else {", 1)
        e(f"unsigned long long h = kshana_mhash_{code}(k) & (unsigned long long)(m->hcap - 1);", 2)
        e("while (m->htab[h]) h = (h + 1) & (unsigned long long)(m->hcap - 1);", 2)
        e("m->htab[h] = m->len;", 2)
        e("}", 1)
        e("return m;", 1)
        e("}")
        e(f"static int kshana_mhas_{code}({mp} *m, {kct} k) {{")
        e(f"return kshana_mfind_{code}(m, k) >= 0;", 1)
        e("}")
        e(f"static int kshana_mdel_{code}({mp} *m, {kct} k) {{")
        e(f"long long i = kshana_mfind_{code}(m, k);", 1)
        e("if (i < 0) return 0;", 1)
        e("for (long long j = i + 1; j < m->len; j++) { m->keys[j - 1] = m->keys[j]; m->vals[j - 1] = m->vals[j]; }", 1)
        e("m->len--;", 1)
        e(f"if (m->hcap) kshana_mrehash_{code}(m, m->hcap);", 1)
        e("return 1;", 1)
        e("}")
        karr = "kshana_arr_i" if ikey else "kshana_arr_s"
        kpush = "kshana_push_i" if ikey else "kshana_push_s"
        e(f"static {karr} *kshana_mkeys_{code}({mp} *m) {{")
        e(f"{karr} *r = {karr}_new();", 1)
        e(f"if (m) for (long long i = 0; i < m->len; i++) {kpush}(r, m->keys[i]);", 1)
        e("return r;", 1)
        e("}")
        e(f"static {mp} *kshana_mcat_{code}({mp} *a, {mp} *b) {{")
        e(f"{mp} *r = kshana_map_{code}_new();", 1)
        e(f"if (a) for (long long i = 0; i < a->len; i++) kshana_mset_{code}(r, a->keys[i], a->vals[i]);", 1)
        e(f"if (b) for (long long i = 0; i < b->len; i++) kshana_mset_{code}(r, b->keys[i], b->vals[i]);", 1)
        e("return r;", 1)
        e("}")
        e(f"static int kshana_eq_map_{code}({mp} *a, {mp} *b) {{")
        e("long long la = a ? a->len : 0, lb = b ? b->len : 0;", 1)
        e("if (la != lb) return 0;", 1)
        e("for (long long i = 0; i < la; i++) {", 1)
        e(f"long long j = kshana_mfind_{code}(b, a->keys[i]);", 2)
        eq = self.eq_expr(val, "a->vals[i]", "b->vals[j]")
        e(f"if (j < 0 || !({eq})) return 0;", 2)
        e("}", 1)
        e("return 1;", 1)
        e("}")
        e(f"static void kshana_print_map_{code}({mp} *m) {{")
        e('printf("{");', 1)
        e("if (m) for (long long k = 0; k < m->len; k++) {", 1)
        if ikey:
            e('printf("%s%lld: ", k ? ", " : "", m->keys[k]);', 2)
        else:
            e('printf("%s\\"%s\\": ", k ? ", " : "", m->keys[k]);', 2)
        if val == "string":
            e('printf("\\"%s\\"", m->vals[k]);', 2)
        else:
            self._emit_print_value(val, "m->vals[k]", 2)
        e("}", 1)
        e('printf("}");', 1)
        e("}")

    def _emit_print_value(self, t, code, indent):
        if t in self.an.structs or t in self.an.ifaces \
                or self.an.is_composite(t) or self.an.is_result(t):
            self.emit(f"{self.print_fn(t)}({code});", indent)
        elif t == "float":
            self.emit(f'printf("%.15g", {code});', indent)
        elif t == "bool":
            self.emit(f'printf("%s", ({code} ? "true" : "false"));', indent)
        elif t == "string":
            self.emit(f'printf("%s", {code});', indent)
        else:
            self.emit(f'printf("%lld", {code});', indent)

    def _helper_name(self, expr: Call, scope) -> str:
        arr_t = self.an.type_of(expr.args[0], scope)
        fn_name = expr.args[-1].id
        acc_t = self.an.type_of(expr.args[1], scope) if expr.func == "red" else ""
        key = (expr.func, arr_t, fn_name, acc_t)
        if key not in self.helpers:
            self.helpers[key] = (f"kshana_{expr.func}_{arr_t}_{fn_name}"
                                 + (f"_{acc_t}" if acc_t else ""))
        return self.helpers[key]

    def _emit_helpers(self):
        # Discover map/flt/red call sites (with their scopes) first.
        sites = []
        def walk(node, scope):
            if isinstance(node, Call) and node.func in ("map", "flt", "red"):
                sites.append((node, scope))
            for v in vars(node).values() if hasattr(node, "__dict__") else []:
                if isinstance(v, Node):
                    walk(v, scope)
                elif isinstance(v, list):
                    for item in v:
                        if isinstance(item, Node):
                            walk(item, scope)
                        elif isinstance(item, tuple):
                            for sub in item:
                                if isinstance(sub, Node):
                                    walk(sub, scope)
                                elif isinstance(sub, list):
                                    for s2 in sub:
                                        if isinstance(s2, Node):
                                            walk(s2, scope)
        for stmt in self.program.body:
            if isinstance(stmt, FuncDef):
                walk(stmt, self.an.local_types[id(stmt)])
            else:
                walk(stmt, self.an.main_types)
        for expr, scope in sites:
            self._helper_name(expr, scope)
        for (kind, arr_t, fn_name, acc_t), helper in self.helpers.items():
            code = self.arr_code(arr_t)
            arr_c = self.c_type(arr_t)
            if kind == "map":
                rt = self.an.functions[fn_name].return_type
                res_t = self.an.arrtype_of(rt)
                res_c, res_code = self.c_type(res_t), self.arr_code(res_t)
                self.emit(f"static {res_c} {helper}({arr_c} a) {{")
                self.emit(f"{res_c} r = kshana_arr_{res_code}_new();", 1)
                self.emit(f"if (a) for (long long k = 0; k < a->len; k++)"
                          f" kshana_push_{res_code}(r, kf_{fn_name}(a->data[k]));", 1)
                self.emit("return r;", 1)
            elif kind == "flt":
                self.emit(f"static {arr_c} {helper}({arr_c} a) {{")
                self.emit(f"{arr_c} r = kshana_arr_{code}_new();", 1)
                self.emit(f"if (a) for (long long k = 0; k < a->len; k++)"
                          f" if (kf_{fn_name}(a->data[k]))"
                          f" kshana_push_{code}(r, a->data[k]);", 1)
                self.emit("return r;", 1)
            else:
                acc_c = self.c_type(acc_t)
                self.emit(f"static {acc_c} {helper}({arr_c} a, {acc_c} acc) {{")
                self.emit(f"if (a) for (long long k = 0; k < a->len; k++)"
                          f" acc = kf_{fn_name}(acc, a->data[k]);", 1)
                self.emit("return acc;", 1)
            self.emit("}")
        if self.helpers:
            self.emit()

    def _program_uses_try(self) -> bool:
        def walk(node):
            if isinstance(node, Try):
                return True
            if isinstance(node, Call) and node.func == "thr":
                return True
            for v in vars(node).values() if hasattr(node, "__dict__") else []:
                if isinstance(v, Node) and walk(v):
                    return True
                if isinstance(v, list):
                    for item in v:
                        if isinstance(item, Node) and walk(item):
                            return True
                        if isinstance(item, tuple):
                            for sub in item:
                                if isinstance(sub, list) and any(
                                        walk(x) for x in sub
                                        if isinstance(x, Node)):
                                    return True
            return False
        return any(walk(stmt) for stmt in self.program.body)

    def _has_try(self, body) -> bool:
        for stmt in body:
            if isinstance(stmt, Try):
                return True
            for attr in ("then_body", "else_body", "body", "default_body",
                         "handler"):
                if hasattr(stmt, attr) and self._has_try(getattr(stmt, attr)):
                    return True
            if isinstance(stmt, Match) and any(
                    self._has_try(b) for _, b in stmt.cases):
                return True
        return False

    def _dbg_frame(self, fname, items, line):
        # items: [(name, type)] in declaration order (mirror codegen.ksh)
        if items:
            code = {"int": "i", "float": "f", "string": "s", "bool": "b",
                    "void": "v"}
            parts = ", ".join(
                f'{{"{n}", "{code.get(t, t)}", &ku_{n}}}' for n, t in items)
            self.emit(f"kshana_dbg_var kshana_dbg_vars[] = {{{parts}}};", 1)
            self.emit(f'kshana_dbg_push("{fname}", kshana_dbg_vars, '
                      f'{len(items)});', 1)
        else:
            self.emit(f'kshana_dbg_push("{fname}", 0, 0);', 1)
        self.emit(f'kshana_dbg_enter("{fname}", {line});', 1)

    def _owned_string_vars(self):
        """String vars whose += may use the capacity-doubling builder:
        the var must never alias (no copy in/out, no store into
        containers, no non-read-only call argument, not a param, not a
        loop var, not global-referenced from another function).
        Returning it is allowed (v8.51): codegen seals the builder
        buffer at the return, so the caller copies on first append
        and can never mutate it through an alias."""
        SAFE = {"len", "ts", "has", "pre", "suf", "up", "lo", "tr",
                "ord", "ulen", "uat", "ucode", "uslice", "uvalid",
                "cnt", "idx", "js", "jesc", "sha256", "md5", "b64e",
                "b64d", "hex", "unhex", "cap", "ttl", "rvs", "alp",
                "dig", "aln", "spc", "fx", "isd", "fsz", "fmtm",
                "base", "dir", "ext", "apth", "env", "assert",
                "assertm", "err", "out"}
        scopes = {}
        def scope_of(key):
            return scopes.setdefault(key, {"cand": set(), "unsafe": set()})
        def names_in(node, out):
            if isinstance(node, Name):
                out.add(node.id)
            for v in vars(node).values() if hasattr(node, "__dict__") else []:
                if isinstance(v, Node):
                    names_in(v, out)
                elif isinstance(v, list):
                    for item in v:
                        if isinstance(item, Node):
                            names_in(item, out)
                        elif isinstance(item, tuple):
                            for sub in item:
                                if isinstance(sub, Node):
                                    names_in(sub, out)
                                elif isinstance(sub, list):
                                    for s2 in sub:
                                        if isinstance(s2, Node):
                                            names_in(s2, out)
        def walk(node, key):
            sc = scope_of(key)
            if isinstance(node, Assign):
                if node.op == "+=":
                    sc["cand"].add(node.name)
                if node.op == "=" and isinstance(node.value, Name):
                    sc["unsafe"].add(node.value.id)
                    sc["unsafe"].add(node.name)
            elif isinstance(node, Call):
                if node.func not in SAFE:
                    for a in node.args:
                        if isinstance(a, Name):
                            sc["unsafe"].add(a.id)
            elif isinstance(node, (ArrayLit, MapLit, StructLit)):
                found = set()
                names_in(node, found)
                sc["unsafe"].update(found)
            elif isinstance(node, (PushStmt, IndexAssign, FieldAssign)):
                found = set()
                names_in(node.value, found)
                sc["unsafe"].update(found)
            elif isinstance(node, ForEach):
                sc["unsafe"].add(node.var)
            elif isinstance(node, GlobalDecl):
                sc["unsafe"].update(node.names)
            for v in vars(node).values() if hasattr(node, "__dict__") else []:
                if isinstance(v, Node):
                    walk(v, key)
                elif isinstance(v, list):
                    for item in v:
                        if isinstance(item, Node):
                            walk(item, key)
                        elif isinstance(item, tuple):
                            for sub in item:
                                if isinstance(sub, Node):
                                    walk(sub, key)
                                elif isinstance(sub, list):
                                    for s2 in sub:
                                        if isinstance(s2, Node):
                                            walk(s2, key)
        for stmt in self.program.body:
            if isinstance(stmt, FuncDef):
                sc = scope_of(stmt.name)
                for pname, _ in stmt.params:
                    sc["unsafe"].add(pname)
                for st in stmt.body:
                    walk(st, stmt.name)
            else:
                walk(stmt, "")
        main_cand = scope_of("")["cand"]
        if main_cand:
            for stmt in self.program.body:
                if isinstance(stmt, FuncDef):
                    found = set()
                    for st in stmt.body:
                        names_in(st, found)
                    scope_of("")["unsafe"].update(found & main_cand)
        owned = set()
        for key, sc in scopes.items():
            for name in sc["cand"] - sc["unsafe"]:
                owned.add((key, name))
        return owned

    def gen_function(self, fn: FuncDef):
        self.cur_fn = fn.name
        self.scope = self.an.local_types[id(fn)]
        self.ret_type = fn.return_type
        self.in_function = True
        self.fn_has_try = self._has_try(fn.body)
        self.try_ct = 0
        self.loop_try = []
        params = ", ".join(f"{self.c_type(t)} ku_{p}"
                           for (p, _), t in zip(fn.params, fn.param_types)) or "void"
        impl_suffix = "__profimpl" if self.prof else ""
        self.emit(f"static KS_NOINLINE {self.c_type(fn.return_type)} "
                  f"kf_{fn.name.replace('.', '_')}{impl_suffix}({params}) {{")
        param_names = {p for p, _ in fn.params}
        for name, t in self.scope.items():
            if name not in param_names:
                self.emit(f"{self.c_type(t)} ku_{name} = {self.c_default(t)};", 1)
        if fn.return_type != "void":
            self.emit(f"{self.c_type(fn.return_type)} kshana_ret;", 1)
        if self.fn_has_try:
            self.emit("int kshana_try_save = kshana_try_depth;", 1)
        if self.track:
            self.emit(f'if (kshana_rt_stack_depth < 256) {{ '
                      f'kshana_rt_stack_fn[kshana_rt_stack_depth] = "{fn.name}"; '
                      f'kshana_rt_stack_line[kshana_rt_stack_depth] = {fn.line}; '
                      f'kshana_rt_stack_depth++; }}', 1)
            self._dbg_frame(fn.name, list(self.scope.items()), fn.line)
            self.emit(f'if (kshana_rt_debug > 0) '
                      f'kshana_trace_enter("{fn.name}", {fn.line});', 1)
        for stmt in fn.body:
            self.gen_stmt(stmt, 1)
        if self.track:
            self.emit("kshana_dbg_pop();", 1)
            self.emit("if (kshana_rt_stack_depth > 0) "
                      "kshana_rt_stack_depth--;", 1)
        if fn.return_type != "void" and not (
                fn.body and isinstance(fn.body[-1], Return)):
            self.emit(f"return {self.default_expr(fn.return_type)};", 1)
        self.emit("}")
        if self.prof:
            idx = self.prof_idx[fn.name]
            args = ", ".join(f"ku_{p}" for p, _ in fn.params)
            self.emit(f"static {self.c_type(fn.return_type)} "
                      f"kf_{fn.name.replace('.', '_')}({params}) {{")
            self.emit(f"long long kshana_prof_start = "
                      f"kshana_prof_enter({idx});", 1)
            if fn.return_type != "void":
                self.emit(f"{self.c_type(fn.return_type)} kshana_prof_r = "
                          f"kf_{fn.name.replace('.', '_')}__profimpl({args});", 1)
                self.emit(f"kshana_prof_exit({idx}, kshana_prof_start);", 1)
                self.emit("return kshana_prof_r;", 1)
            else:
                self.emit(f"kf_{fn.name.replace('.', '_')}__profimpl({args});", 1)
                self.emit(f"kshana_prof_exit({idx}, kshana_prof_start);", 1)
            self.emit("}")
        self.emit()
        self.in_function = False

    def gen_main(self):
        self.cur_fn = ""
        self.scope = self.an.main_types
        self.ret_type = "void"
        self.in_function = False
        self.fn_has_try = self._has_try(
            [s for s in self.program.body if not isinstance(s, FuncDef)])
        self.try_ct = 0
        self.loop_try = []
        self.emit("int main(int argc, char **argv) {")
        self.emit("kshana_rt_argc = argc; kshana_rt_argv = argv;", 1)
        self.emit("atexit(kshana_arena_free);", 1)
        self.emit('if (getenv("KSHANA_MEM_REPORT")) atexit(kshana_mem_report);', 1)
        self.emit("kshana_fn_table = kshana_fn_table_data;", 1)
        self.emit("kshana_fn_count = (int)(sizeof(kshana_fn_table_data) / "
                  "sizeof(kshana_fn_table_data[0]));", 1)
        self.emit('kshana_rt_debug = getenv("KSHANA_DEBUG") ? 1 : 0;', 1)
        self.emit("kshana_guard_install();", 1)
        if self.release:
            self.emit("kshana_rt_unchecked = 1;", 1)
        if self.debug:
            self.emit("kshana_rt_debug = 1;", 1)
        if self.cov:
            for line in self.cov_lines:
                self.emit(f"kshana_cov_add({line});", 1)
            self.emit("atexit(kshana_cov_report);", 1)
        if self.prof:
            for name, idx in self.prof_idx.items():
                self.emit(f'kshana_prof_name({idx}, "{name}");', 1)
            self.emit(f'kshana_prof_name({len(self.prof_idx)}, "main");', 1)
            self.emit("atexit(kshana_prof_report);", 1)
            self.emit(f"long long kshana_prof_start = "
                      f"kshana_prof_enter({len(self.prof_idx)});", 1)
        if self.fn_has_try:
            self.emit("int kshana_try_save = kshana_try_depth;", 1)
        if self.track:
            self.emit('if (kshana_rt_stack_depth < 256) { '
                      'kshana_rt_stack_fn[kshana_rt_stack_depth] = "main"; '
                      'kshana_rt_stack_line[kshana_rt_stack_depth] = 1; '
                      'kshana_rt_stack_depth++; }', 1)
            self._dbg_frame("main", list(self.an.global_types.items()), 1)
            self.emit('if (kshana_rt_debug > 0) '
                      'kshana_trace_enter("main", 1);', 1)
        # Top-level variables are C globals, already declared above.
        for stmt in self.program.body:
            if not isinstance(stmt, FuncDef):
                self.gen_stmt(stmt, 1)
        if self.track:
            self.emit("kshana_dbg_pop();", 1)
            self.emit("if (kshana_rt_stack_depth > 0) "
                      "kshana_rt_stack_depth--;", 1)
        if self.prof:
            self.emit(f"kshana_prof_exit({len(self.prof_idx)}, "
                      f"kshana_prof_start);", 1)
        self.emit("return 0;", 1)
        self.emit("}")

    def gen_body(self, body, indent):
        if not body:
            self.emit(";", indent)
        for stmt in body:
            self.gen_stmt(stmt, indent)

    def _addressable(self, expr) -> bool:
        """C lvalue without a call: a variable, or a field of one."""
        if isinstance(expr, Name):
            return True
        if isinstance(expr, Field):
            return self._addressable(expr.base)
        return False

    def _rhs(self, op, ft, lhs, val, line) -> str:
        if op == "=":
            return val
        if op in ("/=", "%=") and ft in ("int", "bool"):
            fn = "kshana_idiv" if op == "/=" else "kshana_imod"
            return f"{fn}({lhs}, {val}, {line})"
        if op == "+=" and ft == "string":
            return f"kshana_concat({lhs}, {val})"
        if op == "+=" and self.an.is_array(ft):
            return f"kshana_cat_{self.arr_code(ft)}({lhs}, {val})"
        if op == "+=" and self.an.is_map(ft):
            return f"kshana_mcat_{self.arr_code(ft)}({lhs}, {val})"
        return f"{lhs} {op[0]} ({val})"

    def emit_lvalue_assign(self, target, op, val, line, indent):
        """Assign to a Field/Index chain, with setback when the container
        is a struct copy (a[0].x) or a possibly-NULL map (a[0]["k"])."""
        if isinstance(target, Field):
            ft = self.an.type_of(target, self.scope)
            if self._addressable(target.base):
                lhs = self.gen_expr(target)
                self.emit(f"{lhs} = {self._rhs(op, ft, lhs, val, line)};",
                          indent)
                return
            bt = self.an.type_of(target.base, self.scope)
            self.temp_id += 1
            tmp = f"kshana_lv{self.temp_id}"
            self.emit("{", indent)
            self.emit(f"{self.c_type(bt)} {tmp} = "
                      f"{self.gen_expr(target.base)};", indent + 1)
            lhs = f"{tmp}.f_{target.field_name}"
            self.emit(f"{lhs} = {self._rhs(op, ft, lhs, val, line)};",
                      indent + 1)
            self.emit_lvalue_assign(target.base, "=", tmp, line, indent + 1)
            self.emit("}", indent)
            return
        # Index target
        bt = self.an.type_of(target.base, self.scope)
        elem = self.an.elem_of(bt)
        code = self.arr_code(bt)
        idx = self.gen_expr(target.index)
        if not self.an.is_map(bt) and isinstance(target.base, Name):
            var = f"ku_{target.base.id}"
            if op == "=":
                self.emit(f"kshana_set_{code}({var}, {idx}, {val}, {line});",
                          indent)
            else:
                self.temp_id += 1
                iv = f"kshana_ix{self.temp_id}"
                cur = f"kshana_get_{code}({var}, {iv}, {line})"
                rhs = self._rhs(op, elem, cur, val, line)
                self.emit(f"{{ long long {iv} = {idx}; "
                          f"kshana_set_{code}({var}, {iv}, {rhs}, {line}); }}",
                          indent)
            return
        self.temp_id += 1
        cv = f"kshana_lc{self.temp_id}"
        iv = f"kshana_ix{self.temp_id}"
        self.emit("{", indent)
        self.emit(f"{self.c_type(bt)}{cv} = {self.gen_expr(target.base)};",
                  indent + 1)
        itype = "const char *" if (self.an.is_map(bt)
                                   and not self.an.is_imap(bt)) else "long long"
        self.emit(f"{itype} {iv} = {idx};", indent + 1)
        if op == "=":
            newval = val
        elif self.an.is_map(bt):
            cur = f"kshana_mget_{code}({cv}, {iv}, {line})"
            newval = self._rhs(op, elem, cur, val, line)
        else:
            cur = f"kshana_get_{code}({cv}, {iv}, {line})"
            newval = self._rhs(op, elem, cur, val, line)
        if self.an.is_map(bt):
            self.emit(f"{cv} = kshana_mset_{code}({cv}, {iv}, {newval});",
                      indent + 1)
            if self._addressable(target.base):
                self.emit(f"{self.gen_expr(target.base)} = {cv};", indent + 1)
            else:
                self.emit_lvalue_assign(target.base, "=", cv, line,
                                        indent + 1)
        else:
            self.emit(f"kshana_set_{code}({cv}, {iv}, {newval}, {line});",
                      indent + 1)
        self.emit("}", indent)

    def gen_typed(self, expr, expected) -> str:
        """Generate expr at an expected type: empty/nested literals get
        the right element type (aaf := [[1]]), ok/bad get their Result
        payload type, Dog converts to embedded Animal, and a concrete
        struct boxes into an interface value."""
        if isinstance(expr, ArrayLit) and self.an.is_array(expected):
            return self.gen_array_lit(expr, expected)
        if isinstance(expr, MapLit) and self.an.is_map(expected):
            return self.gen_map_lit(expr, expected)
        if isinstance(expr, Call) and expr.func in ("ok", "bad") \
                and self.an.is_result(expected):
            return self.gen_result_ctor(expr, expected)
        src_t = self.an.type_of(expr, self.scope)
        if expected in self.an.structs and src_t in self.an.structs \
                and expected != src_t \
                and expected in self.an.embeds_of(src_t):
            self.temp_id += 1
            tmp = f"kshana_cv{self.temp_id}"
            fields = ", ".join(f"{tmp}.f_{f}"
                               for f, _ in self.an.struct_fields[expected])
            return (f"({{ ks_{src_t} {tmp} = {self.gen_expr(expr)}; "
                    f"(ks_{expected}){{{fields}}}; }})")
        if expected in self.an.ifaces and src_t in self.an.structs:
            tag = self.iface_impls(expected).index(src_t) + 1
            self.temp_id += 1
            tmp = f"kshana_cv{self.temp_id}"
            return (f"({{ ks_{src_t} {tmp} = {self.gen_expr(expr)}; "
                    f"(ks_iface_{expected}){{{tag}, "
                    f"kshana_box(&{tmp}, sizeof({tmp}))}}; }})")
        return self.gen_expr(expr)

    def gen_result_ctor(self, expr, t) -> str:
        code = self.arr_code(t)
        elem = self.an.elem_of(t)
        self.temp_id += 1
        tmp = f"kshana_rv{self.temp_id}"
        alloc = (f"ks_res_{code} *{tmp} = (ks_res_{code} *)"
                 f"kshana_alloc(sizeof(ks_res_{code}))")
        if expr.func == "ok":
            val = self.cast(elem, self.gen_typed(expr.args[0], elem))
            return (f"({{ {alloc}; {tmp}->ok = 1; {tmp}->val = {val}; "
                    f'{tmp}->err = ""; {tmp}; }})')
        msg = self.gen_expr(expr.args[0])
        return (f"({{ {alloc}; {tmp}->ok = 0; "
                f"{tmp}->val = {self.default_expr(elem)}; "
                f"{tmp}->err = {msg}; {tmp}; }})")

    def gen_array_lit(self, expr, t) -> str:
        code = self.arr_code(t)
        if not expr.elements:
            return f"kshana_arr_{code}_new()"
        elem = self.an.elem_of(t)
        elems = ", ".join(self.cast(elem, self.gen_typed(e, elem))
                          for e in expr.elements)
        return f"kshana_arr_{code}_of({len(expr.elements)}, {elems})"

    def gen_map_lit(self, expr, t) -> str:
        code = self.arr_code(t)
        val = self.an.elem_of(t)
        self.temp_id += 1
        tmp = f"kshana_ml{self.temp_id}"
        parts = [f"{self.c_type(t)}{tmp} = kshana_map_{code}_new()"]
        for k, v in zip(expr.keys, expr.values):
            parts.append(f"kshana_mset_{code}({tmp}, {self.gen_expr(k)}, "
                         f"{self.cast(val, self.gen_typed(v, val))})")
        parts.append(tmp)
        return "({ " + "; ".join(parts) + "; })"

    def gen_stmt(self, stmt, indent):
        if isinstance(stmt, (StructDef, Import, GlobalDecl)):
            return
        if self.debug:
            self.emit(f"kshana_trace_line({stmt.line});", indent)
        if self.cov:
            self.emit(f"kshana_cov_hit({stmt.line});", indent)
        if isinstance(stmt, Try):
            self.emit("if (setjmp(kshana_try_stack[kshana_try_depth]) == 0) {",
                      indent)
            self.emit("kshana_rt_stack_at_try[kshana_try_depth] = "
                      "kshana_rt_stack_depth;", indent + 1)
            self.emit("kshana_try_depth++;", indent + 1)
            self.try_ct += 1
            self.gen_body(stmt.body, indent + 1)
            self.try_ct -= 1
            self.emit("kshana_try_depth--;", indent + 1)
            if stmt.handler:
                self.emit("} else {", indent)
                self.gen_body(stmt.handler, indent + 1)
            self.emit("}", indent)
            return
        if isinstance(stmt, Match):
            self.temp_id += 1
            tmp = f"kshana_m{self.temp_id}"
            st = self.an.type_of(stmt.subject, self.scope)
            self.emit("{", indent)
            self.emit(f"{self.c_type(st)} {tmp} = {self.gen_expr(stmt.subject)};",
                      indent + 1)
            first = True
            for patterns, body in stmt.cases:
                conds = []
                for pat in patterns:
                    lit = self.gen_expr(pat)
                    if st == "string":
                        conds.append(f"strcmp({tmp}, {lit}) == 0")
                    else:
                        conds.append(f"{tmp} == {lit}")
                kw = "if" if first else "else if"
                first = False
                self.emit(f"{kw} ({' || '.join(conds)}) {{", indent + 1)
                self.gen_body(body, indent + 2)
                self.emit("}", indent + 1)
            if stmt.default_body:
                if first:
                    self.gen_body(stmt.default_body, indent + 1)
                else:
                    self.emit("else {", indent + 1)
                    self.gen_body(stmt.default_body, indent + 2)
                    self.emit("}", indent + 1)
            self.emit("}", indent)
        elif isinstance(stmt, FieldAssign):
            ft = self.an.type_of(stmt.target, self.scope)
            val = self.gen_typed(stmt.value, ft)
            if isinstance(stmt.target, Field) and stmt.op == "=" \
                    and ft in self.an.structs \
                    and self.an.type_of(stmt.target.base, self.scope) \
                    in self.an.structs \
                    and stmt.target.field_name in self.an.embeds_of(
                        self.an.type_of(stmt.target.base, self.scope)):
                # d.Animal := a  ->  flattened fields ek-ek karke
                self.temp_id += 1
                tmp = f"kshana_cv{self.temp_id}"
                self.emit("{", indent)
                self.emit(f"ks_{ft} {tmp} = {val};", indent + 1)
                for fname, _ft in self.an.struct_fields[ft]:
                    target = Field(base=stmt.target.base, field_name=fname,
                                   line=stmt.line, col=stmt.col)
                    self.emit_lvalue_assign(target, "=", f"{tmp}.f_{fname}",
                                            stmt.line, indent + 1)
                self.emit("}", indent)
                return
            self.emit_lvalue_assign(stmt.target, stmt.op, val,
                                    stmt.line, indent)
        elif isinstance(stmt, Assign):
            tt = stmt.annotation or self.scope.get(
                stmt.name, self.an.global_types.get(stmt.name, "int"))
            value = self.gen_typed(stmt.value, tt)
            if stmt.op == "=":
                self.emit(f"ku_{stmt.name} = {value};", indent)
            elif stmt.op in ("/=", "%=") and tt in ("int", "bool"):
                fn = "kshana_idiv" if stmt.op == "/=" else "kshana_imod"
                self.emit(f"ku_{stmt.name} = {fn}(ku_{stmt.name}, {value}, "
                          f"{stmt.line});", indent)
            elif stmt.op == "+=" and tt == "string":
                fn = ("kshana_str_append"
                      if (self.cur_fn, stmt.name) in self.owned_str
                      else "kshana_concat")
                self.emit(f"ku_{stmt.name} = {fn}(ku_{stmt.name}, {value});", indent)
            elif self.chkof and tt in ("int", "bool") and stmt.op in ("+=", "-=", "*="):
                fn = {"+=": "kshana_add_chk", "-=": "kshana_sub_chk",
                      "*=": "kshana_mul_chk"}[stmt.op]
                self.emit(f"ku_{stmt.name} = {fn}(ku_{stmt.name}, {value}, "
                          f"{stmt.line});", indent)
            elif stmt.op == "+=" and self.an.is_array(tt):
                self.emit(f"ku_{stmt.name} = kshana_cat_{self.arr_code(tt)}"
                          f"(ku_{stmt.name}, {value});", indent)
            elif stmt.op == "+=" and self.an.is_map(tt):
                self.emit(f"ku_{stmt.name} = kshana_mcat_{self.arr_code(tt)}"
                          f"(ku_{stmt.name}, {value});", indent)
            else:
                self.emit(f"ku_{stmt.name} {stmt.op} {value};", indent)
        elif isinstance(stmt, Print):
            if not stmt.values:
                self.emit('printf("\\n");', indent)
                return
            for idx, v in enumerate(stmt.values):
                if idx:
                    self.emit('printf(" ");', indent)
                t = self.an.type_of(v, self.scope)
                code = self.gen_expr(v)
                if t in self.an.structs or t in self.an.ifaces \
                        or self.an.is_composite(t) or self.an.is_result(t):
                    self.emit(f"{self.print_fn(t)}({code});", indent)
                elif t == "float":
                    self.emit(f'printf("%.15g", {code});', indent)
                elif t == "bool":
                    self.emit(f'printf("%s", ({code} ? "true" : "false"));', indent)
                elif t == "string":
                    self.emit(f'printf("%s", {code});', indent)
                else:
                    self.emit(f'printf("%lld", {code});', indent)
            self.emit('printf("\\n");', indent)
        elif isinstance(stmt, If):
            self.emit(f"if ({self.gen_expr(stmt.cond)}) {{", indent)
            self.gen_body(stmt.then_body, indent + 1)
            if stmt.else_body:
                self.emit("} else {", indent)
                self.gen_body(stmt.else_body, indent + 1)
            self.emit("}", indent)
        elif isinstance(stmt, While):
            self.emit(f"while ({self.gen_expr(stmt.cond)}) {{", indent)
            self.loop_try.append(self.try_ct)
            self.gen_body(stmt.body, indent + 1)
            self.loop_try.pop()
            self.emit("}", indent)
        elif isinstance(stmt, ForRange):
            # Bounds/step evaluated exactly once (agent programs may call
            # functions there); negative step loops downward.
            self.temp_id += 1
            e_, s_ = f"kshana_re{self.temp_id}", f"kshana_rs{self.temp_id}"
            var = f"ku_{stmt.var}"
            self.emit(f"long long {e_} = {self.gen_expr(stmt.end)};", indent)
            if stmt.step is not None:
                self.emit(f"long long {s_} = {self.gen_expr(stmt.step)};", indent)
                header = (f"for ({var} = {self.gen_expr(stmt.start)}; "
                          f"{s_} >= 0 ? {var} <= {e_} : {var} >= {e_}; {var} += {s_})")
            else:
                descending = (isinstance(stmt.start, Literal)
                              and isinstance(stmt.end, Literal)
                              and isinstance(stmt.start.value, (int, float))
                              and isinstance(stmt.end.value, (int, float))
                              and stmt.start.value > stmt.end.value)
                if descending:
                    header = f"for ({var} = {self.gen_expr(stmt.start)}; {var} >= {e_}; {var}--)"
                else:
                    header = f"for ({var} = {self.gen_expr(stmt.start)}; {var} <= {e_}; {var}++)"
            self.emit(header + " {", indent)
            self.loop_try.append(self.try_ct)
            self.gen_body(stmt.body, indent + 1)
            self.loop_try.pop()
            self.emit("}", indent)
        elif isinstance(stmt, ForEach):
            self.temp_id += 1
            k, n = f"kshana_fe{self.temp_id}", f"kshana_fn{self.temp_id}"
            src = f"kshana_fs{self.temp_id}"
            it = self.an.type_of(stmt.iterable, self.scope)
            code = self.gen_expr(stmt.iterable)
            if it == "string":
                self.emit(f"const char *{src} = {code};", indent)
                self.emit(f"long long {n} = (long long)strlen({src});", indent)
                self.emit(f"for (long long {k} = 0; {k} < {n}; {k}++) {{", indent)
                self.emit(f"ku_{stmt.var} = kshana_str_at({src}, {k}, {stmt.line});",
                          indent + 1)
            elif self.an.is_map(it):
                # Iterate a snapshot of the keys (insertion order).
                keys = f"kshana_fk{self.temp_id}"
                karr = "kshana_arr_i" if self.an.is_imap(it) else "kshana_arr_s"
                self.emit(f"{self.c_type(it)}{src} = {code};", indent)
                self.emit(f"{karr} *{keys} = "
                          f"kshana_mkeys_{self.arr_code(it)}({src});", indent)
                self.emit(f"long long {n} = {keys}->len;", indent)
                self.emit(f"for (long long {k} = 0; {k} < {n}; {k}++) {{", indent)
                self.emit(f"ku_{stmt.var} = {keys}->data[{k}];", indent + 1)
            else:
                ct = self.c_type(it)
                self.emit(f"{ct}{src} = {code};", indent)
                self.emit(f"long long {n} = {src} ? {src}->len : 0;", indent)
                self.emit(f"for (long long {k} = 0; {k} < {n}; {k}++) {{", indent)
                self.emit(f"ku_{stmt.var} = {src}->data[{k}];", indent + 1)
            self.loop_try.append(self.try_ct)
            self.gen_body(stmt.body, indent + 1)
            self.loop_try.pop()
            self.emit("}", indent)
        elif isinstance(stmt, PushStmt):
            bt = self.an.type_of(stmt.base, self.scope)
            code = self.arr_code(bt)
            val = self.gen_typed(stmt.value, self.an.elem_of(bt))
            if isinstance(stmt.base, Name):
                self.emit(f"ku_{stmt.base.id} = kshana_push_{code}"
                          f"(ku_{stmt.base.id}, {val});", indent)
            elif self._addressable(stmt.base):
                lhs = self.gen_expr(stmt.base)
                self.emit(f"{lhs} = kshana_push_{code}({lhs}, {val});",
                          indent)
            else:
                self.temp_id += 1
                cv = f"kshana_lc{self.temp_id}"
                self.emit("{", indent)
                self.emit(f"{self.c_type(bt)}{cv} = "
                          f"{self.gen_expr(stmt.base)};", indent + 1)
                self.emit(f"{cv} = kshana_push_{code}({cv}, {val});",
                          indent + 1)
                self.emit_lvalue_assign(stmt.base, "=", cv, stmt.line,
                                        indent + 1)
                self.emit("}", indent)
        elif isinstance(stmt, IndexAssign):
            bt = self.an.type_of(stmt.base, self.scope)
            val = self.gen_typed(stmt.value, self.an.elem_of(bt))
            target = Index(base=stmt.base, index=stmt.index,
                           line=stmt.line, col=stmt.col)
            self.emit_lvalue_assign(target, stmt.op, val, stmt.line, indent)
        elif isinstance(stmt, Return):
            if stmt.value is not None:
                self.emit(f"kshana_ret = "
                          f"{self.gen_typed(stmt.value, self.ret_type)};",
                          indent)
                # v8.51: seal owned builder buffers named in the return
                # expression (frame is dead after return; caller copies)
                seen = set()
                stack = [stmt.value]
                while stack:
                    nd = stack.pop()
                    if isinstance(nd, Name) and nd.id not in seen:
                        seen.add(nd.id)
                        if ((self.cur_fn, nd.id) in self.owned_str
                                and self.scope.get(nd.id) == "string"):
                            self.emit(f"kshana_str_seal(ku_{nd.id});", indent)
                    for v in vars(nd).values() if hasattr(nd, "__dict__") else []:
                        if isinstance(v, Node):
                            stack.append(v)
                        elif isinstance(v, list):
                            stack.extend(x for x in v if isinstance(x, Node))
                        elif isinstance(v, tuple):
                            stack.extend(x for x in v if isinstance(x, Node))
            if self.fn_has_try:
                self.emit("kshana_try_depth = kshana_try_save;", indent)
            if self.track:
                self.emit("kshana_dbg_pop();", indent)
                self.emit("if (kshana_rt_stack_depth > 0) "
                          "kshana_rt_stack_depth--;", indent)
            if stmt.value is None:
                self.emit("return;", indent)
            else:
                self.emit("return kshana_ret;", indent)
        elif isinstance(stmt, (Break, Continue)):
            if self.loop_try and self.try_ct > self.loop_try[-1]:
                self.emit(f"kshana_try_depth -= {self.try_ct - self.loop_try[-1]};",
                          indent)
            self.emit("break;" if isinstance(stmt, Break) else "continue;",
                      indent)
        elif isinstance(stmt, Exit):
            code = self.gen_expr(stmt.value) if stmt.value is not None else "0"
            self.emit(f"exit((int)({code}));", indent)
        elif isinstance(stmt, ExprStmt):
            self.emit(f"{self.gen_expr(stmt.value)};", indent)

    def gen_expr(self, expr) -> str:
        if isinstance(expr, Literal):
            if expr.type_name == "string":
                return f'"{c_escape(expr.value)}"'
            if expr.type_name == "bool":
                return "1" if expr.value else "0"
            if expr.type_name == "float":
                return repr(float(expr.value))
            return f"{expr.value}LL"
        if isinstance(expr, Name):
            if expr.id in CONSTANTS and expr.id not in self.scope \
                    and expr.id not in self.an.global_types:
                return CONSTANTS[expr.id]
            return f"ku_{expr.id}"
        if isinstance(expr, StructLit):
            if expr.name in self.an.structs:
                vals = ", ".join(
                    self.cast(ft, self.gen_typed(v, ft))
                    for v, (_, ft) in zip(
                        expr.values, self.an.struct_fields[expr.name]))
            else:
                vals = ", ".join(self.gen_expr(v) for v in expr.values)
            return f"(ks_{expr.name}){{{vals}}}"
        if isinstance(expr, Field):
            bt = self.an.type_of(expr.base, self.scope)
            if self.an.is_result(bt):
                self.temp_id += 1
                tmp = f"kshana_rv{self.temp_id}"
                ct = self.c_type(bt)
                if expr.field_name == "ok":
                    return (f"({{ {ct}{tmp} = {self.gen_expr(expr.base)}; "
                            f"{tmp} ? {tmp}->ok : 0; }})")
                if expr.field_name == "err":
                    return (f"({{ {ct}{tmp} = {self.gen_expr(expr.base)}; "
                            f'{tmp} ? {tmp}->err : "nil result"; }})')
                elem = self.an.elem_of(bt)
                return (f"({{ {ct}{tmp} = {self.gen_expr(expr.base)}; "
                        f"{tmp} ? {tmp}->val : "
                        f"{self.default_expr(elem)}; }})")
            if bt in self.an.structs \
                    and expr.field_name in self.an.embeds_of(bt):
                # d.Animal: embedded value flattened fields se banao
                self.temp_id += 1
                tmp = f"kshana_cv{self.temp_id}"
                fields = ", ".join(
                    f"{tmp}.f_{f}"
                    for f, _ in self.an.struct_fields[expr.field_name])
                return (f"({{ ks_{bt} {tmp} = {self.gen_expr(expr.base)}; "
                        f"(ks_{expr.field_name}){{{fields}}}; }})")
            return f"({self.gen_expr(expr.base)}).f_{expr.field_name}"
        if isinstance(expr, UnaryOp):
            return f"({expr.op}{self.gen_expr(expr.operand)})"
        if isinstance(expr, Call):
            if expr.func in BUILTINS:
                return self.gen_builtin(expr)
            if expr.func.startswith(".") and expr.args:
                bt = self.an.type_of(expr.args[0], self.scope)
                mname = expr.func[1:]
                if self.an.is_result(bt):
                    return self.gen_result_method(expr, bt, mname)
                if self.an.is_iface(bt):
                    sig = [m for m in self.an.ifaces[bt]["methods"]
                           if m[0] == mname][0]
                    args = [self.gen_expr(expr.args[0])] + [
                        self.gen_typed(a, t)
                        for a, t in zip(expr.args[1:], sig[1])]
                    return f"ks_iface_{bt}_{mname}({', '.join(args)})"
                owner, fn = self.an.resolve_method(bt, mname)
                args = [self.gen_typed(expr.args[0], owner)] + [
                    self.gen_typed(a, t)
                    for a, t in zip(expr.args[1:], fn.param_types[1:])]
                return f"kf_{owner}_{mname}({', '.join(args)})"
            fn = self.an.functions.get(expr.func)
            if fn is not None:
                args = ", ".join(
                    self.gen_typed(a, t)
                    for a, t in zip(expr.args, fn.param_types))
            else:
                args = ", ".join(self.gen_expr(a) for a in expr.args)
            return f"kf_{expr.func}({args})"
        if isinstance(expr, ArrayLit):
            t = self.an.type_of(expr, self.scope)
            if not self.an.is_array(t):
                t = "ai"
            return self.gen_array_lit(expr, t)
        if isinstance(expr, MapLit):
            t = self.an.type_of(expr, self.scope)
            if not self.an.is_map(t):
                t = "mi"
            return self.gen_map_lit(expr, t)
        if isinstance(expr, Index):
            bt = self.an.type_of(expr.base, self.scope)
            base, idx = self.gen_expr(expr.base), self.gen_expr(expr.index)
            if bt == "string":
                return f"kshana_str_at({base}, {idx}, {expr.line})"
            if self.an.is_map(bt):
                return f"kshana_mget_{self.arr_code(bt)}({base}, {idx}, {expr.line})"
            return f"kshana_get_{self.arr_code(bt)}({base}, {idx}, {expr.line})"
        if isinstance(expr, Slice):
            bt = self.an.type_of(expr.base, self.scope)
            base = self.gen_expr(expr.base)
            lo = self.gen_expr(expr.lo) if expr.lo is not None else "0"
            hi = self.gen_expr(expr.hi) if expr.hi is not None else "0"
            has_lo = "1" if expr.lo is not None else "0"
            has_hi = "1" if expr.hi is not None else "0"
            if bt == "string":
                return f"kshana_str_slice({base}, {lo}, {has_lo}, {hi}, {has_hi})"
            return (f"kshana_slice_{self.arr_code(bt)}"
                    f"({base}, {lo}, {has_lo}, {hi}, {has_hi})")
        if isinstance(expr, Length):
            bt = self.an.type_of(expr.operand, self.scope)
            code = self.gen_expr(expr.operand)
            if bt == "string":
                return f"kshana_slen({code})"
            # v8.65: evaluate the operand once. The old form emitted
            # (expr ? expr->len : 0), so |sp(s,",")| / |jkeys(j)|
            # ran the call twice (correctness + 2x cost).
            if isinstance(expr.operand, Name) \
                    or not self.an.is_composite(bt):
                return f"({code} ? {code}->len : 0)"
            self.temp_id += 1
            tmp = f"kshana_lv{self.temp_id}"
            return (f"({{ {self.c_type(bt)}{tmp} = {code}; "
                    f"{tmp} ? {tmp}->len : 0; }})")
        if isinstance(expr, BinOp):
            lt = self.an.type_of(expr.left, self.scope)
            rt = self.an.type_of(expr.right, self.scope)
            if self.an.is_composite(lt) and expr.op in ("+", "==", "!="):
                target = lt
                if isinstance(expr.left, (ArrayLit, MapLit)) \
                        and not isinstance(expr.right, (ArrayLit, MapLit)):
                    target = rt
                left = self.gen_typed(expr.left, target)
                right = self.gen_typed(expr.right, target)
                if expr.op == "+":
                    fn = ("kshana_mcat_" if self.an.is_map(target)
                          else "kshana_cat_") + self.arr_code(target)
                    return f"{fn}({left}, {right})"
                eq = f"{self.eq_fn(target)}({left}, {right})"
                return f"({eq})" if expr.op == "==" else f"(!{eq})"
            if expr.op in ("==", "!=") and (
                    lt in self.an.structs or lt in self.an.ifaces
                    or self.an.is_result(lt) or rt in self.an.structs
                    or rt in self.an.ifaces or self.an.is_result(rt)):
                target = lt if (lt in self.an.structs
                                or lt in self.an.ifaces
                                or self.an.is_result(lt)) else rt
                left = self.gen_typed(expr.left, target)
                right = self.gen_typed(expr.right, target)
                eq = f"{self.eq_fn(target)}({left}, {right})"
                return f"({eq})" if expr.op == "==" else f"(!{eq})"
            left, right = self.gen_expr(expr.left), self.gen_expr(expr.right)
            if expr.op == "+" and lt == "string":
                return f"kshana_concat({left}, {right})"
            if expr.op in ("==", "!=", "<", "<=", ">", ">=") and lt == "string":
                return f"(strcmp({left}, {right}) {expr.op} 0)"
            if expr.op == "**":
                return f"pow({left}, {right})"
            # v8.65: nonzero literal divisor can never divide by
            # zero or hit LLONG_MIN/-1, so emit the C operator
            # directly (cc turns %2, /10 etc. into shifts/multiplies
            # instead of a runtime call + idiv instruction).
            _lit_div = (isinstance(expr.right, Literal)
                        and expr.right.type_name == "int"
                        and isinstance(expr.right.value, int)
                        and expr.right.value not in (0, -1))
            if expr.op == "/" and lt in ("int", "bool"):
                if _lit_div:
                    return f"(({left}) / ({right}))"
                return f"kshana_idiv({left}, {right}, {expr.line})"
            if expr.op == "%":
                if _lit_div:
                    return f"(({left}) % ({right}))"
                return f"kshana_imod({left}, {right}, {expr.line})"
            if self.chkof and lt in ("int", "bool") and expr.op in ("+", "-", "*"):
                fn = {"+": "kshana_add_chk", "-": "kshana_sub_chk",
                      "*": "kshana_mul_chk"}[expr.op]
                return f"{fn}({left}, {right}, {expr.line})"
            return f"({left} {expr.op} {right})"
        raise AssertionError(f"unknown expr {expr!r}")



    def gen_result_method(self, expr, bt, mname) -> str:
        elem = self.an.elem_of(bt)
        self.temp_id += 1
        tmp = f"kshana_rv{self.temp_id}"
        base = f"{self.c_type(bt)}{tmp} = {self.gen_expr(expr.args[0])}"
        if mname == "orelse":
            dflt = self.gen_typed(expr.args[1], elem)
            return (f"({{ {base}; {tmp} && {tmp}->ok ? {tmp}->val "
                    f": {dflt}; }})")
        if mname == "must":
            return (f"({{ {base}; if (!{tmp} || !{tmp}->ok) "
                    f'kshana_rt_error("R108", {tmp} ? {tmp}->err : '
                    f'"nil result", {expr.line}); {tmp}->val; }})')
        # .map(f) / .and(f): f is a $function name
        fname = expr.args[1].id
        ffn = self.an.functions[fname]
        if mname == "then":
            rt = ffn.return_type
            return (f"({{ {base}; {tmp} && {tmp}->ok ? "
                    f"kf_{fname}({tmp}->val) : "
                    f"{self.gen_result_ctor_bad(rt, tmp)}; }})")
        rt = self.an.restype_of(ffn.return_type)
        code = self.arr_code(rt)
        self.temp_id += 1
        out = f"kshana_rv{self.temp_id}"
        return (f"({{ {base}; ks_res_{code} *{out} = (ks_res_{code} *)"
                f"kshana_alloc(sizeof(ks_res_{code})); "
                f"if ({tmp} && {tmp}->ok) {{ {out}->ok = 1; "
                f"{out}->val = kf_{fname}({tmp}->val); "
                f'{out}->err = ""; }} else {{ {out}->ok = 0; '
                f"{out}->val = {self.default_expr(ffn.return_type)}; "
                f'{out}->err = {tmp} ? {tmp}->err : "nil result"; }} '
                f"{out}; }})")

    def gen_result_ctor_bad(self, t, src_tmp) -> str:
        code = self.arr_code(t)
        elem = self.an.elem_of(t)
        self.temp_id += 1
        tmp = f"kshana_rv{self.temp_id}"
        return (f"({{ ks_res_{code} *{tmp} = (ks_res_{code} *)"
                f"kshana_alloc(sizeof(ks_res_{code})); {tmp}->ok = 0; "
                f"{tmp}->val = {self.default_expr(elem)}; "
                f'{tmp}->err = {src_tmp} ? {src_tmp}->err : "nil result"; '
                f"{tmp}; }})")

    def gen_builtin(self, expr: Call) -> str:
        name = expr.func
        if name in ("ok", "bad"):
            t = self.an.type_of(expr, self.scope)
            if not self.an.is_result(t):
                t = "ri"   # bad() bina context: check pehle hi rokta hai
            return self.gen_result_ctor(expr, t)
        if name == "trace":
            return "kshana_trace()"
        args = [self.gen_expr(a) for a in expr.args]
        arg_t = [self.an.type_of(a, self.scope) for a in expr.args]
        if name == "abs":
            return f"llabs({args[0]})" if arg_t[0] == "int" else f"fabs({args[0]})"
        if name in ("min", "max"):
            suffix = "f" if "float" in arg_t else "i"
            return f"kshana_{name}_{suffix}({args[0]}, {args[1]})"
        if name == "sqrt":
            return f"sqrt({args[0]})"
        if name == "pow":
            return f"pow({args[0]}, {args[1]})"
        if name in ("floor", "ceil"):
            return f"{name}({args[0]})"
        if name in ("sort", "rev"):
            return f"kshana_{name}_{self.arr_code(arg_t[0])}({args[0]})"
        if name == "sorted":
            return f"kshana_sorted_{self.arr_code(arg_t[0])}({args[0]})"
        if name == "sortcmp":
            return f"kshana_sortcmp_{self.arr_code(arg_t[0])}({args[0]}, kf_{expr.args[1].id})"
        if name in ("jparse", "jgeth", "jfree"):
            return f"kshana_{name}({', '.join(args)})"
        if name == "sum":
            return f"kshana_sum_{TYPE_CODE[arg_t[0]][-1]}({args[0]})"
        if name == "pop":
            return f"kshana_pop_{self.arr_code(arg_t[0])}({args[0]}, {expr.line})"
        if name == "sp":
            return f"kshana_split({args[0]}, {args[1]})"
        if name == "jn":
            return f"kshana_join({args[0]}, {args[1]})"
        if name == "rd":
            return "kshana_rd()"
        if name == "rdi":
            return "kshana_rdi()"
        if name == "rdf":
            return "kshana_rdf()"
        if name == "eof":
            return "kshana_eof()"
        if name == "len":
            bt = arg_t[0]
            if bt == "string":
                return f"kshana_slen({args[0]})"
            if isinstance(expr.args[0], Name) \
                    or not self.an.is_composite(bt):
                return f"({args[0]} ? {args[0]}->len : 0)"
            self.temp_id += 1
            tmp = f"kshana_lv{self.temp_id}"
            return (f"({{ {self.c_type(bt)}{tmp} = {args[0]}; "
                    f"{tmp} ? {tmp}->len : 0; }})")
        if name in ("mhas", "mdel", "mkeys"):
            return f"kshana_{name}_{self.arr_code(arg_t[0])}({', '.join(args)})"
        if name == "mget":
            dflt = self.gen_typed(expr.args[2], self.an.elem_of(arg_t[0]))
            return (f"kshana_mgetd_{self.arr_code(arg_t[0])}"
                    f"({args[0]}, {args[1]}, {dflt})")
        if name == "lnew":
            return "kshana_lnew()"
        if name in ("lock", "unlock"):
            return f"kshana_{name}({args[0]}, {expr.line})"
        if name == "ltry":
            return f"kshana_ltry({args[0]})"
        if name == "chnew":
            return f"kshana_chnew({args[0]}, {expr.line})"
        if name == "chsend":
            return f"kshana_chsend({args[0]}, {args[1]}, {expr.line})"
        if name == "chrecv":
            return f"kshana_chrecv({args[0]}, {expr.line})"
        if name == "chsendt":
            return f"kshana_chsendt({args[0]}, {args[1]}, {args[2]}, {expr.line})"
        if name == "chrecvt":
            return f"kshana_chrecvt({args[0]}, {args[1]}, {expr.line})"
        if name == "chclose":
            return f"kshana_chclose({args[0]}, {expr.line})"
        if name == "chnews":
            return f"kshana_chnews({args[0]}, {expr.line})"
        if name == "chsends":
            return f"kshana_chsends({args[0]}, {args[1]}, {expr.line})"
        if name == "chrecvs":
            return f"kshana_chrecvs({args[0]}, {expr.line})"
        if name == "chsendts":
            return f"kshana_chsendts({args[0]}, {args[1]}, {args[2]}, {expr.line})"
        if name == "chrecvts":
            return f"kshana_chrecvts({args[0]}, {args[1]}, {expr.line})"
        if name == "hush":
            return f"kshana_sethush({args[0]})"
        if name in ("tcplisten", "tcpaccept", "tcpclose", "tcpport",
                    "tcperr", "udpbind", "udpclose", "udperr",
                    "ulen", "uvalid", "uchr", "await", "futdone",
                    "memmark", "memreset", "memstat", "tlsget", "memcheck",
                    "zdef", "zinf"):
            return f"kshana_{name}({', '.join(args)})"
        if name in ("tcpacceptt", "tcpconnect", "tcpsend", "tcprecv", "tcpsendb", "tcprecvb", "zdefl", "zinfl",
                    "udpconnect", "udpsendb",
                    "uat", "ucode", "awaitt", "tlsset"):
            return f"kshana_{name}({args[0]}, {args[1]})"
        if name == "uslice":
            return f"kshana_uslice({args[0]}, {args[1]}, {args[2]})"
        if name in ("futall", "futrace", "futsall", "futsrace", "awaits",
                    "tlsaccept", "tlsclose", "tlsport", "tlserr", "tlsalpn",
                    "sqlopen", "sqlclose", "sqlerr"):
            return f"kshana_{name}({', '.join(args)})"
        if name in ("awaitts", "tlsacceptt", "tlsconnect", "tlsconnectv",
                    "tlsconnecti", "tlsconnecth2", "tlsconnecth2i", "tlssend", "tlsrecv", "tlssendb", "tlsrecvb", "sqlexec", "sqlquery", "tlsstart", "tlsstarti"):
            return f"kshana_{name}({args[0]}, {args[1]})"
        if name in ("sqlexecp", "sqlqueryp", "tcprecvt", "tlsrecvt", "tcprecvbt", "tlsrecvbt", "udprecvb"):
            return f"kshana_{name}({args[0]}, {args[1]}, {args[2]})"
        if name == "udpsendto":
            return f"kshana_udpsendto({args[0]}, {args[1]}, {args[2]}, {args[3]})"
        if name in ("tlslisten", "tlslistenh2"):
            return f"kshana_{name}({args[0]}, {args[1]}, {args[2]})"
        if name == "hreq":
            return f"kshana_hreq({args[0]}, {args[1]}, {args[2]}, {args[3]})"
        if name == "assert":
            return f"kshana_assert({args[0]}, {expr.line})"
        if name == "assertm":
            return f"kshana_assertm({args[0]}, {args[1]}, {expr.line})"
        if name == "push":
            # Only valid as a statement; ExprStmt emits it with ';' and the
            # assignment back to the variable happens here via the Name.
            var = expr.args[0].id
            val = self.gen_typed(expr.args[1], self.an.elem_of(arg_t[0]))
            return (f"(ku_{var} = kshana_push_{self.arr_code(arg_t[0])}"
                    f"(ku_{var}, {val}))")
        if name == "ti":
            if arg_t[0] == "string":
                return f"strtoll({args[0]}, NULL, 10)"
            return f"((long long)({args[0]}))"
        if name == "tf":
            if arg_t[0] == "string":
                return f"strtod({args[0]}, NULL)"
            return f"((double)({args[0]}))"
        if name == "jkeys":
            path = args[1] if len(args) > 1 else '""'
            return f"kshana_jkeys({args[0]}, {path})"
        if name in ("fr", "fw", "fa", "fx", "up", "lo", "tr", "has",
                    "pre", "suf", "rep", "js", "jget", "jnum", "jarr", "jesc", "jobj", "hget", "hpost", "hcode", "now", "today", "date", "clock", "rnd", "rndi", "seed", "rxm", "rxf", "rxr", "sh", "shc", "ls", "mkd", "rm", "cp", "mv", "isd", "base", "dir", "ext", "sin", "cos", "tan", "asin", "acos", "atan", "atan2", "log", "log10", "exp", "sinh", "cosh", "tanh", "hypot", "sgn", "padl", "padr", "rpt", "rvs", "cap", "ttl", "cnt", "fsz", "fmtm", "apth", "home", "tmpd", "exe", "slp", "hgeth", "hposth", "hhead", "sha256", "md5", "sha1", "b64e", "b64d", "hex", "unhex", "uuid", "thr", "ex", "nproc", "rln", "tty", "out", "rdb", "h2get", "h2post", "h2req", "h2ver", "h2last", "csprng", "csprnghex", "csprngb64"):
            return f"kshana_{name}({', '.join(args)})"
        if name == "clamp":
            suffix = "f" if "float" in arg_t else "i"
            return f"kshana_clamp_{suffix}({args[0]}, {args[1]}, {args[2]})"
        if name == "join":
            return f"kshana_thr_join({args[0]})"
        if name == "spn":
            return f"kshana_spn((void *)kf_{expr.args[0].id}, {args[1]})"
        if name == "fut":
            return f"kshana_fut((void *)kf_{expr.args[0].id}, {args[1]})"
        if name == "futs":
            return f"kshana_futs((void *)kf_{expr.args[0].id}, {args[1]})"
        if name == "fe":
            return "kshana_fe()"
        if name == "args":
            return "kshana_args()"
        if name == "sys":
            return f"kshana_sys({args[0]})"
        if name == "pid":
            return "kshana_pid()"
        if name == "cwd":
            return "kshana_cwd()"
        if name == "env":
            return f"kshana_env({args[0]})"
        if name == "err":
            return f"kshana_err({args[0]})"
        if name == "ord":
            idx = args[1] if len(args) > 1 else "0"
            return f"kshana_ord({args[0]}, {idx}, {expr.line})"
        if name == "chr":
            return f"kshana_chr({args[0]})"
        if name in ("alp", "dig", "aln", "spc"):
            code = args[0] if arg_t[0] in ("int", "bool") else f"kshana_char_code_str({args[0]})"
            return f"kshana_{name}({code})"
        if name in ("map", "flt"):
            return f"{self._helper_name(expr, self.scope)}({args[0]})"
        if name == "red":
            return f"{self._helper_name(expr, self.scope)}({args[0]}, {args[1]})"
        if name == "idx":
            # Unique temp names: a fixed "kshana_a" temp collides with a
            # user variable named `a` (self-initialization UB / segfault).
            self.temp_id += 1
            av, rv, kv = (f"kshana_ia{self.temp_id}", f"kshana_ir{self.temp_id}",
                          f"kshana_ik{self.temp_id}")
            elem = self.an.elem_of(arg_t[0])
            val = self.gen_typed(expr.args[1], elem)
            eq = self.eq_expr(elem, f"{av}->data[{kv}]", val)
            return (f"({{ long long {rv} = -1; {self.c_type(arg_t[0])} {av} = {args[0]}; "
                    f"if ({av}) for (long long {kv} = 0; {kv} < {av}->len; {kv}++) "
                    f"if ({eq}) {{ {rv} = {kv}; break; }} "
                    f"{rv}; }})")
        if name == "ts":
            if arg_t[0] == "string":
                return args[0]
            if arg_t[0] == "float":
                return f"kshana_f2s({args[0]})"
            if arg_t[0] == "bool":
                return f'({args[0]} ? "true" : "false")'
            if self.an.is_composite(arg_t[0]):
                raise AssertionError("ts(array/map) unsupported")
            return f"kshana_i2s({args[0]})"
        raise AssertionError(f"unknown builtin {name}")



# --------------------------------------------------------------------------
# Canonical formatter: any valid KSHANA -> canonical ASCII-sigil form.
# Comments are dropped (they carry no semantics).  Output is idempotent:
# fmt(fmt(x)) == fmt(x), and passes `check --canonical`.
# --------------------------------------------------------------------------
_PREC = {"||": 1, "&&": 2, "==": 3, "!=": 3, "<": 4, "<=": 4, ">": 4,
         ">=": 4, "+": 5, "-": 5, "*": 6, "/": 6, "%": 6, "**": 7}


def _fmt_expr(expr, parent_prec=0) -> str:
    if isinstance(expr, Literal):
        if expr.type_name == "string":
            return '"' + c_escape(expr.value) + '"'
        if expr.type_name == "bool":
            return "true" if expr.value else "false"
        if expr.type_name == "float":
            return repr(float(expr.value))
        return str(expr.value)
    if isinstance(expr, Name):
        return expr.id
    if isinstance(expr, StructLit):
        return f"{expr.name}{{{','.join(_fmt_expr(v) for v in expr.values)}}}"
    if isinstance(expr, Field):
        return f"{_fmt_expr(expr.base, 8)}.{expr.field_name}"
    if isinstance(expr, ArrayLit):
        return "[" + ",".join(_fmt_expr(e) for e in expr.elements) + "]"
    if isinstance(expr, MapLit):
        return "{" + ",".join(
            f"{_fmt_expr(k)}:{_fmt_expr(v)}"
            for k, v in zip(expr.keys, expr.values)) + "}"
    if isinstance(expr, Index):
        return f"{_fmt_expr(expr.base, 8)}[{_fmt_expr(expr.index)}]"
    if isinstance(expr, Slice):
        lo = _fmt_expr(expr.lo) if expr.lo is not None else ""
        hi = _fmt_expr(expr.hi) if expr.hi is not None else ""
        return f"{_fmt_expr(expr.base, 8)}[{lo}:{hi}]"
    if isinstance(expr, Length):
        return f"|{_fmt_expr(expr.operand)}|"
    if isinstance(expr, Call):
        if expr.func == "len" and len(expr.args) == 1:
            return f"|{_fmt_expr(expr.args[0])}|"
        if expr.func.startswith("."):
            rest = ",".join(_fmt_expr(a) for a in expr.args[1:])
            return f"{_fmt_expr(expr.args[0], 8)}{expr.func}({rest})"
        return f"{expr.func}({','.join(_fmt_expr(a) for a in expr.args)})"
    if isinstance(expr, UnaryOp):
        inner = _fmt_expr(expr.operand, 7)
        # !(!b) style: parenthesize a unary operand to stay unambiguous
        if isinstance(expr.operand, UnaryOp):
            inner = f"({inner})"
        return f"{expr.op}{inner}"
    if isinstance(expr, BinOp):
        prec = _PREC[expr.op]
        if expr.op == "**":  # right-associative
            text = f"{_fmt_expr(expr.left, 8)}**{_fmt_expr(expr.right, 7)}"
        else:
            # "||" needs spaces: |a|||b| would re-lex as length bars.
            op = " || " if expr.op == "||" else expr.op
            text = (f"{_fmt_expr(expr.left, prec)}{op}"
                    f"{_fmt_expr(expr.right, prec + 1)}")
        return f"({text})" if prec < parent_prec else text
    raise AssertionError(f"cannot format {expr!r}")


def _fmt_block(body) -> str:
    return "{" + ";".join(_fmt_stmt(stmt) for stmt in body) + "}"


def _fmt_type(t) -> str:
    if "<" in t and t.endswith(">"):
        base, _, inner = t.partition("<")
        return base + "<" + ",".join(
            _fmt_type(x) for x in _split_type_args(inner[:-1])) + ">"
    return TYPE_CODE.get(t, t)


def _fmt_stmt(stmt) -> str:
    if isinstance(stmt, StructDef):
        if stmt.name.startswith("%"):
            parts = []
            for n, t in stmt.fields:
                if n.startswith("+"):
                    parts.append(n)
                else:
                    pstr, _, ret = t.partition(">")
                    ptypes = ",".join(_fmt_type(x) for x in pstr.split(",") if x)
                    parts.append(f"{n}({ptypes}):{_fmt_type(ret)}")
            return f"%{stmt.name}{{{','.join(parts)}}}"
        fields = ",".join(n if n.startswith("+")
                          else f"{n}:{_fmt_type(t)}"
                          for n, t in stmt.fields)
        return f"%{stmt.name}{{{fields}}}"
    if isinstance(stmt, GlobalDecl):
        return "*" + ",".join(stmt.names)
    if isinstance(stmt, Import):
        return f'&"{stmt.path}"'
    if isinstance(stmt, Match):
        parts = []
        for patterns, body in stmt.cases:
            parts.append(",".join(_fmt_expr(p) for p in patterns)
                         + _fmt_block(body))
        if stmt.default_body:
            parts.append(":" + _fmt_block(stmt.default_body))
        return f"?={_fmt_expr(stmt.subject)}{{{''.join(parts)}}}"
    if isinstance(stmt, FieldAssign):
        op = ":=" if stmt.op == "=" else stmt.op
        return f"{_fmt_expr(stmt.target)}{op}{_fmt_expr(stmt.value)}"
    if isinstance(stmt, FuncDef):
        shown = stmt.params[1:] if "." in stmt.name else stmt.params
        params = ",".join(
            name + (f":{_fmt_type(ann)}" if ann else "")
            for name, ann in shown)
        ret = f":{_fmt_type(stmt.return_annotation)}" if stmt.return_annotation else ""
        return f"${stmt.name}({params}){ret}{_fmt_block(stmt.body)}"
    if isinstance(stmt, Assign):
        ann = f":{_fmt_type(stmt.annotation)}" if stmt.annotation else ""
        op = ":=" if stmt.op == "=" else stmt.op
        return f"{stmt.name}{ann}{op}{_fmt_expr(stmt.value)}"
    if isinstance(stmt, IndexAssign):
        op = ":=" if stmt.op == "=" else stmt.op
        return f"{_fmt_expr(stmt.base, 8)}[{_fmt_expr(stmt.index)}]{op}{_fmt_expr(stmt.value)}"
    if isinstance(stmt, PushStmt):
        return f"{_fmt_expr(stmt.base, 8)}<<{_fmt_expr(stmt.value)}"
    if isinstance(stmt, Print):
        parts = []
        for v in stmt.values:
            text = _fmt_expr(v)
            if isinstance(v, UnaryOp) and v.op == "!":
                text = f"({text})"  # !! would lex as break
            parts.append(text)
        return "!" + ",".join(parts)
    if isinstance(stmt, If):
        text = f"?{_fmt_expr(stmt.cond)}{_fmt_block(stmt.then_body)}"
        if stmt.else_body:
            if len(stmt.else_body) == 1 and isinstance(stmt.else_body[0], If):
                text += ":" + _fmt_stmt(stmt.else_body[0])
            else:
                text += ":" + _fmt_block(stmt.else_body)
        return text
    if isinstance(stmt, While):
        return f"~{_fmt_expr(stmt.cond)}{_fmt_block(stmt.body)}"
    if isinstance(stmt, ForRange):
        step = f";{_fmt_expr(stmt.step)}" if stmt.step is not None else ""
        return (f"@{stmt.var}:{_fmt_expr(stmt.start, 5)}.."
                f"{_fmt_expr(stmt.end, 5)}{step}{_fmt_block(stmt.body)}")
    if isinstance(stmt, ForEach):
        return f"@{stmt.var}:{_fmt_expr(stmt.iterable)}{_fmt_block(stmt.body)}"
    if isinstance(stmt, Return):
        return "^" + (_fmt_expr(stmt.value) if stmt.value is not None else "")
    if isinstance(stmt, Break):
        return "!!"
    if isinstance(stmt, Continue):
        return "~~"
    if isinstance(stmt, Exit):
        return "^^" + (_fmt_expr(stmt.value) if stmt.value is not None else "")
    if isinstance(stmt, Try):
        text = "??" + _fmt_block(stmt.body)
        if stmt.handler:
            text += ":" + _fmt_block(stmt.handler)
        return text
    if isinstance(stmt, ExprStmt):
        v = stmt.value
        if isinstance(v, Call) and v.func == "push" and len(v.args) == 2 \
                and isinstance(v.args[0], Name):
            return f"{v.args[0].id}<<{_fmt_expr(v.args[1])}"
        return _fmt_expr(v)
    raise AssertionError(f"cannot format {stmt!r}")


def _read_source(path) -> str:
    try:
        data = Path(path).read_bytes()
    except OSError:
        raise KshanaError(f"file nahi mili: {path}", filename=str(path))
    if b"\x00" in data:
        raise KshanaError("source file UTF-8 nahi hai (NUL byte mila)",
                          filename=str(path))
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise KshanaError("source file UTF-8 nahi hai", filename=str(path))


def _pkg_entry(name: str):
    home = os.environ.get("HOME", "")
    if not home or not _valid_pkg_name(name):
        return None
    root = (Path(home) / ".kshana" / "packages").resolve()
    base = root / name
    for cand in (f"{name}.ksh", "main.ksh", "lib.ksh", "index.ksh"):
        f = base / cand
        # entry symlink must stay inside the package dir (v8.52:
        # a planted entry symlink used to import code from anywhere)
        if f.is_file() and f.resolve().parent == base:
            return f
    return None


_PKG_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_PKG_RESERVED = {"con", "prn", "aux", "nul"} | \
    {f"com{i}" for i in range(1, 10)} | {f"lpt{i}" for i in range(1, 10)}


def _valid_pkg_name(name: str) -> bool:
    if not name or len(name) > 128 or ".." in name:
        return False
    if name.split(".")[0].lower() in _PKG_RESERVED:
        return False
    return bool(_PKG_NAME_RE.match(name))



def _stdlib_dirs():
    """v8.53 first-run audit: &"stdlib/kjson.ksh" used to resolve
    ONLY relative to the importing file, so a program outside the
    repo root (or an installed binary with stdlib in
    share/kshana/stdlib, e.g. Termux) could not import any stdlib
    module. Relative path still wins; then $KSHANA_STDLIB,
    exe-relative stdlib/ and ../share/kshana/stdlib,
    ~/.kshana/stdlib, ~/.local/share/kshana/stdlib, ./stdlib.
    Same order in self/cli.ksh stdlibdirs()."""
    out = []
    env_dir = os.environ.get("KSHANA_STDLIB", "")
    if env_dir:
        out.append(Path(env_dir))
    exe = Path(sys.argv[0]) if sys.argv and sys.argv[0] else Path("kshana")
    if "/" not in str(exe):
        found = shutil.which(str(exe))
        exe = Path(found) if found else Path.cwd() / exe
    exe_dir = exe.resolve().parent
    # bootstrap/compiler.py run directly: repo root is two levels up
    out += [exe_dir / "stdlib",
            exe_dir.parent / "share" / "kshana" / "stdlib",
            exe_dir.parent / "stdlib",
            exe_dir.parent.parent / "stdlib"]
    home = Path.home()
    if str(home) and str(home) != ".":
        out += [home / ".kshana" / "stdlib",
                home / ".local" / "share" / "kshana" / "stdlib"]
    out.append(Path.cwd() / "stdlib")
    seen, uniq = set(), []
    for d in out:
        if str(d) not in seen:
            seen.add(str(d)); uniq.append(d)
    return uniq


def _stdlib_dir():
    for d in _stdlib_dirs():
        try:
            if d.is_dir() and any(d.glob("*.ksh")):
                return d
        except OSError:
            continue
    return None

def _resolve_import(path: str, base: Path):
    if path.startswith("pkg:"):
        rest = path[4:]
        name, _, sub = rest.partition("/")
        home = os.environ.get("HOME", "")
        pkg_root = (Path(home) / ".kshana" / "packages").resolve()
        if not _valid_pkg_name(name):
            return pkg_root / "__invalid_pkg_name__"
        if sub:
            # sub-path must stay inside the package directory
            if "\\" in sub or sub.startswith("/"):
                return pkg_root / "__invalid_pkg_name__"
            target = (pkg_root / name / sub).resolve()
            if pkg_root / name not in target.parents and \
                    target != pkg_root / name:
                return pkg_root / "__invalid_pkg_name__"
            return target
        entry = _pkg_entry(name)
        if entry is not None:
            return entry
        cand = pkg_root / name / f"{name}.ksh"
        if cand.exists() and cand.resolve().parent != pkg_root / name:
            return pkg_root / "__invalid_pkg_name__"
        return cand
    rel = (base / path).resolve()
    if rel.is_file():
        return rel
    if path.startswith("stdlib/"):
        rest = path[7:]
        if rest and "\\" not in rest:
            for d in _stdlib_dirs():
                target = (d / rest).resolve()
                if target.is_file() and d.resolve() in target.parents:
                    return target
    return rel


def _expand_imports(program: Program, filename: str,
                    seen: set, stack: list) -> Program:
    """Splice &"path.ksh" modules into one program (include-once).
    Paths resolve relative to the importing file.  Cycles and missing
    files are structured E206/E901 errors."""
    base = Path(filename).resolve().parent
    body = []
    for stmt in program.body:
        if isinstance(stmt, Import):
            target = _resolve_import(stmt.path, base)
            if not target.is_absolute():
                target = target.resolve()
            if target in stack:
                raise KshanaError(
                    f"import cycle hai: {stmt.path} khud ko import karta hai",
                    stmt.line, stmt.col, filename, code="E206",
                    hint="Remove the circular & import; modules must form a DAG.")
            if target in seen:
                continue
            if not target.is_file():
                if stmt.path.startswith("pkg:"):
                    hint = ("Install it first: kshana install <user/repo>, "
                            "then &\"pkg:name\".")
                elif stmt.path.startswith("std:"):
                    hint = ("Stdlib imports look like "
                            "&\"stdlib/kjson.ksh\" (stdlib files are "
                            "k*.ksh); there is no std: prefix. Relative "
                            "imports are &\"path.ksh\", packages "
                            "&\"pkg:name\".")
                elif stmt.path.startswith("stdlib/"):
                    hint = ("Stdlib module not found in the search path. "
                            "Run 'kshana doctor' to see where stdlib was "
                            "looked for, reinstall with ./install.sh "
                            "--prefix ~/.local, or set KSHANA_STDLIB to "
                            "the stdlib directory.")
                else:
                    hint = "Path is relative to the importing .ksh file."
                    if ":" in stmt.path or not stmt.path.endswith(".ksh"):
                        hint = ("Canonical import forms: "
                                "&\"relative/path.ksh\", "
                                "&\"stdlib/kjson.ksh\", &\"pkg:name\".")
                    try:
                        nearby = sorted(q.name for q in base.iterdir()
                                        if q.is_file()
                                        and q.name.endswith(".ksh"))
                    except OSError:
                        nearby = []
                    if nearby and len(nearby) <= 10:
                        hint += (" Nearby .ksh files: "
                                 + ", ".join(nearby) + ".")
                raise KshanaError(f"import file nahi mili: {stmt.path}",
                                  stmt.line, stmt.col, filename, code="E901",
                                  hint=hint)
            seen.add(target)
            sub_src = _read_source(target)
            sub = Parser(Lexer(sub_src, str(target)).tokenize(),
                         str(target)).parse_program()
            body.extend(_expand_imports(sub, str(target), seen,
                                        stack + [target]).body)
        else:
            body.append(stmt)
    return Program(body=body, line=1)


def load_program(source: str, filename: str) -> Program:
    program = Parser(Lexer(source, filename).tokenize(), filename).parse_program()
    root = Path(filename).resolve()
    return _expand_imports(program, filename, {root}, [root])




# --------------------------------------------------------------------------
# Generics: $id<T>(x:T):T monomorphization (v6.7), extended in v6.8 with
# return-context inference, generic methods ($Point.pick<T>), generic
# structs (%Box<T>{v:T}, Box<i> types, $Box<T>.get():T methods).
# Templates are cloned per instantiation before analysis; the template
# itself is removed (never type-checked or codegen'd, like a C++ template
# that is never instantiated). Type arguments are inferred syntactically
# from call arguments (literals, array/map/struct literals, annotated
# variables/parameters, index/field, calls to annotated functions or
# known-return builtins) and, when that is not enough, from the expected
# type at the use site: an annotated assignment (xs:as:=empty()), a
# return statement in an annotated function, or an argument passed to an
# annotated parameter. Mangled names are id__i / first__as / Box__i /
# Point_pick__i; clones are appended in discovery order (children first).
# The self-hosted compiler mirrors this exactly (analyze.ksh).
# --------------------------------------------------------------------------
_GENERIC_BUILTIN_RET = {
    "tcprecv": "string", "tcprecvb": "ai", "tcpsendb": "int", "tcperr": "string", "uat": "string",
    "uchr": "string", "uslice": "string", "ulen": "int", "ucode": "int",
    "await": "int", "futrace": "int", "fut": "ui", "awaitt": "ai",
    "futall": "ai", "ts": "string", "ti": "int", "tf": "float",
    "fr": "string", "rd": "string", "rln": "string", "sp": "as",
    "args": "as", "ls": "as", "jarr": "as", "jkeys": "as",
    "futs": "us", "awaits": "string", "awaitts": "as", "futsall": "as",
    "futsrace": "string", "sqlquery": "as", "hreq": "string",
    "tlsrecv": "string", "tlserr": "string", "sqlerr": "string",
    "tlssendb": "int", "tlsrecvb": "ai", "zdef": "ai", "zinf": "ai", "zdefl": "ai", "zinfl": "ai",
    "tcprecvt": "string", "tlsrecvt": "string", "tcprecvbt": "ai", "tlsrecvbt": "ai",
    "h2get": "string", "h2post": "string", "h2req": "string",
    "h2ver": "string", "h2last": "string", "tlsalpn": "string",
    "assert": "bool", "assertm": "bool",
    "csprng": "ai", "csprnghex": "string", "csprngb64": "string",
    "udpconnect": "int", "udpbind": "int", "udpsendb": "int",
    "udpsendto": "int", "udprecvb": "ai", "udpclose": "bool",
    "udperr": "string", "tlsstart": "int", "tlsstarti": "int",
}


def _split_type_args(s: str) -> list:
    """Split 'int,Box<string>,ai' at top-level commas."""
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch == "<":
            depth += 1
        elif ch == ">":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur:
        out.append(cur)
    return out


def _gen_code(t: str) -> str:
    """Mangle a type for clone names: int->i, Box<int>->Box__i, ai->ai."""
    if "<" in t and t.endswith(">"):
        base, _, inner = t.partition("<")
        return base + "__" + "_".join(
            _gen_code(x) for x in _split_type_args(inner[:-1]))
    return TYPE_CODE.get(t, t)


def _gen_elem(t: str) -> str:
    if t in ELEM_TYPE:
        return ELEM_TYPE[t]
    return t[1:] if len(t) >= 2 else "unknown"


def _gen_resolved(t) -> bool:
    """True when no generic type parameter (single Capital) remains."""
    if not t:
        return True
    if len(t) == 1 and t.isupper():
        return False
    if "<" in t and t.endswith(">"):
        inner = t.partition("<")[2][:-1]
        return all(_gen_resolved(x) for x in _split_type_args(inner))
    if len(t) >= 2 and t[0] in ("a", "m", "n", "r", "u"):
        return _gen_resolved(_gen_elem(t))
    return True


def _gen_subst_type(t, subst: dict):
    if not t:
        return t
    if t in subst:
        return subst[t]
    if "<" in t and t.endswith(">"):
        base, _, inner = t.partition("<")
        inners = [_gen_subst_type(x, subst)
                  for x in _split_type_args(inner[:-1])]
        if all(_gen_resolved(x) for x in inners):
            return base + "__" + "_".join(_gen_code(x) for x in inners)
        return base + "<" + ",".join(inners) + ">"
    if len(t) >= 2 and t[0] in ("a", "m", "n", "r", "u"):
        inner = _gen_subst_type(_gen_elem(t), subst)
        if inner == _gen_elem(t):
            return t
        return t[0] + _gen_code(inner)
    return t


def _gen_decode_code(code: str) -> str:
    return {"i": "int", "f": "float", "s": "string", "b": "bool",
            "v": "void"}.get(code, code)


def _gen_match(pattern, actual, tps, subst, node, filename, clones=None):
    if not pattern or not actual or actual == "unknown":
        return
    if pattern in tps:
        if pattern in subst and subst[pattern] != actual:
            raise KshanaError(
                f"generic type parameter '{pattern}' ke do type hain: "
                f"{subst[pattern]} aur {actual}", node.line, node.col,
                filename, hint="Ek hi call mein ek type parameter ka ek "
                "hi type hona chahiye.")
        subst[pattern] = actual
        return
    if "<" in pattern and pattern.endswith(">"):
        base, _, inner = pattern.partition("<")
        inners = _split_type_args(inner[:-1])
        actual_inners = None
        if clones and actual in clones and clones[actual][0] == base:
            actual_inners = list(clones[actual][1])
        elif actual.startswith(base + "__"):
            codes = actual[len(base) + 2:].split("_")
            if len(codes) == len(inners):
                actual_inners = [_gen_decode_code(c) for c in codes]
        elif "<" in actual and actual.endswith(">") \
                and actual.partition("<")[0] == base:
            actual_inners = _split_type_args(
                actual.partition("<")[2][:-1])
        if actual_inners is not None:
            for p_in, a_in in zip(inners, actual_inners):
                _gen_match(p_in, a_in, tps, subst, node, filename, clones)
        return
    if len(pattern) >= 2 and pattern[0] in ("a", "m", "n", "r", "u") \
            and len(actual) >= 2 and actual[0] == pattern[0]:
        _gen_match(_gen_elem(pattern), _gen_elem(actual), tps, subst,
                   node, filename, clones)


def _expand_generics(program: Program, filename: str) -> Program:
    import copy as _copy
    templates: dict[str, FuncDef] = {}       # base -> generic fn/method
    struct_templates: dict[str, StructDef] = {}
    gstruct_methods: list = []               # $Box<T>.get():T templates
    for stmt in program.body:
        if isinstance(stmt, FuncDef) and "<" in stmt.name:
            if "." in stmt.name and "<" in stmt.name.split(".", 1)[0]:
                gstruct_methods.append(stmt)
                continue
            base = stmt.name.split("<", 1)[0]
            if base in templates:
                raise KshanaError(
                    f"generic function '{base}' do baar define hua hai",
                    stmt.line, stmt.col, filename)
            templates[base] = stmt
        elif isinstance(stmt, StructDef) and "<" in stmt.name \
                and not stmt.name.startswith("%"):
            base = stmt.name.split("<", 1)[0]
            if base in struct_templates:
                raise KshanaError(
                    f"generic struct '{base}' do baar define hua hai",
                    stmt.line, stmt.col, filename)
            struct_templates[base] = stmt
    if not templates and not struct_templates and not gstruct_methods:
        return program

    def tps_of(name: str) -> list:
        inner = name[name.rindex("<") + 1:-1] if name.endswith(">") else ""
        return _split_type_args(inner) if inner else []

    def is_template(stmt) -> bool:
        return (isinstance(stmt, FuncDef) and "<" in stmt.name) or \
            (isinstance(stmt, StructDef) and "<" in stmt.name
             and not stmt.name.startswith("%"))

    var_ann: dict[str, str] = {}
    fn_ret: dict[str, str] = {}
    fn_params: dict[str, list] = {}
    struct_fields: dict[str, list] = {}
    struct_clones: dict[str, tuple] = {}     # Box__i -> (Box, [int])
    fn_clones: set = set()
    deferred: list = []
    changed = [False]

    def walk(node):
        yield node
        for v in vars(node).values() if hasattr(node, "__dict__") else []:
            if isinstance(v, Node):
                yield from walk(v)
            elif isinstance(v, list):
                for item in v:
                    if isinstance(item, Node):
                        yield from walk(item)
                    elif isinstance(item, tuple):
                        for sub in item:
                            if isinstance(sub, Node):
                                yield from walk(sub)

    def normalize_ann(t, node=None):
        """Box<int> -> Box__i (instantiating the struct clone);
        aBox<int> -> aBox__i. Unresolved Box<T> stays as-is."""
        if not t or "<" not in t or not _gen_resolved(t):
            return t
        if t[0] in ("a", "m", "n", "r", "u") and not t[0].isupper() \
                and "<" in t[1:]:
            return t[0] + _gen_code(normalize_ann(t[1:], node))
        base, _, inner = t.partition("<")
        inners = [normalize_ann(x, node)
                  for x in _split_type_args(inner[:-1])]
        if base in struct_templates:
            return instantiate_struct(base, inners, node)
        return base + "__" + "_".join(_gen_code(x) for x in inners)

    def instantiate_struct(base, types, node):
        clone = base + "__" + "_".join(_gen_code(x) for x in types)
        if clone in struct_clones:
            return clone
        tmpl = struct_templates[base]
        tps = _split_type_args(
            tmpl.name.split("<", 1)[1].split(">", 1)[0])
        subst = dict(zip(tps, types))
        struct_clones[clone] = (base, list(types))
        clone_def = _copy.deepcopy(tmpl)
        impl = tmpl.name.partition(">:")[2]
        clone_def.name = clone + (":" + impl if impl else "")
        clone_def.fields = [
            (f, ft if f.startswith("+")
             else normalize_ann(_gen_subst_type(ft, subst), node))
            for f, ft in tmpl.fields]
        program.body.append(clone_def)
        struct_fields[clone] = clone_def.fields
        changed[0] = True
        # Methods defined on the generic struct clone along with it.
        for m in list(gstruct_methods):
            owner_part, _, method_part = m.name.partition(".")
            if owner_part.split("<", 1)[0] != base:
                continue
            mname = method_part.split("<", 1)[0]
            clone_fn = _copy.deepcopy(m)
            clone_fn.params = [
                (pn, clone if pn == "self"
                 else normalize_ann(_gen_subst_type(pa, subst), node)
                 if pa else pa)
                for pn, pa in m.params]
            clone_fn.return_annotation = normalize_ann(
                _gen_subst_type(m.return_annotation, subst), node) \
                if m.return_annotation else None
            for sub in walk(clone_fn):
                if isinstance(sub, Assign) and sub.annotation:
                    sub.annotation = normalize_ann(
                        _gen_subst_type(sub.annotation, subst), node)
                elif isinstance(sub, StructLit) and sub.name == base:
                    sub.name = clone
            clone_fn.return_type = "unknown"
            clone_fn.param_types = []
            if "<" in method_part:
                clone_fn.name = clone + "." + method_part
                templates[clone + "." + mname] = clone_fn
            else:
                clone_fn.name = clone + "." + mname
                program.body.append(clone_fn)
                fn_params[clone_fn.name] = [pa for _, pa in clone_fn.params]
                if clone_fn.return_annotation:
                    fn_ret[clone_fn.name] = clone_fn.return_annotation
        return clone

    def syntactic_type(expr) -> str:
        if isinstance(expr, Literal):
            return expr.type_name
        if isinstance(expr, Name):
            return var_ann.get(expr.id, "unknown")
        if isinstance(expr, StructLit):
            if expr.name in struct_templates:
                tmpl = struct_templates[expr.name]
                tps = _split_type_args(
                    tmpl.name.split("<", 1)[1].split(">", 1)[0])
                subst: dict = {}
                try:
                    for (_f, ft), arg in zip(tmpl.fields, expr.values):
                        _gen_match(ft, syntactic_type(arg), tps, subst,
                                   expr, filename, struct_clones)
                except KshanaError:
                    return "unknown"
                if all(t in subst for t in tps):
                    return expr.name + "__" + "_".join(
                        _gen_code(subst[t]) for t in tps)
                return "unknown"
            return expr.name
        if isinstance(expr, Field):
            bt = syntactic_type(expr.base)
            fields = None
            if bt in struct_clones:
                base, types = struct_clones[bt]
                tmpl = struct_templates[base]
                tps = _split_type_args(
                    tmpl.name.split("<", 1)[1].split(">", 1)[0])
                subst = dict(zip(tps, types))
                fields = [(f, _gen_subst_type(ft, subst))
                          for f, ft in tmpl.fields]
            elif bt in struct_fields:
                fields = struct_fields[bt]
            if fields:
                for fname, ftype in fields:
                    if fname == expr.field_name:
                        return normalize_ann(ftype, expr)
            return "unknown"
        if isinstance(expr, Length):
            return "int"
        if isinstance(expr, ArrayLit):
            if not expr.elements:
                return "unknown"
            elem = syntactic_type(expr.elements[0])
            for e in expr.elements[1:]:
                if syntactic_type(e) != elem:
                    return "unknown"
            if elem == "unknown":
                return "unknown"
            return "a" + _gen_code(elem)
        if isinstance(expr, MapLit):
            if not expr.values:
                return "unknown"
            val = syntactic_type(expr.values[0])
            for e in expr.values[1:]:
                if syntactic_type(e) != val:
                    return "unknown"
            if val == "unknown":
                return "unknown"
            kt = syntactic_type(expr.keys[0]) if expr.keys else "string"
            return ("n" if kt in ("int", "bool") else "m") + _gen_code(val)
        if isinstance(expr, Index):
            bt = syntactic_type(expr.base)
            if len(bt) >= 2 and bt[0] in ("a", "m", "n", "r"):
                return _gen_elem(bt)
            return "string" if bt == "string" else "unknown"
        if isinstance(expr, Slice):
            return syntactic_type(expr.base)
        if isinstance(expr, Call):
            if expr.func.startswith(".") and expr.args:
                owner = syntactic_type(expr.args[0])
                key = owner + expr.func
                if key in fn_ret:
                    return fn_ret[key]
                if key in templates:
                    return generic_call_type(templates[key], expr.args)
                return "unknown"
            if expr.func in fn_ret:
                return fn_ret[expr.func]
            if expr.func in templates:
                return generic_call_type(templates[expr.func], expr.args)
            return _GENERIC_BUILTIN_RET.get(expr.func, "unknown")
        if isinstance(expr, BinOp):
            lt, rt = syntactic_type(expr.left), syntactic_type(expr.right)
            if expr.op == "+" and "string" in (lt, rt):
                return "string"
            if expr.op in ("==", "!=", "<", "<=", ">", ">=", "&&", "||"):
                return "bool"
            if "float" in (lt, rt):
                return "float"
            if lt == "int" and rt == "int":
                return "int"
            return "unknown"
        if isinstance(expr, UnaryOp):
            if expr.op == "!":
                return "bool"
            return syntactic_type(expr.operand)
        return "unknown"

    def generic_call_type(tmpl, args) -> str:
        tps = tps_of(tmpl.name)
        subst: dict = {}
        try:
            for (_pn, pann), arg in zip(tmpl.params, args):
                _gen_match(pann, syntactic_type(arg), tps, subst,
                           tmpl, filename, struct_clones)
        except KshanaError:
            return "unknown"
        if all(t in subst for t in tps) and tmpl.return_annotation:
            return normalize_ann(
                _gen_subst_type(tmpl.return_annotation, subst), tmpl)
        return "unknown"

    # Syntactic environment: annotated vars/params + annotated returns.
    for stmt in program.body:
        if isinstance(stmt, StructDef) and not stmt.name.startswith("%"):
            base = stmt.name.split("<", 1)[0].split(":", 1)[0]
            struct_fields[base if "<" in stmt.name
                          else stmt.name.split(":", 1)[0]] = stmt.fields
        if isinstance(stmt, FuncDef) and not is_template(stmt):
            fn_params[stmt.name] = [pa for _, pa in stmt.params]
            if stmt.return_annotation:
                fn_ret[stmt.name] = stmt.return_annotation
        for node in walk(stmt):
            if isinstance(node, Assign) and node.annotation:
                var_ann[node.name] = normalize_ann(node.annotation, node)
    for stmt in program.body:
        if isinstance(stmt, FuncDef) and not is_template(stmt):
            for pname, pann in stmt.params:
                if pann:
                    var_ann[pname] = normalize_ann(pann, stmt)
    for stmt in program.body:
        for node in walk(stmt):
            if isinstance(node, Assign) and not node.annotation \
                    and node.name not in var_ann:
                t = syntactic_type(node.value)
                if t != "unknown":
                    var_ann[node.name] = t

    def clone_function(tmpl, subst, mangled, node):
        if mangled in fn_clones:
            return
        fn_clones.add(mangled)
        clone = _copy.deepcopy(tmpl)
        clone.name = mangled
        clone.params = [(pn, normalize_ann(
            _gen_subst_type(pa, subst), node) if pa else pa)
            for pn, pa in tmpl.params]
        clone.return_annotation = normalize_ann(
            _gen_subst_type(tmpl.return_annotation, subst), node) \
            if tmpl.return_annotation else None
        for sub in walk(clone):
            if isinstance(sub, Assign) and sub.annotation:
                sub.annotation = normalize_ann(
                    _gen_subst_type(sub.annotation, subst), node)
        clone.return_type = "unknown"
        clone.param_types = []
        program.body.append(clone)
        fn_params[mangled] = [pa for _, pa in clone.params]
        if clone.return_annotation:
            fn_ret[mangled] = clone.return_annotation
        changed[0] = True

    def expand_call(node, expected):
        is_method = node.func.startswith(".") and bool(node.args)
        if is_method:
            owner = syntactic_type(node.args[0])
            base = owner + node.func
        else:
            base = node.func
        tmpl = templates.get(base)
        if tmpl is None:
            return
        tps = tps_of(tmpl.name)
        if len(node.args) != len(tmpl.params):
            shown = len(node.args) - 1 if is_method else len(node.args)
            want = len(tmpl.params) - 1 if is_method else len(tmpl.params)
            raise KshanaError(
                f"generic function '{base}' ko {want} argument chahiye, "
                f"{shown} diye", node.line, node.col, filename)
        subst: dict = {}
        for (_pn, pann), arg in zip(tmpl.params, node.args):
            _gen_match(pann, syntactic_type(arg), tps, subst,
                       node, filename, struct_clones)
        missing = [t for t in tps if t not in subst]
        if missing and expected and tmpl.return_annotation:
            _gen_match(tmpl.return_annotation, expected, tps, subst,
                       node, filename, struct_clones)
            missing = [t for t in tps if t not in subst]
        if missing:
            deferred.append(("fn", node, base, missing))
            return
        mangled = base.replace(".", "_") + "__" + "_".join(
            _gen_code(subst[t]) for t in tps)
        node.func = mangled
        changed[0] = True
        clone_function(tmpl, subst, mangled, node)

    def expand_structlit(node, expected):
        if node.name not in struct_templates:
            return
        tmpl = struct_templates[node.name]
        tps = _split_type_args(
            tmpl.name.split("<", 1)[1].split(">", 1)[0])
        subst: dict = {}
        for (_f, ft), arg in zip(tmpl.fields, node.values):
            _gen_match(ft, syntactic_type(arg), tps, subst,
                       node, filename, struct_clones)
        missing = [t for t in tps if t not in subst]
        if missing and expected:
            _gen_match(node.name + "<" + ",".join(tps) + ">", expected,
                       tps, subst, node, filename, struct_clones)
            missing = [t for t in tps if t not in subst]
        if missing:
            deferred.append(("struct", node, node.name, missing))
            return
        node.name = instantiate_struct(
            node.name, [subst[t] for t in tps], node)
        changed[0] = True

    def param_anns_for(node):
        if node.func.startswith(".") and node.args:
            owner = syntactic_type(node.args[0])
            key = owner + node.func
            if key in fn_params:
                return fn_params[key]
            if key in templates:
                return [pa for _, pa in templates[key].params]
            return []
        if node.func in fn_params:
            return fn_params[node.func]
        if node.func in templates:
            return [pa for _, pa in templates[node.func].params]
        return []

    def walk_node(node, expected="", cur_ret=""):
        if isinstance(node, Assign):
            exp = node.annotation or var_ann.get(node.name, "")
            if exp:
                exp = normalize_ann(exp, node)
            walk_node(node.value, exp, cur_ret)
            if node.annotation:
                ann = normalize_ann(node.annotation, node)
                if ann in struct_templates and \
                        isinstance(node.value, StructLit) and \
                        node.value.name.startswith(ann + "__"):
                    ann = node.value.name
                if ann != node.annotation:
                    node.annotation = ann
                    changed[0] = True
                var_ann[node.name] = ann
            return
        if isinstance(node, Return):
            if node.value is not None:
                walk_node(node.value, cur_ret, cur_ret)
            return
        if isinstance(node, Call):
            anns = param_anns_for(node)
            for i, arg in enumerate(node.args):
                pann = anns[i] if i < len(anns) else ""
                walk_node(arg, pann if pann and _gen_resolved(pann)
                          else "", cur_ret)
            expand_call(node, expected)
            return
        if isinstance(node, StructLit):
            fields = struct_fields.get(node.name, [])
            for i, arg in enumerate(node.values):
                ft = fields[i][1] if i < len(fields) else ""
                walk_node(arg, ft if ft and _gen_resolved(ft) else "",
                          cur_ret)
            expand_structlit(node, expected)
            return
        if isinstance(node, ArrayLit):
            elem_exp = _gen_elem(expected) if len(expected) >= 2 \
                and expected[0] == "a" else ""
            for e in node.elements:
                walk_node(e, elem_exp, cur_ret)
            return
        if isinstance(node, MapLit):
            val_exp = _gen_elem(expected) if len(expected) >= 2 \
                and expected[0] in ("m", "n") else ""
            for k in node.keys:
                walk_node(k, "", cur_ret)
            for v in node.values:
                walk_node(v, val_exp, cur_ret)
            return
        if isinstance(node, BinOp):
            walk_node(node.left, expected if node.op == "+" else "",
                      cur_ret)
            walk_node(node.right, expected if node.op == "+" else "",
                      cur_ret)
            return
        for v in vars(node).values() if hasattr(node, "__dict__") else []:
            if isinstance(v, Node):
                walk_node(v, "", cur_ret)
            elif isinstance(v, list):
                for item in v:
                    if isinstance(item, Node):
                        walk_node(item, "", cur_ret)
                    elif isinstance(item, tuple):
                        for sub in item:
                            if isinstance(sub, Node):
                                walk_node(sub, "", cur_ret)

    for _round in range(64):
        changed[0] = False
        deferred.clear()
        for stmt in list(program.body):
            if is_template(stmt):
                continue
            if isinstance(stmt, FuncDef):
                new_params = [(pn, normalize_ann(pa, stmt) if pa else pa)
                              for pn, pa in stmt.params]
                if new_params != stmt.params:
                    stmt.params = new_params
                    changed[0] = True
                if stmt.return_annotation:
                    rann = normalize_ann(stmt.return_annotation, stmt)
                    if rann != stmt.return_annotation:
                        stmt.return_annotation = rann
                        changed[0] = True
                for pn, pa in stmt.params:
                    if pa:
                        var_ann[pn] = pa
                for sub in walk(stmt):
                    if isinstance(sub, Assign) and sub.annotation:
                        var_ann[sub.name] = normalize_ann(
                            sub.annotation, sub)
                for sub in stmt.body:
                    walk_node(sub, "", stmt.return_annotation or "")
            elif isinstance(stmt, StructDef):
                if not stmt.name.startswith("%"):
                    new_fields = [
                        (f, normalize_ann(ft, stmt)
                         if not f.startswith("+") else ft)
                        for f, ft in stmt.fields]
                    if new_fields != stmt.fields:
                        stmt.fields = new_fields
                        changed[0] = True
                        struct_fields[stmt.name.split(":", 1)[0]] = \
                            new_fields
            else:
                walk_node(stmt)
        if not changed[0]:
            break
    if deferred:
        kind, node, base, missing = deferred[0]
        if kind == "struct":
            raise KshanaError(
                f"generic struct '{base}' ka type parameter "
                f"{', '.join(missing)} infer nahi hua",
                node.line, node.col, filename,
                hint=f"Field value annotate karo ya type likho, "
                     f"jaise x:{base}<i>:={base}{{...}}.")
        raise KshanaError(
            f"generic function '{base}' ka type parameter "
            f"{', '.join(missing)} infer nahi hua",
            node.line, node.col, filename,
            hint="Argument ko annotate karo (x:ai:=[...]), literal do, "
                 "ya expected type do (xs:as:=f()).")
    # Bare generic-struct annotation with no instantiation context.
    for stmt in program.body:
        if is_template(stmt):
            continue
        anns = []
        if isinstance(stmt, FuncDef):
            anns = [pa for _, pa in stmt.params if pa]
            if stmt.return_annotation:
                anns.append(stmt.return_annotation)
        for node in walk(stmt):
            if isinstance(node, Assign) and node.annotation:
                anns.append(node.annotation)
        for ann in anns:
            if ann in struct_templates:
                raise KshanaError(
                    f"generic struct '{ann}' ka type parameter "
                    "infer nahi hua", stmt.line, stmt.col, filename,
                    hint=f"Type likho, jaise {ann}<i> ya {ann}<s>.")
    program.body = [s for s in program.body if not is_template(s)]
    return program


# Deprecated spellings (v7.5): legacy Hinglish keywords + sach/jhooth.
# They still compile (backward compat) but `check` warns W210 and
# --strict rejects them; `kshana migrate --write` rewrites them.
DEPRECATED_WORDS = {
    "kaam": "$", "wapas": "^", "agar": "?", "warna": ":", "jabtak": "~",
    "dohrao": "@", "in": ":", "bolo": "!", "sach": "true",
    "jhooth": "false", "aur": "&&", "ya": "||", "nahi": "!",
    "roko": "!!", "jaari": "~~", "kadam": ";step",
}


def deprecation_warnings(source: str, filename: str) -> list[dict]:
    """W210 for each deprecated spelling in the main source file."""
    out = []
    try:
        tokens = Lexer(source, filename).tokenize()
    except KshanaError:
        return out
    for tok in tokens:
        if isinstance(tok.value, str) and tok.kind != "STRING" \
                and tok.value in DEPRECATED_WORDS:
            out.append({
                "code": "W210",
                "message": f"'{tok.value}' deprecated hai; canonical "
                           f"'{DEPRECATED_WORDS[tok.value]}' use karo "
                           f"(kshana migrate se auto-fix)",
                "line": tok.line, "col": tok.col,
                "hint": "Run: kshana migrate --write <file.ksh>"})
    return out


def analyze(source: str, filename: str):
    program = _expand_generics(load_program(source, filename), filename)
    analyzer = Analyzer(program, filename)
    analyzer.collect()
    analyzer.infer()
    analyzer.check()
    analyzer.warnings.extend(deprecation_warnings(source, filename))
    return program, analyzer


def migrate_source(source: str, filename: str):
    """Migration tool (v7.5): rewrite legacy/non-canonical source to
    canonical form. Returns (migrated, changes) where changes is the
    list of canonical-form violations found (strict set: aliases,
    Unicode symbols, '=' assignment, '>>', indent blocks, single-quote
    strings, number underscores, ++/--, ->). The migrated text is the
    formatter's canonical form (imports are inlined, like fmt), and is
    verified to analyze cleanly with zero canonical violations before
    it is returned -- migrate never writes a broken program."""
    changes = [{"line": e.line, "col": e.col, "message": e.message}
               for e in canonical_violations(source, filename, strict=True)]
    migrated = format_source(source, filename)
    analyze(migrated, filename)
    left = canonical_violations(migrated, filename, strict=True)
    if left:
        raise KshanaError(
            "migrate: canonical form verify nahi hua: " + left[0].message,
            left[0].line, left[0].col, filename)
    return migrated, changes


def _fmt_config(filename: str) -> dict:
    """Formatter config (v7.4): .kshana-fmt.json searched upward from
    the file's directory. Keys: indent (0-8, default 2 when expanding),
    expand (bool: break statement blocks onto lines), max_line (int:
    expand only top-level lines longer than this), final_newline
    (bool, default true). Unknown/invalid keys ignored. No config =
    canonical compact form, unchanged from before."""
    cfg = {}
    try:
        d = Path(filename).resolve().parent
    except Exception:  # noqa: BLE001
        return cfg
    for _ in range(32):
        cand = d / ".kshana-fmt.json"
        if cand.is_file():
            try:
                data = json.loads(cand.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    cfg = data
            except (ValueError, OSError):
                cfg = {}
            break
        if d.parent == d:
            break
        d = d.parent
    return cfg


def _fmt_expand_line(line: str, indent: int) -> str:
    """Break statement blocks in one canonical line onto indented
    lines. A brace pair is a statement block iff it contains a direct
    ';' (map/struct/interface literals and match headers do not), so
    literals stay compact and the output always re-parses."""
    # classify braces (string/comment aware)
    stack = []          # (pos, has_direct_semi)
    expand_open = set()
    expand_close = set()
    semi = set()
    i, n = 0, len(line)
    while i < n:
        c = line[i]
        if c == '"':
            i += 1
            while i < n and line[i] != '"':
                i += 2 if line[i] == "\\" else 1
        elif c == "#":
            break
        elif c == "{":
            stack.append([i, False])
        elif c == ";":
            if stack:
                stack[-1][1] = True
                semi.add(i)
        elif c == "}":
            if stack:
                pos, has = stack.pop()
                if has:
                    expand_open.add(pos)
                    expand_close.add(i)
        i += 1
    if not expand_open:
        return line
    # semis directly inside an expanded block: recompute with depth
    out = []
    depth = 0
    i = 0
    # stack of bool: is this brace expanded?
    bstack = []
    while i < n:
        c = line[i]
        if c == '"':
            j = i + 1
            while j < n and line[j] != '"':
                j += 2 if line[j] == "\\" else 1
            out.append(line[i:j + 1])
            i = j + 1
            continue
        if c == "#":
            out.append(line[i:])
            break
        if c == "{":
            exp = i in expand_open
            bstack.append(exp)
            out.append("{")
            if exp:
                depth += 1
                out.append("\n" + " " * (indent * depth))
        elif c == "}":
            exp = bstack.pop() if bstack else False
            if exp:
                depth -= 1
                out.append("\n" + " " * (indent * depth) + "}")
            else:
                out.append("}")
        elif c == ";" and bstack and bstack[-1]:
            out.append("\n" + " " * (indent * depth))
        else:
            out.append(c)
        i += 1
    return "".join(out)


def _fmt_apply_config(text: str, cfg: dict) -> str:
    expand = bool(cfg.get("expand"))
    max_line = cfg.get("max_line")
    max_line = int(max_line) if isinstance(max_line, (int, float)) \
        and max_line > 0 else 0
    if not expand and not max_line:
        if cfg.get("final_newline") is False:
            return text.rstrip("\n")
        return text
    indent = cfg.get("indent", 2)
    indent = int(indent) if isinstance(indent, (int, float)) else 2
    indent = max(0, min(8, indent))
    lines = text.rstrip("\n").split("\n")
    out = []
    for line in lines:
        if expand or (max_line and len(line) > max_line):
            out.append(_fmt_expand_line(line, indent))
        else:
            out.append(line)
    result = "\n".join(out)
    if cfg.get("final_newline") is not False:
        result += "\n"
    return result


def format_source(source: str, filename: str, cfg: dict = None) -> str:
    """Parse (any alias syntax) and emit canonical form, one top-level
    statement per line.  Imports are inlined, so the canonical form is a
    self-contained single file.  Semantic check runs too, so fmt never
    emits a program that does not compile."""
    analyze(source, filename)  # semantic check (generics expanded inside)
    program = load_program(source, filename)  # fresh: templates unexpanded
    lexer = Lexer(source, filename)
    lexer.tokenize()
    comments = lexer.comments
    parts, ci = [], 0
    for stmt in program.body:
        while ci < len(comments) and comments[ci][0] < stmt.line:
            parts.append(comments[ci][1])
            ci += 1
        parts.append(_fmt_stmt(stmt))
    while ci < len(comments):
        parts.append(comments[ci][1])
        ci += 1
    text = "\n".join(parts) + "\n"
    if cfg is None:
        cfg = _fmt_config(filename)
    return _fmt_apply_config(text, cfg)


# --------------------------------------------------------------------------
# Canonical-form verifier (one construct = one spelling)
# --------------------------------------------------------------------------
NONCANONICAL_WORDS = {
    "kaam": "$", "wapas": "^", "agar": "?", "warna": ":", "jabtak": "~",
    "dohrao": "@", "in": ":", "bolo": "!", "sach": "true", "jhooth": "false",
    "aur": "&&", "ya": "||", "nahi": "!", "roko": "!!", "jaari": "~~",
    "kadam": ";step", "if": "?", "else": ":", "while": "~", "for": "@",
    "return": "^", "print": "!", "and": "&&", "or": "||", "not": "!",
    "break": "!!", "continue": "~~", "fn": "$", "ret": "^", "exit": "^^",
    "len": "|a|", "push": "a<<v",
    "int": "i", "float": "f", "string": "s", "bool": "b", "void": "v",
}


def canonical_violations(source: str, filename: str,
                         strict: bool = False) -> list[KshanaError]:
    """Static verifier: canonical KSHANA is ASCII-sigil only, := assignment,
    { } blocks.  Aliases still compile (backward compat) but fail here."""
    errors: list[KshanaError] = []
    lexer = Lexer(source, filename)
    try:
        tokens = lexer.tokenize()
    except KshanaError as exc:
        return [exc]
    if strict:
        for line, col in lexer.single_quotes:
            errors.append(KshanaError(
                "non-canonical single-quote string; canonical hai double quote",
                line, col, filename, code="E104",
                hint='Use "text" (one construct, one spelling).'))
        for line, col in lexer.underscore_nums:
            errors.append(KshanaError(
                "non-canonical number underscore; canonical hai plain digits",
                line, col, filename, code="E104",
                hint="Write 1000000, not 1_000_000."))
        for tok in tokens:
            if tok.kind in ("++", "--"):
                errors.append(KshanaError(
                    f"non-canonical '{tok.kind}'; canonical hai '+=1'/'-=1'",
                    tok.line, tok.col, filename, code="E104",
                    hint="Use a+=1 (one construct, one spelling)."))
            elif tok.kind == "->":
                errors.append(KshanaError(
                    "non-canonical return-type '->'; canonical hai ':type'",
                    tok.line, tok.col, filename, code="E104",
                    hint="Use $f(x):i{...}."))
    for tok in tokens:
        v = tok.value
        if isinstance(v, str) and v in NONCANONICAL_WORDS and tok.kind != "STRING":
            errors.append(KshanaError(
                f"non-canonical spelling {v!r}; canonical hai {NONCANONICAL_WORDS[v]!r}",
                tok.line, tok.col, filename, code="E104",
                hint=f"Replace {v!r} with {NONCANONICAL_WORDS[v]!r} (one construct, one spelling)."))
        elif isinstance(v, str) and any(ord(ch) > 127 for ch in v) and tok.kind != "STRING":
            errors.append(KshanaError(
                f"non-canonical Unicode symbol {v!r}; ASCII sigil use karo",
                tok.line, tok.col, filename, code="E104",
                hint="Unicode glyphs split into multiple LLM tokens; use the ASCII sigil from DESIGN-AI.md."))
        elif tok.kind == "=" and v == "=":
            errors.append(KshanaError(
                "non-canonical assignment '='; canonical hai ':='",
                tok.line, tok.col, filename, code="E104",
                hint="Use := for declare/assign so == comparison is never confused."))
        elif tok.kind == "BOLO" and v == ">>":
            errors.append(KshanaError(
                "non-canonical print '>>'; canonical hai '!'",
                tok.line, tok.col, filename, code="E104", hint="Use !expr to print."))
        elif tok.kind == "INDENT":
            errors.append(KshanaError(
                "non-canonical indent block; canonical hai { } block",
                tok.line, tok.col, filename, code="E104",
                hint="Wrap the block in { } so indentation carries no meaning."))
    return errors


# --------------------------------------------------------------------------
# Driver / CLI
# --------------------------------------------------------------------------
def compile_to_c(source: str, filename: str, debug: bool = False,
                 fast: bool = False, prof: bool = False,
                 cov: bool = False, chkof: bool = False,
                 release: bool = False) -> str:
    program, analyzer = analyze(source, filename)
    return CodeGen(program, analyzer, debug=debug, fast=fast,
                   prof=prof, cov=cov, chkof=chkof,
                   release=release).generate()


def default_cc() -> str:
    """Env CC, warna cc/gcc/clang me se jo mile (Termux: sirf clang)."""
    if os.environ.get("CC"):
        return os.environ["CC"]
    for cand in ("cc", "gcc", "clang"):
        if shutil.which(cand):
            return cand
    return ""


# --- Binary cache + incremental (runtime-object) compilation ---------------
# Cache key = SHA-256 of the generated C (imports are already expanded
# into it, so any source/module change changes the key) + C compiler
# name AND --version fingerprint + exact CC flags + mode tags
# (debug/fast/prof/coverage/check-overflow/release) + OS/arch +
# version (v8.50 cache audit: previously a dual-polynomial hash over
# C+cc-name+version+fast only, so a compiler upgrade under the same
# name, a different arch sharing the cache dir, or a crafted hash
# collision could serve a stale/wrong binary). Unchanged program ->
# cached binary is reused, no C compile at all. Changed program ->
# only the user-code translation unit is recompiled; the ~1000-line
# runtime is compiled once into a cached object file and relinked.
# Default dir is per-user ~/.cache/kshana (0700), NOT shared
# $TMPDIR/kshana-cache, so another local user cannot pre-plant a
# binary for you to execute (v8.50). Disable with --no-cache or
# KSHANA_NO_CACHE=1; move with KSHANA_CACHE_DIR.
RUNTIME_MARKER = "/* kshana:runtime-end */"
CC_FLAGS = ["-O2", "-fwrapv", "-fno-omit-frame-pointer",
            "-fno-optimize-sibling-calls", "-std=c11",
            "-Wall", "-Wextra",
            "-Wno-unused-variable", "-Wno-unused-but-set-variable",
            "-Wno-unused-function", "-Wno-parentheses-equality",
            "-Wno-unused-function", "-Wno-parentheses-equality"]
# --fast (v6.6): drop frame pointers + sibling-call ban (and KS_NOINLINE
# via CodeGen.fast). Measured fib(35): 73ms default (exact traces) ->
# 44ms sibling-only -> 24ms fast (= no-trace baseline). Trade-off:
# stack traces may miss/merge inlined or tail-call frames, but tail
# recursion becomes constant-stack. Default stays exact for agents.
CC_FLAGS_FAST = ["-O2", "-fwrapv", "-std=c11",
                 "-Wall", "-Wextra",
                 "-Wno-unused-variable", "-Wno-unused-but-set-variable",
            "-Wno-unused-function", "-Wno-parentheses-equality"]


def _hashkey(text: str) -> str:
    """SHA-256; self/cli.ksh uses the sha256() builtin, same key."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _cc_fingerprint(cc: str) -> str:
    """First line of `cc --version`: a compiler upgrade under the
    same name must not serve binaries built by the old compiler."""
    try:
        r = subprocess.run([cc, "--version"], capture_output=True,
                           text=True, timeout=10)
        out = (r.stdout or r.stderr or "").strip().split("\n")
        return out[0].strip() if out else ""
    except Exception:
        return ""


def _platform_tag() -> str:
    # Same construction in self/cli.ksh (env on Windows, uname else)
    if os.environ.get("OS"):
        return (os.environ["OS"] + "-"
                + os.environ.get("PROCESSOR_ARCHITECTURE", ""))
    return platform.system() + "-" + platform.machine()


def _cache_dir() -> Path:
    if os.environ.get("KSHANA_CACHE_DIR"):
        return Path(os.environ["KSHANA_CACHE_DIR"])
    home = Path.home()
    if str(home) and str(home) != ".":
        return home / ".cache" / "kshana"
    return Path(tempfile.gettempdir()) / "kshana-cache"


def _split_runtime(c_code: str):
    parts = c_code.split(RUNTIME_MARKER + "\n", 1)
    if len(parts) != 2:
        return None, None
    return parts[0], parts[1]


def _runtime_header(runtime: str) -> str:
    """Declarations-only view of the runtime for the user translation unit.
    The runtime template is regular: top-level lines are #include/typedef/
    static globals/static function signatures; bodies are indented."""
    out, in_comment, in_inline = [], False, False
    for line in runtime.split("\n"):
        if in_inline:
            out.append(line)
            if line == "}":
                in_inline = False
            continue
        if line.startswith("static inline "):
            # v6.9: header-inline helpers (kshana_norm) ship their body
            # to the user TU so indexing inlines there too.
            out.append(line)
            in_inline = True
            continue
        if in_comment:
            if "*/" in line:
                in_comment = False
            continue
        if line.startswith("/*"):
            if "*/" not in line:
                in_comment = True
            continue
        if line.startswith("#") or line.startswith("typedef"):
            out.append(line)
        elif line.startswith("static "):
            body = line[7:]
            if "(" in body:
                if body.endswith(";") and "{" not in body:
                    out.append(body)
                else:
                    out.append(body[:body.index("{")].rstrip() + ";")
            else:
                for decl in body.rstrip(";").split("; "):
                    if decl.startswith("static "):
                        decl = decl[7:]
                    out.append("extern " + decl.split("=")[0].rstrip() + ";")
    return "\n".join(out) + "\n"


def _runtime_c(runtime: str) -> str:
    return "\n".join((line[7:] if line.startswith("static ") else line)
                     .replace("; static ", "; ")
                     for line in runtime.split("\n"))


def _cc_run(cc: str, args) -> None:
    result = subprocess.run([cc] + args, capture_output=True, text=True)
    if result.returncode != 0:
        raise KshanaError(f"C compiler ({cc}) fail hua:\n{result.stderr.strip()}")


def _rt_obj_path(runtime: str, cc: str, cc_fp: str, flags) -> Path:
    return _cache_dir() / ("rt-" + _hashkey(
        runtime + "|" + cc + "|" + cc_fp + "|"
        + " ".join(sorted(set(flags))) + "|" + _platform_tag()) + ".o")


def _warm_runtime_bg(cc: str, flags, runtime: str, rt_obj: Path) -> bool:
    """v8.54 cold-start: build the cached runtime object in a detached
    background process instead of blocking the first run on it.

    Measured v8.53: cold first run 3.65s, of which ~3.4s is cc -O2
    optimising the whole de-static'd runtime TU (376 functions, most
    unused by the program); the same program as one TU with the static
    runtime (dead-stripped by cc) compiles in ~0.31s. So a cold cache
    now compiles single-TU like --no-cache and warms rt.o in the
    background (nice'd, lock-guarded, atomic rename -- same cache key
    and trust model as v8.50); the next changed program gets the
    ~0.15s incremental path. Opt out: KSHANA_NO_WARM=1. Force the old
    synchronous split build: KSHANA_WARM_SYNC=1. Background warming is
    skipped on Windows and on single-core machines (it would steal the
    only core from the foreground); KSHANA_WARM_BG=1 forces it."""
    if os.name == "nt" or os.environ.get("KSHANA_NO_WARM"):
        return False
    if not os.environ.get("KSHANA_WARM_BG") \
            and (os.cpu_count() or 1) < 2:
        return False
    cache = _cache_dir()
    lock = cache / (rt_obj.name + ".lock")
    src = cache / (rt_obj.name + ".c")
    tmp_obj = cache / f"rt-tmp-{os.getpid()}.o"
    try:
        if lock.is_dir() and time.time() - lock.stat().st_mtime > 180:
            shutil.rmtree(lock, ignore_errors=True)  # stale: warmer died
        lock.mkdir()
    except OSError:
        return False  # another process is already warming this rt.o
    try:
        src.write_text(_runtime_c(runtime), encoding="utf-8")
        script = (
            # sleep first: an immediate edit-rerun should not fight
            # the warmer for CPU; nice 19 keeps it behind foreground.
            'sleep 2; NICE=""; command -v nice >/dev/null 2>&1 '
            '&& NICE="nice -n 19"; '
            f"$NICE {shlex.quote(cc)} "
            + " ".join(shlex.quote(f) for f in flags)
            + f" -c {shlex.quote(str(src))} -o {shlex.quote(str(tmp_obj))}"
            f" >/dev/null 2>&1 && mv {shlex.quote(str(tmp_obj))} "
            f"{shlex.quote(str(rt_obj))}; "
            f"rm -f {shlex.quote(str(src))} {shlex.quote(str(tmp_obj))}; "
            f"rmdir {shlex.quote(str(lock))} 2>/dev/null")
        subprocess.Popen(["sh", "-c", script],
                         stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL,
                         start_new_session=True, close_fds=True)
        return True
    except OSError:
        shutil.rmtree(lock, ignore_errors=True)
        return False


def build(source_path: Path, output: Optional[Path] = None,
          keep_c: bool = False, cc: Optional[str] = None,
          use_cache: bool = True, debug: bool = False,
          fast: bool = False, prof: bool = False,
          cov: bool = False, chkof: bool = False,
          release: bool = False) -> Path:
    cc = cc or default_cc()
    if not cc or (" " not in cc and not shutil.which(cc)
                  and not Path(cc).is_file()):
        raise KshanaError(
            "C compiler nahi mila (cc/gcc/clang) -- kshana compiles via C",
            code="E900",
            hint="Install a C compiler (apt install gcc / pkg install "
                 "clang / xcode-select --install), or set CC / pass "
                 "--cc <compiler>. Run 'kshana doctor' to verify.")
    flags = CC_FLAGS_FAST if fast else CC_FLAGS
    source = _read_source(source_path)
    c_code = compile_to_c(source, str(source_path), debug=debug, fast=fast,
                          prof=prof, cov=cov, chkof=chkof, release=release)
    output = output or source_path.with_suffix("")
    if str(output) == str(source_path):
        output = source_path.with_name(source_path.name + ".out")
    if os.environ.get("OS") == "Windows_NT" and \
            not str(output).lower().endswith(".exe"):
        output = Path(str(output) + ".exe")
    if keep_c:
        output.with_suffix(".c").write_text(c_code, encoding="utf-8")
    cache_on = use_cache and not os.environ.get("KSHANA_NO_CACHE")
    cache_bin = None
    cc_fp = _cc_fingerprint(cc) if cache_on else ""
    mode_tag = "".join("|" + name for name, on in
                       (("debug", debug), ("fast", fast),
                        ("prof", prof), ("cov", cov),
                        ("chkof", chkof), ("release", release)) if on)
    if cache_on:
        cache_dir = _cache_dir()
        cache_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        cache_bin = cache_dir / ("bin-" + _hashkey(
            c_code + "|" + cc + "|" + cc_fp + "|" + " ".join(sorted(set(flags)))
            + "|" + _platform_tag() + "|" + VERSION + mode_tag)
            + (".exe" if os.environ.get("OS") == "Windows_NT" else ""))
        if cache_bin.is_file() and cache_bin.stat().st_size > 0:
            shutil.copyfile(cache_bin, output)
            os.chmod(output, 0o755)
            return output
    runtime, user = _split_runtime(c_code)
    with tempfile.TemporaryDirectory(prefix="kshana-") as td:
        td = Path(td)
        rt_obj = (_rt_obj_path(runtime, cc, cc_fp, flags)
                  if cache_on and runtime is not None else None)
        rt_warm = (rt_obj is not None and rt_obj.is_file()
                   and rt_obj.stat().st_size > 0)
        if rt_obj is not None and (rt_warm
                                   or os.environ.get("KSHANA_WARM_SYNC")):
            # Incremental: reuse the cached runtime object, compile only
            # the user translation unit, then link. KSHANA_WARM_SYNC=1
            # forces building rt.o synchronously here (pre-v8.54 path).
            if not rt_warm:
                rt_c = td / "runtime.c"
                rt_c.write_text(_runtime_c(runtime), encoding="utf-8")
                tmp_obj = _cache_dir() / f"rt-tmp-{os.getpid()}.o"
                _cc_run(cc, flags + ["-c", str(rt_c), "-o", str(tmp_obj)])
                os.replace(tmp_obj, rt_obj)
            user_c = td / "user.c"
            user_c.write_text(_runtime_header(runtime) + user, encoding="utf-8")
            user_o = td / "user.o"
            _cc_run(cc, flags + ["-c", str(user_c), "-o", str(user_o)])
            _cc_run(cc, [str(rt_obj), str(user_o), "-o", str(output), "-lm", "-pthread"]
                    + (["-lws2_32"] if os.name == "nt" else []))
        else:
            # Cold cache (or --no-cache): single TU, static runtime is
            # dead-stripped by cc (~0.31s vs ~3.65s split-cold, v8.54).
            c_path = td / "program.c"
            c_path.write_text(c_code, encoding="utf-8")
            _cc_run(cc, flags + [str(c_path), "-o", str(output), "-lm", "-pthread"]
                    + (["-lws2_32"] if os.name == "nt" else []))
            if rt_obj is not None:
                _warm_runtime_bg(cc, flags, runtime, rt_obj)
    if cache_bin is not None:
        tmp_bin = _cache_dir() / f"bin-tmp-{os.getpid()}"
        shutil.copyfile(output, tmp_bin)
        os.chmod(tmp_bin, 0o755)
        os.replace(tmp_bin, cache_bin)
    return output


def _emit_error(exc: KshanaError, json_errors: bool) -> None:
    errors = getattr(exc, "errors", [exc])
    if json_errors:
        # "error" (first) kept for backward compat; "errors" is the full
        # v7 multi-error list.
        print(json.dumps({"ok": False, "error": errors[0].to_dict(),
                          "errors": [e.to_dict() for e in errors]},
                         ensure_ascii=False), file=sys.stderr)
    else:
        for e in errors:
            print(str(e), file=sys.stderr)
            if e.expected or e.got:
                print(f"  expected: {e.expected}, got: {e.got}",
                      file=sys.stderr)
            if e.hint:
                print(f"  hint: {e.hint}", file=sys.stderr)
        if len(errors) > 1:
            print(f"  ({len(errors)} errors)", file=sys.stderr)


LSP_BUILTIN_DOCS = [
    ('abs', 'abs(x) — absolute value'),
    ('min', 'min(a,b) — smaller value'),
    ('max', 'max(a,b) — larger value'),
    ('sqrt', 'sqrt(x):f — square root'),
    ('pow', 'pow(a,b):f — a raised to b'),
    ('floor', 'floor(x):f — round down'),
    ('ceil', 'ceil(x):f — round up'),
    ('sort', 'sort(a) — sort ai/af/as/ab in place (void); sorted(a) returns a copy'),
    ('sorted', 'sorted(a):ai/af/as/ab — sorted copy, original unchanged'),
    ('sortcmp', 'sortcmp(a,cmp) — in-place sort with $cmp(x,y):i, returns a'),
    ('jparse', 'jparse(json):i — parse+validate once, handle or -1+fe()'),
    ('jgeth', 'jgeth(h,path):s — lookup in parsed JSON handle'),
    ('jfree', 'jfree(h):b — release JSON handle'),
    ('rev', 'rev(a) — reverse array in place, returns a'),
    ('sum', 'sum(a) — sum of numeric array'),
    ('pop', 'pop(a) — remove and return last element'),
    ('sp', 'sp(s,sep):as — split string (sep "" = chars... note: empty sep does not split)'),
    ('jn', 'jn(a,sep):s — join string array'),
    ('rd', 'rd():s — read one stdin line (loads all stdin)'),
    ('rdi', 'rdi():i — read int from stdin'),
    ('rdf', 'rdf():f — read float from stdin'),
    ('eof', 'eof():b — stdin exhausted?'),
    ('ti', 'ti(x):i — to int'),
    ('tf', 'tf(x):f — to float'),
    ('ts', 'ts(x):s — to string'),
    ('len', 'len(a):i — length (canonical: |a|)'),
    ('push', 'push(a,v) — append (canonical: a<<v)'),
    ('fr', 'fr(path):s — read file, ""+fe() on error'),
    ('fw', 'fw(path,s):b — write file'),
    ('fa', 'fa(path,s):b — append to file'),
    ('fx', 'fx(path):b — file exists?'),
    ('fe', 'fe():s — last I/O error message, "" if ok'),
    ('up', 'up(s):s — uppercase'),
    ('lo', 'lo(s):s — lowercase'),
    ('tr', 'tr(s):s — trim whitespace'),
    ('has', 'has(s,sub):b — contains substring'),
    ('rep', 'rep(s,old,new):s — replace all'),
    ('pre', 'pre(s,p):b — starts with prefix'),
    ('suf', 'suf(s,p):b — ends with suffix'),
    ('map', 'map(a,f) — apply $f to each element'),
    ('flt', 'flt(a,f) — keep elements where $f(x) is true'),
    ('red', 'red(a,f,init) — fold/reduce'),
    ('idx', 'idx(a,v):i — index of v or -1 (also idx(as,s) substring search in strings via has)'),
    ('args', 'args():as — command-line arguments after --'),
    ('err', 'err(s) — print to stderr'),
    ('ord', 'ord(s[,i]):i — byte code at i'),
    ('chr', 'chr(n):s — one-char string from code'),
    ('alp', 'alp(c):b — is letter/underscore'),
    ('dig', 'dig(c):b — is digit'),
    ('aln', 'aln(c):b — is alphanumeric'),
    ('spc', 'spc(c):b — is whitespace'),
    ('sys', 'sys(cmd):i — run shell command, exit code'),
    ('pid', 'pid():i — process id'),
    ('cwd', 'cwd():s — current directory'),
    ('env', 'env(name):s — environment variable'),
    ('js', 'js(s):b — is valid JSON?'),
    ('jget', 'jget(json,path):s — value at dotted path a.b.0.c'),
    ('jnum', 'jnum(json,path):f — numeric value at path'),
    ('jarr', 'jarr(json,path):as — array elements as strings'),
    ('jkeys', 'jkeys(json[,path]):as — object keys'),
    ('jesc', 'jesc(s):s — JSON-escape string contents'),
    ('jobj', 'jobj(keys:as,vals:as):s — build JSON object'),
    ('hget', 'hget(url):s — HTTP GET via curl'),
    ('hpost', 'hpost(url,body):s — HTTP POST via curl'),
    ('hcode', 'hcode(url):i — HTTP status code'),
    ('now', 'now():i — unix time seconds'),
    ('today', 'today():s — YYYY-MM-DD'),
    ('date', 'date(fmt):s — strftime format'),
    ('clock', 'clock():f — monotonic seconds'),
    ('rnd', 'rnd():f — random [0,1)'),
    ('rndi', 'rndi(lo,hi):i — random int inclusive'),
    ('seed', 'seed(n) — seed RNG (deterministic)'),
    ('rxm', 'rxm(s,pat):b — POSIX regex match'),
    ('rxf', 'rxf(s,pat):s — first regex match or ""'),
    ('rxr', 'rxr(s,pat,repl):s — regex replace (& = match)'),
    ('sh', 'sh(cmd):s — shell capture stdout'),
    ('shc', 'shc(cmd):i — shell exit code'),
    ('ls', 'ls(dir):as — sorted directory entries'),
    ('mkd', 'mkd(path):b — mkdir -p'),
    ('rm', 'rm(path):b — remove file/empty dir'),
    ('cp', 'cp(src,dst):b — copy file'),
    ('mv', 'mv(src,dst):b — move/rename'),
    ('isd', 'isd(path):b — is directory?'),
    ('base', 'base(path):s — basename'),
    ('dir', 'dir(path):s — dirname'),
    ('ext', 'ext(path):s — extension without dot'),
    ('sin', 'sin(x):f — sine (radians)'),
    ('cos', 'cos(x):f — cosine'),
    ('tan', 'tan(x):f — tangent'),
    ('asin', 'asin(x):f — arc sine'),
    ('acos', 'acos(x):f — arc cosine'),
    ('atan', 'atan(x):f — arc tangent'),
    ('atan2', 'atan2(y,x):f — atan2'),
    ('log', 'log(x):f — natural log'),
    ('log10', 'log10(x):f — log base 10'),
    ('exp', 'exp(x):f — e^x'),
    ('sinh', 'sinh(x):f — hyperbolic sine'),
    ('cosh', 'cosh(x):f — hyperbolic cosine'),
    ('tanh', 'tanh(x):f — hyperbolic tangent'),
    ('hypot', 'hypot(a,b):f — sqrt(a*a+b*b)'),
    ('sgn', 'sgn(x):i — sign -1/0/1'),
    ('clamp', 'clamp(x,lo,hi) — clamp to range'),
    ('padl', 'padl(s,n,c):s — left-pad to width n'),
    ('padr', 'padr(s,n,c):s — right-pad to width n'),
    ('rpt', 'rpt(s,n):s — repeat string'),
    ('rvs', 'rvs(s):s — reverse string'),
    ('cap', 'cap(s):s — capitalize'),
    ('ttl', 'ttl(s):s — title case'),
    ('cnt', 'cnt(s,sub):i — count occurrences'),
    ('fsz', 'fsz(path):i — file size, -1 on error'),
    ('fmtm', 'fmtm(path):i — file mtime, -1 on error'),
    ('apth', 'apth(path):s — absolute/canonical path'),
    ('home', 'home():s — home directory'),
    ('tmpd', 'tmpd():s — temp directory'),
    ('exe', 'exe():s — argv[0]'),
    ('slp', 'slp(ms) — sleep milliseconds'),
    ('hgeth', 'hgeth(url,headers:as):s — GET with headers'),
    ('hposth', 'hposth(url,body,headers:as):s — POST with headers'),
    ('hhead', 'hhead(url):s — HEAD response headers'),
    ('sha256', 'sha256(s):s — hex digest'),
    ('md5', 'md5(s):s — hex digest'),
    ('b64e', 'b64e(s):s — base64 encode'),
    ('b64d', 'b64d(s):s — base64 decode'),
    ('hex', 'hex(s):s — hex encode'),
    ('unhex', 'unhex(s):s — hex decode'),
    ('uuid', 'uuid():s — random UUID v4'),
    ('thr', 'thr(msg) — throw, catch with ??{ }:{ }'),
    ('ex', 'ex():s — caught exception message'),
    ('spn', 'spn(f,arg):i — spawn thread running $f(i):i, returns handle'),
    ('join', 'join(h):i — join thread, result'),
    ('nproc', 'nproc():i — CPU count'),
    ('rln', 'rln():s — read one line interactively (fe()=="eof" at EOF)'),
    ('tty', 'tty():b — stdin is a terminal?'),
    ('out', 'out(s) — print without newline, flushed'),
    ('mhas', 'mhas(m,k):b — map has key'),
    ('mdel', 'mdel(m,k):b — delete map key'),
    ('mkeys', 'mkeys(m):as — map keys'),
    ('mget', 'mget(m,k,default) — map value or default'),
    ('lnew', 'lnew():i — new errorcheck mutex lock handle'),
    ('lock', 'lock(h) — acquire lock (R106 on misuse)'),
    ('unlock', 'unlock(h) — release lock'),
    ('ltry', 'ltry(h):b — try acquire, false if held'),
    ('chnew', 'chnew(cap):i — new int channel (0=rendezvous)'),
    ('chsend', 'chsend(ch,v) — send (blocks; R107 if closed)'),
    ('chrecv', 'chrecv(ch):i — receive (blocks)'),
    ('chsendt', 'chsendt(ch,v,ms):b — timed send'),
    ('chrecvt', 'chrecvt(ch,ms):ai — timed receive [ok,value]'),
    ('chclose', 'chclose(ch) — close channel'),
    ('ok', 'ok(v) — Result success value'),
    ('bad', 'bad(msg) — Result error value (needs expected r<T> type)'),
    ('trace', 'trace():s — last error stack trace / current stack'),
    ('rdb', 'rdb(n):s — read exactly n bytes from stdin (fe()=="eof" if short)'),
    ('chnews', 'chnews(cap):i — new string channel (0=rendezvous)'),
    ('chsends', 'chsends(ch,s) — send string (blocks; R107 closed, R111 wrong kind)'),
    ('chrecvs', 'chrecvs(ch):s — receive string (blocks)'),
    ('chsendts', 'chsendts(ch,s,ms):b — timed string send'),
    ('chrecvts', 'chrecvts(ch,ms):as — timed string receive ["1",value]/["0",""]'),
    ('hush', 'hush(b):b — dry-run mode: suppress !/out/err, side-effect builtins no-op; returns previous'),
    ('tcplisten', 'tcplisten(port):i — TCP listen socket fd, -1+tcperr() on error (port 0 = ephemeral)'),
    ('tcpaccept', 'tcpaccept(srv):i — accept one client (blocks), fd or -1'),
    ('tcpacceptt', 'tcpacceptt(srv,ms):i — accept with timeout, -1 + tcperr()=="timeout"'),
    ('tcpconnect', 'tcpconnect(host,port):i — connect to host:port, fd or -1+tcperr()'),
    ('tcpsend', 'tcpsend(fd,data):i — send all bytes, count or -1'),
    ('tcpsendb', 'tcpsendb(fd,bytes:ai):i — send raw bytes 0-255 (NUL-safe), count or -1'),
    ('tcprecvb', 'tcprecvb(fd,max):ai — receive raw bytes 0-255, [] on close/error'),
    ('tcprecv', 'tcprecv(fd,max):s — receive up to max bytes, "" on close/error'),
    ('tcprecvt', 'tcprecvt(fd,max,ms):s — receive with timeout, "" + tcperr()="timeout"'),
    ('tcprecvbt', 'tcprecvbt(fd,max,ms):ai — receive raw bytes with timeout, [] + tcperr()="timeout"'),
    ('tlsrecvt', 'tlsrecvt(handle,max,ms):s — TLS receive with timeout, "" + tlserr()="timeout"'),
    ('tlsrecvbt', 'tlsrecvbt(handle,max,ms):ai — TLS receive raw bytes with timeout, [] + tlserr()="timeout"'),
    ('tcpclose', 'tcpclose(fd):b — close socket'),
    ('tcpport', 'tcpport(fd):i — bound local port (after tcplisten(0))'),
    ('tcperr', 'tcperr():s — last socket error, "" when ok'),
    ('udpconnect', 'udpconnect(host,port):i — connected UDP socket fd, -1+udperr() on error'),
    ('udpbind', 'udpbind(port):i — bound UDP server socket fd (port 0 = ephemeral, tcpport reads it), -1+udperr()'),
    ('udpsendb', 'udpsendb(fd,bytes:ai):i — send one datagram on a connected UDP socket, count or -1'),
    ('udpsendto', 'udpsendto(fd,host,port,bytes:ai):i — send one datagram to host:port, count or -1'),
    ('udprecvb', 'udprecvb(fd,max,ms):ai — receive one datagram, [] + udperr()="timeout" on timeout (ms<0 blocks)'),
    ('udpclose', 'udpclose(fd):b — close UDP socket'),
    ('udperr', 'udperr():s — last socket error (shared with tcperr), "" when ok'),
    ('ulen', 'ulen(s):i — UTF-8 codepoint count (not bytes)'),
    ('uat', 'uat(s,i):s — codepoint string at index i (negative from end), "" out of range'),
    ('ucode', 'ucode(s,i):i — codepoint value at index i, -1 out of range'),
    ('uchr', 'uchr(cp):s — one-codepoint UTF-8 string, "" if invalid'),
    ('uslice', 'uslice(s,lo,hi):s — codepoint slice [lo,hi), clamped'),
    ('uvalid', 'uvalid(s):b — strict UTF-8 validity'),
    ('fut', 'fut(f,arg):ui — start $f(i):i on a thread, future handle'),
    ('await', 'await(f):i — join future, result (consumes it)'),
    ('awaitt', 'awaitt(f,ms):ai — timed await [1,value]/[0,0]'),
    ('futdone', 'futdone(f):b — future finished? (peek, does not consume)'),
    ('futall', 'futall(fs:aui):ai — await all futures in order'),
    ('futrace', 'futrace(fs:aui):i — await first future to finish'),
    ('futs', 'futs(f,arg):us — start $f(s):s on a thread, string future handle'),
    ('awaits', 'awaits(f):s — join string future, result (consumes it)'),
    ('awaitts', 'awaitts(f,ms):as — timed await ["1",value]/["0",""]'),
    ('futsall', 'futsall(fs:aus):as — await all string futures in order'),
    ('futsrace', 'futsrace(fs:aus):s — await first string future to finish'),
    ('assert', 'assert(cond):b — R112 error if false (catchable, test framework)'),
    ('assertm', 'assertm(cond,msg):b — assert with message'),
    ('hreq', 'hreq(method,url,body,headers:as):s — generic HTTP request via curl'),
    ('tlslisten', 'tlslisten(port,cert,key):i — TLS server handle (PEM files), -1+tlserr()'),
    ('tlsaccept', 'tlsaccept(srv):i — accept TLS client (blocks), handle or -1'),
    ('tlsacceptt', 'tlsacceptt(srv,ms):i — accept TLS client with timeout'),
    ('tlsconnect', 'tlsconnect(host,port):i — TLS connect, CA+hostname verify by default (v7), handle or -1'),
    ('tlsstart', 'tlsstart(fd,host):i — STARTTLS upgrade of a connected TCP fd, CA+hostname verify, TLS handle or -1 (fd closed on failure)'),
    ('tlsstarti', 'tlsstarti(fd,host):i — STARTTLS upgrade WITHOUT cert verify (explicit insecure, self-signed dev only)'),
    ('tlsconnecti', 'tlsconnecti(host,port):i — TLS connect WITHOUT cert verify (explicit insecure, self-signed dev only)'),
    ('tlsconnectv', 'tlsconnectv(host,port):i — TLS connect with CA+hostname verify'),
    ('tlssendb', 'tlssendb(h,bytes:ai):i — send raw bytes 0-255 over TLS (NUL-safe, wss frames)'),
    ('tlsrecvb', 'tlsrecvb(h,max):ai — receive raw bytes 0-255 over TLS, [] on close'),
    ('zdef', 'zdef(bytes:ai):ai — raw DEFLATE compress (zlib), [] + fe() on error'),
    ('zinf', 'zinf(bytes:ai):ai — raw DEFLATE decompress (zlib), [] + fe() on error'),
    ('zdefl', 'zdefl(bytes:ai,sync:b):ai — DEFLATE; sync=true = Z_SYNC_FLUSH (websocket)'),
    ('zinfl', 'zinfl(bytes:ai,partial:b):ai — inflate; partial=true accepts sync-flushed stream'),
    ('tlssend', 'tlssend(h,data):i — send over TLS, bytes or -1'),
    ('tlsrecv', 'tlsrecv(h,max):s — receive over TLS, "" on close/error'),
    ('tlsclose', 'tlsclose(h):b — close TLS handle'),
    ('tlsport', 'tlsport(h):i — bound local port of TLS server'),
    ('tlserr', 'tlserr():s — last TLS error, "" when ok'),
    ('sqlopen', 'sqlopen(path):i — open SQLite db (":memory:" ok), -1+sqlerr()'),
    ('sqlexec', 'sqlexec(db,sql):b — execute SQL statement(s)'),
    ('sqlquery', 'sqlquery(db,sql):as — rows, columns tab-joined'),
    ('sqlexecp', 'sqlexecp(db,sql,params:as):b — execute with ? param binding (injection-safe)'),
    ('sqlqueryp', 'sqlqueryp(db,sql,params:as):as — query with ? param binding'),
    ('sqlclose', 'sqlclose(db):b — close SQLite db'),
    ('sqlerr', 'sqlerr():s — last SQLite error, "" when ok'),
    ('memmark', 'memmark():i — arena mark handle for scoped reset, -1 if table full'),
    ('memreset', 'memreset(mark):i — free arena chunks after mark, freed bytes or -1 (no live pointers from after mark!)'),
    ('sha1', 'sha1(s):s — hex digest (websocket Sec-WebSocket-Accept ke liye)'),
    ('memcheck', 'memcheck():s — arena debug JSON {debug,checked,violations,poisoned_bytes,poisoned_allocs,registered}; KSHANA_MEM_DEBUG=1 par canary+poison'),
    ('memstat', 'memstat():s — arena stats JSON (allocs/live_bytes/chunks/peak_chunks/resets/freed_bytes)'),
    ('tlsset', 'tlsset(key,value):b — thread-local string slot (32 keys/thread)'),
    ('tlsget', 'tlsget(key):s — thread-local string slot, "" if unset'),
    ('h2get', 'h2get(url):s — HTTP/2 GET via curl --http2; body only if HTTP/2 negotiated, else "" + fe() (h2last() tells actual version)'),
    ('h2post', 'h2post(url,body):s — HTTP/2 JSON POST, strict like h2get'),
    ('h2req', 'h2req(method,url,body,headers:as):s — generic HTTP/2 request, strict like h2get'),
    ('h2ver', 'h2ver(url):s — probe negotiated HTTP version "2"/"1.1"/"1.0", "" + fe() on failure'),
    ('h2last', 'h2last():s — version of last h2* request on this thread, "" if none/failed'),
    ('tlslistenh2', 'tlslistenh2(port,cert,key):i — TLS server with ALPN (h2 preferred, http/1.1 fallback), -1+tlserr()'),
    ('tlsconnecth2', 'tlsconnecth2(host,port):i — TLS connect offering ALPN h2/http1.1, CA+hostname verify'),
    ('tlsconnecth2i', 'tlsconnecth2i(host,port):i — ALPN TLS connect WITHOUT cert verify (explicit insecure, self-signed dev only)'),
    ('tlsalpn', 'tlsalpn(h):s — negotiated ALPN protocol "h2"/"http/1.1", "" if none'),
    ('csprng', 'csprng(n):ai — n OS secure random bytes 0-255 (getrandom/getentropy//dev/urandom/BCryptGenRandom/WASI random_get), [] + fe() on failure, never weak fallback; n 1..1048576; hush suppresses'),
    ('csprnghex', 'csprnghex(n):s — n secure random bytes as 2n lowercase hex chars, "" + fe() on failure (see csprng)'),
    ('csprngb64', 'csprngb64(n):s — n secure random bytes as standard base64 with padding, "" + fe() on failure (see csprng)'),
]

# --------------------------------------------------------------------------
# v6.3 LSP server: `kshana lsp` (stdio JSON-RPC). Mirror of self/cli.ksh
# runlsp: diagnostics from the real parser+analyzer (imports expanded),
# hover (builtin docs + document symbols), completion, document symbols,
# formatting. Full-document sync; positions are byte offsets.
LSP_KEYWORDS = [
    ("true", "true — boolean literal"), ("false", "false — boolean literal"),
    ("pi", "pi:f — 3.141592653589793"), ("tau", "tau:f — 6.283185307179586"),
    ("eu", "eu:f — 2.718281828459045 (Euler)"), ("i", "i — int type"),
    ("f", "f — float type"), ("s", "s — string type"), ("b", "b — bool type"),
    ("v", "v — void type"),
    ("ai", "ai — array of int (recursive: aai, aaPoint, ...)"),
    ("af", "af — array of float"), ("as", "as — array of string"),
    ("ab", "ab — array of bool"),
    ("ui", "ui — future of int (fut/await); aui = array of futures"),
    ("us", "us — future of string (futs/awaits); aus = array of string futures"),
]
LSP_SNIPPETS = [
    ("$fn", "$${1:name}(${2:args}){\n\t$0\n}"),
    ("?if", "?${1:cond}{\n\t$0\n}"),
    ("?else", "?${1:cond}{$2}:{$0}"),
    ("@for", "@${1:i}:${2:1}..${3:10}{\n\t$0\n}"),
    ("@each", "@${1:x}:${2:arr}{\n\t!$1$0\n}"),
    ("~while", "~${1:cond}{\n\t$0\n}"),
    ("!print", "!$0"), ("^ret", "^$0"),
    ("%struct", "%${1:Name}{\n\t${2:field}:${3:i}\n}"),
    ("%%iface", "%%${1:Name}{\n\t${2:method}():${3:i}\n}"),
    ("?=match", "?=${1:x}{\n\t${2:1}{!$3}:{$0}\n}"),
    ("??try", "??{\n\t$1\n}:{!ex()$0}"),
    ("&import", '&"${1:mod}.ksh"'),
    ("arr", "${1:a}:${2:ai}:=[$0]"),
    ("maplit", '${1:m}:${2:mi}:={"${3:k}":$0}'),
    ("result", "${1:r}:${2:ri}:=ok($0)"),
    ("method", "$${1:Type}.${2:method}():${3:i}{\n\t^self.$0\n}"),
]


# LSP file-URI conversion (v8.39): one canonical form in both
# compilers. Path -> URI percent-encodes every byte except unreserved
# (A-Za-z0-9-._~), "/" and the Windows drive ":" (RFC 3986, UTF-8
# bytes, uppercase hex). URI -> path percent-decodes byte-wise;
# invalid "%" sequences stay literal and invalid UTF-8 bytes survive
# via surrogateescape, matching the self-hosted byte strings.
# "file://localhost/..." is local; any other authority (UNC/remote)
# returns "" (unsupported). Mirror of self/cli.ksh lsp_uripath /
# lsp_pathuri / lsp_canonuri -- keep byte-identical.
_LSP_ALPHA = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_LSP_KEEP = _LSP_ALPHA + "0123456789/._-~"


def _lsp_isdrive(path: str) -> bool:
    return len(path) >= 2 and path[0] in _LSP_ALPHA and path[1] == ":"


def _lsp_normpath(path: str) -> str:
    # Same lexical algorithm as self/cli.ksh normpath.
    absp = path.startswith("/")
    out = []
    for part in path.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if out and out[-1] != "..":
                out.pop()
            elif not absp:
                out.append(part)
        else:
            out.append(part)
    r = "/".join(out)
    if absp:
        r = "/" + r
    return r or "."


def _lsp_uripath(uri: str) -> str:
    if not uri.lower().startswith("file:"):
        return ""
    rest = uri[5:]
    if rest.startswith("//"):
        rest = rest[2:]
        if rest.startswith("/"):
            rest_path = rest
        else:
            slash = rest.find("/")
            auth = rest if slash < 0 else rest[:slash]
            if auth.lower() != "localhost":
                return ""
            rest_path = "/" if slash < 0 else rest[slash:]
    else:
        rest_path = rest
    raw = bytearray()
    i = 0
    while i < len(rest_path):
        ch = rest_path[i]
        if ch == "%" and i + 2 <= len(rest_path) - 1:
            try:
                raw.append(int(rest_path[i + 1:i + 3], 16))
                i += 3
                continue
            except ValueError:
                pass
        raw.extend(ch.encode("utf-8", "surrogateescape"))
        i += 1
    path = bytes(raw).decode("utf-8", "surrogateescape")
    if len(path) > 2 and path[0] == "/" and _lsp_isdrive(path[1:]):
        path = path[1:]
    return path


def _lsp_pathuri(path: str) -> str:
    drive = _lsp_isdrive(path)
    if drive:
        path = _lsp_normpath(path.replace("\\", "/"))
        if len(path) == 2:
            path += "/"
        elif path[2] != "/":
            path = path[:2] + "/" + path[2:]
    elif path.startswith("/"):
        path = _lsp_normpath(path)
    else:
        path = _lsp_normpath(os.getcwd() + "/" + path)
    out = "file://" + ("/" if drive else "")
    for k, byte in enumerate(os.fsencode(path)):
        ch = chr(byte)
        if ch in _LSP_KEEP or (drive and k == 1 and ch == ":"):
            out += ch
        else:
            out += "%%%02X" % byte
    return out


def _lsp_canon_uri(uri: str) -> str:
    """Canonical form of a client file URI (lowercase hex, %7E,
    localhost authority, encoded drive colon all normalize), so an
    open document matches the workspace-scan URI for the same file.
    Non-file and remote-authority URIs pass through unchanged."""
    if not uri.lower().startswith("file:"):
        return uri
    path = _lsp_uripath(uri)
    return _lsp_pathuri(path) if path else uri


def _lsp_diag(line, col, severity, message, code):
    line = max(line - 1, 0)
    col = max(col - 1, 0)
    return {"range": {"start": {"line": line, "character": col},
                      "end": {"line": line, "character": col + 1}},
            "severity": severity, "code": code, "source": "kshana",
            "message": message}


def _lsp_diags(uri: str, text: str) -> list:
    path = _lsp_uripath(uri) or "untitled.ksh"
    try:
        _program, analyzer = analyze(text, path)
    except KshanaError as exc:
        return [_lsp_diag(e.line, e.col, 1,
                          e.message + (" — hint: " + e.hint if e.hint else ""),
                          e.code)
                for e in getattr(exc, "errors", [exc])]
    return [_lsp_diag(w["line"], w["col"], 2, w["message"], w["code"])
            for w in analyzer.warnings]


def _lsp_symbols(text: str) -> list:
    """[(name, symbol_kind, line, col, detail)] from top-level defs."""
    try:
        program = Parser(Lexer(text, "<lsp>").tokenize(), "<lsp>") \
            .parse_program()
    except KshanaError:
        return []
    out, seen_vars = [], set()
    for stmt in program.body:
        if isinstance(stmt, FuncDef):
            shown = stmt.params[1:] if "." in stmt.name else stmt.params
            params = ",".join(
                name + (f":{_fmt_type(ann)}" if ann else "")
                for name, ann in shown)
            ret = (f":{_fmt_type(stmt.return_annotation)}"
                   if stmt.return_annotation else "")
            out.append((stmt.name, 6 if "." in stmt.name else 12,
                        stmt.line, stmt.col,
                        f"${stmt.name}({params}){ret}"))
        elif isinstance(stmt, StructDef):
            name, kind = stmt.name, 23
            label = "struct"
            if name.startswith("%"):
                name, kind, label = name[1:], 11, "interface"
            fields = []
            for fname, ftype in stmt.fields:
                if fname.startswith("+"):
                    fields.append(fname)
                elif ">" in ftype:
                    pstr, _, ret = ftype.partition(">")
                    fields.append(f"{fname}({pstr}):{_fmt_type(ret)}")
                else:
                    fields.append(f"{fname}:{_fmt_type(ftype)}")
            detail = f"{label} {name}"
            if fields:
                detail += " { " + ", ".join(fields) + " }"
            out.append((name, kind, stmt.line, stmt.col, detail))
        elif isinstance(stmt, Assign) and stmt.name not in seen_vars:
            seen_vars.add(stmt.name)
            detail = f"variable {stmt.name}"
            if stmt.annotation:
                detail += f":{_fmt_type(stmt.annotation)}"
            out.append((stmt.name, 13, stmt.line, stmt.col, detail))
    return out


def _lsp_word(text: str, line: int, char: int) -> str:
    lines = text.split("\n")
    if line < 0 or line >= len(lines):
        return ""
    text_line = lines[line]
    char = min(char, len(text_line))
    start = char
    while start > 0 and (text_line[start - 1].isalnum()
                         or text_line[start - 1] in "_."):
        start -= 1
    end = char
    while end < len(text_line) and (text_line[end].isalnum()
                                    or text_line[end] in "_."):
        end += 1
    return text_line[start:end].strip(".")


def _lsp_hover(text: str, line: int, char: int):
    word = _lsp_word(text, line, char)
    if not word:
        return None
    docs = dict(LSP_BUILTIN_DOCS)
    if word in docs:
        md = f"```kshana\n{docs[word]}\n```\n\nKSHANA builtin"
        return {"contents": {"kind": "markdown", "value": md}}
    for name, doc in LSP_KEYWORDS:
        if name == word:
            return {"contents": {"kind": "markdown",
                                 "value": f"```kshana\n{doc}\n```"}}
    for name, _kind, sline, _col, detail in _lsp_symbols(text):
        if name == word or name.endswith("." + word):
            md = (f"```kshana\n{detail}\n```\n\n"
                  f"defined at line {sline}")
            return {"contents": {"kind": "markdown", "value": md}}
    return None


def _lsp_completion(text: str) -> list:
    items = []
    for name, doc in LSP_BUILTIN_DOCS:
        insert = f"{name}($1)" if BUILTINS[name][1] > 0 else f"{name}()"
        items.append({"label": name, "kind": 3, "detail": doc,
                      "documentation": {"kind": "markdown", "value": doc},
                      "insertText": insert, "insertTextFormat": 2})
    for idx, (name, doc) in enumerate(LSP_KEYWORDS):
        items.append({"label": name, "kind": 25 if idx >= 5 else 14,
                      "detail": doc})
    for label, insert in LSP_SNIPPETS:
        items.append({"label": label, "kind": 15,
                      "detail": "KSHANA snippet", "insertText": insert,
                      "insertTextFormat": 2})
    kind_map = {12: 3, 6: 2, 23: 22, 11: 8, 13: 6}
    for name, kind, _line, _col, detail in _lsp_symbols(text):
        items.append({"label": name, "kind": kind_map.get(kind, 6),
                      "detail": detail})
    return items


def _lsp_document_symbols(text: str) -> list:
    symbols = _lsp_symbols(text)
    nlines = len(text.split("\n"))
    out = []
    for idx, (name, kind, line, col, detail) in enumerate(symbols):
        start_line = max(line - 1, 0)
        start_col = max(col - 1, 0)
        end_line = symbols[idx + 1][2] - 2 if idx + 1 < len(symbols) \
            else nlines - 1
        end_line = max(end_line, start_line)
        out.append({
            "name": name, "detail": detail, "kind": kind,
            "range": {"start": {"line": start_line, "character": start_col},
                      "end": {"line": end_line, "character": 0}},
            "selectionRange": {
                "start": {"line": start_line, "character": start_col},
                "end": {"line": start_line,
                        "character": start_col + len(name)}}})
    return out


def _lsp_definition(uri: str, text: str, line: int, char: int):
    word = _lsp_word(text, line, char)
    if not word:
        return None
    for name, _kind, sline, scol, _detail in _lsp_symbols(text):
        if name == word or name.endswith("." + word):
            start_line = max(sline - 1, 0)
            start_col = max(scol - 1, 0)
            return {"uri": uri,
                    "range": {"start": {"line": start_line,
                                        "character": start_col},
                              "end": {"line": start_line,
                                      "character": start_col + len(name)}}}
    return None


def _lsp_occurrences(text: str, word: str) -> list:
    """All whole-word occurrences of `word` as (line, start, end),
    0-based, skipping string literals and # comments. Document-local
    (v6.7): imports are not followed, matching definition."""
    out = []
    if not word:
        return out
    for lno, line in enumerate(text.split("\n")):
        i, n = 0, len(line)
        while i < n:
            c = line[i]
            if c == "#":
                break
            if c == '"':
                i += 1
                while i < n and line[i] != '"':
                    i += 2 if line[i] == "\\" else 1
                i += 1
                continue
            if c.isalnum() or c == "_":
                j = i
                while j < n and (line[j].isalnum() or line[j] == "_"):
                    j += 1
                if line[i:j] == word:
                    out.append((lno, i, j))
                i = j
                continue
            i += 1
    return out


def _lsp_references(uri: str, text: str, line: int, char: int) -> list:
    word = _lsp_word(text, line, char)
    # method names arrive as Struct.method; rename the last segment
    word = word.split(".")[-1] if word else ""
    return [{"uri": uri,
             "range": {"start": {"line": l, "character": a},
                       "end": {"line": l, "character": b}}}
            for l, a, b in _lsp_occurrences(text, word)]


def _lsp_prepare_rename(text: str, line: int, char: int):
    word = _lsp_word(text, line, char)
    word = word.split(".")[-1] if word else ""
    if not word or word in BUILTINS:
        return None
    for l, a, b in _lsp_occurrences(text, word):
        if l == line and a <= char <= b:
            return {"start": {"line": l, "character": a},
                    "end": {"line": l, "character": b}}
    return None


def _lsp_rename(uri: str, text: str, line: int, char: int, new_name: str):
    word = _lsp_word(text, line, char)
    word = word.split(".")[-1] if word else ""
    if not word or word in BUILTINS:
        return None
    if not new_name or not (new_name[0].isalpha() or new_name[0] == "_") \
            or not all(c.isalnum() or c == "_" for c in new_name) \
            or new_name in BUILTINS or new_name in KEYWORDS:
        return None
    edits = [{"range": {"start": {"line": l, "character": a},
                        "end": {"line": l, "character": b}},
              "newText": new_name}
             for l, a, b in _lsp_occurrences(text, word)]
    if not edits:
        return None
    return {"changes": {uri: edits}}


def _lsp_apply_change(text: str, change: dict) -> str:
    """One contentChange: ranged (incremental, sync kind 2) or full."""
    rng = change.get("range")
    new = change.get("text", "")
    if not rng:
        return new
    lines = text.split("\n")

    def offset(pos):
        line = min(max(pos.get("line", 0), 0), len(lines) - 1)
        char = min(max(pos.get("character", 0), 0), len(lines[line]))
        return sum(len(lines[k]) + 1 for k in range(line)) + char

    start, end = offset(rng["start"]), offset(rng["end"])
    if end < start:
        start, end = end, start
    return text[:start] + new + text[end:]


def _lsp_format(text: str) -> list:
    try:
        program = Parser(Lexer(text, "<lsp>").tokenize(), "<lsp>") \
            .parse_program()
    except KshanaError:
        return []
    lexer = Lexer(text, "<lsp>")
    lexer.tokenize()
    comments, parts, ci = lexer.comments, [], 0
    for stmt in program.body:
        while ci < len(comments) and comments[ci][0] < stmt.line:
            parts.append(comments[ci][1])
            ci += 1
        parts.append(_fmt_stmt(stmt))
    while ci < len(comments):
        parts.append(comments[ci][1])
        ci += 1
    formatted = "\n".join(parts) + "\n"
    if formatted == text:
        return []
    lines = text.split("\n")
    return [{"range": {"start": {"line": 0, "character": 0},
                       "end": {"line": len(lines) - 1,
                               "character": len(lines[-1])}},
             "newText": formatted}]


def _lsp_workspace_docs(docs: dict, root: str) -> dict:
    """All workspace .ksh documents (v7.4): disk scan under the
    initialize root (cap 500 files, .git/node_modules skipped),
    open documents override disk content."""
    out = {}
    if root and Path(root).is_dir():
        count = 0
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames
                                 if d not in (".git", "node_modules"))
            for fn in sorted(filenames):
                if not fn.endswith(".ksh") or count >= 500:
                    continue
                p = Path(dirpath) / fn
                try:
                    out[_lsp_pathuri(str(p))] = \
                        p.read_text(encoding="utf-8")
                    count += 1
                except (OSError, UnicodeDecodeError):
                    continue
    out.update(docs)
    return out


def _lsp_workspace_symbols(docs: dict, root: str, query: str) -> list:
    q = (query or "").lower()
    out = []
    for uri, text in sorted(_lsp_workspace_docs(docs, root).items()):
        for name, kind, line, col, detail in _lsp_symbols(text):
            if q and q not in name.lower():
                continue
            sl, sc = max(line - 1, 0), max(col - 1, 0)
            out.append({
                "name": name, "kind": kind,
                "location": {"uri": uri, "range": {
                    "start": {"line": sl, "character": sc},
                    "end": {"line": sl,
                            "character": sc + len(name)}}},
                "containerName": detail})
            if len(out) >= 1000:
                return out
    return out


def run_lsp() -> int:
    docs: dict[str, str] = {}
    ws_root = ""
    shutdown = False
    stream_in, stream_out = sys.stdin.buffer, sys.stdout.buffer

    def send(obj):
        body = json.dumps(obj, ensure_ascii=False)\
            .encode("utf-8", "replace")
        stream_out.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
        stream_out.flush()

    def publish(uri, text):
        send({"jsonrpc": "2.0",
              "method": "textDocument/publishDiagnostics",
              "params": {"uri": uri,
                         "diagnostics": _lsp_diags(uri, text)}})

    while True:
        content_length = -1
        while True:
            header = stream_in.readline()
            if not header:
                return 0
            header = header.strip()
            if not header:
                break
            if header.lower().startswith(b"content-length:"):
                content_length = int(header.split(b":", 1)[1])
        if content_length < 0:
            return 0
        body = stream_in.read(content_length)
        if len(body) < content_length:
            return 0
        try:
            msg = json.loads(body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            continue
        method = msg.get("method", "")
        msg_id = msg.get("id")
        params = msg.get("params") or {}
        text_doc = params.get("textDocument") or {}
        uri = _lsp_canon_uri(text_doc.get("uri", ""))
        if method == "exit":
            return 0 if shutdown else 1
        elif method == "initialize":
            ws_root = _lsp_uripath(params.get("rootUri") or "") or \
                params.get("rootPath") or ""
            folders = params.get("workspaceFolders") or []
            if not ws_root and folders and isinstance(folders[0], dict):
                ws_root = _lsp_uripath(folders[0].get("uri") or "")
            send({"jsonrpc": "2.0", "id": msg_id, "result": {
                "capabilities": {
                    "positionEncoding": "utf-8",
                    "textDocumentSync": 2,
                    "hoverProvider": True,
                    "completionProvider": {
                        "triggerCharacters": [".", "$", "%", "&"]},
                    "documentSymbolProvider": True,
                    "definitionProvider": True,
                    "referencesProvider": True,
                    "renameProvider": {"prepareProvider": True},
                    "documentFormattingProvider": True,
                    "workspaceSymbolProvider": True},
                "serverInfo": {"name": "kshana-lsp", "version": VERSION}}})
        elif method == "shutdown":
            shutdown = True
            send({"jsonrpc": "2.0", "id": msg_id, "result": None})
        elif method == "textDocument/didOpen":
            docs[uri] = text_doc.get("text", "")
            publish(uri, docs[uri])
        elif method == "textDocument/didChange":
            text = docs.get(uri, "")
            for change in params.get("contentChanges") or [{}]:
                text = _lsp_apply_change(text, change)
            docs[uri] = text
            publish(uri, docs[uri])
        elif method == "textDocument/didSave":
            if params.get("text"):
                docs[uri] = params["text"]
                publish(uri, docs[uri])
        elif method == "textDocument/didClose":
            docs.pop(uri, None)
            send({"jsonrpc": "2.0",
                  "method": "textDocument/publishDiagnostics",
                  "params": {"uri": uri, "diagnostics": []}})
        elif method == "workspace/symbol":
            send({"jsonrpc": "2.0", "id": msg_id,
                  "result": _lsp_workspace_symbols(
                      docs, ws_root, params.get("query", ""))})
        elif method in ("textDocument/hover", "textDocument/completion",
                        "textDocument/documentSymbol",
                        "textDocument/definition",
                        "textDocument/references",
                        "textDocument/prepareRename",
                        "textDocument/rename",
                        "textDocument/formatting"):
            text = docs.get(uri, "")
            if not text:
                path = _lsp_uripath(uri)
                if path and Path(path).is_file():
                    text = Path(path).read_text(encoding="utf-8")
            if method == "textDocument/hover":
                pos = params.get("position") or {}
                result = _lsp_hover(text, pos.get("line", 0),
                                    pos.get("character", 0))
            elif method == "textDocument/definition":
                pos = params.get("position") or {}
                result = _lsp_definition(uri, text, pos.get("line", 0),
                                         pos.get("character", 0))
                if result is None:
                    word = _lsp_word(text, pos.get("line", 0),
                                     pos.get("character", 0))
                    for ouri, otext in sorted(
                            _lsp_workspace_docs(docs, ws_root).items()):
                        if ouri == uri:
                            continue
                        for name, _k, sline, scol, _d in \
                                _lsp_symbols(otext):
                            if name == word or name.endswith("." + word):
                                sl = max(sline - 1, 0)
                                sc = max(scol - 1, 0)
                                result = {"uri": ouri, "range": {
                                    "start": {"line": sl,
                                              "character": sc},
                                    "end": {"line": sl,
                                            "character": sc + len(name)}}}
                                break
                        if result is not None:
                            break
            elif method == "textDocument/references":
                pos = params.get("position") or {}
                word = _lsp_word(text, pos.get("line", 0),
                                 pos.get("character", 0))
                word = word.split(".")[-1] if word else ""
                result = []
                for ouri, otext in sorted(
                        _lsp_workspace_docs(docs, ws_root).items()):
                    for l, a, b in _lsp_occurrences(otext, word):
                        result.append({"uri": ouri, "range": {
                            "start": {"line": l, "character": a},
                            "end": {"line": l, "character": b}}})
            elif method == "textDocument/prepareRename":
                pos = params.get("position") or {}
                result = _lsp_prepare_rename(text, pos.get("line", 0),
                                             pos.get("character", 0))
            elif method == "textDocument/rename":
                pos = params.get("position") or {}
                single = _lsp_rename(uri, text, pos.get("line", 0),
                                     pos.get("character", 0),
                                     params.get("newName", ""))
                if single is None:
                    result = None
                else:
                    word = _lsp_word(text, pos.get("line", 0),
                                     pos.get("character", 0))
                    word = word.split(".")[-1] if word else ""
                    changes = {}
                    for ouri, otext in sorted(
                            _lsp_workspace_docs(docs, ws_root).items()):
                        edits = [{"range": {
                            "start": {"line": l, "character": a},
                            "end": {"line": l, "character": b}},
                            "newText": params.get("newName", "")}
                            for l, a, b in _lsp_occurrences(otext, word)]
                        if edits:
                            changes[ouri] = edits
                    result = {"changes": changes}
            elif method == "textDocument/completion":
                result = _lsp_completion(text)
            elif method == "textDocument/documentSymbol":
                result = _lsp_document_symbols(text)
            else:
                result = _lsp_format(text)
            send({"jsonrpc": "2.0", "id": msg_id, "result": result})
        elif msg_id is not None and method not in (
                "initialized", "$/cancelRequest", "$/setTrace",
                "workspace/didChangeConfiguration",
                "workspace/didChangeWatchedFiles"):
            send({"jsonrpc": "2.0", "id": msg_id,
                  "error": {"code": -32601,
                            "message": f"method not found: {method}"}})


def _repl_entry_is_decl(entry: str) -> bool:
    return entry.lstrip()[:1] in ("$", "%", "&")


def _repl_is_statement(entry: str) -> bool:
    t = entry.lstrip()
    if t[:1] in ("$", "%", "&", "!", "?", "~", "@", "*", "^"):
        return True
    if ":=" in t or "+=" in t or "-=" in t or "*=" in t or "/=" in t \
            or "%=" in t or "<<" in t:
        return True
    return False


def run_repl(json_errors: bool = False) -> int:
    """Line-by-line REPL: state = accumulated decls + statements. Each
    entry recompiles the session, but the replay runs under hush(true)
    (v6.6): prior prints/err/out are suppressed and side-effect builtins
    (fw/fa/sys/sh/shc/hpost/h2post/h2req/mkd/rm/cp/mv/slp) are no-ops, so side
    effects do not repeat; only the new entry runs for real. seed(12345)
    makes rnd replay deterministic. An entry that fails to compile or
    exits non-zero is not committed. Bare expressions are printed.
    :q quit, :reset clear, :help."""
    decls: list = []
    stmts: list = []
    prev_out = ""
    interactive = sys.stdin.isatty()
    if interactive:
        print(f"KSHANA {VERSION} repl -- :q quit, :reset clear, :help",
              file=sys.stderr)
    while True:
        try:
            line = input("ksh> " if interactive else "")
        except EOFError:
            print(file=sys.stderr) if interactive else None
            return 0
        entry = line
        while entry.count("{") > entry.count("}"):
            try:
                more = input("... " if interactive else "")
            except EOFError:
                break
            entry += "\n" + more
        entry = entry.strip()
        if not entry:
            continue
        if entry in (":q", ":quit", "exit"):
            return 0
        if entry == ":reset":
            decls, stmts, prev_out = [], [], ""
            continue
        if entry == ":help":
            print("Type KSHANA: x:=5, !x, bare expression prints, "
                  "$f(n){^n*n}, ??{...}:{!ex()}. :q :reset", file=sys.stderr)
            continue
        is_decl = _repl_entry_is_decl(entry)
        forms = [entry] if _repl_is_statement(entry) else [f"!({entry})", entry]
        committed = False
        last_err = ""
        for form in forms:
            program = "\n".join(["hush(true);seed(12345)"] + decls + stmts
                                + ["hush(false)", form]) + "\n"
            with tempfile.TemporaryDirectory(prefix="kshana-repl-") as td:
                src = Path(td) / "repl.ksh"
                src.write_text(program, encoding="utf-8")
                try:
                    binary = build(src, Path(td) / "prog")
                except KshanaError as exc:
                    last_err = json.dumps({"ok": False, "error": exc.to_dict()},
                                          ensure_ascii=False) \
                        if json_errors else str(exc)
                    continue
                result = subprocess.run([str(binary)], capture_output=True,
                                        text=True, timeout=30)
            out = result.stdout
            suffix = out[len(prev_out):] if out.startswith(prev_out) else out
            if result.returncode == 0:
                sys.stdout.write(suffix)
                sys.stdout.flush()
                if result.stderr:
                    sys.stderr.write(result.stderr)
                prev_out = out
                (decls if is_decl else stmts).append(entry)
                committed = True
                break
            last_err = result.stderr.strip() or f"exit code {result.returncode}"
            if suffix:
                sys.stdout.write(suffix)
                sys.stdout.flush()
            break
        if not committed and last_err:
            print(last_err, file=sys.stderr)


def _pkg_dir() -> Path:
    return Path(os.environ.get("HOME", "")) / ".kshana" / "packages"


# --- Package manager v6.2: semver constraints, lockfile, registry index ---
# Spec:  user/repo[@constraint][#branch] | git-url[@constraint][#branch]
#        local-dir[@constraint] | bare-name[@constraint] (registry index)
# Constraint: 1.2.3 | ^1.2.3 | ~1.2 | >=1.0.0,<2.0.0 | 1.2.x | *
# Manifest: ./kshana.json {name,version,entry,dependencies:{name:spec}}
# Lockfile: ./kshana.lock {version:1,packages:{name:{source,version,ref,
#           commit,constraint}}} -- `install --locked` reproduces it.
# Registry index: kshana-index.json (./, $KSHANA_INDEX, ~/.kshana/index.json
#           or --index) {"packages":{name:{"source":"user/repo",
#           "versions":["1.0.0"] or {"1.0.0":{"ref":"v1.0.0"}}}}}

def _semver(text):
    """'v1.2.3-rc1' -> ((1,2,3), 'rc1') or None. Strict (v8.52):
    prerelease is dot-separated [0-9A-Za-z-] identifiers, numeric
    parts <= 9 digits (self compiler ti() parity); a version like
    1.0.0-../../evil or with spaces is not semver."""
    t = str(text).strip()
    if t[:1] in ("v", "V"):
        t = t[1:]
    core, dash, pre = t.partition("-")
    parts = core.split(".")
    if not 1 <= len(parts) <= 3 or not all(
            x.isdigit() and len(x) <= 9 for x in parts):
        return None
    if dash:
        if not pre or len(pre) > 128 or not all(
                seg and all(c.isalnum() and c.isascii() or c == "-"
                            for c in seg)
                for seg in pre.split(".")):
            return None
    nums = [int(x) for x in parts] + [0] * (3 - len(parts))
    return (tuple(nums), pre, len(parts))


def _semver_key(text):
    sv = _semver(text)
    if sv is None:
        return None
    nums, pre, _ = sv
    # release > prerelease of same core
    return (nums, 0 if pre else 1, pre)


def _constraint_ok(constraint, version) -> bool:
    if not constraint or constraint in ("*", "x", "latest"):
        return True
    sv = _semver(version)
    if sv is None:
        return False
    nums = sv[0]
    for part in constraint.split(","):
        part = part.strip()
        if not part or part in ("*", "x"):
            continue
        op = "="
        for cand in (">=", "<=", ">", "<", "=", "^", "~"):
            if part.startswith(cand):
                op, part = cand, part[len(cand):].strip()
                break
        if part.endswith((".x", ".*")):
            base = part[:-2].split(".")
            if not all(x.isdigit() for x in base):
                return False
            if nums[:len(base)] != tuple(int(x) for x in base):
                return False
            continue
        cv = _semver(part)
        if cv is None:
            return False
        cnums, _pre, nparts = cv
        if op == "=":
            if nums != cnums:
                return False
        elif op == ">=":
            if nums < cnums:
                return False
        elif op == "<=":
            if nums > cnums:
                return False
        elif op == ">":
            if nums <= cnums:
                return False
        elif op == "<":
            if nums >= cnums:
                return False
        elif op == "~":
            hi = (cnums[0] + 1, 0, 0) if nparts == 1 else \
                (cnums[0], cnums[1] + 1, 0)
            if not cnums <= nums < hi:
                return False
        elif op == "^":
            if cnums[0] > 0:
                hi = (cnums[0] + 1, 0, 0)
            elif cnums[1] > 0:
                hi = (0, cnums[1] + 1, 0)
            else:
                hi = (0, 0, cnums[2] + 1)
            if not cnums <= nums < hi:
                return False
    return True


def _parse_spec(spec):
    """-> (source, constraint, branch)."""
    branch = ""
    if "#" in spec:
        spec, branch = spec.split("#", 1)
    constraint = ""
    at = spec.rfind("@")
    if at > spec.rfind("/") and at > 0:
        constraint = spec[at + 1:]
        spec = spec[:at]
    return spec, constraint, branch


def _pkg_name_of(source):
    name = source.rstrip("/").split("/")[-1]
    if name.endswith(".git"):
        name = name[:-4]
    return name


def _read_json_file(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return None


def _pkg_meta(name):
    return _read_json_file(_pkg_dir() / name / ".kshana-meta.json") or {}


def _pkg_manifest_of(dest):
    return _read_json_file(Path(dest) / "kshana.json") or {}


_INDEX_REMOTE = False      # index came from http(s)/git, not a local file
_INDEX_MAX = 4 * 1024 * 1024


def _plaintext_warn(url):
    """http:// / git:// package or index source = MITM can swap the
    code being installed. Warn loudly (localhost exempt); https/ssh
    stay silent. Rejecting would break intranet registries."""
    low = str(url).lower()
    if low.startswith(("http://", "git://")):
        host = low.split("://", 1)[1].split("/")[0].split("@")[-1]
        host = host.split(":")[0].strip("[]")
        if host not in ("localhost", "127.0.0.1", "::1"):
            print(f"warning: plaintext source {url} -- network "
                  f"attacker can substitute package code; "
                  f"https/ssh use karo", file=sys.stderr)


def _registry_cache_dir(url):
    import hashlib
    key = hashlib.sha256(url.encode()).hexdigest()[:16]
    return Path(os.environ.get("HOME", "")) / ".kshana" / "registry" / key


def _fetch_index(spec):
    """Hosted registry index (v7.2, docs/REGISTRY.md): spec may be a
    local file, an http(s) URL to index.json, or a git URL / local git
    repo containing index.json at its root (cloned/pulled into
    ~/.kshana/registry/<hash>). Returns packages dict or None."""
    global _INDEX_REMOTE
    if not spec:
        return None
    spec = str(spec)
    if spec.startswith(("http://", "https://")) and \
            not spec.endswith(".git"):
        _plaintext_warn(spec)
        try:
            import urllib.request
            with urllib.request.urlopen(spec, timeout=15) as resp:
                _plaintext_warn(resp.geturl())   # https->http redirect
                raw = resp.read(_INDEX_MAX + 1)
            if len(raw) > _INDEX_MAX:
                print("warning: registry index 4MiB se bada hai, "
                      "ignore kiya", file=sys.stderr)
                return None
            data = json.loads(raw.decode("utf-8"))
            if isinstance(data, dict):
                _INDEX_REMOTE = True
                return data.get("packages", data)
        except Exception:
            return None
        return None
    if spec.endswith(".git") or spec.startswith("git@"):
        if not _valid_git_url(spec):
            return None
        _plaintext_warn(spec)
        cache = _registry_cache_dir(spec)
        # cache poisoning guard: planted symlink / foreign repo in
        # the cache slot must not be pulled or read as this registry
        if cache.is_symlink():
            return None
        if (cache / ".git").exists():
            origin = subprocess.run(
                ["git", "-C", str(cache), "remote", "get-url", "origin"],
                capture_output=True, text=True).stdout.strip()
            if origin != spec:
                print("warning: registry cache origin match nahi "
                      "karta, ignore kiya", file=sys.stderr)
                return None
            subprocess.run(["git", "-C", str(cache), "pull", "-q",
                            "--ff-only"], capture_output=True, text=True)
        else:
            cache.parent.mkdir(parents=True, exist_ok=True)
            r = subprocess.run(["git", "clone", "-q", "--depth", "1", "--",
                                spec, str(cache)],
                               capture_output=True, text=True)
            if r.returncode != 0:
                return None
        data = _read_json_file(cache / "index.json")
        if isinstance(data, dict):
            _INDEX_REMOTE = True
            return data.get("packages", data)
        return None
    data = _read_json_file(Path(spec).expanduser())
    if isinstance(data, dict):
        return data.get("packages", data)
    # local directory (registry checkout) -> index.json inside
    data = _read_json_file(Path(spec).expanduser() / "index.json")
    if isinstance(data, dict):
        return data.get("packages", data)
    return None


def _load_index(index_path=None):
    global _INDEX_REMOTE
    _INDEX_REMOTE = False
    cands = [index_path, os.environ.get("KSHANA_INDEX"),
             os.environ.get("KSHANA_REGISTRY"),
             str(Path.cwd() / "kshana-index.json"),
             str(Path(os.environ.get("HOME", "")) / ".kshana" /
                 "index.json")]
    for cand in cands:
        if not cand:
            continue
        data = _fetch_index(cand)
        if data is not None:
            return data
    return {}


def _valid_git_url(url: str) -> bool:
    # Reject option injection (-...), ext::/fd:: command transports and
    # non-allowlisted schemes. Local paths and scp-style git@host:path ok.
    if not url or url.startswith("-"):
        return False
    if any(ord(c) <= 32 or ord(c) == 127 for c in url):
        return False        # whitespace/control: no smuggled options
    low = url.lower()
    if "::" in url.split("://")[0]:
        return False        # ext::/fd::/any command transport
    if low.startswith(("ext::", "fd::")):
        return False
    if "://" in url:
        return low.split("://", 1)[0] in ("https", "http", "git", "ssh",
                                           "git+ssh", "file")
    return True


def _valid_ref(ref: str) -> bool:
    return bool(ref) and not ref.startswith("-") and ".." not in ref \
        and not any(c in ref for c in " ~^:?*[\\") \
        and not ref.endswith(("/", ".lock"))


def _git_tags(url):
    if not _valid_git_url(url):
        return None, f"unsafe git url: {url}"
    result = subprocess.run(["git", "ls-remote", "--tags", "--", url],
                            capture_output=True, text=True)
    if result.returncode != 0:
        return None, result.stderr.strip()
    tags = {}
    for line in result.stdout.splitlines():
        _sha, _, ref = line.partition("\t")
        if ref.startswith("refs/tags/") and not ref.endswith("^{}"):
            tag = ref[len("refs/tags/"):]
            if _semver(tag):
                ver = tag[1:] if tag[:1] in ("v", "V") else tag
                tags[ver] = tag
    return tags, ""


def _resolve_version(source, url, constraint, index_entry):
    """Pick (version, ref) for a git source under constraint."""
    tags, err = _git_tags(url)
    if tags is None:
        # offline / unreachable: fall back to registry index versions
        versions = {}
        if index_entry:
            raw = index_entry.get("versions", [])
            if isinstance(raw, dict):
                versions = {v: (info or {}).get("ref", "v" + v)
                            for v, info in raw.items()}
            else:
                versions = {v: "v" + v for v in raw}
        tags = versions
        if not tags:
            return None, None, f"git ls-remote fail hua: {err}"
    ok = [v for v in tags if _constraint_ok(constraint, v)]
    if not ok:
        avail = ", ".join(sorted(tags, key=_semver_key)) or "(koi tag nahi)"
        return None, None, (f"'{source}' ka koi version constraint "
                            f"'{constraint}' satisfy nahi karta; "
                            f"available: {avail}")
    best = max(ok, key=_semver_key)
    return best, tags[best], ""


def _remove_dest(dest):
    """Remove a package dir without following a planted symlink."""
    dest = Path(dest)
    if dest.is_symlink() or dest.is_file():
        dest.unlink()
    elif dest.is_dir():
        shutil.rmtree(dest)


def _escaping_symlink(dest):
    """First symlink inside dest resolving outside dest, or None.
    A package must not smuggle links to ~/.ssh etc into the
    packages tree (meta write / later imports would follow them)."""
    dest = Path(dest)
    real = dest.resolve()
    for dirpath, dirnames, filenames in os.walk(dest):
        for entry in dirnames + filenames:
            p = Path(dirpath) / entry
            if p.is_symlink():
                target = p.resolve()
                if target != real and real not in target.parents:
                    return p
    return None


def _valid_entry_path(entry):
    """Manifest entry: relative .ksh path inside the package."""
    return bool(entry) and not entry.startswith(("/", "\\")) \
        and "\\" not in entry \
        and ".." not in entry.split("/") \
        and all(ord(c) > 32 for c in entry)


def _install_one(name, source, constraint, branch, index_entry,
                 force=False, locked=None):
    """Install a single package (no deps). Returns (info, error)."""
    if not _valid_pkg_name(name):
        return None, f"bad package name {name!r}"
    if branch and not _valid_ref(branch):
        return None, f"bad branch/ref {branch!r}"
    dest = _pkg_dir() / name
    local = Path(source).expanduser()
    # local git repo + constraint/branch -> clone at resolved ref,
    # plain local directory -> copy as-is
    is_local = local.is_dir() and not (
        (constraint or branch) and (local / ".git").exists())
    if "://" in source or source.startswith("git@"):
        url = source
    elif local.is_dir() and not is_local:
        url = str(local)          # local git repo: clone from path
    elif source.count("/") == 1 and not is_local:
        user, _, repo = source.partition("/")
        if not (_valid_pkg_name(user) and _valid_pkg_name(repo)):
            return None, f"bad github spec {source!r} (user/repo)"
        url = f"https://github.com/{source}.git"
    elif is_local:
        url = ""
    else:
        return None, ("install spec hai <github-user/repo>, git URL, "
                      "local directory, ya registry index ka naam")
    if url and not _valid_git_url(url):
        return None, f"unsafe git url: {url}"
    if url:
        _plaintext_warn(url)
    version, ref = "", branch
    if locked:
        version, ref = locked.get("version", ""), locked.get("ref", "")
    elif constraint and not branch and not is_local:
        version, ref, err = _resolve_version(source, url, constraint,
                                             index_entry)
        if err:
            return None, err
    if dest.exists():
        meta = _pkg_meta(name)
        cur = meta.get("version") or _pkg_manifest_of(dest).get("version", "")
        satisfied = (not constraint or _constraint_ok(constraint, cur)) \
            and (not branch or meta.get("ref") == branch) \
            and (not locked or meta.get("commit") == locked.get("commit")
                 or cur == version)
        if satisfied and not force and (constraint or branch or locked):
            return {"name": name, "source": source, "version": cur,
                    "ref": meta.get("ref", ref), "commit": meta.get("commit", ""),
                    "constraint": constraint, "already": True}, ""
        if not force and not constraint and not branch and not locked:
            return None, (f"'{name}' already installed at {dest} "
                          f"(use --force to reinstall)")
        if not satisfied or force:
            _remove_dest(dest)
        else:
            return {"name": name, "source": source, "version": cur,
                    "ref": meta.get("ref", ref),
                    "commit": meta.get("commit", ""),
                    "constraint": constraint, "already": True}, ""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if is_local:
        # symlinks=True: preserve links so the escape scan below can
        # reject them; default copytree silently copied the TARGET
        # content (e.g. a link to a secret file) into the package.
        shutil.copytree(local, dest, symlinks=True,
                        ignore=shutil.ignore_patterns(".git", "__pycache__"))
    else:
        if ref and not _valid_ref(ref):
            return None, f"bad branch/ref {ref!r}"
        cmd = ["git", "clone", "--depth", "1"]
        if ref:
            cmd += ["--branch", ref]
        cmd += ["--", url, str(dest)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0 and ref.startswith("v"):
            # index guessed a v-prefixed tag; try the bare version tag
            _remove_dest(dest)
            cmd[cmd.index(ref)] = ref[1:]
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode == 0:
                ref = ref[1:]
        if result.returncode != 0:
            _remove_dest(dest)
            return None, f"git clone fail hua:\n{result.stderr.strip()}"
        if locked and locked.get("commit") and \
                not re.fullmatch(r"[0-9a-fA-F]{7,64}", locked["commit"]):
            _remove_dest(dest)
            return None, "locked commit hex nahi hai"
        if locked and locked.get("commit"):
            head = subprocess.run(["git", "-C", str(dest), "rev-parse", "HEAD"],
                                  capture_output=True, text=True).stdout.strip()
            if head != locked["commit"]:
                subprocess.run(["git", "-C", str(dest), "fetch", "--depth", "1",
                                "origin", locked["commit"]],
                               capture_output=True, text=True)
                co = subprocess.run(["git", "-C", str(dest), "checkout", "-q",
                                     locked["commit"]],
                                    capture_output=True, text=True)
                if co.returncode != 0:
                    return None, (f"locked commit {locked['commit']} "
                                  f"checkout fail hua")
    bad_link = _escaping_symlink(dest)
    if bad_link is not None:
        _remove_dest(dest)
        return None, (f"'{name}' mein package ke bahar jaane wala "
                      f"symlink hai ({bad_link.name}); install roka")
    manifest = _pkg_manifest_of(dest)
    mname = str(manifest.get("name", ""))
    if mname and mname != name:
        _remove_dest(dest)
        return None, (f"manifest name '{mname}' requested '{name}' "
                      f"se match nahi karta; install roka")
    mver = str(manifest.get("version", ""))
    if mver and _semver(mver) is None:
        _remove_dest(dest)
        return None, f"'{name}' manifest version semver nahi hai: {mver!r}"
    mentry = str(manifest.get("entry", ""))
    if mentry and not _valid_entry_path(mentry):
        _remove_dest(dest)
        return None, f"'{name}' manifest entry path unsafe hai: {mentry!r}"
    if not version:
        version = mver
    if constraint and not branch:
        if not version:
            _remove_dest(dest)
            return None, (f"'{name}' ke kshana.json mein version nahi hai; "
                          f"constraint '{constraint}' verify nahi ho sakta")
        if not _constraint_ok(constraint, version):
            _remove_dest(dest)
            return None, (f"'{name}' version {version} constraint "
                          f"'{constraint}' satisfy nahi karta")
    commit = ""
    if (dest / ".git").exists():
        commit = subprocess.run(["git", "-C", str(dest), "rev-parse", "HEAD"],
                                capture_output=True, text=True).stdout.strip()
    info = {"name": name, "source": source, "version": version,
            "ref": ref, "commit": commit, "constraint": constraint}
    meta_path = dest / ".kshana-meta.json"
    if meta_path.is_symlink():
        meta_path.unlink()   # never write through a planted link
    meta_path.write_text(
        json.dumps(info, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return info, ""


def _install_with_deps(specs, index, force=False, locked_map=None):
    """specs: {name: spec-string}. Transitive deps from each package's
    kshana.json; constraints accumulate, conflicts are errors.
    Returns (installed-info dict, error)."""
    installed = {}
    constraints = {}
    queue = list(specs.items())
    rounds = 0
    while queue:
        rounds += 1
        if rounds > 200:
            return installed, "dependency resolution loop (cycle?)"
        name, spec = queue.pop(0)
        source, constraint, branch = _parse_spec(spec)
        locked = (locked_map or {}).get(name)
        if locked:
            source = locked.get("source", source)
            constraint = locked.get("constraint", constraint)
        index_entry = None
        if "/" not in source and "://" not in source \
                and not Path(source).expanduser().is_dir():
            index_entry = index.get(source)
            if index_entry is None:
                return installed, (f"'{source}' registry index mein nahi "
                                   f"hai (kshana-index.json / --index / "
                                   f"$KSHANA_INDEX dekho)")
            name = source
            if not isinstance(index_entry, dict):
                return installed, f"index entry '{name}' object nahi hai"
            source = str(index_entry.get("source", ""))
            if not source:
                return installed, f"index entry '{name}' mein source nahi hai"
            if _INDEX_REMOTE and "://" not in source \
                    and not source.startswith("git@") \
                    and (source.count("/") != 1
                         or Path(source).expanduser().is_dir()):
                # a remote index must not point at a local path:
                # that copies arbitrary local dirs into packages
                return installed, (f"remote registry index ka source "
                                   f"local path nahi ho sakta: {source!r}")
        if not name:
            name = _pkg_name_of(source)
        if not _valid_pkg_name(name):
            return installed, f"bad package name {name!r} (spec {spec!r})"
        if constraint:
            constraints.setdefault(name, []).append(constraint)
        combined = ",".join(constraints.get(name, []))
        if name in installed and not locked:
            cur = installed[name].get("version", "")
            if _constraint_ok(combined, cur):
                continue
            # re-resolve under all constraints seen so far
            info, err = _install_one(name, source, combined, branch,
                                     index_entry, force=True)
        else:
            info, err = _install_one(name, source, combined, branch,
                                     index_entry, force=force,
                                     locked=locked)
        if err:
            return installed, err
        installed[name] = info
        if not info.get("already"):
            label = f"{name}@{info['version']}" if info["version"] else name
            entry = _pkg_entry(name)
            if entry is None:
                print(f"warning: '{name}' installed at {_pkg_dir() / name} "
                      f"but no entry file ({name}.ksh/main.ksh/lib.ksh/"
                      f"index.ksh); use &\"pkg:{name}/file.ksh\"",
                      file=sys.stderr)
            else:
                print(f"installed {label} -> {_pkg_dir() / name} "
                      f"(entry {entry.name}); use &\"pkg:{name}\"")
        else:
            label = f"{name}@{info['version']}" if info["version"] else name
            print(f"already installed {label}")
        deps = _pkg_manifest_of(_pkg_dir() / name).get("dependencies", {})
        if isinstance(deps, dict):
            for dep_name, dep_spec in deps.items():
                if not _valid_pkg_name(str(dep_name)) \
                        or not isinstance(dep_spec, str):
                    return installed, (f"'{name}' ki dependency "
                                       f"invalid hai: {dep_name!r}")
                if dep_name not in installed or \
                        not _constraint_ok(
                            ",".join(constraints.get(dep_name, []) +
                                     [_parse_spec(str(dep_spec))[1]]),
                            installed[dep_name].get("version", "")):
                    queue.append((dep_name, str(dep_spec)))
    return installed, ""


def _write_lock(installed):
    lock_path = Path.cwd() / "kshana.lock"
    old = _read_json_file(lock_path) or {}
    packages = old.get("packages", {}) if isinstance(old, dict) else {}
    if not isinstance(packages, dict):
        packages = {}
    packages = {k: v for k, v in packages.items()
                if _valid_pkg_name(str(k)) and isinstance(v, dict)}
    for name, info in installed.items():
        packages[name] = {k: info.get(k, "") for k in
                          ("source", "version", "ref", "commit", "constraint")}
    lock_path.write_text(json.dumps({"version": 1, "packages": packages},
                                    indent=2, sort_keys=True) + "\n",
                         encoding="utf-8")
    return lock_path


def pkg_install(spec=None, force=False, index_path=None, locked=False,
                save=False) -> int:
    index = _load_index(index_path)
    manifest_path = Path.cwd() / "kshana.json"
    if locked:
        lock = _read_json_file(Path.cwd() / "kshana.lock")
        if not lock or not lock.get("packages"):
            print("error: kshana.lock nahi mila (--locked ke liye chahiye)",
                  file=sys.stderr)
            return 1
        if not isinstance(lock["packages"], dict):
            print("error: kshana.lock packages object nahi hai",
                  file=sys.stderr)
            return 1
        for lname, info in lock["packages"].items():
            if not _valid_pkg_name(str(lname)) \
                    or not isinstance(info, dict) \
                    or not isinstance(info.get("source", ""), str) \
                    or (info.get("ref") and not _valid_ref(str(info["ref"]))) \
                    or (info.get("commit") and not re.fullmatch(
                        r"[0-9a-fA-F]{7,64}", str(info["commit"]))) \
                    or (info.get("version")
                        and _semver(str(info["version"])) is None):
                print(f"error: kshana.lock entry invalid hai: {lname!r}",
                      file=sys.stderr)
                return 1
        specs = {name: info.get("source", name)
                 for name, info in lock["packages"].items()}
        _installed, err = _install_with_deps(specs, index, force=force,
                                             locked_map=lock["packages"])
        if err:
            print(f"error: {err}", file=sys.stderr)
            return 1
        return 0
    if spec is None:
        manifest = _read_json_file(manifest_path)
        deps = (manifest or {}).get("dependencies", {})
        if not deps:
            print("error: kshana.json mein dependencies nahi hain "
                  "(ya spec do: kshana install user/repo[@^1.2.0])",
                  file=sys.stderr)
            return 1
        if not isinstance(deps, dict) or not all(
                isinstance(v, str) for v in deps.values()):
            print("error: kshana.json dependencies invalid hain",
                  file=sys.stderr)
            return 1
        installed, err = _install_with_deps(
            dict(deps), index, force=force)
        if err:
            print(f"error: {err}", file=sys.stderr)
            return 1
        _write_lock(installed)
        print(f"lockfile likha: {Path.cwd() / 'kshana.lock'}")
        return 0
    source, _c, _b = _parse_spec(spec)
    name = source if "/" not in source else _pkg_name_of(source)
    installed, err = _install_with_deps({name: spec}, index, force=force)
    if err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    if save or manifest_path.is_file():
        manifest = _read_json_file(manifest_path) or {}
        deps = manifest.get("dependencies", {})
        deps[name] = spec
        manifest["dependencies"] = deps
        manifest_path.write_text(json.dumps(manifest, indent=2,
                                            sort_keys=True) + "\n",
                                 encoding="utf-8")
        _write_lock(installed)
        print(f"manifest+lockfile update: {manifest_path}, "
              f"{Path.cwd() / 'kshana.lock'}")
    return 0


def pkg_update(name=None, index_path=None) -> int:
    index = _load_index(index_path)
    manifest = _read_json_file(Path.cwd() / "kshana.json") or {}
    deps = manifest.get("dependencies", {})
    base = _pkg_dir()
    names = [name] if name else sorted(
        d.name for d in base.iterdir() if d.is_dir()) if base.is_dir() else []
    if not names:
        print("(no packages installed)")
        return 0
    installed = {}
    for pkg_name in names:
        if not _valid_pkg_name(pkg_name):
            print(f"error: bad package name {pkg_name!r}", file=sys.stderr)
            return 1
        if not (base / pkg_name).is_dir():
            print(f"error: '{pkg_name}' installed nahi hai", file=sys.stderr)
            return 1
        meta = _pkg_meta(pkg_name)
        spec = deps.get(pkg_name)
        if spec is None:
            source = meta.get("source", "")
            if not source:
                print(f"skip {pkg_name}: source maloom nahi "
                      f"(meta/manifest nahi hai)")
                continue
            spec = source
            if meta.get("ref") and not _semver(meta["ref"]):
                spec += "#" + meta["ref"]       # branch pin: latest head
            elif meta.get("constraint"):
                spec += "@" + meta["constraint"]
            else:
                spec += "@*"
        before = meta.get("version", "") or \
            _pkg_manifest_of(base / pkg_name).get("version", "")
        before_commit = meta.get("commit", "")
        got, err = _install_with_deps({pkg_name: str(spec)}, index,
                                      force=True)
        if err:
            print(f"error: {err}", file=sys.stderr)
            return 1
        installed.update(got)
        after = got[pkg_name].get("version", "")
        if after == before and got[pkg_name].get("commit", "") == before_commit:
            print(f"{pkg_name}@{after} already up to date")
        else:
            print(f"updated {pkg_name}: {before or '?'} -> {after or '?'}")
    if (Path.cwd() / "kshana.json").is_file() or \
            (Path.cwd() / "kshana.lock").is_file():
        _write_lock(installed)
    return 0


def pkg_list() -> int:
    base = _pkg_dir()
    if not base.is_dir():
        print("(no packages installed)")
        return 0
    names = sorted(d.name for d in base.iterdir() if d.is_dir())
    if not names:
        print("(no packages installed)")
        return 0
    for name in names:
        entry = _pkg_entry(name)
        version = _pkg_meta(name).get("version") or \
            _pkg_manifest_of(base / name).get("version", "")
        print(f"{name}\t{version or '-'}\t"
              f"{entry.name if entry else '(no entry file)'}")
    return 0


def pkg_remove(name: str) -> int:
    if not _valid_pkg_name(name):
        print(f"error: bad package name {name!r}", file=sys.stderr)
        return 1
    dest = _pkg_dir() / name
    if not dest.is_dir() and not dest.is_symlink():
        print(f"error: '{name}' installed nahi hai", file=sys.stderr)
        return 1
    _remove_dest(dest)
    manifest_path = Path.cwd() / "kshana.json"
    manifest = _read_json_file(manifest_path)
    if manifest and name in manifest.get("dependencies", {}):
        del manifest["dependencies"][name]
        manifest_path.write_text(json.dumps(manifest, indent=2,
                                            sort_keys=True) + "\n",
                                 encoding="utf-8")
    lock_path = Path.cwd() / "kshana.lock"
    lock = _read_json_file(lock_path)
    if lock and name in lock.get("packages", {}):
        del lock["packages"][name]
        lock_path.write_text(json.dumps(lock, indent=2, sort_keys=True)
                             + "\n", encoding="utf-8")
    print(f"removed {name}")
    return 0


def _git_out(args, cwd=None):
    r = subprocess.run(["git"] + args, capture_output=True, text=True,
                       cwd=cwd)
    return r.stdout.strip() if r.returncode == 0 else ""


def pkg_publish(registry=None, dry_run=False, source=None, push=False):
    """kshana publish: register ./kshana.json package in a git-based
    registry (docs/REGISTRY.md). Registry = local dir (index.json
    edited in place; committed if it is a git repo) or git URL
    (cloned, edited, committed, pushed). --dry-run prints the entry."""
    manifest = _read_json_file(Path.cwd() / "kshana.json")
    if not manifest:
        print("error: ./kshana.json nahi mila (package dir se chalao)",
              file=sys.stderr)
        return 1
    name = str(manifest.get("name", ""))
    version = str(manifest.get("version", ""))
    if not _valid_pkg_name(name):
        print(f"error: kshana.json name invalid hai: {name!r}",
              file=sys.stderr)
        return 1
    if _semver(version) is None:
        print(f"error: kshana.json version semver nahi hai: {version!r}",
              file=sys.stderr)
        return 1
    entry = manifest.get("entry") or ""
    if entry and not _valid_entry_path(str(entry)):
        print(f"error: kshana.json entry path unsafe hai: {entry!r}",
              file=sys.stderr)
        return 1
    cands = [entry] if entry else [f"{name}.ksh", "main.ksh", "lib.ksh",
                                   "index.ksh"]
    if not any((Path.cwd() / c).is_file() for c in cands if c):
        print(f"error: entry file nahi mili ({', '.join(cands)})",
              file=sys.stderr)
        return 1
    if not source:
        source = _git_out(["remote", "get-url", "origin"])
    if not source:
        print("error: source maloom nahi (git remote origin set karo ya "
              "--source do)", file=sys.stderr)
        return 1
    if not _valid_git_url(source):
        print(f"error: unsafe git url: {source}", file=sys.stderr)
        return 1
    _plaintext_warn(source)
    commit = _git_out(["rev-parse", "HEAD"])
    ref = "v" + version
    entry_json = {"source": source,
                  "versions": {version: {"ref": ref, "commit": commit}}}
    if manifest.get("description"):
        entry_json["description"] = str(manifest["description"])
    if dry_run:
        print(json.dumps({name: entry_json}, indent=2, sort_keys=True))
        return 0
    registry = registry or os.environ.get("KSHANA_REGISTRY", "")
    if not registry:
        print("error: registry do (--registry <dir|git-url> ya "
              "$KSHANA_REGISTRY)", file=sys.stderr)
        return 1
    tmp = None
    if registry.endswith(".git") or registry.startswith("git@"):
        if not _valid_git_url(registry):
            print(f"error: unsafe git url: {registry}", file=sys.stderr)
            return 1
        _plaintext_warn(registry)
        tmp = tempfile.mkdtemp(prefix="kshana-registry-")
        r = subprocess.run(["git", "clone", "-q", "--", registry,
                            tmp + "/reg"], capture_output=True, text=True)
        if r.returncode != 0:
            print(f"error: registry clone fail: {r.stderr.strip()}",
                  file=sys.stderr)
            shutil.rmtree(tmp, ignore_errors=True)
            return 1
        reg_dir = Path(tmp) / "reg"
    else:
        reg_dir = Path(registry).expanduser()
        reg_dir.mkdir(parents=True, exist_ok=True)
    try:
        index_path = reg_dir / "index.json"
        if index_path.is_symlink():
            # writing through a planted index.json symlink would
            # overwrite an arbitrary file with registry JSON
            print("error: registry index.json symlink hai; publish roka",
                  file=sys.stderr)
            return 1
        index = _read_json_file(index_path) or {"version": 1,
                                                "packages": {}}
        packages = index.setdefault("packages", {})
        existing = packages.get(name, {})
        versions = existing.get("versions", {})
        if isinstance(versions, list):
            versions = {v: {"ref": "v" + v} for v in versions}
        if version in versions and \
                versions[version].get("commit") not in ("", commit):
            print(f"error: {name}@{version} pehle se published hai "
                  f"(alag commit); version badhao", file=sys.stderr)
            return 1
        versions[version] = {"ref": ref, "commit": commit}
        merged = dict(existing)
        merged.update(entry_json)
        merged["versions"] = versions
        packages[name] = merged
        index["version"] = 1
        index_path.write_text(json.dumps(index, indent=2, sort_keys=True)
                              + "\n", encoding="utf-8")
        if (reg_dir / ".git").exists():
            subprocess.run(["git", "-C", str(reg_dir), "add", "index.json"],
                           capture_output=True, text=True)
            r = subprocess.run(
                ["git", "-C", str(reg_dir), "commit", "-q", "-m",
                 f"publish {name}@{version}"],
                capture_output=True, text=True)
            if r.returncode != 0 and "nothing to commit" not in \
                    (r.stdout + r.stderr):
                print(f"error: registry commit fail: {r.stderr.strip()}",
                      file=sys.stderr)
                return 1
            if tmp or push:
                r = subprocess.run(["git", "-C", str(reg_dir), "push", "-q"],
                                   capture_output=True, text=True)
                if r.returncode != 0:
                    print(f"error: registry push fail: {r.stderr.strip()}",
                          file=sys.stderr)
                    return 1
        print(f"published {name}@{version} -> {registry} "
              f"(ref {ref}, commit {commit[:12] or '-'})")
        return 0
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def pkg_graph(fmt="tree"):
    """kshana graph: dependency tree of ./kshana.json + installed
    packages (transitive), as tree / DOT / JSON."""
    manifest = _read_json_file(Path.cwd() / "kshana.json") or {}
    lock = (_read_json_file(Path.cwd() / "kshana.lock") or {}).get(
        "packages", {})
    root_name = str(manifest.get("name") or "(root)")
    root_ver = str(manifest.get("version") or "")
    nodes, edges, seen = {}, [], set()

    def version_of(name):
        if name in lock:
            return str(lock[name].get("version", ""))
        return str(_pkg_meta(name).get("version") or
                   _pkg_manifest_of(_pkg_dir() / name).get("version", ""))

    def walk(name, deps, path):
        for dep, spec in sorted((deps or {}).items()):
            _src, constraint, _br = _parse_spec(str(spec))
            ver = version_of(dep)
            nodes[dep] = {"name": dep, "version": ver,
                          "source": str(spec)}
            edges.append({"from": name, "to": dep,
                          "constraint": constraint})
            if dep in path or dep in seen:
                continue
            seen.add(dep)
            sub = _pkg_manifest_of(_pkg_dir() / dep).get("dependencies", {})
            walk(dep, sub, path + [dep])

    walk(root_name, manifest.get("dependencies", {}), [root_name])
    if fmt == "json":
        print(json.dumps(
            {"root": {"name": root_name, "version": root_ver},
             "nodes": [nodes[k] for k in sorted(nodes)],
             "edges": edges}, indent=2, sort_keys=True))
        return 0
    if fmt == "dot":
        print("digraph kshana {")
        print(f'  "{root_name}" [shape=box];')
        for e in edges:
            label = f' [label="{e["constraint"]}"]' if e["constraint"] \
                else ""
            print(f'  "{e["from"]}" -> "{e["to"]}"{label};')
        print("}")
        return 0
    print(root_name + (f"@{root_ver}" if root_ver else ""))
    printed = set()

    def tree(deps, prefix, path):
        items = sorted((deps or {}).items())
        for i, (dep, spec) in enumerate(items):
            last = i == len(items) - 1
            _src, constraint, _br = _parse_spec(str(spec))
            ver = version_of(dep)
            label = dep + (f"@{ver}" if ver else " (not installed)")
            if constraint:
                label += f" [{constraint}]"
            note = ""
            if dep in path:
                note = " (cycle)"
            elif dep in printed:
                note = " (*)"
            print(prefix + ("└── " if last else "├── ") + label + note)
            if note:
                continue
            printed.add(dep)
            sub = _pkg_manifest_of(_pkg_dir() / dep).get("dependencies", {})
            tree(sub, prefix + ("    " if last else "│   "), path + [dep])

    tree(manifest.get("dependencies", {}), "", [root_name])
    if printed:
        print("(*) upar dikhaya gaya hai")
    return 0


def run_tests(path: str, json_out: bool = False) -> int:
    """kshana test [file|dir]: discover *_test.ksh / test_*.ksh files,
    run each $test_*() function in isolation (try/catch per test, assert
    failures are caught), print PASS/FAIL per test + summary. A file with
    no $test_* functions runs as-is (top-level asserts). Exit 0 = all pass.
    """
    import re as _re
    root = Path(path or ".")
    if root.is_file():
        files = [root]
    elif root.is_dir():
        files = sorted(
            f for f in list(root.rglob("*_test.ksh"))
            + list(root.rglob("test_*.ksh"))
            if ".git" not in f.parts)
    else:
        _emit_error(KshanaError(f"file nahi mili: {root}",
                                filename=str(root)), json_out)
        return 1
    passed = failed = 0
    results = []
    for f in files:
        source = _read_source(f)
        names = _re.findall(r"^\$(test_\w+)\s*\(", source, _re.M)
        if names:
            wrapper = source + "\n" + "\n".join(
                f'??{{{n}();!"PASS {n}"}}:{{!"FAIL {n}: "+ex()}}'
                for n in names) + "\n"
        else:
            wrapper = source
            names = [f.name]
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(
                    "w", suffix=".ksh", dir=str(f.parent),
                    prefix=".kshana-test-", delete=False,
                    encoding="utf-8") as fh:
                fh.write(wrapper)
                tmp = Path(fh.name)
            with tempfile.TemporaryDirectory(prefix="kshana-test-") as td:
                binary = build(tmp, Path(td) / "program")
                result = subprocess.run([str(binary)], capture_output=True,
                                        text=True, timeout=120)
            seen = {}
            for line in result.stdout.splitlines():
                if line.startswith("PASS "):
                    seen[line[5:].strip()] = (True, "")
                elif line.startswith("FAIL "):
                    rest = line[5:]
                    seen[rest.split(":")[0].strip()] = (False, rest)
            for n in names:
                if names == [f.name] and not _re.search(
                        r"^\$test_\w+\s*\(", source, _re.M):
                    ok = result.returncode == 0
                    detail = "" if ok else (result.stderr.strip()
                                             or result.stdout.strip())
                elif n in seen:
                    ok, detail = seen[n]
                else:
                    ok = False
                    detail = (f"{n}: no result (exit {result.returncode}) "
                              + result.stderr.strip())
                results.append({"file": str(f), "test": n, "ok": ok,
                                "detail": detail})
                if ok:
                    passed += 1
                else:
                    failed += 1
                if not json_out:
                    print(f"{f}: {'PASS' if ok else 'FAIL'} {n}"
                          + ("" if ok else f" -- {detail}"))
        except KshanaError as exc:
            failed += len(names)
            for n in names:
                results.append({"file": str(f), "test": n, "ok": False,
                                "detail": str(exc)})
                if not json_out:
                    print(f"{f}: FAIL {n} -- {exc}")
        except subprocess.TimeoutExpired:
            failed += len(names)
            if not json_out:
                print(f"{f}: FAIL timeout (120s)")
        finally:
            if tmp is not None and tmp.exists():
                tmp.unlink()
    if json_out:
        print(json.dumps({"ok": failed == 0 and passed > 0,
                          "passed": passed, "failed": failed,
                          "results": results}, ensure_ascii=False))
    else:
        print(f"test: {passed} passed, {failed} failed")
    return 0 if failed == 0 and passed > 0 else 1



# --- first-run CLI (v8.53): doctor / help topics / did-you-mean ---
_COMMANDS = [
    ("run", "compile + run a .ksh file"),
    ("build", "compile to a native binary (-o name)"),
    ("check", "static verifier (syntax/type/canonical)"),
    ("fmt", "rewrite to canonical symbol form (-w in place)"),
    ("migrate", "migrate legacy syntax to canonical (--check/--write)"),
    ("repl", "interactive REPL (:q quit)"),
    ("debug", "interactive debugger (b/c/s/n/p/bt)"),
    ("test", "run *_test.ksh tests"),
    ("prof", "profile per-function calls+ms"),
    ("emit-c", "print generated C"),
    ("lsp", "language server (stdio JSON-RPC)"),
    ("install", "install a package (user/repo@^1.2.0, or manifest deps)"),
    ("update", "re-resolve installed packages"),
    ("list", "list installed packages"),
    ("remove", "remove an installed package"),
    ("publish", "publish to a registry (docs/REGISTRY.md)"),
    ("graph", "dependency graph (--dot/--json)"),
    ("doctor", "check this installation (cc/curl/git/cache/stdlib)"),
    ("version", "print version"),
    ("help", "this help (help <command> for one command)"),
]
_HELP_EXTRA = {
    "run": ["  usage: kshana run file.ksh [-- program-args...]",
            "  options: --json --fast --debug --break <line|fn> "
            "--no-cache --cc <cc>"],
    "build": ["  usage: kshana build file.ksh [-o name] [--keep-c] [--json]"],
    "check": ["  usage: kshana check [--canonical] [--strict] "
              "[--json-errors] file.ksh"],
    "install": ["  usage: kshana install [user/repo[@^1.2.0]] "
                "[--index <registry>] [--locked] [--save]",
                "  no spec: install kshana.json manifest deps and "
                "write kshana.lock"],
    "doctor": ["  usage: kshana doctor [--json]",
               "  checks version, C compiler, curl, git, cache dir, "
               "packages, stdlib search path"],
    "test": ["  usage: kshana test [file|dir] [--json]"],
}


def _cmd_suggest(cmd: str) -> str:
    names = [n for n, _ in _COMMANDS]
    close = difflib.get_close_matches(cmd, names, n=1, cutoff=0.5)
    if close:
        return close[0]
    for n in names:
        if n.startswith(cmd) or cmd.startswith(n):
            return n
    return ""


def print_help(topic: str = "") -> int:
    if topic:
        descs = dict(_COMMANDS)
        if topic not in descs:
            print(f"unknown command: {topic}", file=sys.stderr)
            sug = _cmd_suggest(topic)
            if sug:
                print(f"  did you mean 'kshana {sug}'?", file=sys.stderr)
            print("  run 'kshana --help' for all commands",
                  file=sys.stderr)
            return 2
        print(f"kshana {topic} -- {descs[topic]}")
        for line in _HELP_EXTRA.get(
                topic, [f"  usage: kshana {topic} [file.ksh] [options]"
                        "  (see docs/CHEATSHEET.md)"]):
            print(line)
        return 0
    print(f"KSHANA {VERSION} -- a programming language designed "
          "exclusively for AI coding agents")
    print("usage: kshana <command> [file.ksh] [options] "
          "[-- program-args...]")
    print()
    print("commands:")
    for name, desc in _COMMANDS:
        print(f"  {name:<9}{desc}")
    print()
    print("global options: --json-errors --canonical --strict "
          "--strict-canonical --debug --fast --prof --coverage "
          "--check-overflow --release --break <line|fn> --version")
    print()
    print("first run:")
    print("  echo '!\"hello\",40+2' > hello.ksh")
    print("  kshana run hello.ksh        # hello 42")
    print("  kshana doctor               # is this installation healthy?")
    print("  kshana check --canonical --json-errors hello.ksh")
    return 0


def run_doctor(json_out: bool = False) -> int:
    cc = default_cc()
    cc_path = shutil.which(cc) if cc and " " not in cc else None
    if cc and Path(cc).is_file():
        cc_path = cc
    cc_ver = _cc_fingerprint(cc) if cc_path else ""
    curl_path = shutil.which("curl") or ""
    git_path = shutil.which("git") or ""
    cache = _cache_dir()
    cache_ok = any(os.access(d, os.W_OK)
                   for d in [cache, *cache.parents] if d.is_dir())
    rt_objects = (len([f for f in cache.glob("rt-*.o")
                       if f.stat().st_size > 0])
                  if cache.is_dir() else 0)
    sdir = _stdlib_dir()
    scount = len(list(sdir.glob("*.ksh"))) if sdir else 0
    pkg_dir = _pkg_dir()
    pcount = (sum(1 for d in pkg_dir.iterdir() if d.is_dir())
              if pkg_dir.is_dir() else 0)
    exe = Path(sys.argv[0]).resolve() if sys.argv and sys.argv[0] \
        else Path("kshana")
    ok = bool(cc_path) and cache_ok
    warnings = []
    if not curl_path:
        warnings.append("curl not found: hget/hpost/h2* HTTP builtins "
                        "will fail (install curl)")
    if not git_path:
        warnings.append("git not found: kshana install/publish of git "
                        "packages will fail (install git)")
    if not sdir:
        warnings.append("stdlib not found: &\"stdlib/...\" imports will "
                        "fail (reinstall with ./install.sh --prefix "
                        "~/.local or set KSHANA_STDLIB)")
    if json_out:
        print(json.dumps({
            "ok": ok, "version": VERSION, "exe": str(exe),
            "platform": _platform_tag(),
            "cc": {"name": cc, "path": cc_path or "",
                   "version": cc_ver, "ok": bool(cc_path)},
            "curl": curl_path, "git": git_path,
            "cache_dir": str(cache), "cache_ok": cache_ok,
            "runtime_cache_warm": rt_objects > 0,
            "runtime_cache_objects": rt_objects,
            "packages_dir": str(pkg_dir), "packages": pcount,
            "stdlib_dir": str(sdir) if sdir else "",
            "stdlib_modules": scount,
            "home": str(Path.home()),
            "tmp_dir": tempfile.gettempdir(),
            "warnings": warnings}))
        return 0 if ok else 1
    print(f"kshana {VERSION} ({_platform_tag()})")
    print(f"  exe:      {exe}")
    if cc_path:
        print(f"  ok   cc:  {cc_path} ({cc_ver})")
    else:
        print("  FAIL cc:  no C compiler found (cc/gcc/clang) -- "
              "install one, e.g. apt install gcc / pkg install clang "
              "/ xcode-select --install; kshana compiles via C")
    print(f"  ok   curl: {curl_path}" if curl_path else
          "  warn curl: not found (hget/hpost/h2* need it)")
    print(f"  ok   git:  {git_path}" if git_path else
          "  warn git:  not found (package install/publish need it)")
    print(f"  ok   cache: {cache}" if cache_ok else
          f"  FAIL cache: {cache} is not writable "
          "(set KSHANA_CACHE_DIR to a writable dir)")
    print(f"  runtime cache: {'warm' if rt_objects else 'cold'} "
          f"({rt_objects} object(s); first build warms it in the "
          f"background, v8.54)")
    print(f"  packages: {pkg_dir} ({pcount} installed)")
    print(f"  ok   stdlib: {sdir} ({scount} modules)" if sdir else
          "  warn stdlib: not found in search path (reinstall: "
          "./install.sh --prefix ~/.local, or set KSHANA_STDLIB)")
    for w in warnings:
        print(f"  warn: {w}", file=sys.stderr)
    if ok:
        print("doctor: ok -- try: kshana run examples/agent.ksh")
        return 0
    print("doctor: problems found (see FAIL lines above)",
          file=sys.stderr)
    return 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="kshana",
        description="KSHANA -- a programming language designed exclusively "
                    "for AI coding agents (symbol syntax -> C -> native binary)")
    parser.add_argument("--version", action="version", version=f"Kshana {VERSION}")
    parser.add_argument("--json-errors", action="store_true",
                        help="errors machine-readable JSON mein do (agent repair loop)")
    parser.add_argument("--canonical", action="store_true",
                        help="canonical ASCII-sigil form enforce karo (aliases reject)")
    parser.add_argument("--strict", action="store_true",
                        help="warnings (unused/unreachable/missing-return) ko error banao")
    parser.add_argument("--strict-canonical", action="store_true",
                        help="canonical form sakht: aliases, single-quote, "
                             "++/--, ->, number underscore sab reject")
    parser.add_argument("--debug", action="store_true",
                        help="debug trace: har line/function entry stderr par")
    parser.add_argument("--fast", action="store_true",
                        help="fast mode: inline/tail-call allowed, stack "
                             "trace approximate (default: exact trace)")
    parser.add_argument("--prof", action="store_true",
                        help="profiling: function calls/time report (stderr)")
    parser.add_argument("--coverage", action="store_true",
                        help="coverage: statement-line hit report (stderr)")
    parser.add_argument("--check-overflow", action="store_true",
                        help="int overflow par R113 error (default: wrap)")
    parser.add_argument("--fmt-expand", action="store_true",
                        help="fmt: statement blocks ko indented lines par todo")
    parser.add_argument("--fmt-indent", type=int, default=None,
                        help="fmt: indent spaces (0-8)")
    parser.add_argument("--fmt-max-line", type=int, default=None,
                        help="fmt: isse lambi lines expand karo")
    parser.add_argument("--release", action="store_true",
                        help="release: --fast + unchecked indexing")
    parser.add_argument("--break", dest="breaks", action="append",
                        default=[], metavar="LINE|FN",
                        help="interactive debugger breakpoint (run/debug)")
    sub = parser.add_subparsers(dest="command")

    for name, help_text in [("build", "compile karke native binary banao"),
                            ("run", "compile karke turant chalao"),
                            ("debug", "interactive debugger: breakpoints/step/print"),
                            ("lsp", "language server (stdio JSON-RPC)"),
                            ("check", "static verifier: syntax/type/canonical check"),
                            ("emit-c", "generated C code dikhao"),
                            ("fmt", "canonical symbol form mein badlo"),
                            ("migrate", "purana/legacy code canonical form mein migrate karo"),
                            ("repl", "interactive line-by-line REPL"),
                            ("test", "test framework: *_test.ksh discovery, $test_*() + assert"),
                            ("prof", "profile: function calls/time (+ --coverage lines)"),
                            ("install", "package install karo (user/repo[@^1.2.0][#branch])"),
                            ("update", "installed packages update karo"),
                            ("list", "installed packages dikhao"),
                            ("remove", "package hatao"),
                            ("publish", "package registry mein publish karo"),
                            ("graph", "dependency graph dikhao"),
                            ("doctor", "installation check (cc/curl/git/cache/stdlib)"),
                            ("version", "version dikhao"),
                            ("help", "help dikhao (help <command>)")]:
        p = sub.add_parser(name, help=help_text)
        p.add_argument("file", nargs="?" if name in ("repl", "list", "install", "update", "lsp", "test", "publish", "graph", "doctor", "version", "help") else None,
                       help=".ksh source file / package spec")
        p.add_argument("--json-errors", action="store_true", default=argparse.SUPPRESS,
                       help="errors JSON mein do")
        p.add_argument("--canonical", action="store_true", default=argparse.SUPPRESS,
                       help="canonical form enforce karo")
        p.add_argument("--strict", action="store_true", default=argparse.SUPPRESS,
                       help="warnings ko error banao")
        p.add_argument("--strict-canonical", action="store_true",
                       default=argparse.SUPPRESS, help="sakht canonical check")
        p.add_argument("--debug", action="store_true", default=argparse.SUPPRESS,
                       help="debug trace on karo")
        p.add_argument("--fast", action="store_true", default=argparse.SUPPRESS,
                       help="fast mode (approximate stack trace)")
        p.add_argument("--prof", action="store_true", default=argparse.SUPPRESS,
                       help="profiling report (stderr)")
        p.add_argument("--coverage", action="store_true",
                       default=argparse.SUPPRESS,
                       help="coverage report (stderr)")
        p.add_argument("--check-overflow", action="store_true",
                       default=argparse.SUPPRESS,
                       help="int overflow par R113 error")
        p.add_argument("--release", action="store_true",
                       default=argparse.SUPPRESS,
                       help="release: --fast + unchecked indexing")
        p.add_argument("--fmt-expand", action="store_true", default=argparse.SUPPRESS, help="fmt expand")
        p.add_argument("--fmt-indent", type=int, default=argparse.SUPPRESS, help="fmt indent")
        p.add_argument("--fmt-max-line", type=int, default=argparse.SUPPRESS, help="fmt max line")
        p.add_argument("--break", dest="breaks", action="append",
                       default=argparse.SUPPRESS, metavar="LINE|FN",
                       help="debugger breakpoint line/function")
        if name == "build":
            p.add_argument("-o", "--output", help="binary ka naam/path")
            p.add_argument("--keep-c", action="store_true", help="generated .c file rakho")
            p.add_argument("--json", action="store_true",
                           help='structured output: {"ok":true,"binary":...}')
        if name in ("run", "debug", "test"):
            p.add_argument("--json", action="store_true",
                           help='structured output: {"ok":..,"exit_code":..,"stdout":..,"stderr":..}')
        if name == "check":
            p.add_argument("--json", action="store_true",
                           help='structured output: {"ok":true} ya error JSON')
        if name in ("build", "run", "debug", "prof", "test"):
            p.add_argument("--cc", default=None,
                           help="C compiler (default: $CC, else first of cc/gcc/clang)")
            p.add_argument("--no-cache", action="store_true",
                           help="binary cache band karo (har baar pura compile)")
        if name == "fmt":
            p.add_argument("-w", "--write", action="store_true",
                           help="file ko wahi canonical form se overwrite karo")
            p.add_argument("--json", action="store_true",
                           help='structured output: {"ok":true,"formatted":...}')
        if name == "migrate":
            p.add_argument("-w", "--write", action="store_true",
                           help="file ko canonical form se overwrite karo (.bak backup ke saath)")
            p.add_argument("--check", action="store_true",
                           help="sirf report: changes chahiye to exit 1, kuch likho mat")
            p.add_argument("--json", action="store_true",
                           help='structured output: {"ok":true,"changed":...,"changes":N,"migrated":...}')
        if name == "install":
            p.add_argument("--force", action="store_true",
                           help="pehle se installed hai to dobara install karo")
            p.add_argument("--index", default=None,
                           help="registry index file (kshana-index.json)")
            p.add_argument("--locked", action="store_true",
                           help="kshana.lock ke exact versions install karo")
            p.add_argument("--save", action="store_true",
                           help="kshana.json manifest mein dependency likho")
        if name == "update":
            p.add_argument("--index", default=None,
                           help="registry index file (kshana-index.json)")
        if name == "publish":
            p.add_argument("--registry", default=None,
                           help="registry dir ya git URL")
            p.add_argument("--source", default=None,
                           help="package git source (default: origin)")
            p.add_argument("--dry-run", action="store_true",
                           help="entry JSON dikhao, likho mat")
            p.add_argument("--push", action="store_true",
                           help="local registry repo ko push bhi karo")
        if name == "doctor":
            p.add_argument("--json", action="store_true",
                           help="structured doctor report")
        if name == "graph":
            p.add_argument("--json", action="store_true",
                           help="JSON graph")
            p.add_argument("--dot", action="store_true",
                           help="Graphviz DOT graph")

    # `run file.ksh -- a b`: everything after -- goes to the program
    # (args() builtin); compiler flags stay before it.
    prog_args = []
    if argv is None:
        argv = sys.argv[1:]
    if "--" in argv:
        cut = list(argv).index("--")
        prog_args, argv = list(argv)[cut + 1:], list(argv)[:cut]
    # unknown command: friendly did-you-mean instead of argparse dump
    _known = {n for n, _ in _COMMANDS}
    _skip_next = False
    for _tok in argv:
        if _skip_next:
            _skip_next = False
            continue
        if _tok == "--break":
            _skip_next = True
            continue
        if _tok.startswith("-"):
            continue
        if _tok not in _known:
            print(f"unknown command: {_tok}", file=sys.stderr)
            _sug = _cmd_suggest(_tok)
            if _sug:
                print(f"  did you mean 'kshana {_sug}'?",
                      file=sys.stderr)
            print("  run 'kshana --help' for all commands",
                  file=sys.stderr)
            return 2
        break
    if argv and argv[0] in ("-h", "--help"):
        return print_help(argv[1] if len(argv) > 1
                          and not argv[1].startswith("-") else "")
    args = parser.parse_args(argv)
    args.prog_args = prog_args
    if not args.command:
        print("usage: kshana <command> [file.ksh] [options]",
              file=sys.stderr)
        print("  try: kshana --help   (all commands)   "
              "kshana doctor   (check installation)", file=sys.stderr)
        return 2
    if args.command == "help":
        return print_help(args.file or "")
    if args.command == "version":
        print(f"Kshana {VERSION}")
        return 0
    if args.command == "doctor":
        if args.file:
            print("usage: kshana doctor [--json]", file=sys.stderr)
            return 2
        return run_doctor(json_out=getattr(args, "json", False))
    json_errors = getattr(args, "json_errors", False) or getattr(args, "json", False)
    if args.command == "repl":
        return run_repl(json_errors=json_errors)
    if args.command == "lsp":
        return run_lsp()
    breaks = getattr(args, "breaks", []) or []
    interactive = args.command == "debug" or bool(breaks)
    if interactive:
        args.debug = True
        if args.command == "debug":
            args.command = "run"
    if args.command == "test":
        return run_tests(args.file or ".",
                         json_out=getattr(args, "json", False))
    if args.command == "prof":
        args.command = "run"
        args.prof = True
    if getattr(args, "release", False):
        args.fast = True
    if args.command == "list":
        return pkg_list()
    if args.command == "install":
        return pkg_install(args.file, force=getattr(args, "force", False),
                           index_path=getattr(args, "index", None),
                           locked=getattr(args, "locked", False),
                           save=getattr(args, "save", False))
    if args.command == "update":
        return pkg_update(args.file, index_path=getattr(args, "index", None))
    if args.command == "remove":
        return pkg_remove(args.file)
    if args.command == "publish":
        return pkg_publish(registry=getattr(args, "registry", None),
                           dry_run=getattr(args, "dry_run", False),
                           source=getattr(args, "source", None),
                           push=getattr(args, "push", False))
    if args.command == "graph":
        fmt = "json" if getattr(args, "json", False) else \
            "dot" if getattr(args, "dot", False) else "tree"
        return pkg_graph(fmt)
    source_path = Path(args.file)
    if source_path.is_dir():
        _emit_error(KshanaError(
            f"directory hai, .ksh file chahiye: {source_path}",
            filename=str(source_path), code="E901",
            hint=f"Pass a .ksh file, e.g. kshana run "
                 f"{source_path}/main.ksh -- or 'kshana test "
                 f"{source_path}' to run tests in a directory."),
            json_errors)
        return 1
    if not source_path.is_file():
        _emit_error(KshanaError(
            f"file nahi mili: {source_path}",
            filename=str(source_path), code="E901",
            hint=f"Check the path (relative to the current directory "
                 f"{Path.cwd()}); create it first or run "
                 f"'kshana --help'."), json_errors)
        return 1
    try:
        source = _read_source(source_path)
        if getattr(args, "canonical", False) or \
                getattr(args, "strict_canonical", False):
            violations = canonical_violations(
                source, str(source_path),
                strict=getattr(args, "strict_canonical", False))
            if violations:
                # one JSON object with errors[] (v8.55), not one per line
                _emit_error(KshanaMultiError(violations)
                            if len(violations) > 1 else violations[0],
                            json_errors)
                return 1
        if getattr(args, "strict", False) and args.command in ("build", "run", "check"):
            _, strict_an = analyze(source, str(source_path))
            if strict_an.warnings:
                if json_errors:
                    errs = [{"file": str(source_path), "line": w["line"],
                             "col": w["col"], "code": w["code"],
                             "severity": "error", "message": w["message"],
                             "hint": w.get("hint", ""), "expected": "",
                             "got": "", "context": ""}
                            for w in strict_an.warnings]
                    print(json.dumps({"ok": False, "error": errs[0],
                                      "errors": errs,
                                      "warnings": strict_an.warnings},
                                     ensure_ascii=False), file=sys.stderr)
                else:
                    for w in strict_an.warnings:
                        print(f"{source_path}:{w['line']}:{w['col']}: "
                              f"warning[{w['code']}]: {w['message']}", file=sys.stderr)
                        if w.get("hint"):
                            print(f"  hint: {w['hint']}", file=sys.stderr)
                return 1
        if args.command == "check":
            _, check_an = analyze(source, str(source_path))
            if getattr(args, "json", False):
                print(json.dumps({"ok": True, "file": str(source_path),
                                  "warnings": check_an.warnings}))
            else:
                for w in check_an.warnings:
                    print(f"{source_path}:{w['line']}:{w['col']}: "
                          f"warning[{w['code']}]: {w['message']}", file=sys.stderr)
                    if w.get("hint"):
                        print(f"  hint: {w['hint']}", file=sys.stderr)
                print(f"{source_path}: OK")
        elif args.command == "fmt":
            fmt_cfg = _fmt_config(str(source_path))
            if getattr(args, "fmt_expand", False):
                fmt_cfg["expand"] = True
            if getattr(args, "fmt_indent", None) is not None:
                fmt_cfg["indent"] = args.fmt_indent
            if getattr(args, "fmt_max_line", None) is not None:
                fmt_cfg["max_line"] = args.fmt_max_line
            formatted = format_source(source, str(source_path), fmt_cfg)
            if args.write:
                source_path.write_text(formatted, encoding="utf-8")
            if getattr(args, "json", False):
                print(json.dumps({"ok": True, "file": str(source_path),
                                  "formatted": formatted}, ensure_ascii=False))
            elif not args.write:
                print(formatted, end="")
        elif args.command == "migrate":
            migrated, changes = migrate_source(source, str(source_path))
            changed = migrated != source
            written = False
            if args.write and changed and not args.check:
                Path(str(source_path) + ".bak").write_text(
                    source, encoding="utf-8")
                source_path.write_text(migrated, encoding="utf-8")
                written = True
            if getattr(args, "json", False):
                print(json.dumps(
                    {"ok": True, "file": str(source_path),
                     "changed": changed, "changes": len(changes),
                     "change_list": changes, "written": written,
                     "migrated": migrated}, ensure_ascii=False))
            elif args.check:
                print(f"migrate: {len(changes)} change(s) chahiye"
                      if changed else
                      f"migrate: {source_path} pehle se canonical hai")
            elif written:
                print(f"migrate: {source_path} canonical form mein likha "
                      f"({len(changes)} change(s), backup {source_path}.bak)")
            elif args.write:
                print(f"migrate: {source_path} pehle se canonical hai")
            else:
                print(f"migrate: {len(changes)} change(s) "
                      f"(--write se file update karo)", file=sys.stderr)
                print(migrated, end="")
            if args.check and changed:
                return 1
        elif args.command == "emit-c":
            print(compile_to_c(source, str(source_path),
                               debug=getattr(args, "debug", False),
                               fast=getattr(args, "fast", False),
                               prof=getattr(args, "prof", False),
                               cov=getattr(args, "coverage", False),
                               chkof=getattr(args, "check_overflow", False),
                               release=getattr(args, "release", False)), end="")
        elif args.command == "build":
            out = build(source_path, Path(args.output) if args.output else None,
                        keep_c=args.keep_c, cc=args.cc,
                        use_cache=not args.no_cache,
                        debug=getattr(args, "debug", False),
                        fast=getattr(args, "fast", False),
                        prof=getattr(args, "prof", False),
                        cov=getattr(args, "coverage", False),
                               chkof=getattr(args, "check_overflow", False),
                               release=getattr(args, "release", False))
            if getattr(args, "json", False):
                print(json.dumps({"ok": True, "binary": str(out)}))
            else:
                print(f"binary taiyaar: {out}")
        elif args.command == "run":
            with tempfile.TemporaryDirectory(prefix="kshana-") as td:
                binary = build(source_path, Path(td) / "program", cc=args.cc,
                           use_cache=not args.no_cache,
                           debug=getattr(args, "debug", False),
                           fast=getattr(args, "fast", False),
                           prof=getattr(args, "prof", False),
                           cov=getattr(args, "coverage", False),
                               chkof=getattr(args, "check_overflow", False),
                               release=getattr(args, "release", False))
                run_env = None
                if interactive:
                    run_env = dict(os.environ, KSHANA_DBG="1")
                    if breaks:
                        run_env["KSHANA_BREAK"] = ",".join(breaks)
                if getattr(args, "json", False):
                    result = subprocess.run([str(binary)] + args.prog_args, capture_output=True, text=True, env=run_env)
                    print(json.dumps({"ok": result.returncode == 0,
                                      "exit_code": result.returncode,
                                      "stdout": result.stdout,
                                      "stderr": result.stderr}, ensure_ascii=False))
                    return result.returncode
                result = subprocess.run([str(binary)] + args.prog_args, env=run_env)
                return result.returncode
    except KshanaError as exc:
        _emit_error(exc, json_errors)
        return 1
    except RecursionError:
        _emit_error(KshanaError(
            "nesting bahut gehri hai (expression/block depth limit)",
            filename=str(source_path)), json_errors)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
