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
import difflib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

VERSION = "6.1.0"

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
# Map types (string keys) are recursive too: mi/ms/mf/mb, mai, mPoint.
# Internal type strings keep the same spelling: "aai", "mi", "aPoint";
# primitives are int/float/string/bool/void, structs their Capital name.
TYPE_ALIASES = {"i": "int", "f": "float", "s": "string", "b": "bool", "v": "void",
                "ai": "ai", "af": "af", "as": "as", "ab": "ab"}
ARRAY_TYPES = {"ai", "af", "as", "ab"}
ELEM_TYPE = {"ai": "int", "af": "float", "as": "string", "ab": "bool",
             "mi": "int", "mf": "float", "ms": "string", "mb": "bool"}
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
    if word[:1] in ("a", "m") and len(word) >= 2:
        rest = word[1:]
        if rest in ("i", "f", "s", "b") or rest[:1].isupper():
            return True
        return len(rest) >= 2 and rest[:1] in ("a", "m") \
            and _valid_type_word(rest)
    return False
# Built-in (stdlib) functions: name -> (min_args, max_args).  These names are
# reserved.  len/push are non-canonical aliases for |a| and a<<v.
BUILTINS = {"abs": (1, 1), "min": (2, 2), "max": (2, 2), "sqrt": (1, 1),
            "pow": (2, 2), "floor": (1, 1), "ceil": (1, 1),
            "sort": (1, 1), "rev": (1, 1), "sum": (1, 1), "pop": (1, 1),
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
            "js": (1, 1), "jget": (2, 2), "jnum": (2, 2), "jarr": (2, 2), "jkeys": (1, 2), "jesc": (1, 1), "jobj": (2, 2), "hget": (1, 1), "hpost": (2, 2), "hcode": (1, 1), "now": (0, 0), "today": (0, 0), "date": (1, 1), "clock": (0, 0), "rnd": (0, 0), "rndi": (2, 2), "seed": (1, 1), "rxm": (2, 2), "rxf": (2, 2), "rxr": (3, 3), "sh": (1, 1), "shc": (1, 1), "ls": (1, 1), "mkd": (1, 1), "rm": (1, 1), "cp": (2, 2), "mv": (2, 2), "isd": (1, 1), "base": (1, 1), "dir": (1, 1), "ext": (1, 1),
            # v6 stdlib: math/string/file/http-headers/crypto/base64/
            # try-catch (thr/ex) / concurrency (spn/join) -- see SPEC.md
            "sin": (1, 1), "cos": (1, 1), "tan": (1, 1), "asin": (1, 1), "acos": (1, 1), "atan": (1, 1), "atan2": (2, 2), "log": (1, 1), "log10": (1, 1), "exp": (1, 1), "sinh": (1, 1), "cosh": (1, 1), "tanh": (1, 1), "hypot": (2, 2), "sgn": (1, 1), "clamp": (3, 3), "padl": (3, 3), "padr": (3, 3), "rpt": (2, 2), "rvs": (1, 1), "cap": (1, 1), "ttl": (1, 1), "cnt": (2, 2), "fsz": (1, 1), "fmtm": (1, 1), "apth": (1, 1), "home": (0, 0), "tmpd": (0, 0), "exe": (0, 0), "slp": (1, 1), "hgeth": (2, 2), "hposth": (3, 3), "hhead": (1, 1), "sha256": (1, 1), "md5": (1, 1), "b64e": (1, 1), "b64d": (1, 1), "hex": (1, 1), "unhex": (1, 1), "uuid": (0, 0), "thr": (1, 1), "ex": (0, 0), "spn": (2, 2), "join": (1, 1), "nproc": (0, 0),
            "rln": (0, 0), "tty": (0, 0), "out": (1, 1),
            # v6.1: maps + locks/channels
            "mhas": (2, 2), "mdel": (2, 2), "mkeys": (1, 1), "mget": (3, 3),
            "lnew": (0, 0), "lock": (1, 1), "unlock": (1, 1), "ltry": (1, 1),
            "chnew": (1, 1), "chsend": (2, 2), "chrecv": (1, 1),
            "chsendt": (3, 3), "chrecvt": (2, 2), "chclose": (1, 1)}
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
    """Map a human message to a stable machine code + agent-actionable hint."""
    m = message.lower()
    rules = [
        ("c compiler", "E900", "The generated C failed to compile; report this as a compiler bug."),
        ("index sirf", "E203", "Index/slice bounds must be int: a[0], s[1:3]."),
        ("array nahi hai", "E203", "Only arrays (ai/af/as/ab/aai/...), maps (mi/ms/...) and strings can be indexed or iterated; push needs an array."),
        ("map nahi hai", "E203", "Maps are mi/ms/mai/... (string keys): m[\"k\"], |m|, @k:m{...}, mhas/mdel/mkeys/mget."),
        ("builtin", "E202", "Check the built-in name and argument count in DESIGN-AI.md."),
        ("reserved naam", "E205", "Built-in names (abs/min/max/sort/rd/...) cannot be redefined."),
        ("khaali array", "E203", "Annotate an empty array/map: a:ai:=[], m:mi:={}, or push/assign so the type is inferred."),
        ("push sirf statement", "E204", "Use a<<value as a statement, not inside an expression."),
        ("define nahi hai", "E201", "Define it before use: name := value, or $name(...) { ... } for a function."),
        ("argument chahiye", "E202", "Call the function with exactly the declared number of arguments."),
        ("nahi daal sakte", "E203", "Assign a value of the variable's inferred/declared type."),
        ("wapas karta hai", "E203", "Return a value of the function's return type."),
        ("sirf int", "E203", "Use int operands here (range bounds and % are int-only)."),
        ("string", "E203", "Check operand types; strings support +, ==/!=, </>, index, slice, sp/jn."),
        ("argument", "E203", "Pass an argument of the parameter's type."),
        ("indent", "E101", "Use { } blocks (symbol syntax) or consistent 4-space indent."),
        ("string band nahi", "E102", "Close the string with the matching quote on the same line."),
        ("unknown escape", "E102", "Valid escapes: \\n \\t \\r \\\\ \\\" \\' \\0."),
        ("expected tha", "E103", "Insert the expected symbol at this position; see DESIGN-AI.md symbol table."),
        ("expected thi", "E103", "End the statement with ; or a newline, or close the block with }."),
        ("samajh nahi aaya", "E100", "Remove/replace this character; see DESIGN-AI.md for valid symbols."),
        ("sirf loop ke andar", "E204", "!! (break) and ~~ (continue) are only valid inside @/~ loops."),
        ("sirf kaam", "E204", "^ (return) is only valid inside a $ function body."),
        ("top level", "E204", "Define $ functions only at file top level."),
        ("do baar define", "E205", "Rename or remove the duplicate definition."),
        ("duplicate parameter", "E205", "Give each parameter a unique name."),
        ("khaali hai", "E103", "A block needs at least one statement."),
        ("c compiler", "E900", "The generated C failed to compile; report this as a compiler bug."),
        ("file nahi mili", "E901", "Check the source file path."),
        ("struct", "E203", "Structs: %Name{field:type} defines, Name{v,...} constructs, p.field reads."),
        ("import", "E206", "Import with &\"path.ksh\" relative to the importing file; cycles are rejected."),
        ("match pattern", "E203", "Match patterns are literals of the subject type, or :{ } for default."),
        ("constant", "E205", "pi/tau/eu are reserved math constants and cannot be assigned."),
    ]
    for needle, code, hint in rules:
        if needle in m:
            return code, hint
    return "E999", "See DESIGN-AI.md / SPEC.md for the valid syntax."


class KshanaError(Exception):
    def __init__(self, message: str, line: int = 0, col: int = 0, filename: str = "",
                 code: str = "", hint: str = ""):
        self.message, self.line, self.col, self.filename = message, line, col, filename
        auto_code, auto_hint = _classify_error(message)
        self.code = code or auto_code
        self.hint = hint or auto_hint
        # expected/got extracted from parser phrasing when present
        self.expected = self.got = ""
        if " expected tha, lekin " in message:
            self.expected, _, rest = message.partition(" expected tha, lekin ")
            self.got = rest.removesuffix(" mila")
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
        return repr(self.value)


class Lexer:
    def __init__(self, source: str, filename: str = "<kshana>"):
        self.src = source.replace("\r\n", "\n").replace("\r", "\n")
        self.filename = filename
        self.tokens: list[Token] = []
        self.comments: list = []       # (line, "# text") for fmt preservation
        self.single_quotes: list = []  # (line, col) strict-canonical
        self.underscore_nums: list = []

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
                    self._lex_line(raw.expandtabs(4), lineno)
                    self.tokens.append(Token("NEWLINE", "\n", lineno, len(raw) + 1))
            self.tokens.append(Token("EOF", None, len(lines), 1))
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
                    self.error(
                        "indent galat hai: ye level pehle kisi block se match nahi karta",
                        lineno, indent + 1)
            self._lex_line(expanded, lineno)
            self.tokens.append(Token("NEWLINE", "\n", lineno, len(expanded) + 1))
        last = len(lines)
        while len(indent_stack) > 1:
            indent_stack.pop()
            self.tokens.append(Token("DEDENT", 0, last, 1))
        self.tokens.append(Token("EOF", None, last, 1))
        return self.tokens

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
                value = float(text) if seen_dot else int(text)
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
    def __init__(self, tokens, filename="<kshana>"):
        self.tokens, self.pos, self.filename = tokens, 0, filename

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
        return ann

    # -- program / statements ---------------------------------------------
    def parse_program(self) -> Program:
        body = []
        self.skip_newlines()
        while self.cur.kind != "EOF":
            body.append(self.parse_statement(top_level=True))
            self.skip_newlines()
        return Program(body=body, line=1)

    def parse_block(self) -> list:
        """{ } brace block (symbol syntax), indented block, or one statement."""
        if self.cur.kind == "{":
            self.advance()
            body = []
            self.skip_newlines()
            while self.cur.kind not in ("}", "EOF"):
                body.append(self.parse_statement())
                self.skip_newlines()
            self.expect("}", "block ke ant mein '}'")
            if not body:
                self.error("block khaali hai")
            return body
        if self.cur.kind == "NEWLINE":
            self.advance()
            self.expect("INDENT", "block ke liye indent (4 spaces)")
            body = []
            self.skip_newlines()
            while self.cur.kind not in ("DEDENT", "EOF"):
                body.append(self.parse_statement())
                self.skip_newlines()
            self.expect("DEDENT")
            if not body:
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
        params = []
        if self.cur.kind == "." and self.peek().kind == "NAME":
            # Struct method: $Point.dist(args):i{...} -- implicit self:Point
            self.advance()
            mname = self.advance().value
            params.append(("self", name))
            name = name + "." + mname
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
                and self.peek(2).kind == "{"):
            self.advance()  # canonical $name(args):i{...}
            return_ann = self._parse_type("return type")
        if self.cur.kind != "{":
            self.expect(":", "$/kaam definition ke baad '{' ya ':'")
        body = self.parse_block()
        return FuncDef(name=name, params=params, return_annotation=return_ann,
                       body=body, line=tok.line, col=tok.col)

    def parse_structdef(self):
        tok = self.expect("%")
        name_tok = self.expect("NAME", "% ke baad StructName (Capital se shuru)")
        if not name_tok.value[:1].isupper():
            self.error("struct ka naam Capital letter se shuru hona chahiye", name_tok)
        self.expect("{", "struct naam ke baad '{field:type,...}'")
        fields = []
        while self.cur.kind != "}":
            f = self.expect("NAME", "field ka naam")
            self.expect(":", "field naam ke baad ':type'")
            fields.append((f.value, self._parse_type("field type")))
            if not self.match(","):
                break
        self.expect("}", "struct definition ke ant mein '}'")
        if not fields:
            self.error("struct mein kam se kam ek field chahiye", tok)
        self.skip_newlines()
        return StructDef(name=name_tok.value, fields=fields,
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
        return self.parse_or()

    def _binary_level(self, sub, ops):
        left = sub()
        while self.cur.kind in ops:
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
            return UnaryOp(op="-" if tok.kind == "-" else "!",
                           operand=self.parse_unary(), line=tok.line, col=tok.col)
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
        while True:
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
           "bool": "int", "void": "void",
           "ai": "kshana_arr_i *", "af": "kshana_arr_f *",
           "as": "kshana_arr_s *", "ab": "kshana_arr_b *"}
C_DEFAULTS = {"int": "0", "float": "0.0", "string": '""', "bool": "0",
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
            and old[0] in ("a", "m"):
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

    def is_struct(self, t) -> bool:
        return t in self.structs

    def _valid_composite(self, t) -> bool:
        if not isinstance(t, str) or len(t) < 2 or t[0] not in ("a", "m"):
            return False
        rest = t[1:]
        if rest in ("i", "f", "s", "b"):
            return True
        if rest in self.structs:
            return True
        return self._valid_composite(rest)

    def is_array(self, t) -> bool:
        return isinstance(t, str) and t[:1] == "a" \
            and self._valid_composite(t)

    def is_map(self, t) -> bool:
        return isinstance(t, str) and t[:1] == "m" \
            and self._valid_composite(t)

    def is_composite(self, t) -> bool:
        return self.is_array(t) or self.is_map(t)

    def elem_of(self, t) -> str:
        """Array element type, or map value type."""
        if t in ELEM_TYPE:
            return ELEM_TYPE[t]
        if self.is_composite(t):
            return t[1:]
        return "unknown"

    def arrtype_of(self, elem: str) -> str:
        if elem in ("int", "float", "string", "bool"):
            return "a" + TYPE_CODE[elem]
        if elem in self.structs or self.is_composite(elem):
            return "a" + elem
        return "unknown"

    def maptype_of(self, val: str) -> str:
        if val in ("int", "float", "string", "bool"):
            return "m" + TYPE_CODE[val]
        if val in self.structs or self.is_composite(val):
            return "m" + val
        return "unknown"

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
        close = difflib.get_close_matches(name, candidates, n=1, cutoff=0.6)
        return close[0] if close else ""

    # scope collection ------------------------------------------------------
    def collect(self):
        for stmt in self.program.body:
            if isinstance(stmt, StructDef):
                if stmt.name in self.structs:
                    self.error(f"struct '{stmt.name}' do baar define hua hai", stmt)
                if stmt.name in BUILTINS or stmt.name in CONSTANTS:
                    self.error(f"'{stmt.name}' reserved naam hai", stmt)
                fnames = [f for f, _ in stmt.fields]
                if len(set(fnames)) != len(fnames):
                    self.error(f"struct '{stmt.name}' mein duplicate field hai", stmt)
                self.structs[stmt.name] = stmt
        for stmt in self.structs.values():
            for fname, ftype in stmt.fields:
                if ftype not in TYPE_NAMES and not self.is_composite(ftype) \
                        and ftype not in self.structs:
                    self.error(f"struct '{stmt.name}' ke field '{fname}' ka type "
                               f"'{ftype}' define nahi hai (struct)", stmt)
                if ftype == "void":
                    self.error(f"struct field '{fname}' void nahi ho sakta", stmt)
        # Reject by-value struct cycles (impossible in C).
        def visit(name, stack):
            if name in stack:
                self.error(f"struct cycle hai: {' -> '.join(stack + [name])} (struct)",
                           self.structs[name])
            for _, ftype in self.structs[name].fields:
                if ftype in self.structs:
                    visit(ftype, stack + [name])
        for name in self.structs:
            visit(name, [])
        for stmt in self.program.body:
            if isinstance(stmt, FuncDef):
                if stmt.name in BUILTINS or stmt.name in CONSTANTS \
                        or stmt.name in self.structs:
                    self.error(f"'{stmt.name}' reserved naam hai (built-in function)", stmt)
                if stmt.name in self.functions:
                    self.error(f"function '{stmt.name}' do baar define hua hai", stmt)
                if "." in stmt.name and stmt.name.split(".")[0] not in self.structs:
                    self.error(f"method '{stmt.name}' ka struct "
                               f"'{stmt.name.split('.')[0]}' define nahi hai (struct)", stmt)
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
                elif self.is_map(it) or it == "string":
                    elem = "string"   # map iteration yields keys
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
                    target = self.functions.get(
                        self.type_of(call.args[0], scope) + call.func)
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
            sd = self.structs.get(bt)
            if sd:
                for fname, ftype in sd.fields:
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
                fn = self.functions.get(
                    self.type_of(expr.args[0], scope) + expr.func)
            return fn.return_type if fn else "unknown"
        if isinstance(expr, ArrayLit):
            if not expr.elements:
                return "unknown"
            elem = "unknown"
            for e in expr.elements:
                elem = unify(elem, self.type_of(e, scope))
            return self.arrtype_of(elem)
        if isinstance(expr, MapLit):
            if not expr.values:
                return "unknown"
            val = "unknown"
            for e in expr.values:
                val = unify(val, self.type_of(e, scope))
            return self.maptype_of(val)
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
                    "lock", "unlock", "chsend", "chclose"):
            return "void"
        if name == "mget":
            return self.elem_of(arg_t[0]) if arg_t else "unknown"
        if name == "mkeys":
            return "as"
        if name == "chrecvt":
            return "ai"
        if name == "sum":
            return "float" if arg_t and arg_t[0] == "af" else "int"
        if name == "pop":
            return self.elem_of(arg_t[0]) if arg_t else "unknown"
        if name in ("sp", "args", "jarr", "jkeys", "ls"):
            return "as"
        if name in ("jn", "rd", "ts", "chr", "cwd", "env", "jget", "jesc",
                    "jobj", "hget", "hpost", "today", "date", "rxf", "rxr",
                    "sh", "base", "dir", "ext", "rvs", "cap", "ttl", "apth",
                    "home", "tmpd", "exe", "hhead", "sha256", "md5", "b64e",
                    "b64d", "hex", "unhex", "uuid", "ex", "padl", "padr",
                    "rpt", "hgeth", "hposth", "rln"):
            return "string"
        if name in ("rdi", "ti", "len", "ord", "sys", "pid", "hcode", "now",
                    "rndi", "shc", "cnt", "fsz", "fmtm", "sgn", "join",
                    "nproc", "spn", "lnew", "chnew", "chrecv"):
            return "int"
        if name in ("tf", "jnum", "clock", "rnd"):
            return "float"
        if name in ("eof", "fw", "fa", "fx", "has", "pre", "suf", "alp", "dig",
                    "aln", "spc", "js", "rxm", "mkd", "rm", "cp", "mv", "isd",
                    "tty", "mhas", "mdel", "ltry", "chsendt"):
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
        return "unknown"

    # checking --------------------------------------------------------------
    def check(self):
        for stmt in self.program.body:
            if isinstance(stmt, FuncDef):
                self._check_body(stmt.body, self.local_types[id(stmt)], stmt, loop_depth=0)
            else:
                self._check_body([stmt], self.main_types, None, loop_depth=0)
        self.compute_warnings()

    def _compatible(self, target, source):
        return target == source or (target == "float" and source == "int") \
            or (target == "int" and source == "bool") or (target == "bool" and source == "int")

    def _compatible_value(self, target, expr, scope):
        """Like _compatible, but a literal may adapt to the expected
        composite type: aaf := [[1]] and m:mf := {"k":1} are fine because
        codegen emits the literal at the expected element type."""
        if isinstance(expr, ArrayLit) and self.is_array(target):
            return all(self._compatible_value(self.elem_of(target), e, scope)
                       for e in expr.elements)
        if isinstance(expr, MapLit) and self.is_map(target):
            return all(self._compatible_value(self.elem_of(target), e, scope)
                       for e in expr.values)
        return self._compatible(target, self.type_of(expr, scope))

    def _check_body(self, body, scope, fn, loop_depth):
        for stmt in body:
            if isinstance(stmt, (StructDef, Import, GlobalDecl)):
                continue
            if isinstance(stmt, Match):
                self._check_expr(stmt.subject, scope)
                st = self.type_of(stmt.subject, scope)
                if self.is_composite(st) or self.is_struct(st) or st == "void":
                    self.error("match subject sirf int/float/string/bool ho sakta hai (match pattern)", stmt)
                for patterns, body in stmt.cases:
                    for pat in patterns:
                        if not self._compatible(st, pat.type_name) \
                                and not self._compatible(pat.type_name, st):
                            self.error(f"match pattern {pat.type_name} hai, subject {st} hai", pat)
                    self._check_body(body, scope, fn, loop_depth)
                self._check_body(stmt.default_body, scope, fn, loop_depth)
            elif isinstance(stmt, FieldAssign):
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
                if stmt.name in BUILTINS:
                    self.error(f"'{stmt.name}' reserved naam hai (built-in function)", stmt)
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
                    self._check_expr(v, scope)
                    if self.type_of(v, scope) == "void":
                        self.error("void function ka result bolo nahi kar sakte", v)
                    if self.type_of(v, scope) == "unknown":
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
                if self.is_map(bt) and it != "string":
                    self.error("map ki key sirf string hoti hai (index sirf "
                               "string map ke liye)", stmt.index)
                if self.is_array(bt) and it not in ("int", "bool"):
                    self.error("index sirf int hota hai", stmt.index)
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
        if name in ("map", "flt", "red"):
            check_args = expr.args[:-1]
        elif name == "spn":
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
                 and not self.is_composite(arg_t[0]),
                 "void/struct/array/map ko string nahi bana sakte")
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
        elif name in ("js", "jesc", "hget", "hcode", "date", "sh", "shc",
                      "ls", "mkd", "rm", "isd", "base", "dir", "ext", "rvs",
                      "cap", "ttl", "apth", "hhead", "sha256", "md5", "b64e",
                      "b64d", "hex", "unhex", "fsz", "fmtm", "thr", "out"):
            need(arg_t == ["string"], f"{name}(string) chahiye")
        elif name in ("jget", "jnum", "jarr", "hpost", "rxm", "rxf", "cp", "mv", "cnt"):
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
                 and self._compatible(fn.param_types[0], "int")
                 and self._compatible("int", fn.return_type),
                 f"spn function '{fn.name}' ko (int)->int hona chahiye")
            need(arg_t[1] in ("int", "bool"), "spn(f, int arg) chahiye")
        elif name in ("mhas", "mdel"):
            need(self.is_map(arg_t[0]) and arg_t[1] == "string",
                 f"{name}(map, string key) chahiye")
        elif name == "mkeys":
            need(self.is_map(arg_t[0]), "mkeys(map) chahiye")
        elif name == "mget":
            need(self.is_map(arg_t[0]) and arg_t[1] == "string",
                 "mget(map, string key, default) chahiye")
            if self.is_map(arg_t[0]):
                need(self._compatible_value(self.elem_of(arg_t[0]),
                                            expr.args[2], scope),
                     "mget default ka type map value jaisa hona chahiye")
        elif name in ("lock", "unlock", "ltry", "chnew", "chrecv", "chclose"):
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
            if len(fn.params) != 1 or not self._compatible(fn.param_types[0], elem):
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
            if len(fn.params) != 2 or not self._compatible(fn.param_types[0], acc) \
                    or not self._compatible(fn.param_types[1], elem) \
                    or not self._compatible(acc, fn.return_type):
                self.error(f"builtin 'red': function '{fn.name}' ko ({acc},{elem})->{acc} hona chahiye", expr)

    def compute_warnings(self):
        """Warnings for --strict: unused vars/functions, unreachable code,
        missing return path, shadowing globals."""
        used_names, called = set(), set()
        def walk(node, in_fn):
            if isinstance(node, Name):
                used_names.add((id(in_fn), node.id))
            if isinstance(node, Call):
                called.add(node.func)
                if node.func.startswith(".") and node.args:
                    scope = (self.local_types[id(in_fn)] if in_fn is not None
                             else self.main_types)
                    called.add(self.type_of(node.args[0], scope) + node.func)
                if node.func in ("map", "flt", "red") and node.args \
                        and isinstance(node.args[-1], Name):
                    called.add(node.args[-1].id)
                if node.func == "spn" and node.args \
                        and isinstance(node.args[0], Name):
                    called.add(node.args[0].id)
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
        for stmt in self.program.body:
            if isinstance(stmt, FuncDef):
                if stmt.name not in called:
                    self.warn("W202", f"function '{stmt.name}' kabhi call nahi hua", stmt)
                for pname, _ in stmt.params:
                    if pname == "self" and "." in stmt.name:
                        continue
                    if (id(stmt), pname) not in used_names:
                        self.warn("W201", f"parameter '{pname}' use nahi hua", stmt)
                for vname in self.local_types[id(stmt)]:
                    if vname not in [p for p, _ in stmt.params] \
                            and (id(stmt), vname) not in used_names:
                        self.warn("W201", f"variable '{vname}' use nahi hua", stmt)
                    if vname in self.global_types and vname not in [p for p, _ in stmt.params]:
                        self.warn("W205", f"local '{vname}' global ko shadow karta hai", stmt)
                if stmt.return_type != "void" and not self._always_returns(stmt.body):
                    self.warn("W203", f"function '{stmt.name}' har path par value wapas nahi karta", stmt)
                self._warn_unreachable(stmt.body)
            else:
                self._warn_unreachable([stmt])
        for vname in self.main_types:
            if (id(None), vname) not in used_names and \
                    not any((fid, vname) in used_names for fid, _ in used_names):
                pass  # globals may be read inside functions; checked below
            read_anywhere = any(n == vname for _, n in used_names)
            if not read_anywhere:
                self.warn("W201", f"variable '{vname}' use nahi hua",
                          next((s for s in self.program.body
                                if isinstance(s, Assign) and s.name == vname), self.program))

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
                self.warn("W204", "ye statement kabhi nahi chalega (unreachable)", stmt)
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
        if self.type_of(cond, scope) == "string" \
                or self.is_composite(self.type_of(cond, scope)) \
                or self.is_struct(self.type_of(cond, scope)):
            self.error("condition string/array nahi ho sakti (sach/jhooth chahiye)", cond)

    def _check_expr(self, expr, scope):
        if isinstance(expr, StructLit):
            sd = self.structs.get(expr.name)
            if sd is None:
                sug = difflib.get_close_matches(expr.name, list(self.structs), n=1, cutoff=0.6)
                self.error(f"struct '{expr.name}' define nahi hai",
                           expr, hint=f"Did you mean '{sug[0]}'?" if sug else
                           "Define it first: %Name{field:type,...}")
            if len(expr.values) != len(sd.fields):
                self.error(f"struct '{expr.name}' ko {len(sd.fields)} argument chahiye, "
                           f"{len(expr.values)} diye", expr)
            for v, (fname, ftype) in zip(expr.values, sd.fields):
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
            sd = self.structs.get(bt)
            if sd is None:
                self.error(f"{bt} struct nahi hai, .{expr.field_name} field nahi hai", expr)
            if expr.field_name not in [f for f, _ in sd.fields]:
                sug = difflib.get_close_matches(expr.field_name,
                                                [f for f, _ in sd.fields], n=1, cutoff=0.6)
                self.error(f"struct '{bt}' mein field '{expr.field_name}' nahi hai",
                           expr, hint=f"Did you mean '{sug[0]}'?" if sug else "")
        elif isinstance(expr, Name):
            if expr.id in CONSTANTS and expr.id not in scope \
                    and expr.id not in self.global_types:
                return
            if expr.id not in scope and expr.id not in self.global_types:
                sug = self._did_you_mean(expr.id, scope)
                hint = f"Did you mean '{sug}'?" if sug else ""
                self.error(f"variable '{expr.id}' define nahi hai "
                           f"(pehle '{expr.id} := ...' likho)", expr, hint=hint)
        elif isinstance(expr, ArrayLit):
            elem = "unknown"
            for e in expr.elements:
                self._check_expr(e, scope)
                et = self.type_of(e, scope)
                if et == "void":
                    self.error("array ke andar void nahi hai", e)
                merged = unify(elem, et)
                if elem != "unknown" and et != "unknown" and merged == elem \
                        and not self._compatible(elem, et) and not self._compatible(et, elem) \
                        and not self._compatible_value(elem, e, scope):
                    self.error(f"array mein {elem} aur {et} mix nahi ho sakte", e)
                elem = merged
        elif isinstance(expr, MapLit):
            val = "unknown"
            for k, e in zip(expr.keys, expr.values):
                self._check_expr(k, scope)
                if self.type_of(k, scope) != "string":
                    self.error("map ki key sirf string hoti hai", k)
                self._check_expr(e, scope)
                et = self.type_of(e, scope)
                if et == "void":
                    self.error("map ke andar void nahi hai", e)
                merged = unify(val, et)
                if val != "unknown" and et != "unknown" and merged == val \
                        and not self._compatible(val, et) and not self._compatible(et, val) \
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
            if self.is_map(bt) and it != "string":
                self.error("map ki key sirf string hoti hai (index sirf "
                           "string map ke liye)", expr.index)
            if not self.is_map(bt) and it not in ("int", "bool"):
                self.error("index sirf int hota hai", expr.index)
        elif isinstance(expr, Slice):
            self._check_expr(expr.base, scope)
            bt = self.type_of(expr.base, scope)
            if not self.is_array(bt) and bt != "string":
                self.error(f"{bt} array nahi hai, slice nahi ho sakta (map ka slice nahi hota)", expr)
            for bound in (expr.lo, expr.hi):
                if bound is not None:
                    self._check_expr(bound, scope)
                    if self.type_of(bound, scope) not in ("int", "bool"):
                        self.error("slice bound index sirf int hota hai", bound)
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
                fn = self.functions.get(bt + expr.func)
                if fn is None:
                    self.error(f"struct '{bt}' ka method '{expr.func[1:]}' "
                               f"define nahi hai (struct)", expr,
                               hint=f"Define $ {bt}.{expr.func[1:]}(...){{...}} first."
                               .replace("$ ", "$"))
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
                sug = self._did_you_mean(expr.func, scope)
                hint = f"Did you mean '{sug}'?" if sug else ""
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
            if self.is_struct(lt) or self.is_struct(rt):
                if expr.op not in ("==", "!=") or lt != rt:
                    self.error(f"struct par sirf ==/!= chalta hai, woh bhi same struct se (struct)", expr)
            if (lt == "string" or rt == "string") and expr.op not in (
                    "+", "==", "!=", "<", "<=", ">", ">="):
                self.error(f"string par '{expr.op}' nahi chalta", expr)
            if expr.op == "+" and (lt == "string") != (rt == "string"):
                self.error("string ke saath sirf string jod sakte ho", expr)
            if expr.op in ("<", "<=", ">", ">=") and (lt == "string") != (rt == "string"):
                self.error("string ki tulna sirf string se hoti hai", expr)
        elif isinstance(expr, UnaryOp):
            self._check_expr(expr.operand, scope)
            ot = self.type_of(expr.operand, scope)
            if expr.op == "-" and (ot == "string" or self.is_composite(ot)
                                   or self.is_struct(ot)):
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


class CodeGen:
    def __init__(self, program: Program, analyzer: Analyzer, debug=False):
        self.program, self.an = program, analyzer
        self.lines: list[str] = []
        self.scope: dict[str, str] = {}
        self.in_function = False
        self.helpers: dict[tuple, str] = {}
        self.temp_id = 0
        self.debug = debug
        # Call-stack tracking costs ~10x on deep recursion (global RMW per
        # call, measured fib(35) 25ms -> 300ms), so it is compiled in only
        # for --debug builds or programs that use ??/thr error handling.
        self.track = debug or self._program_uses_try()
        self.try_ct = 0          # compile-time ?? nesting (for break/return)
        self.loop_try: list = []  # try_ct at each enclosing loop entry
        self.fn_has_try = False
        self.ret_type = "void"
        self.comp_types: list = []

    def c_type(self, t: str) -> str:
        if t in self.an.structs:
            return f"ks_{t}"
        if self.an.is_array(t):
            return f"kshana_arr_{self.arr_code(t)} *"
        if self.an.is_map(t):
            return f"kshana_map_{self.arr_code(t)} *"
        return C_TYPES[t]

    def c_default(self, t: str) -> str:
        if t in self.an.structs:
            return "{0}"
        if self.an.is_composite(t):
            return "NULL"
        return C_DEFAULTS[t]

    def arr_code(self, t: str) -> str:
        """Runtime suffix: ai->i, aTask->Task, aai->ai, mi->i, mai->ai."""
        return t[1:]

    def print_fn(self, t: str) -> str:
        if t in self.an.structs:
            return f"kshana_print_{t}"
        if self.an.is_map(t):
            return f"kshana_print_map_{self.arr_code(t)}"
        if t in ARRAY_TYPES:
            return f"kshana_print_{self.arr_code(t)}"
        return f"kshana_print_arr_{self.arr_code(t)}"

    def eq_fn(self, t: str) -> str:
        if t in self.an.structs:
            return f"kshana_eq_{t}"
        if self.an.is_map(t):
            return f"kshana_eq_map_{self.arr_code(t)}"
        if t in ARRAY_TYPES:
            return f"kshana_eq_{self.arr_code(t)}"
        return f"kshana_eq_arr_{self.arr_code(t)}"

    def eq_expr(self, t: str, a: str, b: str) -> str:
        if t == "string":
            return f"strcmp({a}, {b}) == 0"
        if t in self.an.structs or self.an.is_composite(t):
            return f"{self.eq_fn(t)}({a}, {b})"
        return f"{a} == {b}"

    def cast(self, t: str, code: str) -> str:
        if t in self.an.structs:
            return code
        return f"({self.c_type(t)})({code})"

    def collect_types(self) -> list:
        """Every composite (array/map) type the program uses, sorted by
        (length, name) so subtypes are emitted before their containers.
        Sources are exactly the ones the KSHANA-written compiler can see:
        globals, params/returns, struct fields, annotations, and the
        type of every AST node."""
        found = set()
        def add(t):
            if self.an.is_composite(t):
                found.add(t)
        for t in self.an.global_types.values():
            add(t)
        for fn in self.an.functions.values():
            add(fn.return_type)
            for t in fn.param_types:
                add(t)
        for sd in self.an.structs.values():
            for _, ft in sd.fields:
                add(ft)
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
                if self.an.is_composite(e) and e not in found:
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
        e('static void kshana_oom(void) {')
        e('fprintf(stderr, "{\\"ok\\":false,\\"error\\":{\\"code\\":\\"R102\\",\\"message\\":\\"out of memory\\"}}\\n");', 1)
        e('exit(1);', 1)
        e('}')
        e('static void *kshana_alloc(size_t n) {')
        e('pthread_mutex_lock(&kshana_rt_alloc_mu);', 1)
        e('size_t need = ((n ? n : 1) + 31) & ~(size_t)15;', 1)
        e('if (need > kshana_rt_chunk_left) {', 1)
        e('size_t cs = need > 1048576 ? need : 1048576;', 2)
        e('kshana_rt_chunk = (char *)malloc(cs); if (!kshana_rt_chunk) kshana_oom();', 2)
        e('if (kshana_rt_nchunks == kshana_rt_chunks_cap) { kshana_rt_chunks_cap = kshana_rt_chunks_cap ? kshana_rt_chunks_cap * 2 : 64; kshana_rt_chunks = (void **)realloc(kshana_rt_chunks, sizeof(void *) * kshana_rt_chunks_cap); if (!kshana_rt_chunks) kshana_oom(); }', 2)
        e('kshana_rt_chunks[kshana_rt_nchunks++] = kshana_rt_chunk; kshana_rt_chunk_left = cs;', 2)
        e('}', 1)
        e('char *raw = kshana_rt_chunk; kshana_rt_chunk += need; kshana_rt_chunk_left -= need;', 1)
        e('*(size_t *)raw = n; pthread_mutex_unlock(&kshana_rt_alloc_mu); return raw + 16;', 1)
        e('}')
        e('static void *kshana_realloc(void *old, size_t n) {')
        e('if (!old) return kshana_alloc(n);', 1)
        e('size_t oldn = *(size_t *)((char *)old - 16);', 1)
        e('void *ptr = kshana_alloc(n);', 1)
        e('memcpy(ptr, old, oldn < n ? oldn : n); return ptr;', 1)
        e('}')
        e('static void kshana_arena_free(void) {')
        e('for (size_t k = 0; k < kshana_rt_nchunks; k++) free(kshana_rt_chunks[k]);', 1)
        e('free(kshana_rt_chunks); kshana_rt_chunks = NULL; kshana_rt_nchunks = 0; kshana_rt_chunk = NULL; kshana_rt_chunk_left = 0;', 1)
        e('}')
        e("static void kshana_rt_error(const char *code, const char *msg, int line);")
        e("static void kshana_oob(long long idx, long long len, int line) {")
        e("static char buf[160];", 1)
        e('snprintf(buf, sizeof(buf), "index %lld out of bounds (length %lld)", idx, len);', 1)
        e('kshana_rt_error("R101", buf, line);', 1)
        e("}")
        e("static long long kshana_norm(long long idx, long long len, int line) {")
        e("long long j = idx < 0 ? idx + len : idx;", 1)
        e("if (j < 0 || j >= len) kshana_oob(idx, len, line);", 1)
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
            e(f"typedef struct {arr} {{ long long len; long long cap; {ct} *data; }} {arr};")
            e(f"static {arr} *kshana_arr_{code}_new(void) {{")
            e(f"{arr} *a = ({arr} *)kshana_alloc(sizeof({arr}));", 1)
            e("a->len = 0; a->cap = 0; a->data = NULL; return a;", 1)
            e("}")
            e(f"static {arr} *kshana_push_{code}({arr} *a, {ct} v) {{")
            e(f"if (!a) a = kshana_arr_{code}_new();", 1)
            e("if (a->len == a->cap) { a->cap = a->cap ? a->cap * 2 : 8;", 1)
            e(f"a->data = ({ct} *)kshana_realloc(a->data, sizeof({ct}) * (size_t)a->cap); }}", 2)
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
            if code == "s":
                cmp_body = "return strcmp(*(const char *const *)x, *(const char *const *)y);"
            elif code == "f":
                cmp_body = "double d = *(const double *)x - *(const double *)y; return (d > 0) - (d < 0);"
            elif code == "i":
                cmp_body = "long long d = *(const long long *)x - *(const long long *)y; return (d > 0) - (d < 0);"
            else:
                cmp_body = "return *(const int *)x - *(const int *)y;"
            e(f"static int kshana_cmp_{code}(const void *x, const void *y) {{ {cmp_body} }}")
            e(f"static void kshana_sort_{code}({arr} *a) {{")
            e(f"if (a && a->len > 1) qsort(a->data, (size_t)a->len, sizeof({ct}), kshana_cmp_{code});", 1)
            e("}")
            e(f"static void kshana_rev_{code}({arr} *a) {{")
            e("if (!a) return;", 1)
            e(f"for (long long k = 0; k < a->len / 2; k++) {{ {ct} t = a->data[k];", 1)
            e("a->data[k] = a->data[a->len - 1 - k]; a->data[a->len - 1 - k] = t; }", 2)
            e("}")
            e(f"static void kshana_print_{code}({arr} *a) {{")
            e('printf("[");', 1)
            e("if (a) for (long long k = 0; k < a->len; k++) {", 1)
            if code == "b":
                e('printf("%s%s", k ? ", " : "", a->data[k] ? "sach" : "jhooth");', 2)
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
        e("long long len = (long long)strlen(s);", 1)
        e("long long j = kshana_norm(idx, len, line);", 1)
        e("char *r = (char *)kshana_alloc(2); r[0] = s[j]; r[1] = 0; return r;", 1)
        e("}")
        e("static const char *kshana_str_slice(const char *s, long long lo, int has_lo,"
          " long long hi, int has_hi) {")
        e("long long len = (long long)strlen(s); long long x, y;", 1)
        e("kshana_slice_bounds(len, lo, has_lo, hi, has_hi, &x, &y);", 1)
        e("char *r = (char *)kshana_alloc((size_t)(y - x) + 1);", 1)
        e("memcpy(r, s + x, (size_t)(y - x)); r[y - x] = 0; return r;", 1)
        e("}")
        e("static kshana_arr_s *kshana_split(const char *s, const char *sep) {")
        e("kshana_arr_s *r = kshana_arr_s_new();", 1)
        e("size_t sl = strlen(sep);", 1)
        e("if (sl == 0) { kshana_push_s(r, s); return r; }", 1)
        e("const char *p = s;", 1)
        e("for (;;) { const char *q = strstr(p, sep);", 1)
        e("if (!q) { kshana_push_s(r, p); break; }", 2)
        e("char *part = (char *)kshana_alloc((size_t)(q - p) + 1);", 2)
        e("memcpy(part, p, (size_t)(q - p)); part[q - p] = 0;", 2)
        e("kshana_push_s(r, part); p = q + sl; }", 2)
        e("return r;", 1)
        e("}")
        e("static const char *kshana_join(kshana_arr_s *a, const char *sep) {")
        e("size_t total = 1; long long n = a ? a->len : 0;", 1)
        e("for (long long k = 0; k < n; k++) total += strlen(a->data[k]) + strlen(sep);", 1)
        e("char *r = (char *)kshana_alloc(total); r[0] = 0;", 1)
        e("for (long long k = 0; k < n; k++) { if (k) strcat(r, sep); strcat(r, a->data[k]); }", 1)
        e("return r;", 1)
        e("}")
        # conversions + min/max
        e("static const char *kshana_i2s(long long v) { char *r = (char *)kshana_alloc(32);"
          " snprintf(r, 32, \"%lld\", v); return r; }")
        e("static const char *kshana_f2s(double v) { char *r = (char *)kshana_alloc(40);"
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
        e("char *r = (char *)kshana_alloc(n + 1); memcpy(r, s, n); r[n] = 0; return r;", 1)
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
        e("static void kshana_err(const char *s) { fprintf(stderr, \"%s\\n\", s); }")
        e("static long long kshana_ord(const char *s, long long idx, int line) {")
        e("long long len = (long long)strlen(s);", 1)
        e("return (unsigned char)s[kshana_norm(idx, len, line)];", 1)
        e("}")
        e("static const char *kshana_chr(long long code) {")
        e("char *r = (char *)kshana_alloc(2);", 1)
        e("r[0] = (char)(code & 0xff); r[1] = 0; return r;", 1)
        e("}")
        e("static long long kshana_char_code_str(const char *s) {")
        e("return s[0] ? (unsigned char)s[0] : -1;", 1)
        e("}")
        e("static int kshana_alp(long long c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_'; }")
        e("static int kshana_dig(long long c) { return c >= '0' && c <= '9'; }")
        e("static int kshana_aln(long long c) { return kshana_alp(c) || kshana_dig(c); }")
        e("static int kshana_spc(long long c) { return c == ' ' || c == '\\t' || c == '\\n' || c == '\\r'; }")
        e("static long long kshana_sys(const char *cmd) { int r = system(cmd);"
          " if (r == -1) return -1; if (WIFEXITED(r)) return WEXITSTATUS(r);"
          " return 128 + WTERMSIG(r); }")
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
        e('    char *r = (char *)kshana_alloc(n + 1); memcpy(r, s, n); r[n] = 0; return r;')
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
        e('                    const char *kd = kshana_js_decode(p);')
        e('                    const char *v = kshana_js_ws(kshana_js_ws(ke) + 1);')
        e('                    const char *ve = kshana_js_skip(v, 0);')
        e('                    if (strlen(kd) == sl && !strncmp(kd, seg, sl)) found = v;')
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
        e('    else if (WIFEXITED(r)) *code = WEXITSTATUS(r);')
        e('    else *code = 128 + WTERMSIG(r);')
        e('    return kshana_sb_done(&b);')
        e('}')
        e('static const char *kshana_sh(const char *cmd) {')
        e('    long long code = 0;')
        e('    const char *out = kshana_capture(cmd, &code);')
        e('    size_t n = strlen(out);')
        e("    while (n && (out[n - 1] == '\\n' || out[n - 1] == '\\r')) n--;")
        e('    kshana_rt_file_err = code == 0 ? "" : "command exited with non-zero status";')
        e('    return kshana_strdup_n(out, n);')
        e('}')
        e('static long long kshana_shc(const char *cmd) {')
        e('    long long code = 0;')
        e('    kshana_capture(cmd, &code);')
        e('    kshana_rt_file_err = code == 0 ? "" : "command exited with non-zero status";')
        e('    return code;')
        e('}')
        e('static const char *kshana_hget(const char *url) {')
        e('    kshana_sb b = {0, 0, 0};')
        e('    kshana_sb_puts(&b, "curl -sS -L -m 30 -- ");')
        e('    kshana_sb_puts(&b, kshana_shq(url));')
        e('    kshana_sb_puts(&b, " 2>/dev/null");')
        e('    long long code = 0;')
        e('    const char *out = kshana_capture(kshana_sb_done(&b), &code);')
        e('    kshana_rt_file_err = code == 0 ? "" : "http request failed (curl missing or network error)";')
        e('    return out;')
        e('}')
        e('static const char *kshana_hpost(const char *url, const char *body) {')
        e('    kshana_sb b = {0, 0, 0};')
        e('    kshana_sb_puts(&b, "curl -sS -L -m 30 -H \'Content-Type: application/json\' --data-binary ");')
        e('    kshana_sb_puts(&b, kshana_shq(body));')
        e('    kshana_sb_puts(&b, " -- ");')
        e('    kshana_sb_puts(&b, kshana_shq(url));')
        e('    kshana_sb_puts(&b, " 2>/dev/null");')
        e('    long long code = 0;')
        e('    const char *out = kshana_capture(kshana_sb_done(&b), &code);')
        e('    kshana_rt_file_err = code == 0 ? "" : "http request failed (curl missing or network error)";')
        e('    return out;')
        e('}')
        e('static long long kshana_hcode(const char *url) {')
        e('    kshana_sb b = {0, 0, 0};')
        e('    kshana_sb_puts(&b, "curl -s -L -m 30 -o /dev/null -w \'%{http_code}\' -- ");')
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
        e('    localtime_r(&t, &tmv);')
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
        e('/* ---- POSIX extended regex ---- */')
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
        e('static int kshana_mkd(const char *path) {')
        e('    if (!path[0]) { kshana_rt_file_err = "empty path"; return 0; }')
        e('    char *tmp = (char *)kshana_strdup_n(path, strlen(path));')
        e('    size_t n = strlen(tmp);')
        e("    while (n > 1 && tmp[n - 1] == '/') tmp[--n] = 0;")
        e('    for (size_t k = 1; k < n; k++) {')
        e("        if (tmp[k] == '/') { tmp[k] = 0; mkdir(tmp, 0777); tmp[k] = '/'; }")
        e('    }')
        e('    mkdir(tmp, 0777);')
        e('    int ok = kshana_isd(tmp);')
        e('    kshana_rt_file_err = ok ? "" : "cannot create directory";')
        e('    return ok;')
        e('}')
        e('static int kshana_rm(const char *path) {')
        e('    int ok = kshana_isd(path) ? rmdir(path) == 0 : unlink(path) == 0;')
        e('    kshana_rt_file_err = ok ? "" : "cannot remove (missing, or non-empty directory)";')
        e('    return ok;')
        e('}')
        e('static int kshana_cp(const char *src, const char *dst) {')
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
        e('/* ---- v6: call stack, try/catch (setjmp), debug trace ---- */')
        e('static _Thread_local const char *kshana_rt_stack_fn[256];')
        e('static _Thread_local int kshana_rt_stack_line[256];')
        e('static _Thread_local int kshana_rt_stack_depth = 0;')
        e('static int kshana_rt_debug = -1;')
        e('static _Thread_local const char *kshana_rt_ex = "";')
        e('static _Thread_local jmp_buf kshana_try_stack[64];')
        e('static _Thread_local int kshana_try_depth = 0;')
        e('static _Thread_local int kshana_rt_stack_at_try[64];')
        e('static void kshana_trace_enter(const char *fn, int line) {')
        e('    fprintf(stderr, "DBG enter %s (line %d) depth %d\\n", fn, line, kshana_rt_stack_depth);')
        e('}')
        e('static void kshana_trace_pop(void) {')
        e('    if (kshana_rt_stack_depth > 0) kshana_rt_stack_depth--;')
        e('}')
        e('static void kshana_trace_line(int line) {')
        e('    if (kshana_rt_debug > 0) fprintf(stderr, "DBG line %d\\n", line);')
        e('}')
        e('static const char *kshana_stack_json(void) {')
        e('    kshana_sb b = {0, 0, 0};')
        e('    char tmp[64];')
        e("    kshana_sb_putc(&b, '[');")
        e('    for (int k = 0; k < kshana_rt_stack_depth; k++) {')
        e("        if (k) kshana_sb_putc(&b, ',');")
        e('        kshana_sb_putc(&b, \'"\');')
        e('        kshana_sb_puts(&b, kshana_rt_stack_fn[k]);')
        e('        snprintf(tmp, sizeof(tmp), ":%d", kshana_rt_stack_line[k]);')
        e('        kshana_sb_puts(&b, tmp);')
        e('        kshana_sb_putc(&b, \'"\');')
        e('    }')
        e("    kshana_sb_putc(&b, ']');")
        e('    return kshana_sb_done(&b);')
        e('}')
        e('static void kshana_rt_error(const char *code, const char *msg, int line) {')
        e('    kshana_rt_ex = msg;')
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
        e("    char ch = c[0] ? c[0] : ' ';")
        e('    char *r = (char *)kshana_alloc((size_t)w + 1);')
        e('    memset(r, ch, (size_t)(w - n));')
        e('    memcpy(r + (w - n), s, (size_t)n + 1);')
        e('    return r;')
        e('}')
        e('static const char *kshana_padr(const char *s, long long w, const char *c) {')
        e('    long long n = (long long)strlen(s);')
        e('    if (w <= n) return s;')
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
        e('    const char *p = s;')
        e('    while ((p = strstr(p, sub)) != NULL) { count++; p += m; }')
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
        e('    char *rp = realpath(path, NULL);')
        e('    if (rp) {')
        e('        const char *r = kshana_strdup_n(rp, strlen(rp));')
        e('        free(rp);')
        e('        kshana_rt_file_err = "";')
        e('        return r;')
        e('    }')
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
        e('    return v ? v : "";')
        e('}')
        e('static const char *kshana_tmpd(void) {')
        e('    const char *v = getenv("TMPDIR");')
        e('    return (v && v[0]) ? v : "/tmp";')
        e('}')
        e('static const char *kshana_exe(void) {')
        e('    return kshana_rt_argc > 0 ? kshana_rt_argv[0] : "";')
        e('}')
        e('static void kshana_slp(long long ms) {')
        e('    if (ms <= 0) return;')
        e('    struct timespec ts;')
        e('    ts.tv_sec = (time_t)(ms / 1000);')
        e('    ts.tv_nsec = (long)(ms % 1000) * 1000000L;')
        e('    nanosleep(&ts, NULL);')
        e('}')
        e('static long long kshana_nproc(void) {')
        e('    long n = sysconf(_SC_NPROCESSORS_ONLN);')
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
        e('    kshana_sb b = {0, 0, 0};')
        e('    kshana_sb_puts(&b, "curl -sS -L -m 30");')
        e('    if (head_only) kshana_sb_puts(&b, " -I");')
        e('    if (headers) {')
        e('        for (long long k = 0; k < headers->len; k++) {')
        e('            kshana_sb_puts(&b, " -H ");')
        e('            kshana_sb_puts(&b, kshana_shq(headers->data[k]));')
        e('        }')
        e('    }')
        e('    if (is_post) {')
        e('        kshana_sb_puts(&b, " --data-binary ");')
        e('        kshana_sb_puts(&b, kshana_shq(body));')
        e('    }')
        e('    kshana_sb_puts(&b, " -- ");')
        e('    kshana_sb_puts(&b, kshana_shq(url));')
        e('    kshana_sb_puts(&b, " 2>/dev/null");')
        e('    long long code = 0;')
        e('    const char *out = kshana_capture(kshana_sb_done(&b), &code);')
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
        e('    char *line = NULL;')
        e('    size_t cap = 0;')
        e('    ssize_t n = getline(&line, &cap, stdin);')
        e('    if (n < 0) { free(line); kshana_rt_file_err = "eof"; return ""; }')
        e("    while (n > 0 && (line[n - 1] == '\\n' || line[n - 1] == '\\r')) line[--n] = 0;")
        e('    const char *r = kshana_strdup_n(line, (size_t)n);')
        e('    free(line);')
        e('    kshana_rt_file_err = "";')
        e('    return r;')
        e('}')
        e('static int kshana_tty(void) { return isatty(0) ? 1 : 0; }')
        e('static void kshana_out(const char *s) { fputs(s, stdout); fflush(stdout); }')
        e('/* ---- v6 concurrency: pthread spawn/join, $f(i):i functions ---- */')
        e('typedef struct kshana_spn_slot { pthread_t th; long long (*fn)(long long); long long arg; long long result; int used; } kshana_spn_slot;')
        e('static kshana_spn_slot kshana_spn_slots[256];')
        e('static void *kshana_spn_run(void *p) {')
        e('    kshana_spn_slot *slot = (kshana_spn_slot *)p;')
        e('    slot->result = slot->fn(slot->arg);')
        e('    return NULL;')
        e('}')
        e('static long long kshana_spn(void *fn, long long arg) {')
        e('    for (int k = 0; k < 256; k++) {')
        e('        if (!kshana_spn_slots[k].used) {')
        e('            kshana_spn_slots[k].used = 1;')
        e('            kshana_spn_slots[k].fn = (long long (*)(long long))fn;')
        e('            kshana_spn_slots[k].arg = arg;')
        e('            kshana_spn_slots[k].result = 0;')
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
        e('typedef struct { pthread_mutex_t mu; pthread_cond_t not_full; pthread_cond_t not_empty; long long *buf; long long cap; long long head; long long len; long long slot; long long gen; int has_slot; int used; int closed; } kshana_chan;')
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
        e('        c->has_slot = 0; c->closed = 0; c->used = 1;')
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
        e('static void kshana_chsend(long long id, long long v, int line) {')
        e('    kshana_chsend2(id, v, 0, 0, line);')
        e('}')
        e('static int kshana_chsendt(long long id, long long v, long long ms, int line) {')
        e('    return kshana_chsend2(id, v, ms, 1, line);')
        e('}')
        e('static long long kshana_chrecv(long long id, int line) {')
        e('    long long v = 0; kshana_chrecv2(id, 0, 0, line, &v); return v;')
        e('}')
        e('static kshana_arr_i *kshana_chrecvt(long long id, long long ms, int line) {')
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
        e()
        e('/* kshana:runtime-end */')

    def generate(self) -> str:
        self.emit("/* Generated by Kshana compiler v" + VERSION + " - do not edit */")
        self.emit("#define _POSIX_C_SOURCE 200809L")
        self.emit("#include <stdio.h>")
        self.emit("#include <stdlib.h>")
        self.emit("#include <string.h>")
        self.emit("#include <math.h>")
        self.emit("#include <stdarg.h>")
        self.emit("#include <unistd.h>")
        self.emit("#include <sys/wait.h>")
        self.emit("#include <time.h>")
        self.emit("#include <regex.h>")
        self.emit("#include <dirent.h>")
        self.emit("#include <sys/stat.h>")
        self.emit("#include <errno.h>")
        self.emit("#include <limits.h>")
        self.emit("#include <setjmp.h>")
        self.emit("#include <pthread.h>")
        self.emit()
        self.emit("static void *kshana_alloc(size_t n);")
        self.emit("static void *kshana_realloc(void *old, size_t n);")
        self.emit("static const char *kshana_concat(const char *a, const char *b) {")
        self.emit("size_t la = strlen(a), lb = strlen(b);", 1)
        self.emit("char *r = (char *)kshana_alloc(la + lb + 1);", 1)
        self.emit('if (!r) { fprintf(stderr, "memory khatam\\n"); exit(1); }', 1)
        self.emit("memcpy(r, a, la); memcpy(r + la, b, lb + 1);", 1)
        self.emit("return r;", 1)
        self.emit("}")
        self.emit()
        self._emit_runtime()
        self.comp_types = self.collect_types()
        forwards = [t for t in self.comp_types if t not in ARRAY_TYPES]
        for t in forwards:
            kind = "map" if self.an.is_map(t) else "arr"
            self.emit(f"typedef struct kshana_{kind}_{self.arr_code(t)} "
                      f"kshana_{kind}_{self.arr_code(t)};")
        if forwards:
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
        self._emit_helpers()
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
            for _, ftype in self.an.structs[name].fields:
                if ftype in self.an.structs:
                    visit(ftype)
            order.append(name)
        for name in self.an.structs:
            visit(name)
        return order

    def _emit_structs(self):
        for name in self._struct_order():
            sd = self.an.structs[name]
            fields = " ".join(f"{self.c_type(ft)} f_{fn};"
                              for fn, ft in sd.fields)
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
            sd = self.an.structs[name]
            self.emit(f"static void kshana_print_{name}(ks_{name} v) {{")
            self.emit(f'printf("{name}{{");', 1)
            for i, (fname, ftype) in enumerate(sd.fields):
                sep = ", " if i else ""
                self.emit(f'printf("{sep}{fname}=");', 1)
                self._emit_print_value(ftype, f"v.f_{fname}", 1)
            self.emit('printf("}");', 1)
            self.emit("}")
            conds = []
            for fname, ftype in sd.fields:
                if ftype == "string":
                    conds.append(f"strcmp(a.f_{fname}, b.f_{fname}) == 0")
                elif self.an.is_composite(ftype):
                    conds.append(f"{self.eq_fn(ftype)}(a.f_{fname}, b.f_{fname})")
                elif ftype in self.an.structs:
                    conds.append(f"kshana_eq_{ftype}(a.f_{fname}, b.f_{fname})")
                else:
                    conds.append(f"a.f_{fname} == b.f_{fname}")
            self.emit(f"static int kshana_eq_{name}(ks_{name} a, ks_{name} b) {{")
            self.emit(f"return {' && '.join(conds)};", 1)
            self.emit("}")
        # Array-of-struct runtime (aName), same shape as primitive arrays.
        for name in self._struct_order():
            arr, ct = f"kshana_arr_{name}", f"ks_{name}"
            self.emit(f"typedef struct {arr} {{ long long len; long long cap;"
                      f" {ct} *data; }} {arr};")
            self.emit(f"static {arr} *kshana_arr_{name}_new(void) {{")
            self.emit(f"{arr} *a = ({arr} *)kshana_alloc(sizeof({arr}));", 1)
            self.emit("a->len = 0; a->cap = 0; a->data = NULL; return a;", 1)
            self.emit("}")
            self.emit(f"static {arr} *kshana_push_{name}({arr} *a, {ct} v) {{")
            self.emit(f"if (!a) a = kshana_arr_{name}_new();", 1)
            self.emit("if (a->len == a->cap) { a->cap = a->cap ? a->cap * 2 : 8;", 1)
            self.emit(f"a->data = ({ct} *)kshana_realloc(a->data,"
                      f" sizeof({ct}) * (size_t)a->cap); }}", 2)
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
            if self.an.is_array(t):
                self._emit_nested_array(t)
            else:
                self._emit_map(t)
        if todo:
            self.emit()

    def _emit_nested_array(self, t):
        code = self.arr_code(t)
        elem = self.an.elem_of(t)
        arr = f"kshana_arr_{code}"
        ect = self.c_type(elem)
        e = self.emit
        e(f"typedef struct {arr} {{ long long len; long long cap; {ect} *data; }} {arr};")
        e(f"static {arr} *kshana_arr_{code}_new(void) {{")
        e(f"{arr} *a = ({arr} *)kshana_alloc(sizeof({arr}));", 1)
        e("a->len = 0; a->cap = 0; a->data = NULL; return a;", 1)
        e("}")
        e(f"static {arr} *kshana_push_{code}({arr} *a, {ect} v) {{")
        e(f"if (!a) a = kshana_arr_{code}_new();", 1)
        e("if (a->len == a->cap) { a->cap = a->cap ? a->cap * 2 : 8;", 1)
        e(f"a->data = ({ect} *)kshana_realloc(a->data, sizeof({ect}) * (size_t)a->cap); }}", 2)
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
        code = self.arr_code(t)
        val = self.an.elem_of(t)
        mp = f"kshana_map_{code}"
        vct = self.c_type(val)
        e = self.emit
        e(f"typedef struct {mp} {{ long long len; long long cap; const char **keys; {vct} *vals; }} {mp};")
        e(f"static {mp} *kshana_map_{code}_new(void) {{")
        e(f"{mp} *m = ({mp} *)kshana_alloc(sizeof({mp}));", 1)
        e("m->len = 0; m->cap = 0; m->keys = NULL; m->vals = NULL; return m;", 1)
        e("}")
        e(f"static long long kshana_mfind_{code}({mp} *m, const char *k) {{")
        e("if (!m) return -1;", 1)
        e("for (long long i = 0; i < m->len; i++) if (strcmp(m->keys[i], k) == 0) return i;", 1)
        e("return -1;", 1)
        e("}")
        e(f"static {vct} kshana_mget_{code}({mp} *m, const char *k, int line) {{")
        e(f"long long i = kshana_mfind_{code}(m, k);", 1)
        e("if (i < 0) {", 1)
        e("static _Thread_local char buf[256];", 2)
        e('snprintf(buf, sizeof(buf), "map key not found: %s", k);', 2)
        e('kshana_rt_error("R104", buf, line);', 2)
        e("}", 1)
        e("return m->vals[i];", 1)
        e("}")
        e(f"static {vct} kshana_mgetd_{code}({mp} *m, const char *k, {vct} dflt) {{")
        e(f"long long i = kshana_mfind_{code}(m, k);", 1)
        e("return i < 0 ? dflt : m->vals[i];", 1)
        e("}")
        e(f"static {mp} *kshana_mset_{code}({mp} *m, const char *k, {vct} v) {{")
        e(f"if (!m) m = kshana_map_{code}_new();", 1)
        e(f"long long i = kshana_mfind_{code}(m, k);", 1)
        e("if (i >= 0) { m->vals[i] = v; return m; }", 1)
        e("if (m->len == m->cap) { m->cap = m->cap ? m->cap * 2 : 8;", 1)
        e("m->keys = (const char **)kshana_realloc(m->keys, sizeof(const char *) * (size_t)m->cap);", 2)
        e(f"m->vals = ({vct} *)kshana_realloc(m->vals, sizeof({vct}) * (size_t)m->cap); }}", 2)
        e("m->keys[m->len] = k; m->vals[m->len] = v; m->len++; return m;", 1)
        e("}")
        e(f"static int kshana_mhas_{code}({mp} *m, const char *k) {{")
        e(f"return kshana_mfind_{code}(m, k) >= 0;", 1)
        e("}")
        e(f"static int kshana_mdel_{code}({mp} *m, const char *k) {{")
        e(f"long long i = kshana_mfind_{code}(m, k);", 1)
        e("if (i < 0) return 0;", 1)
        e("for (long long j = i + 1; j < m->len; j++) { m->keys[j - 1] = m->keys[j]; m->vals[j - 1] = m->vals[j]; }", 1)
        e("m->len--; return 1;", 1)
        e("}")
        e(f"static kshana_arr_s *kshana_mkeys_{code}({mp} *m) {{")
        e("kshana_arr_s *r = kshana_arr_s_new();", 1)
        e("if (m) for (long long i = 0; i < m->len; i++) kshana_push_s(r, m->keys[i]);", 1)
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
        e('printf("%s\\"%s\\": ", k ? ", " : "", m->keys[k]);', 2)
        if val == "string":
            e('printf("\\"%s\\"", m->vals[k]);', 2)
        else:
            self._emit_print_value(val, "m->vals[k]", 2)
        e("}", 1)
        e('printf("}");', 1)
        e("}")

    def _emit_print_value(self, t, code, indent):
        if t in self.an.structs or self.an.is_composite(t):
            self.emit(f"{self.print_fn(t)}({code});", indent)
        elif t == "float":
            self.emit(f'printf("%.15g", {code});', indent)
        elif t == "bool":
            self.emit(f'printf("%s", ({code} ? "sach" : "jhooth"));', indent)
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

    def gen_function(self, fn: FuncDef):
        self.scope = self.an.local_types[id(fn)]
        self.ret_type = fn.return_type
        self.in_function = True
        self.fn_has_try = self._has_try(fn.body)
        self.try_ct = 0
        self.loop_try = []
        params = ", ".join(f"{self.c_type(t)} ku_{p}"
                           for (p, _), t in zip(fn.params, fn.param_types)) or "void"
        self.emit(f"static {self.c_type(fn.return_type)} "
                  f"kf_{fn.name.replace('.', '_')}({params}) {{")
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
            self.emit(f'if (kshana_rt_debug > 0) '
                      f'kshana_trace_enter("{fn.name}", {fn.line});', 1)
        for stmt in fn.body:
            self.gen_stmt(stmt, 1)
        if self.track:
            self.emit("if (kshana_rt_stack_depth > 0) "
                      "kshana_rt_stack_depth--;", 1)
        if fn.return_type != "void":
            default = self.c_default(fn.return_type)
            if fn.return_type in self.an.structs:
                default = f"(ks_{fn.return_type}){{0}}"
            self.emit(f"return {default};", 1)
        self.emit("}")
        self.emit()
        self.in_function = False

    def gen_main(self):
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
        if self.track:
            self.emit('kshana_rt_debug = getenv("KSHANA_DEBUG") ? 1 : 0;', 1)
            if self.debug:
                self.emit("kshana_rt_debug = 1;", 1)
        if self.fn_has_try:
            self.emit("int kshana_try_save = kshana_try_depth;", 1)
        if self.track:
            self.emit('if (kshana_rt_stack_depth < 256) { '
                      'kshana_rt_stack_fn[kshana_rt_stack_depth] = "main"; '
                      'kshana_rt_stack_line[kshana_rt_stack_depth] = 1; '
                      'kshana_rt_stack_depth++; }', 1)
            self.emit('if (kshana_rt_debug > 0) '
                      'kshana_trace_enter("main", 1);', 1)
        # Top-level variables are C globals, already declared above.
        for stmt in self.program.body:
            if not isinstance(stmt, FuncDef):
                self.gen_stmt(stmt, 1)
        if self.track:
            self.emit("if (kshana_rt_stack_depth > 0) "
                      "kshana_rt_stack_depth--;", 1)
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
        itype = "const char *" if self.an.is_map(bt) else "long long"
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
        """Generate expr at an expected composite type so empty/nested
        literals get the right element type: aaf := [[1]], m:mi := {}."""
        if isinstance(expr, ArrayLit) and self.an.is_array(expected):
            return self.gen_array_lit(expr, expected)
        if isinstance(expr, MapLit) and self.an.is_map(expected):
            return self.gen_map_lit(expr, expected)
        return self.gen_expr(expr)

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
                self.emit(f"ku_{stmt.name} = kshana_concat(ku_{stmt.name}, {value});", indent)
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
                if t in self.an.structs or self.an.is_composite(t):
                    self.emit(f"{self.print_fn(t)}({code});", indent)
                elif t == "float":
                    self.emit(f'printf("%.15g", {code});', indent)
                elif t == "bool":
                    self.emit(f'printf("%s", ({code} ? "sach" : "jhooth"));', indent)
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
                self.emit(f"{self.c_type(it)}{src} = {code};", indent)
                self.emit(f"kshana_arr_s *{keys} = "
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
            if self.fn_has_try:
                self.emit("kshana_try_depth = kshana_try_save;", indent)
            if self.track:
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
            sd = self.an.structs.get(expr.name)
            if sd:
                vals = ", ".join(
                    self.cast(ft, self.gen_typed(v, ft))
                    for v, (_, ft) in zip(expr.values, sd.fields))
            else:
                vals = ", ".join(self.gen_expr(v) for v in expr.values)
            return f"(ks_{expr.name}){{{vals}}}"
        if isinstance(expr, Field):
            return f"({self.gen_expr(expr.base)}).f_{expr.field_name}"
        if isinstance(expr, UnaryOp):
            return f"({expr.op}{self.gen_expr(expr.operand)})"
        if isinstance(expr, Call):
            if expr.func in BUILTINS:
                return self.gen_builtin(expr)
            fn = self.an.functions.get(expr.func)
            if fn is None and expr.func.startswith(".") and expr.args:
                bt0 = self.an.type_of(expr.args[0], self.scope)
                fn = self.an.functions.get(bt0 + expr.func)
            if fn is not None:
                args = ", ".join(
                    self.gen_typed(a, t)
                    for a, t in zip(expr.args, fn.param_types))
            else:
                args = ", ".join(self.gen_expr(a) for a in expr.args)
            if expr.func.startswith("."):
                bt = self.an.type_of(expr.args[0], self.scope)
                return f"kf_{bt}_{expr.func[1:]}({args})"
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
                return f"((long long)strlen({code}))"
            return f"({code} ? {code}->len : 0)"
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
            left, right = self.gen_expr(expr.left), self.gen_expr(expr.right)
            if expr.op == "+" and lt == "string":
                return f"kshana_concat({left}, {right})"
            if expr.op in ("==", "!=") and lt in self.an.structs:
                eq = f"kshana_eq_{lt}({left}, {right})"
                return f"({eq})" if expr.op == "==" else f"(!{eq})"
            if expr.op in ("==", "!=", "<", "<=", ">", ">=") and lt == "string":
                return f"(strcmp({left}, {right}) {expr.op} 0)"
            if expr.op == "**":
                return f"pow({left}, {right})"
            if expr.op == "/" and lt in ("int", "bool"):
                return f"kshana_idiv({left}, {right}, {expr.line})"
            if expr.op == "%":
                return f"kshana_imod({left}, {right}, {expr.line})"
            return f"({left} {expr.op} {right})"
        raise AssertionError(f"unknown expr {expr!r}")



    def gen_builtin(self, expr: Call) -> str:
        name = expr.func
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
                return f"((long long)strlen({args[0]}))"
            return f"({args[0]} ? {args[0]}->len : 0)"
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
                    "pre", "suf", "rep", "js", "jget", "jnum", "jarr", "jesc", "jobj", "hget", "hpost", "hcode", "now", "today", "date", "clock", "rnd", "rndi", "seed", "rxm", "rxf", "rxr", "sh", "shc", "ls", "mkd", "rm", "cp", "mv", "isd", "base", "dir", "ext", "sin", "cos", "tan", "asin", "acos", "atan", "atan2", "log", "log10", "exp", "sinh", "cosh", "tanh", "hypot", "sgn", "padl", "padr", "rpt", "rvs", "cap", "ttl", "cnt", "fsz", "fmtm", "apth", "home", "tmpd", "exe", "slp", "hgeth", "hposth", "hhead", "sha256", "md5", "b64e", "b64d", "hex", "unhex", "uuid", "thr", "ex", "nproc", "rln", "tty", "out"):
            return f"kshana_{name}({', '.join(args)})"
        if name == "clamp":
            suffix = "f" if "float" in arg_t else "i"
            return f"kshana_clamp_{suffix}({args[0]}, {args[1]}, {args[2]})"
        if name == "join":
            return f"kshana_thr_join({args[0]})"
        if name == "spn":
            return f"kshana_spn((void *)kf_{expr.args[0].id}, {args[1]})"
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
                return f'({args[0]} ? "sach" : "jhooth")'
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
            text = (f"{_fmt_expr(expr.left, prec)}{expr.op}"
                    f"{_fmt_expr(expr.right, prec + 1)}")
        return f"({text})" if prec < parent_prec else text
    raise AssertionError(f"cannot format {expr!r}")


def _fmt_block(body) -> str:
    return "{" + ";".join(_fmt_stmt(stmt) for stmt in body) + "}"


def _fmt_type(t) -> str:
    return TYPE_CODE.get(t, t)


def _fmt_stmt(stmt) -> str:
    if isinstance(stmt, StructDef):
        fields = ",".join(f"{n}:{_fmt_type(t)}" for n, t in stmt.fields)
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


def _pkg_entry(name: str):
    home = os.environ.get("HOME", "")
    if not home:
        return None
    base = Path(home) / ".kshana" / "packages" / name
    for cand in (f"{name}.ksh", "main.ksh", "lib.ksh", "index.ksh"):
        if (base / cand).is_file():
            return base / cand
    return None


def _resolve_import(path: str, base: Path):
    if path.startswith("pkg:"):
        rest = path[4:]
        name, _, sub = rest.partition("/")
        if sub:
            home = os.environ.get("HOME", "")
            return Path(home) / ".kshana" / "packages" / name / sub
        entry = _pkg_entry(name)
        if entry is not None:
            return entry
        home = os.environ.get("HOME", "")
        return Path(home) / ".kshana" / "packages" / name / f"{name}.ksh"
    return (base / path).resolve()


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
                hint = ("Install it first: kshana install <user/repo>, "
                        "then &\"pkg:name\"." if stmt.path.startswith("pkg:")
                        else "Path is relative to the importing .ksh file.")
                raise KshanaError(f"import file nahi mili: {stmt.path}",
                                  stmt.line, stmt.col, filename, code="E901",
                                  hint=hint)
            seen.add(target)
            sub_src = target.read_text(encoding="utf-8")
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


def analyze(source: str, filename: str):
    program = load_program(source, filename)
    analyzer = Analyzer(program, filename)
    analyzer.collect()
    analyzer.infer()
    analyzer.check()
    return program, analyzer


def format_source(source: str, filename: str) -> str:
    """Parse (any alias syntax) and emit canonical form, one top-level
    statement per line.  Imports are inlined, so the canonical form is a
    self-contained single file.  Semantic check runs too, so fmt never
    emits a program that does not compile."""
    program, _ = analyze(source, filename)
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
    return "\n".join(parts) + "\n"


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
def compile_to_c(source: str, filename: str, debug: bool = False) -> str:
    program, analyzer = analyze(source, filename)
    return CodeGen(program, analyzer, debug=debug).generate()


def default_cc() -> str:
    """Env CC, warna cc/gcc/clang me se jo mile (Termux: sirf clang)."""
    if os.environ.get("CC"):
        return os.environ["CC"]
    for cand in ("cc", "gcc", "clang"):
        if shutil.which(cand):
            return cand
    return "cc"


# --- Binary cache + incremental (runtime-object) compilation ---------------
# Cache key = hash of the generated C (imports are already expanded into it,
# so any source/module change changes the key) + C compiler + version.
# Unchanged program -> cached binary is reused, no C compile at all.
# Changed program -> only the user-code translation unit is recompiled; the
# ~1000-line runtime is compiled once into a cached object file and relinked.
# Disable with --no-cache or KSHANA_NO_CACHE=1; move with KSHANA_CACHE_DIR.
RUNTIME_MARKER = "/* kshana:runtime-end */"
CC_FLAGS = ["-O2", "-fwrapv", "-std=c11", "-Wall", "-Wextra",
            "-Wno-unused-variable", "-Wno-unused-but-set-variable"]


def _hashkey(text: str) -> str:
    """Same algorithm in self/cli.ksh so both compilers share one cache."""
    h1, h2 = 5381, 52711
    for line in text.split("\n"):
        for b in line.encode("utf-8"):
            h1 = (h1 * 131 + b) % 1000000007
            h2 = (h2 * 137 + b) % 998244353
        h1 = (h1 * 131 + 10) % 1000000007
        h2 = (h2 * 137 + 10) % 998244353
    return f"{h1}-{h2}-{len(text.encode('utf-8'))}"


def _cache_dir() -> Path:
    if os.environ.get("KSHANA_CACHE_DIR"):
        return Path(os.environ["KSHANA_CACHE_DIR"])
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
    out, in_comment = [], False
    for line in runtime.split("\n"):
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


def build(source_path: Path, output: Optional[Path] = None,
          keep_c: bool = False, cc: Optional[str] = None,
          use_cache: bool = True, debug: bool = False) -> Path:
    cc = cc or default_cc()
    source = source_path.read_text(encoding="utf-8")
    c_code = compile_to_c(source, str(source_path), debug=debug)
    output = output or source_path.with_suffix("")
    if str(output) == str(source_path):
        output = source_path.with_name(source_path.name + ".out")
    if keep_c:
        output.with_suffix(".c").write_text(c_code, encoding="utf-8")
    cache_on = use_cache and not os.environ.get("KSHANA_NO_CACHE")
    cache_bin = None
    if cache_on:
        cache_dir = _cache_dir()
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_bin = cache_dir / ("bin-" + _hashkey(c_code + "|" + cc + "|" + VERSION))
        if cache_bin.is_file():
            shutil.copyfile(cache_bin, output)
            os.chmod(output, 0o755)
            return output
    runtime, user = _split_runtime(c_code)
    with tempfile.TemporaryDirectory(prefix="kshana-") as td:
        td = Path(td)
        if cache_on and runtime is not None:
            # Incremental: reuse the cached runtime object, compile only
            # the user translation unit, then link.
            rt_obj = _cache_dir() / ("rt-" + _hashkey(runtime + "|" + cc) + ".o")
            if not rt_obj.is_file():
                rt_c = td / "runtime.c"
                rt_c.write_text(_runtime_c(runtime), encoding="utf-8")
                tmp_obj = _cache_dir() / f"rt-tmp-{os.getpid()}.o"
                _cc_run(cc, CC_FLAGS + ["-c", str(rt_c), "-o", str(tmp_obj)])
                os.replace(tmp_obj, rt_obj)
            user_c = td / "user.c"
            user_c.write_text(_runtime_header(runtime) + user, encoding="utf-8")
            user_o = td / "user.o"
            _cc_run(cc, CC_FLAGS + ["-c", str(user_c), "-o", str(user_o)])
            _cc_run(cc, [str(rt_obj), str(user_o), "-o", str(output), "-lm", "-pthread"])
        else:
            c_path = td / "program.c"
            c_path.write_text(c_code, encoding="utf-8")
            _cc_run(cc, CC_FLAGS + [str(c_path), "-o", str(output), "-lm", "-pthread"])
    if cache_bin is not None:
        tmp_bin = _cache_dir() / f"bin-tmp-{os.getpid()}"
        shutil.copyfile(output, tmp_bin)
        os.chmod(tmp_bin, 0o755)
        os.replace(tmp_bin, cache_bin)
    return output


def _emit_error(exc: KshanaError, json_errors: bool) -> None:
    if json_errors:
        print(json.dumps({"ok": False, "error": exc.to_dict()}, ensure_ascii=False),
              file=sys.stderr)
    else:
        print(str(exc), file=sys.stderr)
        if exc.hint:
            print(f"  hint: {exc.hint}", file=sys.stderr)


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
    """Line-by-line REPL: state = accumulated decls + statements, each entry
    recompiles and reruns the whole session (binary cache keeps it fast)
    and only the new stdout suffix is shown. An entry that fails to compile
    or exits non-zero is not committed, so the session survives errors.
    Bare expressions are printed. :q quit, :reset clear, :help."""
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
            if is_decl:
                program = "\n".join(decls + [form] + stmts) + "\n"
            else:
                program = "\n".join(decls + stmts + [form]) + "\n"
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


def pkg_install(spec: str, force: bool = False) -> int:
    name = spec.rstrip("/").split("/")[-1]
    if name.endswith(".git"):
        name = name[:-4]
    if not name or name in (".", ".."):
        print(f"error: bad package spec {spec!r}", file=sys.stderr)
        return 1
    dest = _pkg_dir() / name
    if dest.exists():
        if not force:
            print(f"error: '{name}' already installed at {dest} "
                  f"(use --force to reinstall)", file=sys.stderr)
            return 1
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    local = Path(spec).expanduser()
    if local.is_dir():
        shutil.copytree(local, dest,
                        ignore=shutil.ignore_patterns(".git", "__pycache__"))
    else:
        if "://" in spec or spec.startswith("git@"):
            url = spec
        elif spec.count("/") == 1:
            url = f"https://github.com/{spec}.git"
        else:
            print("error: install spec hai <github-user/repo>, git URL, "
                  "ya local directory", file=sys.stderr)
            return 1
        result = subprocess.run(["git", "clone", "--depth", "1", url, str(dest)],
                                capture_output=True, text=True)
        if result.returncode != 0:
            print(f"error: git clone fail hua:\n{result.stderr.strip()}",
                  file=sys.stderr)
            return 1
    entry = _pkg_entry(name)
    if entry is None:
        print(f"warning: '{name}' installed at {dest} but no entry file "
              f"({name}.ksh/main.ksh/lib.ksh/index.ksh); "
              f'use &"pkg:{name}/file.ksh"', file=sys.stderr)
    else:
        print(f"installed {name} -> {dest} (entry {entry.name}); "
              f'use &"pkg:{name}"')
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
        print(f"{name}\t{entry.name if entry else '(no entry file)'}")
    return 0


def pkg_remove(name: str) -> int:
    if "/" in name or name in ("", ".", ".."):
        print(f"error: bad package name {name!r}", file=sys.stderr)
        return 1
    dest = _pkg_dir() / name
    if not dest.is_dir():
        print(f"error: '{name}' installed nahi hai", file=sys.stderr)
        return 1
    shutil.rmtree(dest)
    print(f"removed {name}")
    return 0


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
    sub = parser.add_subparsers(dest="command")

    for name, help_text in [("build", "compile karke native binary banao"),
                            ("run", "compile karke turant chalao"),
                            ("check", "static verifier: syntax/type/canonical check"),
                            ("emit-c", "generated C code dikhao"),
                            ("fmt", "canonical symbol form mein badlo"),
                            ("repl", "interactive line-by-line REPL"),
                            ("install", "package install karo (github user/repo)"),
                            ("list", "installed packages dikhao"),
                            ("remove", "package hatao")]:
        p = sub.add_parser(name, help=help_text)
        p.add_argument("file", nargs="?" if name in ("repl", "list") else None,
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
        if name == "build":
            p.add_argument("-o", "--output", help="binary ka naam/path")
            p.add_argument("--keep-c", action="store_true", help="generated .c file rakho")
            p.add_argument("--json", action="store_true",
                           help='structured output: {"ok":true,"binary":...}')
        if name == "run":
            p.add_argument("--json", action="store_true",
                           help='structured output: {"ok":..,"exit_code":..,"stdout":..,"stderr":..}')
        if name == "check":
            p.add_argument("--json", action="store_true",
                           help='structured output: {"ok":true} ya error JSON')
        if name in ("build", "run"):
            p.add_argument("--cc", default=None,
                           help="C compiler (default: $CC, else first of cc/gcc/clang)")
            p.add_argument("--no-cache", action="store_true",
                           help="binary cache band karo (har baar pura compile)")
        if name == "fmt":
            p.add_argument("-w", "--write", action="store_true",
                           help="file ko wahi canonical form se overwrite karo")
            p.add_argument("--json", action="store_true",
                           help='structured output: {"ok":true,"formatted":...}')
        if name == "install":
            p.add_argument("--force", action="store_true",
                           help="pehle se installed hai to dobara install karo")

    # `run file.ksh -- a b`: everything after -- goes to the program
    # (args() builtin); compiler flags stay before it.
    prog_args = []
    if argv is None:
        argv = sys.argv[1:]
    if "--" in argv:
        cut = list(argv).index("--")
        prog_args, argv = list(argv)[cut + 1:], list(argv)[:cut]
    args = parser.parse_args(argv)
    args.prog_args = prog_args
    if not args.command:
        parser.print_help()
        return 2
    json_errors = getattr(args, "json_errors", False) or getattr(args, "json", False)
    if args.command == "repl":
        return run_repl(json_errors=json_errors)
    if args.command == "list":
        return pkg_list()
    if args.command == "install":
        return pkg_install(args.file, force=getattr(args, "force", False))
    if args.command == "remove":
        return pkg_remove(args.file)
    source_path = Path(args.file)
    if not source_path.is_file():
        _emit_error(KshanaError(f"file nahi mili: {source_path}",
                                filename=str(source_path)), json_errors)
        return 1
    try:
        source = source_path.read_text(encoding="utf-8")
        if getattr(args, "canonical", False) or \
                getattr(args, "strict_canonical", False):
            violations = canonical_violations(
                source, str(source_path),
                strict=getattr(args, "strict_canonical", False))
            if violations:
                for exc in violations:
                    _emit_error(exc, json_errors)
                return 1
        if getattr(args, "strict", False) and args.command in ("build", "run", "check"):
            _, strict_an = analyze(source, str(source_path))
            if strict_an.warnings:
                if json_errors:
                    print(json.dumps({"ok": False, "warnings": strict_an.warnings},
                                     ensure_ascii=False), file=sys.stderr)
                else:
                    for w in strict_an.warnings:
                        print(f"{source_path}:{w['line']}:{w['col']}: "
                              f"warning[{w['code']}]: {w['message']}", file=sys.stderr)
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
                print(f"{source_path}: OK")
        elif args.command == "fmt":
            formatted = format_source(source, str(source_path))
            if args.write:
                source_path.write_text(formatted, encoding="utf-8")
            if getattr(args, "json", False):
                print(json.dumps({"ok": True, "file": str(source_path),
                                  "formatted": formatted}, ensure_ascii=False))
            elif not args.write:
                print(formatted, end="")
        elif args.command == "emit-c":
            print(compile_to_c(source, str(source_path),
                               debug=getattr(args, "debug", False)), end="")
        elif args.command == "build":
            out = build(source_path, Path(args.output) if args.output else None,
                        keep_c=args.keep_c, cc=args.cc,
                        use_cache=not args.no_cache,
                        debug=getattr(args, "debug", False))
            if getattr(args, "json", False):
                print(json.dumps({"ok": True, "binary": str(out)}))
            else:
                print(f"binary taiyaar: {out}")
        elif args.command == "run":
            with tempfile.TemporaryDirectory(prefix="kshana-") as td:
                binary = build(source_path, Path(td) / "program", cc=args.cc,
                           use_cache=not args.no_cache,
                           debug=getattr(args, "debug", False))
                if getattr(args, "json", False):
                    result = subprocess.run([str(binary)] + args.prog_args, capture_output=True, text=True)
                    print(json.dumps({"ok": result.returncode == 0,
                                      "exit_code": result.returncode,
                                      "stdout": result.stdout,
                                      "stderr": result.stderr}, ensure_ascii=False))
                    return result.returncode
                result = subprocess.run([str(binary)] + args.prog_args)
                return result.returncode
    except KshanaError as exc:
        _emit_error(exc, json_errors)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
