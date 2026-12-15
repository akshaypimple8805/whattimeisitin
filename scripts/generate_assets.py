"""Generate custom Meridian Clock SVG, PNG favicon suite, ICO, and 1200x630 OG image."""
from pathlib import Path
import math
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "assets" / "img"
IMG_DIR.mkdir(parents=True, exist_ok=True)

INDIGO = (55, 48, 163, 255)      # #3730a3
INDIGO_DARK = (30, 27, 75, 255)  # #1e1b4b
AMBER = (217, 119, 6, 255)       # #d97706
AMBER_LT = (251, 191, 36, 255)   # #fbbf24
WHITE = (255, 255, 255, 255)
BG_LIGHT = (246, 247, 251, 255)  # #f6f7fb
INK = (15, 23, 42, 255)          # #0f172a
MUTED = (71, 85, 105, 255)       # #475569
EMERALD = (5, 150, 105, 255)     # #059669


def write_icon_svg() -> None:
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64" fill="none">
  <defs>
    <linearGradient id="meridianBg" x1="8" y1="6" x2="56" y2="58" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#3730a3"/>
      <stop offset="100%" stop-color="#1e1b4b"/>
    </linearGradient>
    <linearGradient id="solarArc" x1="14" y1="16" x2="50" y2="48" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#fbbf24"/>
      <stop offset="100%" stop-color="#d97706"/>
    </linearGradient>
  </defs>
  <rect x="4" y="4" width="56" height="56" rx="14" fill="url(#meridianBg)"/>
  <circle cx="32" cy="32" r="20" stroke="#ffffff" stroke-opacity="0.24" stroke-width="2"/>
  <ellipse cx="32" cy="32" rx="10" ry="20" stroke="#ffffff" stroke-opacity="0.32" stroke-width="1.6"/>
  <line x1="12" y1="32" x2="52" y2="32" stroke="#ffffff" stroke-opacity="0.28" stroke-width="1.6"/>
  <path d="M 32 12 A 20 20 0 0 1 52 32" stroke="url(#solarArc)" stroke-width="3" stroke-linecap="round"/>
  <line x1="32" y1="32" x2="32" y2="18" stroke="#ffffff" stroke-width="3.2" stroke-linecap="round"/>
  <line x1="32" y1="32" x2="43" y2="37" stroke="#fbbf24" stroke-width="2.8" stroke-linecap="round"/>
  <circle cx="32" cy="32" r="3.2" fill="#fbbf24"/>
</svg>
"""
    (IMG_DIR / "icon.svg").write_text(svg, encoding="utf-8")


def draw_meridian_icon(size: int) -> Image.Image:
    scale = 4
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    pad = int(s * 0.06)
    rad = int(s * 0.22)
    d.rounded_rectangle([pad, pad, s - pad, s - pad], radius=rad, fill=INDIGO)

    cx, cy = s // 2, s // 2
    r = int(s * 0.31)
    # Meridian ellipse + equator
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255, 75), width=max(2, s // 32))
    rx = int(r * 0.48)
    d.ellipse([cx - rx, cy - r, cx + rx, cy + r], outline=(255, 255, 255, 95), width=max(2, s // 38))
    d.line([cx - r, cy, cx + r, cy], fill=(255, 255, 255, 85), width=max(2, s // 38))

    # Solar arc top-right quadrant
    d.arc([cx - r, cy - r, cx + r, cy + r], start=270, end=360, fill=AMBER_LT, width=max(3, s // 20))

    # Clock hands
    lw_hr = max(3, s // 19)
    lw_min = max(3, s // 22)
    d.line([cx, cy, cx, cy - int(r * 0.68)], fill=WHITE, width=lw_hr)
    d.line([cx, cy, cx + int(r * 0.54), cy + int(r * 0.25)], fill=AMBER_LT, width=lw_min)

    hub = max(3, s // 18)
    d.ellipse([cx - hub, cy - hub, cx + hub, cy + hub], fill=AMBER_LT)

    return img.resize((size, size), Image.Resampling.LANCZOS)


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/segoeui.ttf" if not bold else "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arial.ttf" if not bold else "C:/Windows/Fonts/arialbd.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def generate_og_image() -> None:
    w, h = 1200, 630
    img = Image.new("RGBA", (w, h), BG_LIGHT)
    d = ImageDraw.Draw(img)

    # Top meridian accent bar
    d.rectangle([0, 0, w, 10], fill=INDIGO)
    d.rectangle([0, 10, w, 14], fill=AMBER)

    # Subtle meridian grid lines on right half
    for gx in range(640, 1200, 70):
        d.line([gx, 14, gx, h], fill=(226, 232, 240, 255), width=1)
    for gy in range(80, h, 70):
        d.line([600, gy, w, gy], fill=(226, 232, 240, 255), width=1)

    # Left branding badge + icon
    icon = draw_meridian_icon(88)
    img.paste(icon, (72, 68), icon)

    f_brand = load_font(34, bold=True)
    f_title = load_font(56, bold=True)
    f_sub = load_font(26, bold=False)
    f_card_lbl = load_font(18, bold=True)
    f_card_time = load_font(38, bold=True)
    f_card_sub = load_font(17, bold=False)

    d.text((180, 92), "WhatTimeIsItIn", font=f_brand, fill=INDIGO)
    d.text((72, 194), "Live World Clock &", font=f_title, fill=INK)
    d.text((72, 262), "Exact Local Time", font=f_title, fill=INDIGO)
    d.text((72, 352), "Instant city, state, and country clocks with live seconds,", font=f_sub, fill=MUTED)
    d.text((72, 390), "sunrise telemetry, DST tracking, and day-night terminator map.", font=f_sub, fill=MUTED)

    # Feature pills
    pills = ["220+ Locations", "Day / Night Map", "Time Scrubber", "Zero Tracking"]
    px = 72
    for label in pills:
        bbox = d.textbbox((0, 0), label, font=f_card_sub)
        pw = (bbox[2] - bbox[0]) + 32
        d.rounded_rectangle([px, 472, px + pw, 514], radius=21, fill=(237, 241, 247, 255), outline=(203, 213, 225, 255), width=1)
        d.text((px + 16, 483), label, font=f_card_sub, fill=INK)
        px += pw + 12

    d.text((72, 558), "whattimeisitin.maharashtraboardsolutions.net", font=f_card_sub, fill=MUTED)

    # Right preview clock cards
    cards = [
        ("LONDON  UK", "14:25:08", "GMT  UTC+00:00", EMERALD),
        ("NEW YORK  US", "09:25:08", "EST  UTC-05:00", INDIGO),
        ("TOKYO  JP", "23:25:08", "JST  UTC+09:00", AMBER),
    ]
    cy = 84
    for city, tm, meta, badge in cards:
        d.rounded_rectangle([670, cy, 1128, cy + 138], radius=18, fill=WHITE, outline=(219, 226, 239, 255), width=2)
        d.rounded_rectangle([670, cy, 682, cy + 138], radius=6, fill=badge)
        d.text((706, cy + 20), city, font=f_card_lbl, fill=MUTED)
        d.text((706, cy + 46), tm, font=f_card_time, fill=INK)
        d.text((706, cy + 98), meta, font=f_card_sub, fill=badge)
        cy += 158

    img.convert("RGB").save(IMG_DIR / "og-image.png", "PNG", optimize=True)


def main() -> None:
    write_icon_svg()
    sizes = {
        "favicon-16x16.png": 16,
        "favicon-32x32.png": 32,
        "favicon-48x48.png": 48,
        "apple-touch-icon.png": 180,
        "icon-192.png": 192,
        "icon-512.png": 512,
    }
    rendered = {}
    for fname, sz in sizes.items():
        im = draw_meridian_icon(sz)
        im.save(IMG_DIR / fname, "PNG", optimize=True)
        rendered[sz] = im

    # Multi-size favicon.ico at root AND in assets/img
    ico_imgs = [rendered[16], rendered[32], rendered[48]]
    ico_imgs[0].save(ROOT / "favicon.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])
    ico_imgs[0].save(IMG_DIR / "favicon.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])

    generate_og_image()
    print("Generated SVG, PNG favicons, ICO, and 1200x630 og-image.png")


if __name__ == "__main__":
    main()
