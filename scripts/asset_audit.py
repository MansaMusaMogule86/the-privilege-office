"""Audit every media asset and write docs/ASSET_AUDIT.md plus an optional contact sheet.

Usage:
    python scripts/asset_audit.py                 # inventory + docs/ASSET_AUDIT.md
    python scripts/asset_audit.py --sheet out.png # also render a visual contact sheet

The audit reports, per category: file count, unique images (md5), average size,
geometry, duplicate fan-out and whether the catalogue resolves to a real file.
It never asserts ownership of third-party photography - it only records what exists.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".avif", ".gif", ".svg"}

try:
    from PIL import Image
except ImportError:  # pragma: no cover - pillow is a dev dependency
    Image = None


def digest(path: Path) -> str:
    # MD5 is used purely as a fast duplicate detector for local asset auditing, never for security.
    h = hashlib.md5(usedforsecurity=False)  # noqa: S324
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def geometry(path: Path) -> tuple[int, int] | None:
    if Image is None:
        return None
    try:
        with Image.open(path) as im:
            return im.size
    except Exception:
        return None


def scan(folder: Path) -> dict:
    files = [f for f in folder.rglob("*") if f.is_file() and f.suffix.lower() in IMAGE_EXT]
    hashes: dict[str, list[Path]] = defaultdict(list)
    sizes: list[int] = []
    small: list[tuple[str, int, int]] = []
    for f in files:
        hashes[digest(f)].append(f)
        sizes.append(f.stat().st_size)
        dims = geometry(f)
        if dims and min(dims) < 700:
            small.append((str(f.relative_to(ROOT)), dims[0], dims[1]))
    duplicates = {h: v for h, v in hashes.items() if len(v) > 1}
    return {
        "files": files,
        "count": len(files),
        "unique": len(hashes),
        "avg_kb": int(sum(sizes) / len(sizes) / 1024) if sizes else 0,
        "max_kb": int(max(sizes) / 1024) if sizes else 0,
        "duplicate_groups": duplicates,
        "duplicate_files": sum(len(v) for v in duplicates.values()),
        "low_resolution": small,
    }


def contact_sheet(paths: list[Path], out: Path, cell: int = 240, cols: int = 6) -> None:
    if Image is None:
        raise SystemExit("pillow required for --sheet")
    rows = (len(paths) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell, rows * cell), (11, 12, 11))
    for index, p in enumerate(paths):
        try:
            with Image.open(p) as im:
                im = im.convert("RGB")
                im.thumbnail((cell, cell))
                x = (index % cols) * cell + (cell - im.width) // 2
                y = (index // cols) * cell + (cell - im.height) // 2
                sheet.paste(im, (x, y))
        except OSError:
            # Unreadable image: skip it rather than failing the whole audit.
            continue
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, optimize=True)
    print(f"contact sheet -> {out}")

def build_report(report: dict, static_stats: dict, resolved: int, missing: list, frames: int) -> str:
    from app.catalog import ALL

    out: list[str] = ["# Asset audit", "", f"Generated {date.today().isoformat()} by `scripts/asset_audit.py`.", ""]
    out += [
        "## Rights status (read first)", "",
        "- Files under `public/images/**` are designed category previews except the venue records that follow",
        "  the original DALC repository path convention.",
        "- `public/CATALOG_ASSET_INDEX.json` marks designed previews with `original_dalc_photo: false`.",
        "- **No image right is asserted by this audit.** Reuse permission for venue photography must be",
        "  confirmed with each venue or photographer before a public commercial launch.",
        "- Duplicate artwork is reported below so identical placeholders are never presented as supplier",
        "  photography for two different products.", "",
        "## Category inventory", "",
        "| Folder | Files | Unique | Dup. files | Avg KB | Max KB | Low-res (<700px) |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name, s in sorted(report.items()):
        out.append(f"| `images/{name}` | {s['count']} | {s['unique']} | {s['duplicate_files']} | {s['avg_kb']} | {s['max_kb']} | {len(s['low_resolution'])} |")
    out.append(f"| `static/**` | {static_stats['count']} | {static_stats['unique']} | {static_stats['duplicate_files']} | {static_stats['avg_kb']} | {static_stats['max_kb']} | {len(static_stats['low_resolution'])} |")
    out += ["", "## Duplicate artwork groups (largest fan-out)", ""]
    groups = sorted(((len(v), v) for s in report.values() for v in s["duplicate_groups"].values()), key=lambda r: r[0], reverse=True)
    if not groups:
        out.append("No duplicate image bytes detected.")
    else:
        out += ["| Copies | Folder | Example path |", "| --- | --- | --- |"]
        for count, files in groups[:14]:
            out.append(f"| {count} | `{files[0].parent.parent.name}` | `{files[0].relative_to(ROOT).as_posix()}` |")
    out += [
        "", "## Catalogue resolution", "",
        f"- Catalogue entries: **{len(ALL)}**",
        f"- Entries resolving to a local media file: **{resolved}**",
        f"- Additional gallery frames available: **{frames}**",
        f"- Entries without a local file (remote reference or branded fallback in use): **{len(missing)}**",
    ]
    if missing:
        out += ["", "| Entry | Category | Reference |", "| --- | --- | --- |"]
        out += [f"| {i.name} | `{i.category}` | `{i.image[:88]}` |" for i in missing[:40]]
    low = [row for s in report.values() for row in s["low_resolution"]]
    out += ["", "## Low resolution files (< 700px on the shortest edge)", ""]
    if not low:
        out.append("None detected.")
    else:
        out += ["| Path | Width | Height |", "| --- | --- | --- |"]
        out += [f"| `{r[0]}` | {r[1]} | {r[2]} |" for r in low[:40]]
    out += ["", "## Photography still required per category", ""]
    expects = {
        "restaurants": "venue photography", "nightclubs": "venue photography",
        "beach_clubs": "venue photography", "dining_entertainment": "show photography",
        "hotels": "property photography", "villas": "property photography",
        "car-rentals": "vehicle photography per model", "yachts": "vessel photography per hull",
        "private-jets": "aircraft photography per type", "water-sports": "equipment photography",
        "desert-adventures": "activity photography", "activities": "activity photography",
        "transfers": "fleet photography", "flights": "cabin and service photography",
        "business-services": "service photography", "events": "event photography",
    }
    for folder, need in expects.items():
        present = report.get(folder, {}).get("unique", 0)
        flag = "verified supplier photography required" if present <= 2 else "partly covered"
        out.append(f"- `{folder}`: {need} - {flag} ({present} unique local file(s)).")
    out += [
        "",
        "`TPO_ASSET_MODE=local` (default) serves `public/images` at `/media`.",
        "`TPO_ASSET_MODE=remote` switches venue imagery back to the DALC GitHub source URLs.",
    ]
    return "\n".join(out) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sheet", default="")
    parser.add_argument("--sheet-limit", type=int, default=36)
    parser.add_argument("--out", default=str(ROOT / "docs" / "ASSET_AUDIT.md"))
    args = parser.parse_args()

    from app.catalog import ALL
    from app.media import resolver

    media_root = ROOT / "public" / "images"
    report = {p.name: scan(p) for p in sorted(media_root.iterdir()) if p.is_dir()}
    static_stats = scan(ROOT / "static")

    resolved, missing, frames = 0, [], 0
    for item in ALL:
        path = resolver.local_path(item)
        if path and path.exists():
            resolved += 1
            frames += max(0, len(resolver.gallery(item)) - 1)
        else:
            missing.append(item)

    text = build_report(report, static_stats, resolved, missing, frames)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"asset audit -> {out}")
    print(f"catalogue={len(ALL)} resolved={resolved} missing={len(missing)} gallery_frames={frames}")

    if args.sheet:
        samples: list[Path] = []
        for stats in report.values():
            seen: set[str] = set()
            for f in stats["files"]:
                h = digest(f)
                if h not in seen:
                    seen.add(h)
                    samples.append(f)
        contact_sheet(samples[: args.sheet_limit], Path(args.sheet))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

