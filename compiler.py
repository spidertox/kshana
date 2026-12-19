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
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

VERSION = "3.0.0"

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
# Array types: ai/af/as/ab = array of int/float/string/bool.
TYPE_ALIASES = {"i": "int", "f": "float", "s": "string", "b": "bool", "v": "void",
                "ai": "ai", "af": "af", "as": "as", "ab": "ab"}
ARRAY_TYPES = {"ai", "af", "as", "ab"}
ELEM_TYPE = {"ai": "int", "af": "float", "as": "string", "ab": "bool"}
TYPE_CODE = {"int": "i", "float": "f", "string": "s", "bool": "b", "void": "v",
             "ai": "ai", "af": "af", "as": "as", "ab": "ab"}
# Built-in (stdlib) functions: name -> (min_args, max_args).  These names are
# reserved.  len/push are non-canonical aliases for |a| and a<<v.
BUILTINS = {"abs": (1, 1), "min": (2, 2), "max": (2, 2), "sqrt": (1, 1),
            "pow": (2, 2), "floor": (1, 1), "ceil": (1, 1),
            "sort": (1, 1), "rev": (1, 1), "sum": (1, 1), "pop": (1, 1),
            "sp": (2, 2), "jn": (2, 2), "rd": (0, 0), "rdi": (0, 0),
            "rdf": (0, 0), "eof": (0, 0), "ti": (1, 1), "tf": (1, 1),
            "ts": (1, 1), "len": (1, 1), "push": (2, 2)}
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
        ("index sirf", "E203", "Index/slice bounds must be int: a[0], s[1:3]."),
        ("array nahi hai", "E203", "Only arrays (ai/af/as/ab) and strings can be indexed, pushed or iterated."),
        ("builtin", "E202", "Check the built-in name and argument count in DESIGN-AI.md."),
        ("reserved naam", "E205", "Built-in names (abs/min/max/sort/rd/...) cannot be redefined."),
        ("khaali array", "E203", "Annotate an empty array: a:ai:=[], or push an element so the type is inferred."),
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
        return {"file": self.filename, "line": self.line, "col": self.col,
                "code": self.code, "message": self.message, "hint": self.hint,
                "expected": self.expected, "got": self.got}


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
            if not stripped or stripped.startswith("#"):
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
                break
            # Canonical ASCII sigils (primary syntax; Unicode = alias only).
            # $ function, @ for-range, ~ while, ^ return, !! break,
            # ~~ continue, ^^ exit.  ASCII glyphs are single BPE tokens in
            # mainstream LLM tokenizers; exotic Unicode glyphs often split
            # into several tokens (see DESIGN-AI.md research notes).
            two_sigil = line[i:i + 2]
            if two_sigil in ("!!", "~~", "^^"):
                kind = {"!!": "ROKO", "~~": "JAARI", "^^": "EXIT"}[two_sigil]
                self.tokens.append(Token(kind, two_sigil, lineno, col))
                i += 2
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
                text = line[i:j].replace("_", "")
                value = float(text) if seen_dot else int(text)
                self.tokens.append(Token("NUMBER", value, lineno, col))
                i = j
                continue
            if c in "\"'":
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
                       "+=", "-=", "*=", "/=", "%=", ":=", ">>", "<<", "++", "--"):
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
    base: object = None        # Name node
    index: object = None
    value: object = None
    op: str = "="

@dataclass
class PushStmt(Node):
    base: object = None        # Name node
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
        if tok.kind == "NAME" and self.peek().kind == "[":
            # a[i] := v / a[i] += v / a[i]++  (only if an assign op follows ']')
            save = self.pos
            self.advance(); self.advance()
            try:
                idx = self.parse_expr()
                if self.cur.kind == "]" and self.peek().kind in (
                        "=", "+=", "-=", "*=", "/=", "%=", "++", "--"):
                    self.advance()
                    op = self.advance().kind
                    if op in ("++", "--"):
                        value = Literal(value=1, type_name="int", line=tok.line, col=tok.col)
                        op = "+=" if op == "++" else "-="
                    else:
                        value = self.parse_expr()
                    self.end_of_statement()
                    return IndexAssign(base=Name(id=tok.value, line=tok.line, col=tok.col),
                                       index=idx, value=value, op=op,
                                       line=tok.line, col=tok.col)
            except KshanaError:
                pass
            self.pos = save
        if tok.kind == "NAME":
            nxt = self.peek()
            if nxt.kind in ("=", "+=", "-=", "*=", "/=", "%=") or (
                    nxt.kind == ":" and self.peek(2).kind == "NAME"
                    and (self.peek(2).value in TYPE_NAMES
                         or self.peek(2).value in TYPE_ALIASES)):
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
            type_tok = self.expect("NAME", "type ka naam (int/float/string/bool)")
            annotation = TYPE_ALIASES.get(type_tok.value, type_tok.value)
            if (annotation not in TYPE_NAMES and annotation not in ARRAY_TYPES) or annotation == "void":
                self.error(f"unknown type {type_tok.value!r}; i/f/s/b/ai/af/as/ab use karo", type_tok)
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
        self.expect("(", "function naam ke baad '('")
        params = []
        if self.cur.kind != ")":
            while True:
                p = self.expect("NAME", "parameter ka naam")
                ann = None
                if self.match(":"):
                    t = self.expect("NAME", "parameter type")
                    ann = TYPE_ALIASES.get(t.value, t.value)
                    if (ann not in TYPE_NAMES and ann not in ARRAY_TYPES) or ann == "void":
                        self.error(f"unknown type {t.value!r}", t)
                params.append((p.value, ann))
                if not self.match(","):
                    break
        self.expect(")", "parameters ke baad ')'")
        return_ann = None
        if self.cur.kind in ("->", "ARROW"):
            self.advance()
            t = self.expect("NAME", "return type")
            return_ann = TYPE_ALIASES.get(t.value, t.value)
            if return_ann not in TYPE_NAMES and return_ann not in ARRAY_TYPES:
                self.error(f"unknown return type {t.value!r}", t)
        if (return_ann is None and self.cur.kind == ":"
                and self.peek().kind == "NAME"
                and (self.peek().value in TYPE_NAMES or self.peek().value in TYPE_ALIASES)
                and self.peek(2).kind == "{"):
            self.advance()  # canonical $name(args):i{...}
            return_ann = TYPE_ALIASES.get(self.advance().value, self.tokens[self.pos-1].value)
        if self.cur.kind != "{":
            self.expect(":", "$/kaam definition ke baad '{' ya ':'")
        body = self.parse_block()
        return FuncDef(name=name, params=params, return_annotation=return_ann,
                       body=body, line=tok.line, col=tok.col)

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

    def parse_unary(self):
        tok = self.cur
        if tok.kind in ("-", "NAHI", "!"):
            self.advance()
            return UnaryOp(op="-" if tok.kind == "-" else "!",
                           operand=self.parse_unary(), line=tok.line, col=tok.col)
        return self.parse_atom()

    def parse_atom(self):
        tok = self.cur
        if tok.kind == "NUMBER":
            self.advance()
            return Literal(value=tok.value,
                           type_name="float" if isinstance(tok.value, float) else "int",
                           line=tok.line, col=tok.col)
        if tok.kind == "STRING":
            self.advance()
            return Literal(value=tok.value, type_name="string", line=tok.line, col=tok.col)
        if tok.kind in ("SACH", "JHOOTH"):
            self.advance()
            return Literal(value=(tok.kind == "SACH"), type_name="bool",
                           line=tok.line, col=tok.col)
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
        if tok.kind == "NAME":
            self.advance()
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
        """Index a[i] and slice a[lo:hi] / s[lo:hi] chains."""
        while self.cur.kind == "[":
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
        return expr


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
    return old  # conflict is reported in the checking pass


class Analyzer:
    def __init__(self, program: Program, filename="<kshana>"):
        self.program, self.filename = program, filename
        self.functions: dict[str, FuncDef] = {}
        self.global_types: dict[str, str] = {}
        self.local_types: dict[int, dict[str, str]] = {}   # id(FuncDef) -> vars
        self.main_types: dict[str, str] = {}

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
            if isinstance(stmt, FuncDef):
                if stmt.name in BUILTINS:
                    self.error(f"'{stmt.name}' reserved naam hai (built-in function)", stmt)
                if stmt.name in self.functions:
                    self.error(f"function '{stmt.name}' do baar define hua hai", stmt)
                self.functions[stmt.name] = stmt
                stmt.param_types = [ann or "unknown" for _, ann in stmt.params]
                stmt.return_type = stmt.return_annotation or "unknown"
                names = [p for p, _ in stmt.params]
                if len(set(names)) != len(names):
                    self.error(f"function '{stmt.name}' mein duplicate parameter hai", stmt)
        for stmt in self.program.body:
            if isinstance(stmt, FuncDef):
                scope = {p: (ann or "unknown") for p, ann in stmt.params}
                self._collect_vars(stmt.body, scope)
                self.local_types[id(stmt)] = scope
            else:
                self._collect_vars([stmt], self.main_types)
        # Top-level variables are also visible (read-only) inside functions.
        self.global_types = dict(self.main_types)

    def _collect_vars(self, body, scope):
        for stmt in body:
            if isinstance(stmt, Assign):
                if stmt.name in scope and stmt.annotation:
                    pass
                scope[stmt.name] = unify(scope.get(stmt.name, "unknown"),
                                         stmt.annotation or "unknown")
            elif isinstance(stmt, ForRange):
                scope.setdefault(stmt.var, "int")
                self._collect_vars(stmt.body, scope)
            elif isinstance(stmt, ForEach):
                scope.setdefault(stmt.var, "unknown")
                self._collect_vars(stmt.body, scope)
            elif isinstance(stmt, If):
                self._collect_vars(stmt.then_body, scope)
                self._collect_vars(stmt.else_body, scope)
            elif isinstance(stmt, While):
                self._collect_vars(stmt.body, scope)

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
                changed |= self._infer_body(stmt.body, scope, stmt, upd)
            else:
                changed |= self._infer_body([stmt], self.main_types, None, upd)
        self.global_types = {k: unify(self.global_types.get(k, "unknown"), v)
                             for k, v in self.main_types.items()}
        return changed

    def _infer_body(self, body, scope, fn, upd) -> bool:
        changed = False
        for stmt in body:
            if isinstance(stmt, Assign):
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
                changed |= self._infer_body(stmt.body, scope, fn, upd)
            elif isinstance(stmt, ForEach):
                it = self.type_of(stmt.iterable, scope)
                elem = ELEM_TYPE.get(it, "string" if it == "string" else "unknown")
                upd(scope, stmt.var, elem)
                changed |= self._infer_body(stmt.body, scope, fn, upd)
            elif isinstance(stmt, PushStmt):
                et = self.type_of(stmt.value, scope)
                if et in ("int", "float", "string", "bool"):
                    upd(scope, stmt.base.id, "a" + TYPE_CODE[et])
            elif isinstance(stmt, IndexAssign):
                pass  # element type comes from the array itself
            elif isinstance(stmt, If):
                changed |= self._infer_body(stmt.then_body, scope, fn, upd)
                changed |= self._infer_body(stmt.else_body, scope, fn, upd)
            elif isinstance(stmt, While):
                changed |= self._infer_body(stmt.body, scope, fn, upd)
            # Call sites anywhere can pin down parameter types.
            for call in self._calls_in(stmt):
                target = self.functions.get(call.func)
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
        if op in ("&&", "||", "==", "!=", "<", "<=", ">", ">="):
            return "bool"
        if lt in ARRAY_TYPES or rt in ARRAY_TYPES:
            if op == "+" and lt in ARRAY_TYPES and rt in ARRAY_TYPES:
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
            return self.global_types.get(expr.id, "unknown")
        if isinstance(expr, UnaryOp):
            return "bool" if expr.op == "!" else self.type_of(expr.operand, scope)
        if isinstance(expr, BinOp):
            return self._binop_type(expr.op, self.type_of(expr.left, scope),
                                    self.type_of(expr.right, scope))
        if isinstance(expr, Call):
            if expr.func in BUILTINS:
                return self._builtin_type(expr, scope)
            fn = self.functions.get(expr.func)
            return fn.return_type if fn else "unknown"
        if isinstance(expr, ArrayLit):
            if not expr.elements:
                return "unknown"
            elem = "unknown"
            for e in expr.elements:
                elem = unify(elem, self.type_of(e, scope))
            if elem in ("int", "float", "string", "bool"):
                return "a" + TYPE_CODE[elem]
            return "unknown"
        if isinstance(expr, Index):
            bt = self.type_of(expr.base, scope)
            if bt in ARRAY_TYPES:
                return ELEM_TYPE[bt]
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
        if name in ("sqrt", "pow", "floor", "ceil", "rdf"):
            return "float"
        if name in ("sort", "rev", "push"):
            return "void"
        if name == "sum":
            return "float" if arg_t and arg_t[0] == "af" else "int"
        if name == "pop":
            return ELEM_TYPE.get(arg_t[0], "unknown") if arg_t else "unknown"
        if name == "sp":
            return "as"
        if name in ("jn", "rd", "ts"):
            return "string"
        if name in ("rdi", "ti", "len"):
            return "int"
        if name == "tf":
            return "float"
        if name == "eof":
            return "bool"
        return "unknown"

    # checking --------------------------------------------------------------
    def check(self):
        for stmt in self.program.body:
            if isinstance(stmt, FuncDef):
                self._check_body(stmt.body, self.local_types[id(stmt)], stmt, loop_depth=0)
            else:
                self._check_body([stmt], self.main_types, None, loop_depth=0)

    def _compatible(self, target, source):
        return target == source or (target == "float" and source == "int") \
            or (target == "int" and source == "bool") or (target == "bool" and source == "int")

    def _check_body(self, body, scope, fn, loop_depth):
        for stmt in body:
            if isinstance(stmt, Assign):
                if stmt.name in BUILTINS:
                    self.error(f"'{stmt.name}' reserved naam hai (built-in function)", stmt)
                t = self.type_of(stmt.value, scope)
                self._check_expr(stmt.value, scope)
                if isinstance(stmt.value, ArrayLit) and not stmt.value.elements \
                        and not stmt.annotation \
                        and scope.get(stmt.name, "unknown") not in ARRAY_TYPES:
                    self.error("khaali array ka type samajh nahi aaya", stmt)
                target = scope.get(stmt.name, "int")
                if stmt.op == "%=" and (target == "float" or t == "float"):
                    self.error("'%' sirf int par chalta hai", stmt)
                if t == "unknown" and isinstance(stmt.value, ArrayLit) \
                        and target in ARRAY_TYPES:
                    pass
                elif not self._compatible(target, t):
                    self.error(f"'{stmt.name}' {target} hai, usme {t} nahi daal sakte", stmt)
            elif isinstance(stmt, Print):
                for v in stmt.values:
                    self._check_expr(v, scope)
                    if self.type_of(v, scope) == "void":
                        self.error("void function ka result bolo nahi kar sakte", v)
            elif isinstance(stmt, If):
                self._check_cond(stmt.cond, scope)
                self._check_body(stmt.then_body, scope, fn, loop_depth)
                self._check_body(stmt.else_body, scope, fn, loop_depth)
            elif isinstance(stmt, While):
                self._check_cond(stmt.cond, scope)
                self._check_body(stmt.body, scope, fn, loop_depth + 1)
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
                if it not in ARRAY_TYPES and it != "string":
                    self.error(f"@x:... for-each sirf array/string par chalta hai, {it} array nahi hai", stmt)
                self._check_body(stmt.body, scope, fn, loop_depth + 1)
            elif isinstance(stmt, PushStmt):
                self._check_expr(stmt.base, scope)
                self._check_expr(stmt.value, scope)
                bt = scope.get(stmt.base.id, self.global_types.get(stmt.base.id, "unknown"))
                if bt not in ARRAY_TYPES:
                    self.error(f"'{stmt.base.id}' array nahi hai, usme << push nahi ho sakta", stmt)
                et = self.type_of(stmt.value, scope)
                if not self._compatible(ELEM_TYPE[bt], et):
                    self.error(f"array {bt} mein {et} nahi daal sakte", stmt)
            elif isinstance(stmt, IndexAssign):
                self._check_expr(stmt.base, scope)
                self._check_expr(stmt.index, scope)
                self._check_expr(stmt.value, scope)
                bt = scope.get(stmt.base.id, self.global_types.get(stmt.base.id, "unknown"))
                if bt not in ARRAY_TYPES:
                    self.error(f"'{stmt.base.id}' array nahi hai, index assignment nahi ho sakta", stmt)
                if self.type_of(stmt.index, scope) not in ("int", "bool"):
                    self.error("index sirf int hota hai", stmt.index)
                et = self.type_of(stmt.value, scope)
                if stmt.op == "%=" and ELEM_TYPE[bt] == "float":
                    self.error("'%' sirf int par chalta hai", stmt)
                if not self._compatible(ELEM_TYPE[bt], et):
                    self.error(f"array {bt} ke element mein {et} nahi daal sakte", stmt)
            elif isinstance(stmt, Return):
                if fn is None:
                    self.error("'wapas' sirf kaam (function) ke andar hota hai", stmt)
                if stmt.value is not None:
                    self._check_expr(stmt.value, scope)
                    t = self.type_of(stmt.value, scope)
                    if fn.return_type == "void":
                        self.error(f"function '{fn.name}' void hai, value wapas nahi kar sakta", stmt)
                    if not self._compatible(fn.return_type, t):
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
        for a in expr.args:
            self._check_expr(a, scope)
        arg_t = [self.type_of(a, scope) for a in expr.args]
        def need(cond, msg):
            if not cond:
                self.error(f"builtin '{name}': {msg}", expr)
        if name in ("abs", "sqrt", "floor", "ceil"):
            need(arg_t[0] in ("int", "float"), "number chahiye")
        elif name in ("min", "max", "pow"):
            need(all(t in ("int", "float") for t in arg_t), "numbers chahiye")
        elif name in ("sort", "rev", "pop"):
            need(arg_t[0] in ARRAY_TYPES, "array chahiye")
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
            need(arg_t[0] in ARRAY_TYPES or arg_t[0] == "string",
                 "array/string chahiye")
        elif name == "push":
            need(arg_t[0] in ARRAY_TYPES, "pehla argument array chahiye")
            need(isinstance(expr.args[0], Name), "push sirf variable par chalta hai")
            if arg_t[0] in ARRAY_TYPES:
                need(self._compatible(ELEM_TYPE[arg_t[0]], arg_t[1]),
                     f"array {arg_t[0]} mein {arg_t[1]} nahi daal sakte")
        elif name in ("ti", "tf"):
            need(arg_t[0] in ("int", "float", "bool", "string"),
                 "number/string chahiye")
        elif name == "ts":
            need(arg_t[0] != "void", "void ko string nahi bana sakte")

    def _check_cond(self, cond, scope):
        self._check_expr(cond, scope)
        if self.type_of(cond, scope) in ("string",) + tuple(ARRAY_TYPES):
            self.error("condition string/array nahi ho sakti (sach/jhooth chahiye)", cond)

    def _check_expr(self, expr, scope):
        if isinstance(expr, Name):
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
                if et in ARRAY_TYPES or et == "void":
                    self.error("array ke andar array/void abhi nahi hai", e)
                merged = unify(elem, et)
                if elem != "unknown" and et != "unknown" and merged == elem \
                        and not self._compatible(elem, et) and not self._compatible(et, elem):
                    self.error(f"array mein {elem} aur {et} mix nahi ho sakte", e)
                elem = merged
        elif isinstance(expr, Index):
            self._check_expr(expr.base, scope)
            self._check_expr(expr.index, scope)
            bt = self.type_of(expr.base, scope)
            if bt not in ARRAY_TYPES and bt != "string":
                self.error(f"{bt} array nahi hai, index nahi ho sakta", expr)
            if self.type_of(expr.index, scope) not in ("int", "bool"):
                self.error("index sirf int hota hai", expr.index)
        elif isinstance(expr, Slice):
            self._check_expr(expr.base, scope)
            bt = self.type_of(expr.base, scope)
            if bt not in ARRAY_TYPES and bt != "string":
                self.error(f"{bt} array nahi hai, slice nahi ho sakta", expr)
            for bound in (expr.lo, expr.hi):
                if bound is not None:
                    self._check_expr(bound, scope)
                    if self.type_of(bound, scope) not in ("int", "bool"):
                        self.error("slice bound index sirf int hota hai", bound)
        elif isinstance(expr, Length):
            self._check_expr(expr.operand, scope)
            bt = self.type_of(expr.operand, scope)
            if bt not in ARRAY_TYPES and bt != "string":
                self.error(f"|...| length sirf array/string ki hoti hai, {bt} array nahi hai", expr)
        elif isinstance(expr, Call):
            if expr.func in BUILTINS:
                self._check_builtin(expr, scope)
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
                if not self._compatible(ptype, t):
                    self.error(f"function '{expr.func}' ka argument {ptype} hai, {t} diya", arg)
        elif isinstance(expr, BinOp):
            self._check_expr(expr.left, scope)
            self._check_expr(expr.right, scope)
            lt, rt = self.type_of(expr.left, scope), self.type_of(expr.right, scope)
            if expr.op == "%" and (lt == "float" or rt == "float"):
                self.error("'%' sirf int par chalta hai", expr)
            if (lt in ARRAY_TYPES or rt in ARRAY_TYPES):
                if expr.op == "+" and lt in ARRAY_TYPES and rt in ARRAY_TYPES \
                        and unify(lt, rt) not in (lt, rt):
                    self.error(f"{lt} aur {rt} array nahi jod sakte", expr)
                elif expr.op not in ("+", "==", "!="):
                    self.error(f"array par '{expr.op}' nahi chalta (sirf +, ==, !=)", expr)
                elif expr.op == "+" and not (lt in ARRAY_TYPES and rt in ARRAY_TYPES):
                    self.error("array ke saath sirf array jod sakte ho; ek element ke liye a<<v", expr)
            if (lt == "string" or rt == "string") and expr.op not in (
                    "+", "==", "!=", "<", "<=", ">", ">="):
                self.error(f"string par '{expr.op}' nahi chalta", expr)
            if expr.op == "+" and (lt == "string") != (rt == "string"):
                self.error("string ke saath sirf string jod sakte ho", expr)
            if expr.op in ("<", "<=", ">", ">=") and (lt == "string") != (rt == "string"):
                self.error("string ki tulna sirf string se hoti hai", expr)
        elif isinstance(expr, UnaryOp):
            self._check_expr(expr.operand, scope)
            if expr.op == "-" and self.type_of(expr.operand, scope) == "string":
                self.error("string par '-' nahi chalta", expr)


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
    def __init__(self, program: Program, analyzer: Analyzer):
        self.program, self.an = program, analyzer
        self.lines: list[str] = []
        self.scope: dict[str, str] = {}
        self.in_function = False
        self.temp_id = 0

    def emit(self, text="", indent=0):
        self.lines.append("    " * indent + text)


    def _emit_runtime(self):
        """C runtime: arrays (reference semantics), bounds-checked index
        with JSON error on stderr, string ops, stdin input, conversions."""
        e = self.emit
        e("static void kshana_oob(long long idx, long long len, int line) {")
        e('fprintf(stderr, "{\\"ok\\":false,\\"error\\":{\\"code\\":\\"R101\\",'
          '\\"message\\":\\"index %lld out of bounds (length %lld)\\",\\"line\\":%d}}\\n",'
          " idx, len, line);", 1)
        e("exit(1);", 1)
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
            e(f"{arr} *a = ({arr} *)malloc(sizeof({arr}));", 1)
            e("a->len = 0; a->cap = 0; a->data = NULL; return a;", 1)
            e("}")
            e(f"static {arr} *kshana_push_{code}({arr} *a, {ct} v) {{")
            e(f"if (!a) a = kshana_arr_{code}_new();", 1)
            e("if (a->len == a->cap) { a->cap = a->cap ? a->cap * 2 : 8;", 1)
            e(f"a->data = ({ct} *)realloc(a->data, sizeof({ct}) * (size_t)a->cap); }}", 2)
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
        e("char *r = (char *)malloc(2); r[0] = s[j]; r[1] = 0; return r;", 1)
        e("}")
        e("static const char *kshana_str_slice(const char *s, long long lo, int has_lo,"
          " long long hi, int has_hi) {")
        e("long long len = (long long)strlen(s); long long x, y;", 1)
        e("kshana_slice_bounds(len, lo, has_lo, hi, has_hi, &x, &y);", 1)
        e("char *r = (char *)malloc((size_t)(y - x) + 1);", 1)
        e("memcpy(r, s + x, (size_t)(y - x)); r[y - x] = 0; return r;", 1)
        e("}")
        e("static kshana_arr_s *kshana_split(const char *s, const char *sep) {")
        e("kshana_arr_s *r = kshana_arr_s_new();", 1)
        e("size_t sl = strlen(sep);", 1)
        e("if (sl == 0) { kshana_push_s(r, s); return r; }", 1)
        e("const char *p = s;", 1)
        e("for (;;) { const char *q = strstr(p, sep);", 1)
        e("if (!q) { kshana_push_s(r, p); break; }", 2)
        e("char *part = (char *)malloc((size_t)(q - p) + 1);", 2)
        e("memcpy(part, p, (size_t)(q - p)); part[q - p] = 0;", 2)
        e("kshana_push_s(r, part); p = q + sl; }", 2)
        e("return r;", 1)
        e("}")
        e("static const char *kshana_join(kshana_arr_s *a, const char *sep) {")
        e("size_t total = 1; long long n = a ? a->len : 0;", 1)
        e("for (long long k = 0; k < n; k++) total += strlen(a->data[k]) + strlen(sep);", 1)
        e("char *r = (char *)malloc(total); r[0] = 0;", 1)
        e("for (long long k = 0; k < n; k++) { if (k) strcat(r, sep); strcat(r, a->data[k]); }", 1)
        e("return r;", 1)
        e("}")
        # conversions + min/max
        e("static const char *kshana_i2s(long long v) { char *r = (char *)malloc(32);"
          " snprintf(r, 32, \"%lld\", v); return r; }")
        e("static const char *kshana_f2s(double v) { char *r = (char *)malloc(40);"
          " snprintf(r, 40, \"%.15g\", v); return r; }")
        e("static long long kshana_min_i(long long a, long long b) { return a < b ? a : b; }")
        e("static long long kshana_max_i(long long a, long long b) { return a > b ? a : b; }")
        e("static double kshana_min_f(double a, double b) { return a < b ? a : b; }")
        e("static double kshana_max_f(double a, double b) { return a > b ? a : b; }")
        # stdin input: whole stdin buffered on first read
        e("static char *kshana_in_buf = NULL; static size_t kshana_in_pos = 0;"
          " static size_t kshana_in_len = 0;")
        e("static void kshana_in_load(void) {")
        e("if (kshana_in_buf) return;", 1)
        e("size_t cap = 65536; kshana_in_buf = (char *)malloc(cap);", 1)
        e("size_t got;", 1)
        e("while ((got = fread(kshana_in_buf + kshana_in_len, 1,"
          " cap - kshana_in_len, stdin)) > 0) {", 1)
        e("kshana_in_len += got;", 2)
        e("if (kshana_in_len == cap) { cap *= 2;"
          " kshana_in_buf = (char *)realloc(kshana_in_buf, cap); } }", 2)
        e("}")
        e("static int kshana_eof(void) {")
        e("kshana_in_load();", 1)
        e("size_t p = kshana_in_pos;", 1)
        e("while (p < kshana_in_len && (kshana_in_buf[p] == ' ' ||"
          " kshana_in_buf[p] == '\\t' || kshana_in_buf[p] == '\\n' ||"
          " kshana_in_buf[p] == '\\r')) p++;", 1)
        e("return p >= kshana_in_len;", 1)
        e("}")
        e("static const char *kshana_rd(void) {")
        e("kshana_in_load();", 1)
        e("if (kshana_in_pos >= kshana_in_len) return \"\";", 1)
        e("size_t start = kshana_in_pos;", 1)
        e("while (kshana_in_pos < kshana_in_len &&"
          " kshana_in_buf[kshana_in_pos] != '\\n') kshana_in_pos++;", 1)
        e("size_t end = kshana_in_pos;", 1)
        e("if (kshana_in_pos < kshana_in_len) kshana_in_pos++;", 1)
        e("if (end > start && kshana_in_buf[end - 1] == '\\r') end--;", 1)
        e("char *r = (char *)malloc(end - start + 1);", 1)
        e("memcpy(r, kshana_in_buf + start, end - start); r[end - start] = 0;", 1)
        e("return r;", 1)
        e("}")
        e("static long long kshana_rdi(void) {")
        e("kshana_in_load();", 1)
        e("while (kshana_in_pos < kshana_in_len &&"
          " (kshana_in_buf[kshana_in_pos] == ' ' || kshana_in_buf[kshana_in_pos] == '\\t'"
          " || kshana_in_buf[kshana_in_pos] == '\\n'"
          " || kshana_in_buf[kshana_in_pos] == '\\r')) kshana_in_pos++;", 1)
        e("if (kshana_in_pos >= kshana_in_len) return 0;", 1)
        e("char *endp; long long v = strtoll(kshana_in_buf + kshana_in_pos, &endp, 10);", 1)
        e("kshana_in_pos = (size_t)(endp - kshana_in_buf); return v;", 1)
        e("}")
        e("static double kshana_rdf(void) {")
        e("kshana_in_load();", 1)
        e("while (kshana_in_pos < kshana_in_len &&"
          " (kshana_in_buf[kshana_in_pos] == ' ' || kshana_in_buf[kshana_in_pos] == '\\t'"
          " || kshana_in_buf[kshana_in_pos] == '\\n'"
          " || kshana_in_buf[kshana_in_pos] == '\\r')) kshana_in_pos++;", 1)
        e("if (kshana_in_pos >= kshana_in_len) return 0.0;", 1)
        e("char *endp; double v = strtod(kshana_in_buf + kshana_in_pos, &endp);", 1)
        e("kshana_in_pos = (size_t)(endp - kshana_in_buf); return v;", 1)
        e("}")
        e()

    def generate(self) -> str:
        self.emit("/* Generated by Kshana compiler v" + VERSION + " - do not edit */")
        self.emit("#include <stdio.h>")
        self.emit("#include <stdlib.h>")
        self.emit("#include <string.h>")
        self.emit("#include <math.h>")
        self.emit("#include <stdarg.h>")
        self.emit()
        self.emit("static const char *kshana_concat(const char *a, const char *b) {")
        self.emit("size_t la = strlen(a), lb = strlen(b);", 1)
        self.emit("char *r = (char *)malloc(la + lb + 1);", 1)
        self.emit('if (!r) { fprintf(stderr, "memory khatam\\n"); exit(1); }', 1)
        self.emit("memcpy(r, a, la); memcpy(r + la, b, lb + 1);", 1)
        self.emit("return r;", 1)
        self.emit("}")
        self.emit()
        self._emit_runtime()
        # Globals (top-level variables)
        for name, t in self.an.global_types.items():
            self.emit(f"static {C_TYPES[t]} kshana_{name} = {C_DEFAULTS[t]};")
        if self.an.global_types:
            self.emit()
        # Prototypes (enables recursion / mutual recursion)
        for fn in self.an.functions.values():
            params = ", ".join(f"{C_TYPES[t]} kshana_{p}"
                               for (p, _), t in zip(fn.params, fn.param_types)) or "void"
            self.emit(f"static {C_TYPES[fn.return_type]} kshana_{fn.name}({params});")
        if self.an.functions:
            self.emit()
        for stmt in self.program.body:
            if isinstance(stmt, FuncDef):
                self.gen_function(stmt)
        self.gen_main()
        return "\n".join(self.lines) + "\n"

    def gen_function(self, fn: FuncDef):
        self.scope = self.an.local_types[id(fn)]
        self.in_function = True
        params = ", ".join(f"{C_TYPES[t]} kshana_{p}"
                           for (p, _), t in zip(fn.params, fn.param_types)) or "void"
        self.emit(f"static {C_TYPES[fn.return_type]} kshana_{fn.name}({params}) {{")
        param_names = {p for p, _ in fn.params}
        for name, t in self.scope.items():
            if name not in param_names:
                self.emit(f"{C_TYPES[t]} kshana_{name} = {C_DEFAULTS[t]};", 1)
        for stmt in fn.body:
            self.gen_stmt(stmt, 1)
        if fn.return_type != "void":
            self.emit(f"return {C_DEFAULTS[fn.return_type]};", 1)
        self.emit("}")
        self.emit()
        self.in_function = False

    def gen_main(self):
        self.scope = self.an.main_types
        self.in_function = False
        self.emit("int main(void) {")
        # Top-level variables are C globals, already declared above.
        for stmt in self.program.body:
            if not isinstance(stmt, FuncDef):
                self.gen_stmt(stmt, 1)
        self.emit("return 0;", 1)
        self.emit("}")

    def gen_body(self, body, indent):
        if not body:
            self.emit(";", indent)
        for stmt in body:
            self.gen_stmt(stmt, indent)

    def gen_stmt(self, stmt, indent):
        if isinstance(stmt, Assign):
            value = self.gen_expr(stmt.value)
            if stmt.op == "=":
                self.emit(f"kshana_{stmt.name} = {value};", indent)
            elif stmt.op == "+=" and self.scope.get(stmt.name) == "string":
                self.emit(f"kshana_{stmt.name} = kshana_concat(kshana_{stmt.name}, {value});", indent)
            else:
                self.emit(f"kshana_{stmt.name} {stmt.op} {value};", indent)
        elif isinstance(stmt, Print):
            if not stmt.values:
                self.emit('printf("\\n");', indent)
                return
            for idx, v in enumerate(stmt.values):
                if idx:
                    self.emit('printf(" ");', indent)
                t = self.an.type_of(v, self.scope)
                code = self.gen_expr(v)
                if t in ARRAY_TYPES:
                    self.emit(f"kshana_print_{TYPE_CODE[t][-1]}({code});", indent)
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
            self.gen_body(stmt.body, indent + 1)
            self.emit("}", indent)
        elif isinstance(stmt, ForRange):
            # Bounds/step evaluated exactly once (agent programs may call
            # functions there); negative step loops downward.
            self.temp_id += 1
            e_, s_ = f"kshana_re{self.temp_id}", f"kshana_rs{self.temp_id}"
            var = f"kshana_{stmt.var}"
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
            self.gen_body(stmt.body, indent + 1)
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
                self.emit(f"kshana_{stmt.var} = kshana_str_at({src}, {k}, {stmt.line});",
                          indent + 1)
            else:
                ct = C_TYPES[it]
                self.emit(f"{ct}{src} = {code};", indent)
                self.emit(f"long long {n} = {src} ? {src}->len : 0;", indent)
                self.emit(f"for (long long {k} = 0; {k} < {n}; {k}++) {{", indent)
                self.emit(f"kshana_{stmt.var} = {src}->data[{k}];", indent + 1)
            self.gen_body(stmt.body, indent + 1)
            self.emit("}", indent)
        elif isinstance(stmt, PushStmt):
            bt = self.scope.get(stmt.base.id,
                                self.an.global_types.get(stmt.base.id, "ai"))
            code = TYPE_CODE[bt][-1]
            self.emit(f"kshana_{stmt.base.id} = kshana_push_{code}"
                      f"(kshana_{stmt.base.id}, {self.gen_expr(stmt.value)});", indent)
        elif isinstance(stmt, IndexAssign):
            bt = self.scope.get(stmt.base.id,
                                self.an.global_types.get(stmt.base.id, "ai"))
            code = TYPE_CODE[bt][-1]
            idx = self.gen_expr(stmt.index)
            if stmt.op == "=":
                self.emit(f"kshana_set_{code}(kshana_{stmt.base.id}, {idx}, "
                          f"{self.gen_expr(stmt.value)}, {stmt.line});", indent)
            elif stmt.op == "+=" and ELEM_TYPE[bt] == "string":
                self.emit(f"kshana_set_{code}(kshana_{stmt.base.id}, {idx}, "
                          f"kshana_concat(kshana_get_{code}(kshana_{stmt.base.id}, {idx}, {stmt.line}), "
                          f"{self.gen_expr(stmt.value)}), {stmt.line});", indent)
            else:
                self.emit(f"kshana_set_{code}(kshana_{stmt.base.id}, {idx}, "
                          f"kshana_get_{code}(kshana_{stmt.base.id}, {idx}, {stmt.line}) "
                          f"{stmt.op[0]} ({self.gen_expr(stmt.value)}), {stmt.line});", indent)
        elif isinstance(stmt, Return):
            if stmt.value is None:
                self.emit("return;", indent)
            else:
                self.emit(f"return {self.gen_expr(stmt.value)};", indent)
        elif isinstance(stmt, Break):
            self.emit("break;", indent)
        elif isinstance(stmt, Continue):
            self.emit("continue;", indent)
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
            return f"kshana_{expr.id}"
        if isinstance(expr, UnaryOp):
            return f"({expr.op}{self.gen_expr(expr.operand)})"
        if isinstance(expr, Call):
            if expr.func in BUILTINS:
                return self.gen_builtin(expr)
            args = ", ".join(self.gen_expr(a) for a in expr.args)
            return f"kshana_{expr.func}({args})"
        if isinstance(expr, ArrayLit):
            t = self.an.type_of(expr, self.scope)
            if t not in ARRAY_TYPES:
                t = "ai"
            code = TYPE_CODE[t][-1]
            if not expr.elements:
                return f"kshana_arr_{code}_new()"
            elems = ", ".join(self.gen_expr(e) for e in expr.elements)
            return f"kshana_arr_{code}_of({len(expr.elements)}, {elems})"
        if isinstance(expr, Index):
            bt = self.an.type_of(expr.base, self.scope)
            base, idx = self.gen_expr(expr.base), self.gen_expr(expr.index)
            if bt == "string":
                return f"kshana_str_at({base}, {idx}, {expr.line})"
            return f"kshana_get_{TYPE_CODE[bt][-1]}({base}, {idx}, {expr.line})"
        if isinstance(expr, Slice):
            bt = self.an.type_of(expr.base, self.scope)
            base = self.gen_expr(expr.base)
            lo = self.gen_expr(expr.lo) if expr.lo is not None else "0"
            hi = self.gen_expr(expr.hi) if expr.hi is not None else "0"
            has_lo = "1" if expr.lo is not None else "0"
            has_hi = "1" if expr.hi is not None else "0"
            if bt == "string":
                return f"kshana_str_slice({base}, {lo}, {has_lo}, {hi}, {has_hi})"
            return (f"kshana_slice_{TYPE_CODE[bt][-1]}"
                    f"({base}, {lo}, {has_lo}, {hi}, {has_hi})")
        if isinstance(expr, Length):
            bt = self.an.type_of(expr.operand, self.scope)
            code = self.gen_expr(expr.operand)
            if bt == "string":
                return f"((long long)strlen({code}))"
            return f"({code} ? {code}->len : 0)"
        if isinstance(expr, BinOp):
            lt = self.an.type_of(expr.left, self.scope)
            left, right = self.gen_expr(expr.left), self.gen_expr(expr.right)
            if expr.op == "+" and lt == "string":
                return f"kshana_concat({left}, {right})"
            if expr.op == "+" and lt in ARRAY_TYPES:
                return f"kshana_cat_{TYPE_CODE[lt][-1]}({left}, {right})"
            if expr.op in ("==", "!=") and lt in ARRAY_TYPES:
                eq = f"kshana_eq_{TYPE_CODE[lt][-1]}({left}, {right})"
                return f"({eq})" if expr.op == "==" else f"(!{eq})"
            if expr.op in ("==", "!=", "<", "<=", ">", ">=") and lt == "string":
                return f"(strcmp({left}, {right}) {expr.op} 0)"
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
            return f"kshana_{name}_{TYPE_CODE[arg_t[0]][-1]}({args[0]})"
        if name == "sum":
            return f"kshana_sum_{TYPE_CODE[arg_t[0]][-1]}({args[0]})"
        if name == "pop":
            return f"kshana_pop_{TYPE_CODE[arg_t[0]][-1]}({args[0]}, {expr.line})"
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
        if name == "push":
            # Only valid as a statement; ExprStmt emits it with ';' and the
            # assignment back to the variable happens here via the Name.
            var = expr.args[0].id
            return (f"(kshana_{var} = kshana_push_{TYPE_CODE[arg_t[0]][-1]}"
                    f"(kshana_{var}, {args[1]}))")
        if name == "ti":
            if arg_t[0] == "string":
                return f"strtoll({args[0]}, NULL, 10)"
            return f"((long long)({args[0]}))"
        if name == "tf":
            if arg_t[0] == "string":
                return f"strtod({args[0]}, NULL)"
            return f"((double)({args[0]}))"
        if name == "ts":
            if arg_t[0] == "string":
                return args[0]
            if arg_t[0] == "float":
                return f"kshana_f2s({args[0]})"
            if arg_t[0] == "bool":
                return f'({args[0]} ? "sach" : "jhooth")'
            if arg_t[0] in ARRAY_TYPES:
                raise AssertionError("s(array) unsupported")
            return f"kshana_i2s({args[0]})"
        raise AssertionError(f"unknown builtin {name}")



# --------------------------------------------------------------------------
# Canonical formatter: any valid KSHANA -> canonical ASCII-sigil form.
# Comments are dropped (they carry no semantics).  Output is idempotent:
# fmt(fmt(x)) == fmt(x), and passes `check --canonical`.
# --------------------------------------------------------------------------
_PREC = {"||": 1, "&&": 2, "==": 3, "!=": 3, "<": 4, "<=": 4, ">": 4,
         ">=": 4, "+": 5, "-": 5, "*": 6, "/": 6, "%": 6}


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
    if isinstance(expr, ArrayLit):
        return "[" + ",".join(_fmt_expr(e) for e in expr.elements) + "]"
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
        return f"{expr.func}({','.join(_fmt_expr(a) for a in expr.args)})"
    if isinstance(expr, UnaryOp):
        inner = _fmt_expr(expr.operand, 7)
        # !(!b) style: parenthesize a unary operand to stay unambiguous
        if isinstance(expr.operand, UnaryOp):
            inner = f"({inner})"
        return f"{expr.op}{inner}"
    if isinstance(expr, BinOp):
        prec = _PREC[expr.op]
        text = (f"{_fmt_expr(expr.left, prec)}{expr.op}"
                f"{_fmt_expr(expr.right, prec + 1)}")
        return f"({text})" if prec < parent_prec else text
    raise AssertionError(f"cannot format {expr!r}")


def _fmt_block(body) -> str:
    return "{" + ";".join(_fmt_stmt(stmt) for stmt in body) + "}"


def _fmt_stmt(stmt) -> str:
    if isinstance(stmt, FuncDef):
        params = ",".join(
            name + (f":{TYPE_CODE[ann]}" if ann else "")
            for name, ann in stmt.params)
        ret = f":{TYPE_CODE[stmt.return_annotation]}" if stmt.return_annotation else ""
        return f"${stmt.name}({params}){ret}{_fmt_block(stmt.body)}"
    if isinstance(stmt, Assign):
        ann = f":{TYPE_CODE[stmt.annotation]}" if stmt.annotation else ""
        op = ":=" if stmt.op == "=" else stmt.op
        return f"{stmt.name}{ann}{op}{_fmt_expr(stmt.value)}"
    if isinstance(stmt, IndexAssign):
        op = ":=" if stmt.op == "=" else stmt.op
        return f"{stmt.base.id}[{_fmt_expr(stmt.index)}]{op}{_fmt_expr(stmt.value)}"
    if isinstance(stmt, PushStmt):
        return f"{stmt.base.id}<<{_fmt_expr(stmt.value)}"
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
    if isinstance(stmt, ExprStmt):
        v = stmt.value
        if isinstance(v, Call) and v.func == "push" and len(v.args) == 2 \
                and isinstance(v.args[0], Name):
            return f"{v.args[0].id}<<{_fmt_expr(v.args[1])}"
        return _fmt_expr(v)
    raise AssertionError(f"cannot format {stmt!r}")


def format_source(source: str, filename: str) -> str:
    """Parse (any alias syntax) and emit canonical form, one top-level
    statement per line.  Semantic check runs too, so fmt never emits a
    program that does not compile."""
    tokens = Lexer(source, filename).tokenize()
    program = Parser(tokens, filename).parse_program()
    analyzer = Analyzer(program, filename)
    analyzer.collect()
    analyzer.infer()
    analyzer.check()
    return "\n".join(_fmt_stmt(stmt) for stmt in program.body) + "\n"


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


def canonical_violations(source: str, filename: str) -> list[KshanaError]:
    """Static verifier: canonical KSHANA is ASCII-sigil only, := assignment,
    { } blocks.  Aliases still compile (backward compat) but fail here."""
    errors: list[KshanaError] = []
    try:
        tokens = Lexer(source, filename).tokenize()
    except KshanaError as exc:
        return [exc]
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
def compile_to_c(source: str, filename: str) -> str:
    tokens = Lexer(source, filename).tokenize()
    program = Parser(tokens, filename).parse_program()
    analyzer = Analyzer(program, filename)
    analyzer.collect()
    analyzer.infer()
    analyzer.check()
    return CodeGen(program, analyzer).generate()


def build(source_path: Path, output: Optional[Path] = None,
          keep_c: bool = False, cc: str = "gcc") -> Path:
    source = source_path.read_text(encoding="utf-8")
    c_code = compile_to_c(source, str(source_path))
    output = output or source_path.with_suffix("")
    if str(output) == str(source_path):
        output = source_path.with_name(source_path.name + ".out")
    if keep_c:
        c_path = output.with_suffix(".c")
        c_path.write_text(c_code, encoding="utf-8")
        tmp = None
    else:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".c", delete=False, encoding="utf-8")
        tmp.write(c_code)
        tmp.close()
        c_path = Path(tmp.name)
    try:
        cmd = [cc, "-O2", "-std=c11", "-Wall", "-Wextra",
               "-Wno-unused-variable", "-Wno-unused-but-set-variable",
               str(c_path), "-o", str(output), "-lm"]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise KshanaError(f"C compiler ({cc}) fail hua:\n{result.stderr.strip()}")
    finally:
        if tmp is not None:
            os.unlink(c_path)
    return output


def _emit_error(exc: KshanaError, json_errors: bool) -> None:
    if json_errors:
        print(json.dumps({"ok": False, "error": exc.to_dict()}, ensure_ascii=False),
              file=sys.stderr)
    else:
        print(str(exc), file=sys.stderr)
        if exc.hint:
            print(f"  hint: {exc.hint}", file=sys.stderr)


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
    sub = parser.add_subparsers(dest="command")

    for name, help_text in [("build", "compile karke native binary banao"),
                            ("run", "compile karke turant chalao"),
                            ("check", "static verifier: syntax/type/canonical check"),
                            ("emit-c", "generated C code dikhao"),
                            ("fmt", "canonical symbol form mein badlo")]:
        p = sub.add_parser(name, help=help_text)
        p.add_argument("file", help=".ksh source file")
        p.add_argument("--json-errors", action="store_true", default=argparse.SUPPRESS,
                       help="errors JSON mein do")
        p.add_argument("--canonical", action="store_true", default=argparse.SUPPRESS,
                       help="canonical form enforce karo")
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
            p.add_argument("--cc", default=os.environ.get("CC", "gcc"),
                           help="C compiler (default: gcc)")
        if name == "fmt":
            p.add_argument("-w", "--write", action="store_true",
                           help="file ko wahi canonical form se overwrite karo")
            p.add_argument("--json", action="store_true",
                           help='structured output: {"ok":true,"formatted":...}')

    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 2
    json_errors = getattr(args, "json_errors", False) or getattr(args, "json", False)
    source_path = Path(args.file)
    if not source_path.is_file():
        _emit_error(KshanaError(f"file nahi mili: {source_path}",
                                filename=str(source_path)), json_errors)
        return 1
    try:
        source = source_path.read_text(encoding="utf-8")
        if getattr(args, "canonical", False):
            violations = canonical_violations(source, str(source_path))
            if violations:
                for exc in violations:
                    _emit_error(exc, json_errors)
                return 1
        if args.command == "check":
            compile_to_c(source, str(source_path))
            if getattr(args, "json", False):
                print(json.dumps({"ok": True, "file": str(source_path)}))
            else:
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
            print(compile_to_c(source, str(source_path)), end="")
        elif args.command == "build":
            out = build(source_path, Path(args.output) if args.output else None,
                        keep_c=args.keep_c, cc=args.cc)
            if getattr(args, "json", False):
                print(json.dumps({"ok": True, "binary": str(out)}))
            else:
                print(f"binary taiyaar: {out}")
        elif args.command == "run":
            with tempfile.TemporaryDirectory(prefix="kshana-") as td:
                binary = build(source_path, Path(td) / "program", cc=args.cc)
                if getattr(args, "json", False):
                    result = subprocess.run([str(binary)], capture_output=True, text=True)
                    print(json.dumps({"ok": result.returncode == 0,
                                      "exit_code": result.returncode,
                                      "stdout": result.stdout,
                                      "stderr": result.stderr}, ensure_ascii=False))
                    return result.returncode
                result = subprocess.run([str(binary)])
                return result.returncode
    except KshanaError as exc:
        _emit_error(exc, json_errors)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
