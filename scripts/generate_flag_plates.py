"""Generate flag plates for destinations that have no photography yet.

Each plate is a plain dark gradient with the country's flag and a
"coming soon" line. It is written into the owner photography slot public/images/destinations/<country>/hero.jpg,
so a real photograph dropped into that slot later simply replaces it.

Live markets are labelled "Photography coming soon" (the market itself is open for requests);
coming-soon and planned countries are labelled "Coming soon".

Flags are public-domain national flags, fetched from flagcdn.com by ISO code.

Usage:
    python scripts/generate_flag_plates.py    # skips any country that already has a hero image
To regenerate one plate, delete its hero.jpg and run again (a real photo is never overwritten).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from generate_editorial_plates import PALETTE  # noqa: E402

from app.registry import REGISTRY  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "public" / "images" / "destinations"
SKIP = {"ae"}  # the UAE already has real photography
SIZE = (1920, 1080)
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".avif"}
UA = {"User-Agent": "TPO-flag-plates/1.0"}


def font(size: int, serif: bool = False):
    names = ["georgia.ttf", "DejaVuSerif.ttf"] if serif else ["segoeui.ttf", "DejaVuSans.ttf", "arial.ttf"]
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def flag(code: str) -> Image.Image:
    request = urllib.request.Request(f"https://flagcdn.com/w1280/{code}.png", headers=UA)
    data = urllib.request.urlopen(request, timeout=60).read()
    if data[:4] != b"\x89PNG":
        raise ValueError(f"flag {code}: not a PNG")
    return Image.open(io.BytesIO(data)).convert("RGB")


def plate(name: str, code: str, label: str) -> Image.Image:
    width, height = SIZE
    # Plain obsidian-to-charcoal gradient: no brand geometry, so the flag is the only subject.
    top, bottom = PALETTE["obsidian"], PALETTE["charcoal"]
    base = Image.new("RGB", SIZE)
    draw = ImageDraw.Draw(base)
    for y in range(height):
        ratio = y / (height - 1)
        draw.line([(0, y), (width, y)], fill=tuple(int(top[c] * (1 - ratio) + bottom[c] * ratio) for c in range(3)))
    art = flag(code)
    box_w = int(width * 0.42)
    art = art.resize((box_w, int(art.height * box_w / art.width)), Image.LANCZOS)
    x, y = int(width * 0.53), int(height * 0.47 - art.height / 2)
    base.paste(art, (x, y))
    draw.rectangle([x - 1, y - 1, x + art.width, y + art.height], outline=PALETTE["champagne"], width=2)
    centre = x + art.width / 2
    draw.text((centre, y + art.height + 50), name, font=font(64, serif=True), fill=PALETTE["silver"], anchor="ma")
    draw.text((centre, y + art.height + 135), label.upper(), font=font(28), fill=PALETTE["champagne"], anchor="ma")
    return base


def main() -> int:
    argparse.ArgumentParser(description=__doc__).parse_args()
    record = DEST / "FLAG_PLATES.json"  # lets scaffold_media.py tell plates from photographs
    plates = json.loads(record.read_text(encoding="utf-8")) if record.exists() else {}
    for country in REGISTRY.countries:
        if country.id in SKIP:
            continue
        target = DEST / country.slug / "hero.jpg"
        existing = [p for p in (DEST / country.slug).glob("hero.*") if p.suffix.lower() in EXTENSIONS]
        if existing:
            print(f"[exists] {existing[0].relative_to(ROOT)}")
            continue
        label = "Photography coming soon" if REGISTRY.status(country) == "live" else "Coming soon"
        image = plate(country.name, country.id, label)
        target.parent.mkdir(parents=True, exist_ok=True)
        image.save(target, "JPEG", quality=84, optimize=True, progressive=True)
        plates[f"destinations/{country.slug}/hero.jpg"] = hashlib.sha256(target.read_bytes()).hexdigest()
        print(f"[ok] {target.relative_to(ROOT)} ({label})")
    record.write_text(json.dumps(plates, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("Flag plates are brand artwork, not photography. Replace a hero.jpg with a real photo at any time.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
