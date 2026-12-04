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

F_HEAD = "fonts/Mukta-ExtraBold.ttf"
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


# ---------- hashtags ----------
CATS = [
    ("#राजनीति", ["प्रधानमन्त्री", "मन्त्री", "उपराष्ट्रपति", "राष्ट्रपति", "सांसद",
                 "कांग्रेस", "एमाले", "माओवादी", "संसद", "सरकार", "निर्वाचन", "चुनाव"]),
    ("#दुर्घटना", ["दुर्घटना", "मृत्यु", "निधन", "आगलागी", "बाढी", "पहिरो",
                  "भूकम्प", "घाइते", "हत्या"]),
    ("#खेलकुद", ["क्रिकेट", "फुटबल", "खेल", "फ्री फायर", "एथलेटिक्स", "कप",
                "लिग", "खेलाडी", "भलिबल"]),
    ("#अन्तर्राष्ट्रिय", ["अमेरिका", "चीन", "भारत", "रुस", "युक्रेन", "इजरायल",
                       "पाकिस्तान", "बंगलादेश", "संयुक्त राष्ट्र", "सार्क", "ट्रम्प"]),
    ("#अर्थतन्त्र", ["बजेट", "अर्थ", "शेयर", "नेप्से", "सुन", "चाँदी", "रुपैयाँ",
                   "ब्याज", "बैंक", "मूल्य", "महँगी"]),
    ("#बिजुली", ["विद्युत", "बिजुली", "कटौती"]),
    ("#मौसम", ["मौसम", "वर्षा", "हिमपात", "चिसो", "तापक्रम"]),
    ("#चितवन", ["चितवन", "भरतपुर"]),
    ("#मनोरञ्जन", ["फिल्म", "गायक", "कलाकार", "सिनेमा", "गीत"]),
    ("#प्रहरी", ["प्रहरी", "पक्राउ", "अदालत", "अख्तियार", "भ्रष्टाचार"]),
    ("#स्वास्थ्य", ["अस्पताल", "स्वास्थ्य", "डेंगु", "रोग"]),
    ("#शिक्षा", ["परीक्षा", "विद्यालय", "विश्वविद्यालय", "शिक्षा", "एसईई"]),
]
SUFFIXES = ["सँगको", "सँग", "बाट", "लाई", "हरू", "हरु", "को", "का", "की", "मा", "ले"]
STOP = {"नेपाल", "आज", "भने", "गरे", "गर्न", "भएको", "हुने", "छन्", "थिए"}


def make_hashtags(title, summary=""):
    text = title + " " + summary
    tags = []
    for tag, keys in CATS:
        if any(k in text for k in keys):
            tags.append(tag)
        if len(tags) == 2:
            break
    for w in title.split():
        w = re.sub(r"[^\u0900-\u0963\u0966-\u097FA-Za-z0-9]", "", w)
        for suf in SUFFIXES:
            if w.endswith(suf) and len(w) - len(suf) >= 3:
                w = w[:-len(suf)]
                break
        if len(w) >= 4 and w not in STOP:
            t = "#" + w
            if t not in tags:
                tags.append(t)
            break
    for t in ["#नेपाल", "#ताजासमाचार"]:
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
    """Text ko width ठीक `target` pixel bhanda badhi nahune sabai bhanda thulo font."""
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
    """Headline 2 line ma: sabai bhanda thulo font jasle fit hunchha."""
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
                               Image.LANCZOS)
            bg.paste(logo, ((S - logo.width) // 2, (PH - logo.height) // 2), logo)
        except Exception as ex:
            print("Logo error:", ex)
        card.paste(bg, (0, 0))

    # navy panel + banko rato line (kona 690, bich 720)
    curve = [(x, 690 + 30 * math.sin(math.pi * x / S)) for x in range(0, S + 1, 6)]
    d.polygon(curve + [(S, 985), (0, 985)], fill=NAVY)
    d.line(curve, fill=(225, 25, 35), width=5)

    # headline: line 1 safed, line 2 pahelo
    lines, fh = split_headline(d, title)
    pitch = int(fh.size * 1.15)
    y = 850 - pitch * (len(lines) - 1) / 2
    for i, ln in enumerate(lines):
        d.text((S / 2 + 3, y + 3), ln, font=fh, fill=(0, 0, 0), anchor="mm")
        d.text((S / 2, y), ln, font=fh,
               fill=(255, 255, 255) if i == 0 else YELLOW, anchor="mm")
        y += pitch

    # date badge
    dtxt = nepali_date()
    fd = fit_font(d, F_BOLD, dtxt, 169)
    tw = text_w(d, dtxt, fd)
    d.rounded_rectangle((22, 27, 96 + tw + 25, 85), radius=29, fill=RED)
    draw_calendar(d, 42, 38, 34)
    d.text((96, 57), dtxt, font=fd, fill="white", anchor="lm")

    # footer
    d.rectangle((0, 985, S, S), fill=RED)
    d.line((0, 985, S, 985), fill=(235, 90, 90), width=2)
    cy = 1033
    t1, t2, t3 = "पूरा समाचार कमेन्टमा", "ilovechitwan", "सधै समाचार, सत्य समाचार"
    d.text((58, cy), t1, font=fit_font(d, F_BOLD, t1, 242), fill="white", anchor="lm")
    d.line((362, cy - 26, 362, cy + 26), fill="white", width=2)
    d.ellipse((412, cy - 27, 466, cy + 27), fill=(24, 119, 242))
    d.text((441, cy + 22), "f", font=font(F_HEAD, 56), fill="white", anchor="ms")
    d.text((480, cy), t2, font=fit_font(d, F_BOLD, t2, 188), fill="white", anchor="lm")
    d.line((720, cy - 26, 720, cy + 26), fill="white", width=2)
    d.text((750, cy), t3, font=fit_font(d, F_SEMI, t3, 300), fill="white", anchor="lm")

    card.save(out, quality=95)


# ---------- facebook ----------
def post_fb(path, caption, link):
    r = requests.post(
        f"https://graph.facebook.com/v19.0/{FB_PAGE_ID}/photos",
        data={"caption": caption, "access_token": FB_TOKEN},
        files={"source": open(path, "rb")}, timeout=60)
    if not r.ok:
        raise Exception(f"{r.status_code} {r.text}")
    pid = r.json().get("post_id") or r.json().get("id")
    c = requests.post(f"https://graph.facebook.com/v19.0/{pid}/comments",
                      data={"message": link, "access_token": FB_TOKEN},
                      timeout=30)
    if not c.ok:
        print("Comment error:", c.text)


def main():
    done = load_published()
    for n, e in enumerate(collect_news(done), 1):
        title = re.sub(r"\s+", " ", e.title).strip()
        summary = BeautifulSoup(e.get("summary", ""), "html.parser").get_text()[:200]
        photo = None
        iu = get_image_url(e.link, e)
        if iu:
            try:
                photo = Image.open(io.BytesIO(
                    requests.get(iu, headers=HDR, timeout=30).content)).convert("RGB")
            except Exception:
                photo = None
        out = f"card_{n}.jpg"
        make_card(title, photo, out)
        caption = f"{title}\n\nपूरा समाचार कमेन्टमा 👇\n\n{make_hashtags(title, summary)}"
        try:
            post_fb(out, caption, e.link)
            done.append(e.link)
            print("Posted:", title)
        except Exception as ex:
            print("FB error:", ex)
    json.dump(done[-500:], open(PUBLISHED, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
