"""Generate the branded editorial plates used where no verified photography exists.

These are deliberately non-photographic: layered obsidian gradients, the brand's beveled
hexagon geometry and a keyhole watermark, plus a discreet frame. They give sections without
supplier photography a controlled, on-brand appearance without ever implying a specific
venue, vehicle or vessel.

Usage:
    python scripts/generate_editorial_plates.py            # writes into static/img
    python scripts/generate_editorial_plates.py --size 2400x1400 --force
"""
from __future__ import annotations

import argparse
import math
import random
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFilter
except ImportError as exc:  # pragma: no cover
    raise SystemExit("Pillow is required: pip install -r requirements-dev.txt") from exc

ROOT = Path(__file__).resolve().parents[1]

PALETTE = {
    "obsidian": (11, 12, 11),
    "charcoal": (26, 27, 24),
    "silver": (198, 196, 188),
    "champagne": (201, 169, 108),
    "bronze": (122, 96, 58),
}

PLATES = [
    ("fallback-editorial.jpg", "obsidian", 11),
    ("fallback-editorial-dining.jpg", "bronze", 23),
    ("fallback-editorial-night.jpg", "charcoal", 37),
    ("fallback-editorial-coast.jpg", "charcoal", 53),
    ("editorial-concierge.jpg", "obsidian", 71),
    ("editorial-membership.jpg", "bronze", 83),
    ("editorial-aviation.jpg", "charcoal", 97),
    ("editorial-mobility.jpg", "obsidian", 113),
    ("editorial-trust.jpg", "charcoal", 131),
    # Category plates: used where no verified supplier photography exists, so that a category
    # never presents another supplier's product photograph as its own.
    ("plate-cars.jpg", "charcoal", 151),
    ("plate-yachts.jpg", "obsidian", 167),
    ("plate-jets.jpg", "charcoal", 181),
    ("plate-villas.jpg", "bronze", 199),
    ("plate-flights.jpg", "obsidian", 211),
    ("plate-transfers.jpg", "charcoal", 229),
    ("plate-desert.jpg", "bronze", 241),
    ("plate-water.jpg", "obsidian", 257),
    ("plate-air.jpg", "charcoal", 269),
    ("plate-wellness.jpg", "bronze", 283),
    ("plate-culture.jpg", "obsidian", 307),
    ("plate-events.jpg", "bronze", 331),
    ("plate-business.jpg", "charcoal", 349),
]


def hexagon(draw: ImageDraw.ImageDraw, cx: float, cy: float, radius: float, width: int, colour) -> None:
    points = [
        (cx + radius * math.cos(math.radians(60 * index - 90)),
         cy + radius * math.sin(math.radians(60 * index - 90)))
        for index in range(6)
    ]
    draw.line(points + [points[0]], fill=colour, width=width, joint="curve")


def keyhole(draw: ImageDraw.ImageDraw, cx: float, cy: float, scale: float, colour, weight: int) -> None:
    radius = 26 * scale
    draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], outline=colour, width=weight)
    top = cy + radius * 0.7
    spread = 20 * scale
    draw.line([(cx - radius * 0.45, top), (cx - spread, top + 60 * scale)], fill=colour, width=weight)
    draw.line([(cx + radius * 0.45, top), (cx + spread, top + 60 * scale)], fill=colour, width=weight)


def build(tint: str, seed: int, size: tuple[int, int]) -> Image.Image:
    width, height = size
    rng = random.Random(seed)  # deterministic, non-cryptographic: seeds reproducible brand artwork  # noqa: S311
    accent = PALETTE[tint]
    base = Image.new("RGB", size, PALETTE["obsidian"])
    pixels = base.load()
    for y in range(height):
        ratio = (y / max(1, height - 1)) ** 1.4
        row = tuple(
            int(PALETTE["obsidian"][channel] * (1 - ratio)
                + (accent[channel] * 0.42 + PALETTE["charcoal"][channel] * 0.58) * ratio)
            for channel in range(3)
        )
        for x in range(width):
            pixels[x, y] = row

    sweep = Image.new("L", size, 0)
    offset = int(width * rng.uniform(0.05, 0.45))
    ImageDraw.Draw(sweep).polygon(
        [(offset, height), (offset + width * 0.22, height), (offset + width * 0.44, 0), (offset + width * 0.22, 0)],
        fill=54,
    )
    sweep = sweep.filter(ImageFilter.GaussianBlur(width / 14))
    base = Image.composite(Image.new("RGB", size, PALETTE["silver"]), base, sweep)

    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    silver = (*PALETTE["silver"], 46)
    gold = (*PALETTE["champagne"], 130)
    cx, cy = width * rng.uniform(0.55, 0.78), height * rng.uniform(0.30, 0.52)
    hexagon(draw, cx, cy, min(width, height) * 0.30, 2, silver)
    hexagon(draw, cx, cy, min(width, height) * 0.21, 1, silver)
    keyhole(draw, cx, cy - height * 0.05, min(width, height) / 620,
            (*PALETTE["champagne"], 96), max(2, int(min(width, height) / 700)))
    margin = int(min(width, height) * 0.06)
    draw.line([(margin, margin), (margin + width * 0.09, margin)], fill=gold, width=2)
    draw.line([(margin, margin), (margin, margin + height * 0.07)], fill=gold, width=2)
    draw.rectangle([margin, height - margin - 1, width - margin, height - margin], outline=silver, width=1)
    base = Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")

    noise = Image.effect_noise(size, 12).convert("L")
    base = Image.blend(base, Image.merge("RGB", (noise, noise, noise)), 0.03)
    vignette = Image.new("L", size, 0)
    ImageDraw.Draw(vignette).ellipse([-width * 0.25, -height * 0.25, width * 1.25, height * 1.25], fill=255)
    vignette = vignette.filter(ImageFilter.GaussianBlur(min(width, height) / 6))
    return Image.composite(base, Image.new("RGB", size, PALETTE["obsidian"]), vignette)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "static" / "img"))
    parser.add_argument("--size", default="2400x1400")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    width, height = (int(part) for part in args.size.lower().split("x"))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = 0
    for name, tint, seed in PLATES:
        target = out_dir / name
        if target.exists() and not args.force:
            print(f"[cached] {name}")
            continue
        plate = build(tint, seed, (width, height))
        plate.save(target, quality=84, optimize=True, progressive=True)
        written += 1
        print(f"[ok] {name} {plate.size[0]}x{plate.size[1]} {target.stat().st_size // 1024} KB")
    print(f"\nwritten={written} -> {out_dir}")
    print("These plates are illustrative brand artwork, not supplier photography.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

