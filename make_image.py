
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
    LEFT:
    सधै खबर, सत्य खबर

    CENTRE:
    Facebook logo + ilovechitwan

    RIGHT:
    Comment icon + पूरा समाचार कमेन्टमा

    Separators:
    सधै खबर, सत्य खबर | Facebook | Comment
    """

    draw.rectangle(
        (0, 1400, S, S),
        fill=RED
    )

    slogan = "सधै खबर, सत्य खबर"
    page_name = "ilovechitwan"
    comment = "पूरा समाचार कमेन्टमा"

    separator = "|"

    # Initial font sizes
    left_font = font("ExtraBold", 43)
    page_font = font("ExtraBold", 45)
    right_font = font("ExtraBold", 43)
    sep_font = font("Bold", 42)

    fb_size = 52
    comment_icon_size = 42

    gap = 10
    sep_gap = 14

    def measure():
        left_w = draw.textlength(
            slogan,
            font=left_font
        )

        page_w = draw.textlength(
            page_name,
            font=page_font
        )

        right_w = draw.textlength(
            comment,
            font=right_font
        )

        sep_w = draw.textlength(
            separator,
            font=sep_font
        )

        centre_w = fb_size + gap + page_w

        right_group_w = (
            comment_icon_size + gap + right_w
        )

        total_w = (
            left_w
            + sep_gap + sep_w + sep_gap
            + centre_w
            + sep_gap + sep_w + sep_gap
            + right_group_w
        )

        return (
            left_w,
            page_w,
            right_w,
            sep_w,
            centre_w,
            right_group_w,
            total_w
        )

    values = measure()

    # Reduce font sizes if all sections do not fit
    while values[6] > S - 56 and left_font.size > 28:

        left_font = font(
            "ExtraBold",
            left_font.size - 2
        )

        page_font = font(
            "ExtraBold",
            page_font.size - 2
        )

        right_font = font(
            "ExtraBold",
            right_font.size - 2
        )

        sep_font = font(
            "Bold",
            max(26, sep_font.size - 2)
        )

        values = measure()

    (
        left_w,
        page_w,
        right_w,
        sep_w,
        centre_w,
        right_group_w,
        total_w
    ) = values

    # Facebook group is exactly in the centre
    centre_x = (S - centre_w) / 2
    centre_end = centre_x + centre_w

    # Left slogan starts from left corner
    left_x = 28
    left_end = left_x + left_w

    # Right comment group ends at right corner
    right_x = S - 28 - right_group_w

    # Place first separator between slogan and Facebook group
    gap1 = centre_x - left_end

    sep1_x = left_end + (gap1 - sep_w) / 2

    # Place second separator between Facebook and comment group
    gap2 = right_x - centre_end

    sep2_x = centre_end + (gap2 - sep_w) / 2

    # Keep all text vertically centred in footer
    def text_y(fnt):
        bbox = draw.textbbox(
            (0, 0),
            "अ",
            font=fnt
        )

        text_height = bbox[3] - bbox[1]

        return (
            1468
            - text_height / 2
            - bbox[1]
        )

    # --------------------------------
    # LEFT: सधै खबर, सत्य खबर
    # --------------------------------

    draw.text(
        (left_x, text_y(left_font)),
        slogan,
        font=left_font,
        fill=YELLOW
    )

    # First separator
    draw.text(
        (sep1_x, text_y(sep_font)),
        separator,
        font=sep_font,
        fill=WHITE
    )

    # --------------------------------
    # CENTRE: Facebook logo
    # --------------------------------

    fb_y = 1442

    draw.ellipse(
        (
            centre_x,
            fb_y,
            centre_x + fb_size,
            fb_y + fb_size
        ),
        fill=(24, 119, 242)
    )

    draw.text(
        (centre_x + 14, fb_y - 13),
        "f",
        font=font("ExtraBold", 62),
        fill=WHITE
    )

    # Facebook page name
    draw.text(
        (
            centre_x + fb_size + gap,
            text_y(page_font)
        ),
        page_name,
        font=page_font,
        fill=WHITE
    )

    # Second separator
    draw.text(
        (sep2_x, text_y(sep_font)),
        separator,
        font=sep_font,
        fill=WHITE
    )

    # --------------------------------
    # RIGHT: Comment icon
    # --------------------------------

    icon_x = right_x
    icon_y = 1448

    draw.rounded_rectangle(
        (
            icon_x,
            icon_y,
            icon_x + comment_icon_size,
            icon_y + 37
        ),
        radius=8,
        outline=WHITE,
        width=4
    )

    # Comment bubble tail
    draw.polygon(
        [
            (icon_x + 10, icon_y + 34),
            (icon_x + 8, icon_y + 46),
            (icon_x + 24, icon_y + 36)
        ],
        fill=WHITE
    )

    # Comment text at right corner
    draw.text(
        (
            icon_x + comment_icon_size + gap,
            text_y(right_font)
        ),
        comment,
        font=right_font,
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
