
#!/usr/bin/env python3
"""Hamro Chitwan square news card."""

import os
import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps

S = 1536
PHOTO_H = 1050

NAVY = (10, 25, 90)
RED = (200, 20, 30)
YELLOW = (255, 214, 0)
WHITE = (255, 255, 255)

FONT_DIR = "assets/fonts"
os.makedirs(FONT_DIR, exist_ok=True)

FONT_URLS = {
    "Mukta-ExtraBold.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/mukta/Mukta-ExtraBold.ttf",
    "Mukta-Bold.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/mukta/Mukta-Bold.ttf",
    "Mukta-SemiBold.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/mukta/Mukta-SemiBold.ttf",
}

MONTHS = [
    "बैशाख", "जेठ", "असार", "साउन",
    "भदौ", "असोज", "कात्तिक", "मंसिर",
    "पुस", "माघ", "फागुन", "चैत"
]


def ensure_fonts():
    for name, url in FONT_URLS.items():
        path = os.path.join(FONT_DIR, name)

        if not os.path.exists(path):
            r = requests.get(url, timeout=45)
            r.raise_for_status()

            with open(path, "wb") as f:
                f.write(r.content)


def font(weight, size):
    path = os.path.join(FONT_DIR, f"Mukta-{weight}.ttf")
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def nepali_digits(value):
    return str(value).translate(
        str.maketrans("0123456789", "०१२३४५६७८९")
    )


def nepali_date():
    import nepali_datetime

    nd = nepali_datetime.date.today()

    return (
        f"{nepali_digits(nd.day)} "
        f"{MONTHS[nd.month - 1]} "
        f"{nepali_digits(nd.year)}"
    )


def cover(im, size):
    """
    Fill photo area and crop a little from outer edges.
    This can remove some edge logos/text, but cannot
    reliably remove text or watermarks in the middle.
    """
    im = im.convert("RGB")

    # Slight zoom for trimming unwanted edge content.
    w, h = im.size
    im = im.resize(
        (int(w * 1.07), int(h * 1.07)),
        Image.Resampling.LANCZOS
    )

    return ImageOps.fit(
        im,
        size,
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.45)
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
    draw.rounded_rectangle(
        (x, y, x + 38, y + 38),
        radius=5,
        outline=WHITE,
        width=4
    )

    draw.line(
        (x + 2, y + 11, x + 36, y + 11),
        fill=WHITE,
        width=4
    )

    draw.line(
        (x + 10, y - 4, x + 10, y + 7),
        fill=WHITE,
        width=5
    )

    draw.line(
        (x + 28, y - 4, x + 28, y + 7),
        fill=WHITE,
        width=5
    )

    for yy in (20, 28):
        for xx in (11, 19, 27):
            draw.rectangle(
                (x + xx - 1, y + yy - 1,
                 x + xx + 1, y + yy + 1),
                fill=WHITE
            )


def draw_curved_divider(draw):
    """Curved red separator and navy headline panel."""

    curve = []

    for x in range(0, S + 1, 6):
        n = (x - S / 2) / (S / 2)

        # Center dips gently down, like the reference image.
        y = 1000 + 48 * (1 - n * n)

        curve.append((x, int(y)))

    panel = curve + [
        (S, S),
        (0, S)
    ]

    draw.polygon(panel, fill=NAVY)

    # Red curved separator.
    draw.line(
        curve,
        fill=RED,
        width=9,
        joint="curve"
    )


def draw_headline(draw, title):
    max_width = S - 130
    size = 112

    while size >= 68:
        fnt = font("ExtraBold", size)
        lines = wrap_text(draw, title, fnt, max_width)

        if len(lines) <= 2:
            break

        size -= 4

    fnt = font("ExtraBold", size)
    lines = wrap_text(draw, title, fnt, max_width)

    while len(lines) > 3 and size > 62:
        size -= 2
        fnt = font("ExtraBold", size)
        lines = wrap_text(draw, title, fnt, max_width)

    lines = lines[:3]
    line_h = int(size * 1.27)
    total_h = line_h * len(lines)

    y = 1065 + (325 - total_h) // 2

    for i, line in enumerate(lines):
        width = draw.textlength(line, font=fnt)
        x = (S - width) / 2

        color = WHITE if i == 0 else YELLOW

        draw.text(
            (x + 4, y + 5),
            line,
            font=fnt,
            fill=(0, 0, 0)
        )

        draw.text(
            (x, y),
            line,
            font=fnt,
            fill=color
        )

        y += line_h


def fit_font(draw, text, weight, max_size, min_size, max_width):
    for size in range(max_size, min_size - 1, -2):
        fnt = font(weight, size)

        if draw.textlength(text, font=fnt) <= max_width:
            return fnt

    return font(weight, min_size)


def draw_footer(draw):
    # Red footer background.
    draw.rectangle(
        (0, 1400, S, S),
        fill=RED
    )

    # Three equal footer sections.
    col1_center = 256
    col2_center = 768
    col3_center = 1280

    # Section 1: पूरा समाचार कमेन्टमा
    text1 = "पूरा समाचार कमेन्टमा"
    f1 = fit_font(
        draw, text1, "Bold", 52, 38, 460
    )

    w1 = draw.textlength(text1, font=f1)

    draw.text(
        (col1_center - w1 / 2, 1445),
        text1,
        font=f1,
        fill=WHITE
    )

    # Section 2: Facebook icon + ilovechitwan
    icon_x = 555
    icon_y = 1445
    icon_size = 65

    draw.ellipse(
        (
            icon_x,
            icon_y,
            icon_x + icon_size,
            icon_y + icon_size
        ),
        fill=(24, 119, 242)
    )

    fb_font = font("ExtraBold", 67)

    draw.text(
        (icon_x + 19, icon_y - 10),
        "f",
        font=fb_font,
        fill=WHITE
    )

    page_text = "ilovechitwan"
    page_font = fit_font(
        draw, page_text, "Bold", 48, 36, 300
    )

    draw.text(
        (icon_x + 82, 1450),
        page_text,
        font=page_font,
        fill=WHITE
    )

    # Section 3: Slogan
    slogan = "सधै खबर, सत्य खबर"

    slogan_font = fit_font(
        draw, slogan, "Bold", 49, 36, 475
    )

    slogan_width = draw.textlength(
        slogan,
        font=slogan_font
    )

    draw.text(
        (col3_center - slogan_width / 2, 1450),
        slogan,
        font=slogan_font,
        fill=WHITE
    )

    # White separators between the three sections.
    draw.line(
        (512, 1435, 512, 1510),
        fill=WHITE,
        width=3
    )

    draw.line(
        (1024, 1435, 1024, 1510),
        fill=WHITE,
        width=3
    )


def draw_date(draw):
    date_text = nepali_date()
    date_font = font("Bold", 39)

    text_width = draw.textlength(
        date_text,
        font=date_font
    )

    pill_width = int(text_width + 115)

    draw.rounded_rectangle(
        (32, 38, 32 + pill_width, 125),
        radius=44,
        fill=RED
    )

    draw_calendar(draw, 55, 63)

    draw.text(
        (110, 48),
        date_text,
        font=date_font,
        fill=WHITE
    )


def make_card(title, photo, out):
    ensure_fonts()

    if photo is None:
        raise ValueError(
            "Photo is required. Cards without a real news photo must be skipped."
        )

    if not isinstance(photo, Image.Image):
        photo = Image.open(photo)

    card = Image.new(
        "RGB",
        (S, S),
        NAVY
    )

    # Photo area.
    card.paste(
        cover(photo, (S, PHOTO_H)),
        (0, 0)
    )

    draw = ImageDraw.Draw(card)

    # Date badge.
    draw_date(draw)

    # Curved photo/headline boundary.
    draw_curved_divider(draw)

    # Headline.
    draw_headline(draw, title)

    # Footer.
    draw_footer(draw)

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
