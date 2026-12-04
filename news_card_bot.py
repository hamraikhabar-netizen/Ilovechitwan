import os, re, io, json, math, datetime as dt
import requests, feedparser
import nepali_datetime
from bs4 import BeautifulSoup
from PIL import Image, ImageDraw, ImageFont

FEEDS = {
    "onlinekhabar": "https://www.onlinekhabar.com/feed",
    "setopati": "https://www.setopati.com/feed",
}
PER_RUN = 3
PUBLISHED = "published_news.json"
FB_PAGE_ID = os.environ["FB_PAGE_ID"].strip()
FB_TOKEN = os.environ["FB_PAGE_TOKEN"].strip()
HDR = {"User-Agent": "Mozilla/5.0"}

F_HEAD = "fonts/Mukta-ExtraBold.ttf"   # headline: Mukta ExtraBold
F_BOLD = "fonts/Mukta-Bold.ttf"
F_SEMI = "fonts/Mukta-SemiBold.ttf"

LOGO = "assets/file_00000000b28c8208bbcc5d31991825cf.png"

NAVY = (10, 25, 90)
RED = (200, 20, 30)
YELLOW = (255, 214, 0)

MONTHS = ["बैशाख", "जेठ", "असार", "श्रावण", "भदौ", "असोज",
          "कार्तिक", "मंसिर", "पौष", "माघ", "फागुन", "चैत"]
DIG = str.maketrans("0123456789", "०१२३४५६७८९")


def font(path, size):
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)


def nepali_date():
    now = dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=45)
    n = nepali_datetime.date.from_datetime_date(now.date())
    return f"{n.day} {MONTHS[n.month - 1]} {n.year}".translate(DIG)


# ---------- hashtags (English) ----------
CATS = [
    ("#Politics", ["प्रधानमन्त्री", "मन्त्री", "उपराष्ट्रपति", "राष्ट्रपति", "सांसद",
                   "कांग्रेस", "एमाले", "माओवादी", "संसद", "सरकार", "निर्वाचन", "चुनाव"]),
    ("#Accident", ["दुर्घटना", "मृत्यु", "निधन", "आगलागी", "बाढी", "पहिरो",
                   "भूकम्प", "घाइते", "हत्या"]),
    ("#Sports", ["क्रिकेट", "फुटबल", "खेल", "फ्री फायर", "एथलेटिक्स", "कप",
                 "लिग", "खेलाडी", "भलिबल"]),
    ("#World", ["अमेरिका", "चीन", "भारत", "रुस", "युक्रेन", "इजरायल",
                "पाकिस्तान", "बंगलादेश", "संयुक्त राष्ट्र", "सार्क", "ट्रम्प"]),
    ("#Economy", ["बजेट", "अर्थ", "शेयर", "नेप्से", "सुन", "चाँदी", "रुपैयाँ",
                  "ब्याज", "बैंक", "मूल्य", "महँगी"]),
    ("#Electricity", ["विद्युत", "बिजुली", "कटौती"]),
    ("#Weather", ["मौसम", "वर्षा", "हिमपात", "चिसो", "तापक्रम"]),
    ("#Chitwan", ["चितवन", "भरतपुर"]),
    ("#Entertainment", ["फिल्म", "गायक", "कलाकार", "सिनेमा", "गीत"]),
    ("#Crime", ["प्रहरी", "पक्राउ", "अदालत", "अख्तियार", "भ्रष्टाचार"]),
    ("#Health", ["अस्पताल", "स्वास्थ्य", "डेंगु", "रोग"]),
    ("#Education", ["परीक्षा", "विद्यालय", "विश्वविद्यालय", "शिक्षा", "एसईई"]),
]


def make_hashtags(title, summary=""):
    text = title + " " + summary
    tags = []
    for tag, keys in CATS:
        if any(k in text for k in keys):
            tags.append(tag)
        if len(tags) == 2:
            break
    for t in ["#Nepal", "#NepalNews", "#BreakingNews"]:
        if len(tags) >= 3:
            break
        if t not in tags:
            tags.append(t)
    return " ".join(tags[:3])


# ---------- news fetching ----------
def load_published():
    if os.path.exists(PUBLISHED):
        return json.load(open(PUBLISHED, encoding="utf-8"))
    return []


def get_image_url(link, entry):
    try:
        html = requests.get(link, headers=HDR, timeout=20).text
        og = BeautifulSoup(html, "html.parser").find("meta", property="og:image")
        if og and og.get("content"):
            return og["content"]
    except Exception:
        pass
    for m in entry.get("media_content", []) + entry.get("media_thumbnail", []):
        if m.get("url"):
            return m["url"]
    return None


def collect_news(done):
    per_source = {}
    for name, url in FEEDS.items():
        try:
            feed = feedparser.parse(
                requests.get(url, headers=HDR, timeout=20).content)
            per_source[name] = [e for e in feed.entries
                                if e.get("link") and e.link not in done]
        except Exception as ex:
            print("Feed error:", name, ex)
            per_source[name] = []
    picked = []
    while len(picked) < PER_RUN and any(per_source.values()):
        for name in list(per_source):
            if per_source[name] and len(picked) < PER_RUN:
                picked.append(per_source[name].pop(0))
    return picked


# ---------- image helpers ----------
def crop_logo(img):
    """Mathi/tala/sidebat crop garera logo ra page ko text hataune."""
    w, h = img.size
    return img.crop((int(w * 0.03), int(h * 0.05), int(w * 0.97), int(h * 0.88)))


def cover(img, tw, th):
    w, h = img.size
    s = max(tw / w, th / h)
    img = img.resize((int(w * s) + 1, int(h * s) + 1), Image.LANCZOS)
    l, t = (img.width - tw) // 2, (img.height - th) // 2
    return img.crop((l, t, l + tw, t + th))


def text_w(d, t, f):
    return d.textlength(t, font=f)


def fit_font(d, path, text, target, hi=80):
    """Width `target` bhitra aaune sabai bhanda thulo font."""
    for s in range(hi, 11, -1):
        f = font(path, s)
        if text_w(d, text, f) <= target:
            return f
    return font(path, 12)


def best_split(d, words, fh):
    best, bw = None, 10**9
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        m = max(text_w(d, a, fh), text_w(d, b, fh))
        if m < bw:
            best, bw = [a, b], m
    return best, bw


def trim(d, line, fh, maxw):
    while text_w(d, line + "…", fh) > maxw and " " in line:
        line = line.rsplit(" ", 1)[0]
    return line + "…"


def split_headline(d, title, maxw=980):
    """Headline 2 line ma: sabai bhanda thulo Mukta ExtraBold jasle fit hunchha."""
    words = title.split()
    for size in range(90, 45, -2):
        fh = font(F_HEAD, size)
        if len(words) == 1:
            if text_w(d, title, fh) <= maxw:
                return [title], fh
            continue
        best, bw = best_split(d, words, fh)
        if bw <= maxw:
            return best, fh
    fh = font(F_HEAD, 46)
    if len(words) == 1:
        return [trim(d, title, fh, maxw)], fh
    best, bw = best_split(d, words, fh)
    return [trim(d, l, fh, maxw) if text_w(d, l, fh) > maxw else l
            for l in best], fh


def draw_calendar(d, x, y, s=34):
    d.rounded_rectangle((x, y + 4, x + s, y + s), radius=6, outline="white", width=3)
    d.rectangle((x, y + 4, x + s, y + 14), fill="white")
    d.line((x + 9, y, x + 9, y + 8), fill="white", width=3)
    d.line((x + s - 9, y, x + s - 9, y + 8), fill="white", width=3)
    for r in range(2):
        for c in range(4):
            cx, cy = x + 5 + c * 8, y + 19 + r * 7
            d.rectangle((cx, cy, cx + 3, cy + 3), fill="white")


def draw_comment_icon(d, x, cy, w=46, h=36):
    """Comment (speech bubble) icon: x = baya kinara, cy = bich ko y."""
    top = cy - h // 2 - 3
    d.rounded_rectangle((x, top, x + w, top + h), radius=9, fill="white")
    # tail
    d.polygon([(x + 9, top + h - 2), (x + 9, top + h + 9), (x + 22, top + h - 2)],
              fill="white")
    # 3 dots
    for i in range(3):
        dx = x + w // 2 - 11 + i * 11
        d.ellipse((dx - 3, top + h // 2 - 3, dx + 3, top + h // 2 + 3), fill=RED)


# ---------- card ----------
def make_card(title, photo, out):
    S = 1080
    card = Image.new("RGB", (S, S), NAVY)
    d = ImageDraw.Draw(card)

    # photo / logo
    PH = 730
    if photo:
        card.paste(cover(crop_logo(photo), S, PH), (0, 0))
    else:
        bg = Image.new("RGB", (S, PH), (255, 255, 255))
        try:
            logo = Image.open(LOGO).convert("RGBA")
            maxw, maxh = int(S * 0.7), int(PH * 0.6)
            s = min(maxw / logo.width, maxh / logo.height)
            logo = logo.resize((int(logo.width * s), int(logo.height * s)),
                               Image.L
