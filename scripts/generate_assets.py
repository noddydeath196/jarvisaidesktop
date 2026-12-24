"""Generate branded icon and installer artwork for JARVIS (run from project root).

Requires Pillow (installed in the dev venv). Produces:
  resources/icons/icon.png (512), icon.ico (multi-size),
  installerSidebar.bmp (164x314), installerHeader.bmp (150x57)
  frontend/public/jarvis-logo.png (256) for documentation
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
ICONS = ROOT / "resources" / "icons"
FONTS = ROOT / "resources" / "fonts"
ICONS.mkdir(parents=True, exist_ok=True)
FONTS.mkdir(parents=True, exist_ok=True)

CYAN = (0, 240, 255)
BRIGHT = (228, 247, 255)
NAVY = (3, 11, 22)
PANEL = (7, 22, 37)
BLUE = (0, 119, 255)


def font(size: int):
    for name in ("Orbitron.ttf", "Orbitron-Variable.ttf"):
        p = FONTS / name
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                pass
    return ImageFont.load_default()


def draw_logo(size: int = 1024) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = size
    c = s // 2
    # Rounded navy background
    d.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * 0.2), fill=NAVY + (255,))
    # Outer glow rings
    for r, w, a in ((int(s * 0.43), int(s * 0.018), 150), (int(s * 0.36), int(s * 0.008), 190), (int(s * 0.30), int(s * 0.006), 110)):
        d.ellipse([c - r, c - r, c + r, c + r], outline=CYAN + (a,), width=w)
    # Dashed ring segments
    for i in range(24):
        a0 = i * 15
        r = int(s * 0.40)
        d.arc([c - r, c - r, c + r, c + r], a0, a0 + 7, fill=CYAN + (220,), width=int(s * 0.008))
    # Arc-reactor style diamond petals
    def petal(angle_deg: float, length: float, width: float):
        ang = math.radians(angle_deg)
        tip = (c + math.cos(ang) * length, c + math.sin(ang) * length)
        base = length * 0.28
        left = (c + math.cos(ang - 0.55) * base, c + math.sin(ang - 0.55) * base)
        right = (c + math.cos(ang + 0.55) * base, c + math.sin(ang + 0.55) * base)
        mid_l = (c + math.cos(ang - 0.42) * width * 0.62, c + math.sin(ang - 0.42) * width * 0.62)
        mid_r = (c + math.cos(ang + 0.42) * width * 0.62, c + math.sin(ang + 0.42) * width * 0.62)
        poly = [tip, mid_l, left, (c, c), right, mid_r]
        d.polygon(poly, fill=PANEL + (255,), outline=CYAN + (255,))
        d.line(poly + [tip], fill=CYAN + (255,), width=int(s * 0.014), joint="curve")

    for ang in (0, 90, 180, 270):
        petal(ang, s * 0.33, s * 0.2)
    # Bright inner core with glow
    glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    r = int(s * 0.055)
    gd.ellipse([c - r, c - r, c + r, c + r], fill=CYAN + (255,))
    glow = glow.filter(ImageFilter.GaussianBlur(int(s * 0.028)))
    img = Image.alpha_composite(img, glow)
    d = ImageDraw.Draw(img)
    r2 = int(s * 0.035)
    d.ellipse([c - r2, c - r2, c + r2, c + r2], fill=BRIGHT + (255,))
    return img


def sidebar_image() -> Image.Image:
    w, h = 164, 314
    img = Image.new("RGB", (w, h), NAVY)
    px = img.load()
    for y in range(h):
        for x in range(w):
            t = y / h
            vx = (x - w / 2) / (w / 2)
            glow = max(0.0, 1.0 - (vx * vx * 0.9 + (t - 0.45) ** 2 * 3.0))
            r = int(3 + 0 * t + 0 * glow)
            g = int(11 + 45 * glow + 20 * (1 - t))
            b = int(22 + 65 * glow + 28 * (1 - t))
            px[x, y] = (min(255, r), min(255, g), min(255, b))
    d = ImageDraw.Draw(img, "RGBA")
    # grid
    for x in range(0, w, 18):
        d.line([(x, 0), (x, h)], fill=CYAN + (16,), width=1)
    for y in range(0, h, 18):
        d.line([(0, y), (w, y)], fill=CYAN + (16,), width=1)
    s = 96
    logo = draw_logo(512).resize((s, s), Image.LANCZOS)
    img.paste(logo, ((w - s) // 2, 44), logo)
    f_big = font(19)
    f_small = font(8)
    for i, ch in enumerate("J.A.R.V.I.S."):
        pass
    lines = ["J.A.R.V.I.S.", "AI DESKTOP ASSISTANT", "CLICKLYTICS"]
    y = 164
    for i, text in enumerate(lines):
        f = f_big if i == 0 else f_small
        try:
            bbox = d.textbbox((0, 0), text, font=f)
            tw = bbox[2] - bbox[0]
        except Exception:
            tw = 0
        d.text(((w - tw) // 2, y), text, font=f, fill=BRIGHT if i == 0 else CYAN + (220,))
        y += 28 if i == 0 else 18
    d.line([(24, 242), (w - 24, 242)], fill=CYAN + (90,), width=1)
    d.text((28, 252), "JUST A RATHER VERY", font=f_small, fill=(135, 169, 196))
    d.text((28, 264), "INTELLIGENT SYSTEM", font=f_small, fill=(135, 169, 196))
    d.rectangle([0, 0, w - 1, h - 1], outline=CYAN + (80,), width=1)
    return img


def header_image() -> Image.Image:
    w, h = 150, 57
    img = Image.new("RGB", (w, h), NAVY)
    d = ImageDraw.Draw(img, "RGBA")
    for x in range(w):
        t = x / w
        d.line([(x, 0), (x, h)], fill=(int(3 + 0 * t), int(11 + 22 * t), int(22 + 40 * t)))
    logo = draw_logo(512).resize((40, 40), Image.LANCZOS)
    img.paste(logo, (8, 8), logo)
    f = font(11)
    d.text((54, 14), "J.A.R.V.I.S.", font=f, fill=BRIGHT)
    f2 = font(6)
    d.text((54, 31), "INSTALLER · 2.0.0", font=f2, fill=CYAN + (220,))
    d.line([(0, h - 1), (w, h - 1)], fill=CYAN + (180,), width=2)
    return img


def main() -> None:
    logo = draw_logo(1024)
    logo.resize((512, 512), Image.LANCZOS).save(ICONS / "icon.png")
    logo.resize((256, 256), Image.LANCZOS).save(ROOT / "frontend" / "public" / "jarvis-logo.png")
    ico_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    logo.resize((256, 256), Image.LANCZOS).save(ICONS / "icon.ico", format="ICO", sizes=ico_sizes)
    sidebar_image().save(ICONS / "installerSidebar.bmp", format="BMP")
    header_image().save(ICONS / "installerHeader.bmp", format="BMP")
    print("Generated icons and installer artwork in", ICONS)


if __name__ == "__main__":
    main()
