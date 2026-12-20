# KSHANA for VS Code

Syntax highlighting and snippets for **KSHANA**, the symbol-based
programming language designed exclusively for AI coding agents.
Files: `.ksh`, `.kshana`.

Canonical sigils get their own scopes, so themes colour them distinctly:

| Sigil | Meaning | Sigil | Meaning |
|---|---|---|---|
| `$name(){}` | function | `!expr` | print |
| `^expr` | return | `^^code` | exit |
| `?cond{}` / `:{}` | if / else | `?=` | pattern match |
| `@i:a..b{}` | for-range | `@x:a{}` | for-each |
| `~cond{}` | while | `!!` / `~~` | break / continue |
| `:=` `+=` … | assignment | `a<<v` | array push |
| `\|a\|` | length | `%Name{}` | struct |
| `&"mod.ksh"` | import | `#` | comment |

Also highlighted: strings/escapes, numbers, `true/false/sach/jhooth`,
types (`i f s b v ai af as ab`, struct types), the v5.1 agent stdlib
builtins (`jget`, `hget`, `sh`, `rxm`, …), legacy Hinglish keywords
(`kaam`, `agar`, `bolo`, …), fields (`p.x`) and operators.

Snippets: type `$fn`, `?if`, `@for`, `@each`, `~while`, `!print`,
`^ret`, `arr`, `%struct`, `?=match`, `&import`, `jget`, `hget`, `fr`,
`fib` and more (prefixes start with the sigil itself).

## Install

From a `.vsix` file (if one was built next to this folder):

```bash
code --install-extension vscode-kshana-0.1.0.vsix
```

Or in VS Code: Extensions view → `...` menu → *Install from VSIX…*

## Build the .vsix yourself

```bash
cd vscode-kshana
npx @vscode/vsce package
```

That produces `vscode-kshana-0.1.0.vsix`. No build step / no
dependencies — this is a declarative extension (grammar + snippets
only, no extension-host code).

Before publishing to the Marketplace, set a real `publisher` in
`package.json` (currently the placeholder `kshana-lang`) and add an
`icon` (128×128 PNG).

## Scope / honest limits

Highlighting + snippets + bracket/comment behaviour only. No language
server, no diagnostics, no formatter integration yet — `kshana check`
and `kshana fmt` from the compiler CLI remain the source of truth.
TextMate highlighting is regex-based, so a sigil inside an unusual
context can occasionally be coloured as the wrong token; it never
affects compilation.

KSHANA itself: https://github.com/spidertox/kshana
