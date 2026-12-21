#!/usr/bin/env python3
"""KSHANA docs site generator (v6.7): docs/*.md + README/SPEC/DESIGN-AI
se static HTML pages, aur examples/ gallery. Dependency-free.

Usage: python3 scripts/build_docs.py [--out docs/site]
Output: index.html, one page per markdown file, examples.html.
"""
import argparse
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CSS = """
body{font-family:system-ui,sans-serif;max-width:860px;margin:2rem auto;
padding:0 1rem;line-height:1.55;color:#1a1a2e;background:#fafafa}
a{color:#b45309} code{background:#e9ecef;padding:.1em .3em;border-radius:4px}
pre{background:#1a1a2e;color:#e6e6fa;padding:1rem;border-radius:8px;
overflow-x:auto} pre code{background:none;color:inherit;padding:0}
table{border-collapse:collapse} td,th{border:1px solid #ccc;padding:.3em .6em}
nav{margin-bottom:1.5rem} nav a{margin-right:1rem}
h1,h2,h3{color:#16213e}
"""


def inline(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)",
                  lambda m: f'<a href="{md_link(m.group(2))}">{m.group(1)}</a>',
                  text)
    return text


def md_link(url: str) -> str:
    if url.endswith(".md"):
        return Path(url).stem.lower() + ".html"
    if ".md#" in url:
        base, frag = url.split("#", 1)
        return Path(base).stem.lower() + ".html#" + frag
    return url


def md_to_html(md: str) -> str:
    out, lines, i = [], md.split("\n"), 0
    in_list = in_table = False

    def close_blocks():
        nonlocal in_list, in_table
        if in_list:
            out.append("</ul>")
            in_list = False
        if in_table:
            out.append("</table>")
            in_table = False

    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            close_blocks()
            lang = line[3:].strip()
            buf = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append(f'<pre><code class="language-{html.escape(lang)}">'
                       + html.escape("\n".join(buf)) + "</code></pre>")
            continue
        m = re.match(r"^(#{1,6})\s+(.*)", line)
        if m:
            close_blocks()
            level = len(m.group(1))
            out.append(f"<h{level}>{inline(m.group(2))}</h{level}>")
            i += 1
            continue
        if re.match(r"^\s*[-*]\s+", line):
            if not in_list:
                close_blocks()
                out.append("<ul>")
                in_list = True
            out.append("<li>" + inline(re.sub(r"^\s*[-*]\s+", "", line))
                       + "</li>")
            i += 1
            continue
        if line.strip().startswith("|") and line.strip().endswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if all(re.match(r"^:?-{2,}:?$", c) for c in cells):
                i += 1
                continue
            if not in_table:
                close_blocks()
                out.append("<table>")
                in_table = True
            tag = "th" if not any("<td>" in o for o in out[-3:]) else "td"
            out.append("<tr>" + "".join(
                f"<{tag}>{inline(c)}</{tag}>" for c in cells) + "</tr>")
            i += 1
            continue
        if not line.strip():
            close_blocks()
            i += 1
            continue
        if re.match(r"^\s*(-{3,}|\*{3,})\s*$", line):
            close_blocks()
            out.append("<hr>")
            i += 1
            continue
        close_blocks()
        out.append(f"<p>{inline(line)}</p>")
        i += 1
    close_blocks()
    return "\n".join(out)


def page(title: str, body: str, nav: str) -> str:
    return ("<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            f"<title>{html.escape(title)} — KSHANA</title>"
            f"<style>{CSS}</style></head><body>{nav}{body}"
            "</body></html>\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "site"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    sources = [ROOT / "README.md", ROOT / "SPEC.md", ROOT / "DESIGN-AI.md"]
    sources += sorted((ROOT / "docs").glob("*.md"))
    pages = []
    for src in sources:
        if src.is_file():
            pages.append((src.stem.lower(), src.stem.title(), src))
    nav = "<nav>" + "".join(
        f'<a href="{slug}.html">{html.escape(name)}</a>'
        for slug, name, _ in pages)
    nav += '<a href="examples.html">Examples</a></nav>'

    for slug, name, src in pages:
        body = md_to_html(src.read_text(encoding="utf-8"))
        (out / f"{slug}.html").write_text(page(name, body, nav),
                                          encoding="utf-8")

    # Examples gallery: every examples/*.ksh with its leading comment.
    parts = ["<h1>KSHANA examples gallery</h1>"]
    for ex in sorted((ROOT / "examples").glob("*.ksh")):
        code = ex.read_text(encoding="utf-8")
        desc = ""
        for ln in code.split("\n"):
            if ln.startswith("#"):
                desc = ln.lstrip("# ").strip()
                break
            if ln.strip():
                break
        parts.append(f"<h2>{html.escape(ex.name)}</h2>")
        if desc:
            parts.append(f"<p>{html.escape(desc)}</p>")
        parts.append("<pre><code>" + html.escape(code) + "</code></pre>")
    (out / "examples.html").write_text(
        page("Examples", "\n".join(parts), nav), encoding="utf-8")

    index = ["<h1>KSHANA (क्षण)</h1>",
             "<p>A fast, symbol-dense programming language designed "
             "exclusively for AI coding agents. It compiles to C and "
             "then to a native binary, and the compiler is self-hosted "
             "in KSHANA itself (bootstrap fixpoint verified).</p>",
             "<h2>Documentation</h2><ul>"]
    for slug, name, _ in pages:
        index.append(f'<li><a href="{slug}.html">{html.escape(name)}</a></li>')
    index.append('<li><a href="examples.html">Examples gallery</a></li>')
    index.append("</ul>")
    (out / "index.html").write_text(
        page("KSHANA", "\n".join(index), nav), encoding="utf-8")
    print(f"docs site: {len(pages) + 2} pages -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
