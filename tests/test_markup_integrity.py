"""Prove the markup-integrity gate in scripts/audit_accessibility.py can fail.

A check that never fails is not a check. These cases feed the auditor small markup samples and
assert it reports unbalanced elements, while remaining quiet on valid markup and on genuinely
self-closing SVG elements.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_auditor():
    spec = importlib.util.spec_from_file_location("audit_accessibility", ROOT / "scripts" / "audit_accessibility.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(module)
    return module


def audit(markup: str):
    module = load_auditor()
    auditor = module.Auditor()
    auditor.feed(markup)
    return auditor


def test_unclosed_element_is_reported():
    auditor = audit("<html lang='en'><body><div><p>Text</p></body></html>")
    assert any("div" in issue for issue in auditor.unbalanced) or "div" in auditor.open_tags


def test_stray_closing_tag_is_reported():
    auditor = audit("<html lang='en'><body><p>Text</p></section></body></html>")
    assert any("</section>" in issue for issue in auditor.unbalanced)


def test_valid_markup_is_quiet():
    auditor = audit("<html lang='en'><body><main><h1>Title</h1><p>Body</p></main></body></html>")
    assert auditor.unbalanced == []
    assert [tag for tag in auditor.open_tags if tag not in {"html", "body"}] == []


def test_self_closing_svg_is_not_an_open_ancestor():
    auditor = audit(
        "<html lang='en'><body>"
        '<span aria-hidden="true"><svg viewBox="0 0 24 24"><circle r="4"/><path d="M0 0"/></svg></span>'
        '<button type="button">Visible</button>'
        "</body></html>"
    )
    assert auditor.unbalanced == []
    assert auditor.focusable_in_hidden == 0
