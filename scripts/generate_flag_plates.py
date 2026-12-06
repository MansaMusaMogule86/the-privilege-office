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
import io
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
    # The flag fills the whole frame (cover crop), so the placeholder has no empty border.
    art = flag(code)
    scale = max(width / art.width, height / art.height)
    art = art.resize((round(art.width * scale), round(art.height * scale)), Image.LANCZOS)
    left, top = (art.width - width) // 2, (art.height - height) // 2
    base = art.crop((left, top, left + width, top + height)).convert("RGBA")
    # Obsidian fade over the lower half keeps the caption legible on any flag colour.
    shade = Image.new("RGBA", SIZE)
    draw = ImageDraw.Draw(shade)
    start = int(height * 0.35)
    for y in range(start, height):
        alpha = int(250 * min(1.0, (y - start) / (height * 0.35)) ** 0.8)
        draw.line([(0, y), (width, y)], fill=(*PALETTE["obsidian"], alpha))
    base = Image.alpha_composite(base, shade).convert("RGB")
    draw = ImageDraw.Draw(base)
    # Caption kept centred and above 85% height so cover crops in narrower cards keep it.
    draw.text((width / 2, height * 0.70), name, font=font(72, serif=True), fill=PALETTE["silver"], anchor="ma")
    draw.text((width / 2, height * 0.70 + 100), label.upper(), font=font(30), fill=PALETTE["champagne"], anchor="ma")
    return base


def main() -> int:
    argparse.ArgumentParser(description=__doc__).parse_args()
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
        print(f"[ok] {target.relative_to(ROOT)} ({label})")
    print("Flag plates are brand artwork, not photography. Replace a hero.jpg with a real photo at any time.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
