"""Import the structured reference datasets used to enrich the service catalogue.

Fetches the machine-readable datasets behind the imported source catalogue (hotels, yachts,
activities, car sections, aircraft, free zones, venues) into `public/datasets/` together with a
provenance manifest. Nothing here asserts a supplier relationship: values are recorded as reference
data that still requires supplier confirmation.

The archive itself is never hard-coded: it is private source material, so the operator supplies it
once as `--repo owner/repo` or as `TPO_SOURCE_ARCHIVE`. The manifest records per-dataset sizes and
hashes so an import stays verifiable afterwards.

Usage:
    python scripts/import_reference_data.py --repo owner/repo      # fetch every dataset
    python scripts/import_reference_data.py --list                 # show configured sources
    python scripts/import_reference_data.py --only hotels,yachts
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "public" / "datasets"
ARCHIVE_ENV = "TPO_SOURCE_ARCHIVE"
BRANCH = os.environ.get("TPO_SOURCE_ARCHIVE_BRANCH", "master").strip() or "master"
MANIFEST = DEST / "MANIFEST.json"


def archive_repo(explicit: str = "") -> str:
    """Resolve the source archive as `owner/repo`, or explain how to supply it."""
    candidates = [explicit, os.environ.get(ARCHIVE_ENV, "")]
    if MANIFEST.exists():
        try:
            candidates.append(str(json.loads(MANIFEST.read_text(encoding="utf-8")).get("source_archive", "")))
        except json.JSONDecodeError:
            pass
    for candidate in candidates:
        value = str(candidate or "").strip().strip("/")
        if value:
            return value
    raise SystemExit(
        "No source archive configured.\n"
        f"Set {ARCHIVE_ENV}=owner/repo or pass --repo owner/repo.\n"
        "See docs/CATALOG_PROVENANCE.md for what is recorded for verification."
    )

SOURCES: dict[str, str] = {
    "hotels": "src/data/travel/hotels/hotels.json",
    "yachts": "src/data/yachts/yachts.json",
    "aircraft": "src/data/travel/jets/aircraft.json",
    "activities": "src/data/experiences/activities_data.json",
    "car_sections": "src/data/transport/car_sections.json",
    "freezones": "src/data/business/freezones.json",
    "airports": "src/data/travel/flights/airports.json",
}

UA = {"User-Agent": "ThePrivilegeOfficeDataImporter/1.0"}

# TypeScript data modules converted to JSON on import (see ts_literals).
TS_SOURCES: dict[str, str] = {
    "venues": "src/data/venues/venuesData.ts",
    "car_fleet": "src/data/transport/carsData.ts",
    "chauffeur_fleet": "src/data/transport/chauffeurFleet.ts",
    "yacht_fleet": "src/data/yachts/yachtsData.ts",
    "jet_fleet": "src/data/jets/jetFleet.ts",
}


def fetch(path: str, raw_base: str) -> bytes:
    request = urllib.request.Request(raw_base + urllib.parse.quote(path), headers=UA)
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read(20_000_000)


def _literal(source: str, start: int) -> str:
    """Return the balanced object/array literal beginning at `start`."""
    depth = 0
    quote = ""
    index = start
    while index < len(source):
        char = source[index]
        if quote:
            if char == "\\":
                index += 2
                continue
            if char == quote:
                quote = ""
        elif char in "'\"`":
            quote = char
        elif char in "[{":
            depth += 1
        elif char in "]}":
            depth -= 1
            if depth == 0:
                return source[start:index + 1]
        index += 1
    raise ValueError("unbalanced literal")


def ts_to_value(literal: str, context: dict | None = None):
    """Convert a simple TypeScript object/array literal into Python objects.

    Supports quoted keys, unquoted identifier keys, single/double quoted strings,
    numbers, booleans, null/undefined, trailing commas and references to previously
    resolved exports (`NAME["key"]`, `NAME.key`). Unsupported constructs return None
    so the caller skips the file instead of importing corrupt data.
    """
    out: list[str] = []
    quote = ""
    index = 0
    while index < len(literal):
        char = literal[index]
        if quote:
            if char == "\\" and index + 1 < len(literal):
                out.append(char + literal[index + 1])
                index += 2
                continue
            if char == quote:
                out.append('"')
                quote = ""
            elif char == '"':
                out.append('\\"')
            elif char == "\n":
                out.append("\\n")
            else:
                out.append(char)
            index += 1
            continue
        if char in "'\"":
            quote = char
            out.append('"')
            index += 1
            continue
        if char == ",":
            lookahead = literal[index + 1:].lstrip()
            if lookahead[:1] in ("}", "]"):
                index += 1
                continue
        if char.isalpha() or char in "_$":
            word = ""
            while index < len(literal) and (literal[index].isalnum() or literal[index] in "_$.-"):
                word += literal[index]
                index += 1
            lookahead = literal[index:].lstrip()
            if lookahead.startswith(":"):
                out.append(f'"{word}"')
                continue
            if word in {"true", "false", "null"}:
                out.append(word)
                continue
            if word in {"undefined", "NaN"}:
                out.append("null")
                continue
            if word.startswith(("as", "satisfies")):
                out.append("")
                continue
            resolved = _resolve_reference(literal, index, word, context)
            if resolved is not None:
                value, index = resolved
                out.append("null" if value is None else json.dumps(value))
                continue
            return None
        out.append(char)
        index += 1
    if quote:
        return None
    try:
        return json.loads("".join(out))
    except json.JSONDecodeError:
        return None


def _resolve_reference(literal: str, index: int, word: str, context: dict | None):
    """Resolve `NAME['key']`, `NAME.key` or a direct `NAME` reference to source data.

    Returns (value, new_index) when the identifier is a known export, using None for a
    reference whose key is absent so optional fields degrade to null. Returns None when
    the identifier is unknown, which makes the caller reject the whole literal.
    """
    if not context or word not in context:
        return None
    value = context[word]
    if literal[index:index + 1] == "[":
        end = literal.index("]", index)
        key = literal[index + 1:end].strip().strip("'\"")
        index = end + 1
        if isinstance(value, dict):
            return value.get(key), index
        if isinstance(value, list) and key.isdigit() and int(key) < len(value):
            return value[int(key)], index
        return None, index
    if literal[index:index + 1] == ".":
        cursor = index + 1
        attribute = ""
        while cursor < len(literal) and (literal[cursor].isalnum() or literal[cursor] in "_$"):
            attribute += literal[cursor]
            cursor += 1
        if isinstance(value, dict):
            return value.get(attribute), cursor
        return None, cursor
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value, index
    return None, index


def ts_array_elements(literal: str, context: dict | None = None) -> list:
    """Convert a top-level array literal element by element, keeping the successes."""
    values = []
    for element in split_top_level(literal):
        value = ts_to_value(element, context=context)
        if value is not None:
            values.append(value)
    return values


def split_top_level(literal: str) -> list[str]:
    """Split `[a, b, c]` into its top-level element literals."""
    elements: list[str] = []
    depth = 0
    quote = ""
    start = None
    index = 0
    while index < len(literal):
        char = literal[index]
        if quote:
            if char == "\\":
                index += 2
                continue
            if char == quote:
                quote = ""
        elif char in "'\"`":
            quote = char
        elif char in "[{":
            if depth == 0:
                start = index
            depth += 1
        elif char in "]}":
            depth -= 1
            if depth == 0 and start is not None:
                elements.append(literal[start:index + 1])
                start = None
        index += 1
    return elements


def ts_literals(source: str) -> dict[str, object]:
    """Extract every top-level `export const NAME = <literal>` into a mapping.

    Exports are processed in source order so later literals can reference earlier ones
    (for example `VENUE_COORDINATES['nobu']`). Candidate literals are tried in order so
    that TypeScript type annotations such as `VenueCategory[]` are skipped.
    """
    found: dict[str, object] = {}
    for match in re.finditer(r"export\s+const\s+([A-Za-z0-9_$]+)\s*(?::[^=]+)?=", source):
        name = match.group(1)
        window = source[match.end(): match.end() + 600]
        for offset, char in enumerate(window):
            if char not in "[{":
                continue
            position = match.end() + offset
            try:
                literal = _literal(source, position)
            except ValueError:
                continue
            value = ts_to_value(literal, context=found)
            if value is None:
                if literal[:1] == "[":
                    partial = ts_array_elements(literal, context=found)
                    if partial:
                        found[name] = partial
                        break
                continue
            if isinstance(value, (list, dict)) and not value:
                continue
            found[name] = value
            break
    return found



def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", default="")
    parser.add_argument("--repo", default="", help="Archive as owner/repo (else TPO_SOURCE_ARCHIVE, else the manifest).")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    if args.list:
        for name, path in SOURCES.items():
            print(f"{name:14s} {path}")
        return 0

    repo = archive_repo(args.repo)
    raw_base = f"https://raw.githubusercontent.com/{repo}/{BRANCH}/"
    wanted = [n.strip() for n in args.only.split(",") if n.strip()] or list(SOURCES)
    DEST.mkdir(parents=True, exist_ok=True)
    manifest_path = DEST / "MANIFEST.json"
    manifest: dict = {"source_archive": repo, "branch": BRANCH, "datasets": {}}
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    manifest.setdefault("datasets", {})

    ok, failed = 0, []
    for name in wanted:
        path = SOURCES.get(name)
        if not path:
            print(f"[skip] unknown dataset '{name}'")
            continue
        target = DEST / f"{name}.json"
        if target.exists() and not args.force:
            print(f"[cached] {name} -> {target.name}")
            ok += 1
            continue
        try:
            payload = fetch(path, raw_base)
            data = json.loads(payload.decode("utf-8", "replace"))
        except Exception as exc:
            print(f"[fail] {name}: {type(exc).__name__} {exc}")
            failed.append(name)
            continue
        target.write_bytes(payload)
        rows = len(data) if isinstance(data, list) else len(data.keys())
        manifest["datasets"][name] = {
            "source_path": path,
            "bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest()[:16],
            "top_level_entries": rows,
            "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        ok += 1
        print(f"[ok] {name}: {rows} top-level entries, {len(payload) // 1024} KB")

    manifest["note"] = (
        "Reference data copied from the source catalogue for enrichment only. "
        "Prices and availability remain subject to supplier confirmation."
    )
    ts_ok, ts_failed = import_ts(manifest, force=args.force, only=wanted, raw_base=raw_base)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"\njson imported={ok} failed={len(failed)} | ts imported={ts_ok} skipped={len(ts_failed)}")
    print(f"manifest={manifest_path}")
    if failed or ts_failed:
        if failed:
            print("failed datasets:", ", ".join(failed))
        if ts_failed:
            print("skipped ts modules:", ", ".join(ts_failed))
        return 1
    return 0


def import_ts(manifest: dict, force: bool, only: list[str], raw_base: str) -> tuple[int, list[str]]:
    """Convert the configured TypeScript data modules into cached JSON."""
    imported, skipped = 0, []
    for name, path in TS_SOURCES.items():
        if only and name not in only and list(SOURCES) != only:
            # `--only` targets JSON datasets; TS modules are converted when named explicitly.
            if name not in only:
                continue
        target = DEST / f"{name}.json"
        if target.exists() and not force:
            print(f"[cached] {name} (ts)")
            imported += 1
            continue
        try:
            text = fetch(path, raw_base).decode("utf-8", "replace")
            text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
            text = re.sub(r"(?m)^\s*//.*$", "", text)
            # Normalise unescaped apostrophes inside single-quoted strings ("Dubai's finest").
            text = re.sub(r"(?<=\w)'(?=\w)", "\u2019", text)
            values = ts_literals(text)
        except Exception as exc:
            print(f"[fail] {name} (ts): {type(exc).__name__} {exc}")
            skipped.append(name)
            continue
        if not values:
            print(f"[skip] {name} (ts): no convertible literals")
            skipped.append(name)
            continue
        target.write_text(json.dumps(values, indent=1) + "\n", encoding="utf-8")
        manifest["datasets"][name] = {
            "source_path": path,
            "kind": "typescript-converted",
            "exports": sorted(values),
            "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        imported += 1
        print(f"[ok] {name} (ts): exports {', '.join(sorted(values))}")
    return imported, skipped


if __name__ == "__main__":
    raise SystemExit(main())
