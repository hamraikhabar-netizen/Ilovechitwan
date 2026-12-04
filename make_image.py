
#!/usr/bin/env python3
"""Square Hamro Chitwan news card with curved photo divider and improved footer."""

import os
import requests
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFont, ImageOps

S = 1536
PHOTO_H = 1050
NAVY = (10, 25, 90)
RED = (200, 20, 30)
YELLOW = (255, 214, 0)

LOGO = os.getenv(
    "LOGO_FILE",
    "assets/file_00000000b28c8208bbcc5d31991825cf.png"
)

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
            response = requests.get(url, timeout=45)
            response.raise_for_status()

            with open(path, "wb") as f:
                f.write(response.content)


def font_path(weight="ExtraBold"):
    return os.path.join(FONT_DIR, f"Mukta-{weight}.ttf")


def font(weight, size):
    try:
        return ImageFont.truetype(font_path(weight), size)
    except Exception:
        return ImageFont.load_default()


MONTHS = [
    "बैशाख", "जेठ", "असार", "साउन",
    "भदौ", "असोज", "कात्तिक", "मंसिर",
    "पुस", "माघ", "फागुन", "चैत"
]


def nepali_digits(value):
    """Convert English digits into Nepali digits."""
    english = "0123456789"
    nepali = "०१२३४५६७८९"
    return str(value).translate(str.maketrans(english, nepali))


def nepali_date():
    """Return the current Bikram Sambat date."""
    try:
        import nepali_datetime

        nd = nepali_datetime.date.today()

        day = nepali_digits(nd.day)
        month = MONTHS[nd.month - 1]
        year = nepali_digits(nd.year)

        return f"{day} {month} {year}"

    except Exception as exc:
        raise RuntimeError(
            "नेपाली मिति देखाउन nepali-datetime package आवश्यक छ। "
            "requirements.txt मा nepali-datetime थप्नुहोस्।"
        ) from exc


def cover(im, size):
    return ImageOps.fit(
        im.convert("RGB"),
        size,
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.42)
    )


def wrap_text(draw, text, fnt, max_width):
    words = (text or "").split()
    lines = []
    line = ""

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
    """Small white calendar icon."""
    draw.rounded_rectangle(
        (x, y, x + 36, y + 36),
        radius=5,
        outline="white",
        width=4
    )

    draw.line(
        (x + 2, y + 11, x + 34, y + 11),
        fill="white",
        width=4
    )

    draw.line(
        (x + 9, y - 4, x + 9, y + 7),
        fill="white",
        width=5
    )

    draw.line(
        (x + 27, y - 4, x + 27, y + 7),
        fill="white",
        width=5
    )

    for yy in (19, 27):
        for xx in (10, 18, 26):
            draw.rectangle(
                (x + xx - 1, y + yy - 1, x + xx + 1, y + yy + 1),
                fill="white"
            )


def draw_curved_panel(draw):
    """
    Draw a navy panel with a gentle curved upper edge.
    The center of the curve drops slightly lower than the sides.
    """
    points = []

    for x in range(0, S + 1, 8):
        normalized = (x - S / 2) / (S / 2)

        # Gentle downward curve in the middle.
        y = 1025 + 55 * (1 - normalized ** 2)

        points.append((x, int(y)))

    points.extend([
        (S, S),
        (0, S)
    ])

    draw.polygon(points, fill=NAVY)


def draw_centered_text(draw, text, y, fnt, fill):
    width = draw.textlength(text, font=fnt)
    x = (S - width) / 2

    draw.text(
        (x + 2, y + 3),
        text,
        font=fnt,
        fill=(80, 0, 0)
    )

    draw.text(
        (x, y),
        text,
        font=fnt,
        fill=fill
    )


def make_card(title, photo, out):
    ensure_fonts()

    if photo is None:
        raise ValueError(
            "Photo is required; cards without a real news photo must be skipped."
        )

    if not isinstance(photo, Image.Image):
        photo = Image.open(photo)

    card = Image.new("RGB", (S, S), NAVY)

    # Photo background.
    card.paste(
        cover(photo, (S, PHOTO_H)),
        (0, 0)
    )

    d = ImageDraw.Draw(card)

    # Curved navy headline panel.
    draw_curved_panel(d)

    # Headline text.
    max_width = S - 115
    size = 112

    while size >= 70:
        fnt = font("ExtraBold", size)
        lines = wrap_text(d, title, fnt, max_width)

        if len(lines) <= 2:
            break

        size -= 4

    lines = wrap_text(
        d,
        title,
        font("ExtraBold", size),
        max_width
    )

    while len(lines) > 3 and size > 62:
        size -= 2
        lines = wrap_text(
            d,
            title,
            font("ExtraBold", size),
            max_width
        )

    lines = lines[:3]

    fnt = font("ExtraBold", size)
    line_h = int(size * 1.28)
    total_h = line_h * len(lines)

    y = 1050 + (350 - total_h) // 2

    for i, line in enumerate(lines):
        width = d.textlength(line, font=fnt)
        x = (S - width) / 2

        d.text(
            (x + 4, y + 5),
            line,
            font=fnt,
            fill=(0, 0, 0)
        )

        d.text(
            (x, y),
            line,
            font=fnt,
            fill="white" if i == 0 else YELLOW
        )

        y += line_h

    # Small Nepali date badge at top-left.
    date_text = nepali_date()
    date_font = font("Bold", 38)

    pill_w = int(d.textlength(date_text, font=date_font)) + 125

    d.rounded_rectangle(
        (32, 38, 32 + pill_w, 112),
        radius=38,
        fill=RED
    )

    draw_calendar(d, 54, 59)

    d.text(
        (105, 47),
        date_text,
        font=date_font,
        fill="white"
    )

    # Red footer.
    d.rectangle(
        (0, 1400, S, S),
        fill=RED
    )

    # First footer line: page name + comment instruction.
    footer_font = font("ExtraBold", 55)

    footer_text = "ilovechitwan  |  पूरा समाचार कमेन्टमा"

    draw_centered_text(
        d,
        footer_text,
        1405,
        footer_font,
        "white"
    )

    # Second footer line: larger slogan.
    slogan_font = font("ExtraBold", 51)

    slogan = "सधै खबर, सत्य खबर"

    draw_centered_text(
        d,
        slogan,
        1470,
        slogan_font,
        YELLOW
    )

    # Save card.
    os.makedirs(
        os.path.dirname(out) or ".",
        exist_ok=True
    )

    card.save(
        out,
        format="PNG",
        optimize=True
    )

    return out
