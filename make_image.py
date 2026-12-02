import json
import os
import re
import urllib.request
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

# =====================================
# SETTINGS  (square card, like the sample)
# =====================================

W, H = 1080, 1080
PHOTO_H = 735            # photo height (panel curve covers the bottom part)
PANEL_EDGE_Y = 690       # panel top at left/right edges
PANEL_SAG = 32           # how much the centre of the panel curves down
FOOTER_Y = 982           # red footer starts here

NAVY_TOP = (6, 14, 44)
NAVY_BOTTOM = (10, 26, 72)
RED = (214, 18, 24)
RED_DARK = (170, 10, 16)
YELLOW = (255, 221, 0)
WHITE = (255, 255, 255)

FOOTER_LEFT = "पूरा समाचार कमेन्टमा"
FOOTER_MID = "ilovechitwan"
FOOTER_RIGHT = "सधै समाचार, सत्य समाचार"

NEWS_FILE = Path("news.json")
STATE_FILE = Path("published_news.json")
IMAGE_DIR = Path("news_images")
IMAGE_DIR.mkdir(exist_ok=True)

NEPALI_BOLD = [
    "fonts/Mukta-Bold.ttf",
    "fonts/NotoSansDevanagari-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
    "/usr/share/fonts/truetype/lohit-devanagari/Lohit-Devanagari.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
NEPALI_REG = [
    "fonts/Mukta-SemiBold.ttf",
    "fonts/NotoSansDevanagari-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
] + NEPALI_BOLD
ENGLISH_BOLD = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
HEADLINE_STROKE = 0   # headline lai bold banaune (0 = normal, 3 = aru bold)
HEADLINE_FONT = ["fonts/Mukta-ExtraBold.ttf"] + NEPALI_BOLD

_font_cache = {}


def font(paths, size):
    key = (tuple(paths), size)
    if key in _font_cache:
        return _font_cache[key]
    for p in paths:
        if os.path.exists(p):
            try:
                f = ImageFont.truetype(p, size, layout_engine=ImageFont.Layout.RAQM)
            except Exception:
                f = ImageFont.truetype(p, size)
            _font_cache[key] = f
            return f
    f = ImageFont.load_default()
    _font_cache[key] = f
    return f


# =====================================
# NEPALI DATE  ->  "८ मंसिर २०८३, मंगलबार"
# =====================================

MONTHS = ["बैशाख", "जेठ", "असार", "साउन", "भदौ", "असोज",
          "कात्तिक", "मंसिर", "पुष", "माघ", "फागुन", "चैत"]
DIGITS = "०१२३४५६७८९"


def nep_num(v):
    return "".join(DIGITS[int(c)] if c.isdigit() else c for c in str(v))


def nepali_date():
    try:
        import nepali_datetime
        t = nepali_datetime.date.today()
        return f"{nep_num(t.day)} {MONTHS[t.month - 1]} {nep_num(t.year)}"
    except Exception as exc:
        print("DATE ERROR:", exc)
        return ""


# =====================================
# PHOTO
# =====================================

def download_photo(url):
    if not url:
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=25) as r:
            raw = r.read()
        img = Image.open(BytesIO(raw))
        img.load()
        return ImageOps.exif_transpose(img).convert("RGB")
    except Exception as exc:
        print("PHOTO ERROR:", exc)
        return None


def fit_photo(img):
    if img is None:
        img = Image.new("RGB", (W, PHOTO_H), (50, 50, 50))
    return ImageOps.fit(img, (W, PHOTO_H),
                        method=Image.Resampling.LANCZOS,
                        centering=(0.5, 0.30))   # keep faces visible


# =====================================
# HELPERS
# =====================================

def text_w(draw, text, fnt):
    b = draw.textbbox((0, 0), text, font=fnt)
    return b[2] - b[0]


def vgradient(size, top, bottom):
    w, h = size
    base = Image.new("RGB", size, top)
    d = ImageDraw.Draw(base)
    for y in range(h):
        t = y / max(h - 1, 1)
        d.line([(0, y), (w, y)],
               fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return base


def curve_points(step=6):
    """Panel top edge: higher at the sides, lower in the centre."""
    pts = []
    for x in range(0, W + step, step):
        x = min(x, W)
        k = 1 - ((x - W / 2) / (W / 2)) ** 2
        pts.append((x, PANEL_EDGE_Y + PANEL_SAG * k))
    return pts


# =====================================
# DRAW PARTS
# =====================================

def draw_panel(canvas):
    pts = curve_points()
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(pts + [(W, H), (0, H)], fill=255)
    canvas.paste(vgradient((W, H), NAVY_TOP, NAVY_BOTTOM), (0, 0), mask)

    # glowing red line on the curve
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).line(pts, fill=(255, 40, 40, 255), width=16, joint="curve")
    glow = glow.filter(ImageFilter.GaussianBlur(9))
    canvas.alpha_composite(glow)

    d = ImageDraw.Draw(canvas)
    d.line(pts, fill=RED, width=6, joint="curve")

    # soft white-hot highlight in the centre of the line
    hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cy = PANEL_EDGE_Y + PANEL_SAG
    ImageDraw.Draw(hl).ellipse((W // 2 - 140, cy - 4, W // 2 + 140, cy + 4),
                               fill=(255, 190, 170, 200))
    canvas.alpha_composite(hl.filter(ImageFilter.GaussianBlur(5)))


def draw_calendar_icon(d, x, y, s=34):
    """Small calendar icon, top-left corner at (x, y)."""
    d.rounded_rectangle((x, y + 4, x + s, y + s), radius=5, outline=WHITE, width=3)
    d.rectangle((x, y + 4, x + s, y + 13), fill=WHITE)
    d.line((x + 9, y, x + 9, y + 8), fill=WHITE, width=3)
    d.line((x + s - 9, y, x + s - 9, y + 8), fill=WHITE, width=3)
    for r in range(2):
        for c in range(3):
            cx = x + 7 + c * 9
            cy = y + 18 + r * 8
            d.rectangle((cx, cy, cx + 4, cy + 4), fill=WHITE)


def draw_date(canvas):
    date = nepali_date()
    if not date:
        return
    d = ImageDraw.Draw(canvas)
    f = font(NEPALI_BOLD, 30)

    tw = text_w(d, date, f)
    pad_l, icon, gap, pad_r = 20, 34, 18, 26
    bw = pad_l + icon + gap + tw + pad_r
    bx, by, bh = 22, 26, 58

    # pill with a lighter border (like the sample)
    d.rounded_rectangle((bx, by, bx + bw, by + bh), radius=bh // 2,
                        fill=(200, 12, 20), outline=(255, 90, 90), width=2)
    draw_calendar_icon(d, bx + pad_l, by + (bh - icon) // 2 - 1, icon)
    d.text((bx + pad_l + icon + gap, by + bh // 2 + 1), date,
           font=f, fill=WHITE, anchor="lm")


def split_two_lines(draw, title):
    """Largest font size where the title fits on two balanced lines."""
    words = title.split()
    max_w = 985

    if len(words) < 2:
        for size in range(96, 40, -2):
            f = font(HEADLINE_FONT, size)
            if text_w(draw, title, f) <= max_w:
                return title, "", f
        return title, "", font(HEADLINE_FONT, 40)

    for size in range(96, 36, -2):
        f = font(HEADLINE_FONT, size)
        best, best_score = None, float("inf")
        for i in range(1, len(words)):
            a, b = " ".join(words[:i]), " ".join(words[i:])
            wa, wb = text_w(draw, a, f), text_w(draw, b, f)
            if wa <= max_w and wb <= max_w:
                score = abs(wa - wb)
                if score < best_score:
                    best, best_score = (a, b, f), score
        if best:
            return best

    f = font(HEADLINE_FONT, 36)
    return " ".join(words[:-1]), words[-1], f


def draw_headline(canvas, title):
    d = ImageDraw.Draw(canvas)
    first, second, f = split_two_lines(d, title)

    y1, y2 = 800, 898
    if not second:
        y1 = 850

    # soft shadow for readability
    for (txt, y, col) in ((first, y1, WHITE), (second, y2, YELLOW)):
        if not txt:
            continue
        d.text((W // 2 + 3, y + 4), txt, font=f, fill=(0, 0, 0), anchor="mm")
        d.text((W // 2, y), txt, font=f, fill=col, anchor="mm",
               stroke_width=HEADLINE_STROKE, stroke_fill=col)


def draw_facebook_icon(d, cx, cy, r=27):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(24, 119, 242))
    # "f" letter: thick white shape drawn with text, bottom-right aligned
    d.text((cx + 6, cy + r - 2), "f", font=font(ENGLISH_BOLD, 46), fill=WHITE, anchor="ms")


def draw_footer(canvas):
    # red footer bar with gradient
    bar = vgradient((W, H - FOOTER_Y), (225, 20, 28), RED_DARK)
    canvas.paste(bar, (0, FOOTER_Y))

    # glowing top edge
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).line((0, FOOTER_Y, W, FOOTER_Y), fill=(255, 60, 60, 255), width=10)
    canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(7)))

    d = ImageDraw.Draw(canvas)
    d.line((0, FOOTER_Y + 1, W, FOOTER_Y + 1), fill=(255, 120, 110), width=2)

    mid_y = FOOTER_Y + (H - FOOTER_Y) // 2 + 2     # centre line of the footer
    baseline = mid_y + 12                          # ONE common baseline for all 3 texts

    # three equal columns
    col = W // 3
    div1, div2 = col, col * 2
    centers = (col // 2, col + col // 2, 2 * col + col // 2)

    for x in (div1, div2):
        d.line((x, FOOTER_Y + 24, x, H - 24), fill=WHITE, width=3)

    # one common font size for left + right text (shrinks only if needed)
    max_w = col - 50
    size = 34
    while size > 20:
        f_left = font(NEPALI_BOLD, size)
        f_right = font(NEPALI_REG, size)
        if (text_w(d, FOOTER_LEFT, f_left) <= max_w
                and text_w(d, FOOTER_RIGHT, f_right) <= max_w):
            break
        size -= 1

    # LEFT
    d.text((centers[0], baseline), FOOTER_LEFT, font=f_left, fill=WHITE, anchor="ms")

    # MIDDLE: facebook icon + page name (same font family as the rest)
    f_mid = font(NEPALI_BOLD, size + 2)
    r = 27
    gap = 14
    tw = text_w(d, FOOTER_MID, f_mid)
    total = 2 * r + gap + tw
    start = centers[1] - total // 2
    draw_facebook_icon(d, start + r, mid_y, r)
    d.text((start + 2 * r + gap, baseline), FOOTER_MID, font=f_mid, fill=WHITE, anchor="ls")

    # RIGHT
    d.text((centers[2], baseline), FOOTER_RIGHT, font=f_right, fill=WHITE, anchor="ms")


# =====================================
# CREATE CARD
# =====================================

def create_card(article, index):
    title = (article.get("title") or "").strip()
    if not title:
        return False

    canvas = Image.new("RGBA", (W, H), NAVY_TOP + (255,))

    photo = fit_photo(download_photo(article.get("image_url", "")))
    canvas.paste(photo.convert("RGBA"), (0, 0))

    draw_panel(canvas)
    draw_date(canvas)
    draw_headline(canvas, title)
    draw_footer(canvas)

    output = IMAGE_DIR / f"news_{index:02d}.jpg"
    canvas.convert("RGB").save(output, "JPEG", quality=95, optimize=True,
                               progressive=True, subsampling=0)
    print("NEWS CARD SAVED:", output)
    return True


# =====================================
# MAIN
# =====================================

def main():
    if not NEWS_FILE.exists():
        raise FileNotFoundError("news.json not found")

    data = json.loads(NEWS_FILE.read_text(encoding="utf-8"))
    articles = data.get("articles", [])
    if not articles:
        print("No news available")
        return

    published = []
    if STATE_FILE.exists():
        try:
            published = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            published = []

    done = {x.get("link") for x in published if isinstance(x, dict)}

    for old in IMAGE_DIR.glob("news_*.jpg"):
        old.unlink()

    made = 0
    for index, article in enumerate(articles, start=1):
        link = (article.get("link") or "").split("#")[0].rstrip("/")
        if not link or link in done:
            continue
        try:
            if create_card(article, index):
                made += 1
        except Exception as exc:
            print("CARD ERROR:", index, exc)

    print("NEW CARDS CREATED:", made)


if __name__ == "__main__":
    main()
