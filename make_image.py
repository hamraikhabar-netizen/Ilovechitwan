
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
FB_BLUE = (24, 119, 242)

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
            response = requests.get(url, timeout=45)
            response.raise_for_status()

            with open(path, "wb") as f:
                f.write(response.content)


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

    day = nepali_digits(nd.day)
    month = MONTHS[nd.month - 1]
    year = nepali_digits(nd.year)

    return f"{day} {month} {year}"


def cover(im, size):
    """Slight zoom and crop of outer photo edges."""

    im = im.convert("RGB")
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
                (
                    x + xx - 1,
                    y + yy - 1,
                    x + xx + 1,
                    y + yy + 1
                ),
                fill=WHITE
            )


def draw_date(draw):
    date_text = nepali_date()
    date_font = font("Bold", 39)

    text_width = draw.textlength(date_text, font=date_font)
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


def draw_curved_divider(draw):
    """Curved red separator and navy headline panel."""

    curve = []

    for x in range(0, S + 1, 6):
        n = (x - S / 2) / (S / 2)
        y = 1000 + 48 * (1 - n * n)
        curve.append((x, int(y)))

    panel = curve + [(S, S), (0, S)]

    draw.polygon(panel, fill=NAVY)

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


def draw_footer(draw):
    """
    Footer:
    पूरा समाचार कमेन्टमा | Facebook icon + ilovechitwan |
    सधै खबर, सत्य खबर

    All elements centered horizontally and vertically
    inside the red footer area.
    """

    FOOTER_TOP = 1400
    FOOTER_BOTTOM = S

    draw.rectangle(
        (0, FOOTER_TOP, S, FOOTER_BOTTOM),
        fill=RED
    )

    text1 = "पूरा समाचार कमेन्टमा"
    text2 = "ilovechitwan"
    text3 = "सधै खबर, सत्य खबर"

    separator = "|"

    fb_size = 54
    icon_gap = 10
    gap = 18

    # Initial font sizes
    size1 = 46
    size2 = 50
    size3 = 47

    sep_size = 44
    fb_font_size = 62

    while True:
        f1 = font("Bold", size1)
        f2 = font("ExtraBold", size2)
        f3 = font("ExtraBold", size3)
        fs = font("Bold", sep_size)
        ff = font("ExtraBold", fb_font_size)

        w1 = draw.textlength(text1, font=f1)
        w2 = draw.textlength(text2, font=f2)
        w3 = draw.textlength(text3, font=f3)
        ws = draw.textlength(separator, font=fs)

        total = (
            w1 + gap
            + ws + gap
            + fb_size + icon_gap + w2
            + gap + ws + gap
            + w3
        )

        if total <= S - 70:
            break

        size1 -= 2
        size2 -= 2
        size3 -= 2
        sep_size -= 2
        fb_font_size -= 2

        if size1 < 26:
            break

    # Exact horizontal center
    x = (S - total) / 2

    # Exact vertical center of red footer
    center_y = (FOOTER_TOP + FOOTER_BOTTOM) / 2

    def draw_centered_text(xpos, text, fnt, color):
        bbox = draw.textbbox((0, 0), text, font=fnt)

        text_h = bbox[3] - bbox[1]

        ypos = center_y - text_h / 2 - bbox[1]

        draw.text(
            (xpos, ypos),
            text,
            font=fnt,
            fill=color
        )

    # 1. पूरा समाचार कमेन्टमा
    draw_centered_text(
        x,
        text1,
        f1,
        WHITE
    )

    x += w1 + gap

    # 2. First separator
    draw_centered_text(
        x,
        separator,
        fs,
        WHITE
    )

    x += ws + gap

    # 3. Facebook blue circular icon
    icon_y = center_y - fb_size / 2

    draw.ellipse(
        (
            x,
            icon_y,
            x + fb_size,
            icon_y + fb_size
        ),
        fill=FB_BLUE
    )

    # Facebook f centered inside circle
    fb_bbox = draw.textbbox((0, 0), "f", font=ff)

    fb_w = fb_bbox[2] - fb_bbox[0]
    fb_h = fb_bbox[3] - fb_bbox[1]

    fb_x = x + (fb_size - fb_w) / 2 - fb_bbox[0]
    fb_y = center_y - fb_h / 2 - fb_bbox[1] - 1

    draw.text(
        (fb_x, fb_y),
        "f",
        font=ff,
        fill=WHITE
    )

    x += fb_size + icon_gap

    # 4. Facebook page name
    draw_centered_text(
        x,
        text2,
        f2,
        WHITE
    )

    x += w2 + gap

    # 5. Second separator
    draw_centered_text(
        x,
        separator,
        fs,
        WHITE
    )

    x += ws + gap

    # 6. Slogan
    draw_centered_text(
        x,
        text3,
        f3,
        YELLOW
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

    # News photo
    card.paste(
        cover(photo, (S, PHOTO_H)),
        (0, 0)
    )

    draw = ImageDraw.Draw(card)

    # Nepali date
    draw_date(draw)

    # Curved photo/headline divider
    draw_curved_divider(draw)

    # News headline
    draw_headline(draw, title)

    # Centered footer
    draw_footer(draw)

    # Save image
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
