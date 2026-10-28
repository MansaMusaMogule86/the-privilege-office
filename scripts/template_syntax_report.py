"""Count the constructs that make VS Code's HTML validator flag Jinja templates.

The built-in HTML language service parses these files as plain HTML. Anything that is not HTML —
`{{ ... }}` inside a start tag, a `{% if %}` between attributes, Jinja inside `<script>`/`<style>` —
is reported as an error in the Problems panel. This produces the same per-file counts, so the fix
can be confirmed rather than guessed.

Usage:
    python scripts/template_syntax_report.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"

TAG = re.compile(r"<[a-zA-Z][^>]*>", re.S)
JINJA = re.compile(r"\{[{%]")
SCRIPTISH = re.compile(r"<(script|style)\b[^>]*>(.*?)</\1>", re.S | re.I)

def main() -> int:
    total = 0
    rows: list[tuple[str, int, int, int, int]] = []
    for path in sorted(TEMPLATES.rglob("*.html")):
        text = path.read_text(encoding="utf-8")
        tags = TAG.findall(text)
        occurrences = sum(len(JINJA.findall(tag)) for tag in tags)
        in_tag = sum(1 for tag in tags if JINJA.search(tag))
        in_script = sum(1 for _, body in SCRIPTISH.findall(text) if JINJA.search(body))
        unclosed = count_unclosed(text)
        rows.append((path.relative_to(ROOT).as_posix(), occurrences, in_tag, in_script, unclosed))
        total += occurrences + in_script + unclosed

    width = max(len(name) for name, *_ in rows)
    print(f"{'template':<{width}}  jinja-in-tags  tags  in-script  unbalanced")
    for name, occurrences, in_tag, in_script, unclosed in rows:
        if occurrences or in_script or unclosed:
            print(f"{name:<{width}}  {occurrences:>13}  {in_tag:>4}  {in_script:>9}  {unclosed:>10}")
    print(f"\ntemplates with editor diagnostics: {sum(1 for _, occ, _, b, c in rows if occ + b + c)}")
    print(f"Jinja constructs a plain HTML parser cannot read: {total}")
    real = [name for name, _, _, _, unclosed in rows if unclosed]
    print(f"templates with genuinely unbalanced tags: {len(real)}")
    for name in real:
        print(" -", name)
    return 1 if real else 0


def count_unclosed(text: str) -> int:
    """Count tag-balance problems that are real markup errors, ignoring Jinja control flow."""
    stripped = re.sub(r"\{[{%].*?[%}]\}", "", text, flags=re.S)
    stack: list[str] = []
    problems = 0
    for match in re.finditer(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)\b[^>]*?(/?)>", stripped, re.S):
        closing, name, self_closing = match.group(1), match.group(2).lower(), match.group(3)
        if name in {"br", "hr", "img", "input", "meta", "link", "source", "area", "base",
                    "col", "embed", "param", "track", "wbr"}:
            continue
        if closing:
            if stack and stack[-1] == name:
                stack.pop()
            elif name in stack:
                problems += 1
                while stack and stack.pop() != name:
                    pass
        elif not self_closing:
            stack.append(name)
    return problems + len(stack)


if __name__ == "__main__":
    sys.exit(main())
