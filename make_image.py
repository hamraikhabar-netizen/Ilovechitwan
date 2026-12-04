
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
            response = requests.get(url, timeout=45)
            response.raise_for_status()

            with open(path, "wb") as f:
                f.write(response.content)


def font(weight, size):
    path = os.path.join(
        FONT_DIR,
        f"Mukta-{weight}.ttf"
    )

    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def nepali_digits(value):
    return str(value).translate(
        str.maketrans(
            "0123456789",
            "०१२३४५६७८९"
        )
    )


def nepali_date():
    import nepali_datetime

    nd = nepali_datetime.date.today()

    day = nepali_digits(nd.day)
    month = MONTHS[nd.month - 1]
    year = nepali_digits(nd.year)

    return f"{day} {month} {year}"


def cover(im, size):
    """
    Slight zoom and crop of outer photo edges.
    This may trim edge logos/text, but cannot reliably
    remove watermarks in the middle of a photo.
    """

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

    draw_calendar(
        draw,
        55,
        63
    )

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

        curve.append(
            (x, int(y))
        )

    panel = curve + [
        (S, S),
        (0, S)
    ]

    draw.polygon(
        panel,
        fill=NAVY
    )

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

        lines = wrap_text(
            draw,
            title,
            fnt,
            max_width
        )

        if len(lines) <= 2:
            break

        size -= 4

    fnt = font("ExtraBold", size)

    lines = wrap_text(
        draw,
        title,
        fnt,
        max_width
    )

    while len(lines) > 3 and size > 62:
        size -= 2

        fnt = font("ExtraBold", size)

        lines = wrap_text(
            draw,
            title,
            fnt,
            max_width
        )

    lines = lines[:3]

    line_h = int(size * 1.27)
    total_h = line_h * len(lines)

    y = 1065 + (325 - total_h) // 2

    for i, line in enumerate(lines):
        width = draw.textlength(
            line,
            font=fnt
        )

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
    """
    Entire footer group centered horizontally and vertically.

    सधै खबर, सत्य खबर | Facebook logo + ilovechitwan |
    Comment icon + पूरा समाचार कमेन्टमा
    """

    draw.rectangle(
        (0, 1400, S, S),
        fill=RED
    )

    slogan = "सधै खबर, सत्य खबर"
    page_name = "ilovechitwan"
    comment = "पूरा समाचार कमेन्टमा"

    f1 = font("ExtraBold", 48)
    f2 = font("ExtraBold", 48)
    f3 = font("ExtraBold", 48)
    sep_font = font("Bold", 44)

    fb_size = 54
    comment_icon_size = 43

    gap = 14
    sep_gap = 16

    separator = "|"

    def measure():
        w1 = draw.textlength(slogan, font=f1)
        w2 = draw.textlength(page_name, font=f2)
        w3 = draw.textlength(comment, font=f3)
        ws = draw.textlength(separator, font=sep_font)

        total = (
            w1 + sep_gap + ws + sep_gap
            + fb_size + gap + w2
            + sep_gap + ws + sep_gap
            + comment_icon_size + gap + w3
        )

        return w1, w2, w3, ws, total

    w1, w2, w3, ws, total = measure()

    # Reduce text sizes if the complete group is too wide
    while total > S - 60 and f1.size > 30:
        f1 = font("ExtraBold", f1.size - 2)
        f2 = font("ExtraBold", f2.size - 2)
        f3 = font("ExtraBold", f3.size - 2)
        sep_font = font(
            "Bold",
            max(28, sep_font.size - 2)
        )

        w1, w2, w3, ws, total = measure()

    # Start position: exact horizontal centering
    x = (S - total) / 2

    # Vertical text alignment
    def text_y(fnt):
        bbox = draw.textbbox(
            (0, 0),
            "अ",
            font=fnt
        )

        return 1450 - (bbox[1] + bbox[3]) // 2

    # 1. Slogan
    draw.text(
        (x, text_y(f1)),
        slogan,
        font=f1,
        fill=YELLOW
    )

    x += w1 + sep_gap

    # Separator 1
    draw.text(
        (x, text_y(sep_font)),
        separator,
        font=sep_font,
        fill=WHITE
    )

    x += ws + sep_gap

    # 2. Facebook logo
    fb_y = 1423

    draw.ellipse(
        (
            x,
            fb_y,
            x + fb_size,
            fb_y + fb_size
        ),
        fill=(24, 119, 242)
    )

    draw.text(
        (x + 15, fb_y - 13),
        "f",
        font=font("ExtraBold", 63),
        fill=WHITE
    )

    x += fb_size + gap

    # Facebook page name
    draw.text(
        (x, text_y(f2)),
        page_name,
        font=f2,
        fill=WHITE
    )

    x += w2 + sep_gap

    # Separator 2
    draw.text(
        (x, text_y(sep_font)),
        separator,
        font=sep_font,
        fill=WHITE
    )

    x += ws + sep_gap

    # 3. Comment icon
    icon_y = 1430

    draw.rounded_rectangle(
        (
            x,
            icon_y,
            x + comment_icon_size,
            icon_y + 38
        ),
        radius=9,
        outline=WHITE,
        width=4
    )

    draw.polygon(
        [
            (x + 10, icon_y + 35),
            (x + 8, icon_y + 47),
            (x + 24, icon_y + 37)
        ],
        fill=WHITE
    )

    x += comment_icon_size + gap

    # Comment text
    draw.text(
        (x, text_y(f3)),
        comment,
        font=f3,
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

    # Footer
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
