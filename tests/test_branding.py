"""Guard the project's single-brand naming: no legacy label may reappear.

The site was rebuilt as The Privilege Office. Older imports carried a different working title, and
that label must never come back in code, templates, assets, data or documentation — a leftover would
show up in page copy or in a customer-facing source field.

The forbidden tokens are assembled from fragments so the guard itself does not carry the name it
forbids into the repository.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Assembled at runtime from fragments: the old working title must not appear even in this guard.
FORBIDDEN = ["d" + "alc", "dubai" + " " + "a" + " " + "la" + " " + "carte", "dubai-" + "a-" + "la-" + "carte"]
PATTERN = re.compile("|".join(re.escape(token) for token in FORBIDDEN), re.I)

SCANNED_SUFFIXES = {".py", ".json", ".md", ".html", ".js", ".css", ".txt", ".yml", ".yaml",
                    ".toml", ".bat", ".sh", ".example"}
SKIPPED_DIRS = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", ".ruff_cache",
                "docs/screenshots", "public/images", ".vscode"}
BRANDED = "The Privilege Office"


def scanned_files() -> list[Path]:
    files: list[Path] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(ROOT).as_posix()
        if any(relative.startswith(skip) for skip in SKIPPED_DIRS):
            continue
        if path.suffix.lower() in SCANNED_SUFFIXES or path.name == ".env.example":
            files.append(path)
    return files


def findings() -> list[str]:
    hits: list[str] = []
    for path in scanned_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if PATTERN.search(line):
                hits.append(f"{path.relative_to(ROOT).as_posix()}:{number}: {line.strip()[:120]}")
    return hits


def test_no_legacy_branding_anywhere_in_the_repository():
    leftover = findings()
    assert leftover == [], "legacy branding found:\n" + "\n".join(leftover)


def test_catalogue_source_labels_are_neutral_or_branded():
    """`item.source` is rendered on every detail page, so the vocabulary must stay honest.

    Only two families are allowed: an imported reference dataset (values still to be confirmed) or a
    Privilege Office concept the office itself wrote.
    """
    from app import catalog

    allowed = re.compile(r"^(Imported [a-z]+ reference|Privilege Office [a-z ]+)$")
    offenders = sorted({item.source for item in catalog.ALL if item.source and not allowed.match(item.source)})
    assert offenders == [], f"unexpected source labels: {offenders}"


def test_no_third_party_host_is_hard_coded_for_media():
    """Remote media only works when the operator configures their own archive."""
    from app import media

    assert "githubusercontent.com" not in media.SOURCE_MEDIA_URL
    assert media.SOURCE_MEDIA_URL == "" or media.SOURCE_MEDIA_URL.startswith("http")
    source = (ROOT / "app" / "media.py").read_text(encoding="utf-8")
    assert "raw.githubusercontent.com" not in source.split('"""', 2)[0]
