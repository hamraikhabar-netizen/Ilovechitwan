#!/usr/bin/env python3
"""Square Hamro Chitwan news card matching the supplied reference."""
import os, re, requests
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFont, ImageOps

S = 1536
PHOTO_H = 1050
NAVY = (10, 25, 90)
RED = (200, 20, 30)
YELLOW = (255, 214, 0)
LOGO = os.getenv("LOGO_FILE", "assets/file_00000000b28c8208bbcc5d31991825cf.png")
FONT_DIR = "assets/fonts"
os.makedirs(FONT_DIR, exist_ok=True)

FONT_URLS = {
    "Mukta-ExtraBold.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/mukta/Mukta-ExtraBold.ttf",
    "Mukta-Bold.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/mukta/Mukta-Bold.ttf",
    "Mukta-SemiBold.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/mukta/Mukta-SemiBold.ttf",
}
def ensure_fonts():
    for name, url in FONT_URLS.items():
        path = os.path.join(FONT_DIR, name)
        if not os.path.exists(path):
            r = requests.get(url, timeout=45)
            r.raise_for_status()
            with open(path, "wb") as f:
                f.write(r.content)

def font_path(weight="ExtraBold"):
    return os.path.join(FONT_DIR, f"Mukta-{weight}.ttf")

def font(weight, size):
    try:
        return ImageFont.truetype(font_path(weight), size)
    except Exception:
        return ImageFont.load_default()

MONTHS = ["बैशाख", "जेठ", "असार", "साउन", "भदौ", "असोज",
          "कात्तिक", "मंसिर", "पुस", "माघ", "फागुन", "चैत"]

def nepali_date():
    try:
        import nepali_datetime
        nd = nepali_datetime.date.today()
        return f"{nd.day} {MONTHS[nd.month-1]} {nd.year}"
    except Exception:
        # Keep a readable date if the optional Nepali calendar package is unavailable.
        return datetime.now(timezone(timedelta(hours=5, minutes=45))).strftime("%d-%m-%Y")

def cover(im, size):
    return ImageOps.fit(im.convert("RGB"), size, method=Image.Resampling.LANCZOS,
                        centering=(0.5, 0.42))

def wrap_text(draw, text, fnt, max_width):
    words = (text or "").split()
    lines, line = [], ""
    for word in words:
        trial = word if not line else line + " " + word
        if draw.textlength(trial, font=fnt) <= max_width:
            line = trial
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines

def draw_calendar(draw, x, y):
    # White calendar pictogram inside the red date pill.
    draw.rounded_rectangle((x, y, x+48, y+48), radius=5, outline="white", width=5)
    draw.line((x+2, y+14, x+46, y+14), fill="white", width=5)
    draw.line((x+12, y-5, x+12, y+8), fill="white", width=6)
    draw.line((x+36, y-5, x+36, y+8), fill="white", width=6)
    for yy in (23, 34):
        for xx in (12, 24, 36):
            draw.rectangle((x+xx-2, y+yy-2, x+xx+2, y+yy+2), fill="white")

def make_card(title, photo, out):
    ensure_fonts()
    if photo is None:
        raise ValueError("Photo is required; cards without a real news photo must be skipped.")
    if not isinstance(photo, Image.Image):
        photo = Image.open(photo)
    card = Image.new("RGB", (S, S), NAVY)
    card.paste(cover(photo, (S, PHOTO_H)), (0, 0))
    d = ImageDraw.Draw(card)

    # Navy headline panel and fine red separator.
    d.rectangle((0, PHOTO_H, S, 1400), fill=NAVY)
    d.line((0, PHOTO_H, S, PHOTO_H), fill=RED, width=7)

    # Keep the first line white and the remaining lines yellow, as in the reference.
    max_width = S - 115
    size = 112
    while size >= 70:
        fnt = font("ExtraBold", size)
        lines = wrap_text(d, title, fnt, max_width)
        if len(lines) <= 2:
            break
        size -= 4
    lines = wrap_text(d, title, font("ExtraBold", size), max_width)
    if len(lines) > 3:
        # Prefer a concise headline rather than clipping important text.
        while len(lines) > 3 and size > 62:
            size -= 2
            lines = wrap_text(d, title, font("ExtraBold", size), max_width)
    lines = lines[:3]
    fnt = font("ExtraBold", size)
    line_h = int(size * 1.28)
    total_h = line_h * len(lines)
    y = PHOTO_H + (350 - total_h) // 2
    for i, line in enumerate(lines):
        w = d.textlength(line, font=fnt)
        x = (S - w) / 2
        d.text((x+4, y+5), line, font=fnt, fill=(0, 0, 0))
        d.text((x, y), line, font=fnt, fill=(255, 255, 255) if i == 0 else YELLOW)
        y += line_h

    # Nepali date badge, top-left.
    date_text = nepali_date()
    date_font = font("Bold", 48)
    pill_w = int(d.textlength(date_text, font=date_font)) + 190
    d.rounded_rectangle((32, 38, 32+pill_w, 132), radius=48, fill=RED)
    draw_calendar(d, 65, 62)
    d.text((140, 42), date_text, font=date_font, fill="white")

    # Red footer, scaled from the reference layout.
    d.rectangle((0, 1400, S, S), fill=RED)
    footer_font = font("Bold", 42)
    d.text((70, 1450), "पूरा समाचार कमेन्टमा", font=footer_font, fill="white")
    d.line((545, 1440, 545, 1510), fill="white", width=3)
    d.ellipse((595, 1443, 665, 1513), fill=(24, 119, 242))
    d.text((614, 1435), "f", font=font("ExtraBold", 68), fill="white")
    d.text((685, 1450), "ilovechitwan", font=font("Bold", 43), fill="white")
    d.line((1080, 1440, 1080, 1510), fill="white", width=3)
    d.text((1110, 1450), "सधै समाचार, सत्य समाचार", font=font("SemiBold", 37), fill="white")

    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    card.save(out, format="PNG", optimize=True)
    return out
