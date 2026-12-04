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

MONTHS = ["बैशाख", "जेठ", "असार", "श्रावण", "भदौ", "असोज",
          "कार्तिक", "मंसिर", "पौष", "माघ", "फागुन", "चैत"]
DIG = str.maketrans("0123456789", "०१२३४५६७८९")


def font(path, size):
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)


def nepali_date():
    now = dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=45)
    n = nepali_datetime.date.from_datetime_date(now.date())
    return f"{n.day} {MONTHS[n.month - 1]} {n.year}".translate(DIG)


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


def wrap(d, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if text_w(d, test, f) <= maxw:
            cur = test
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def split_headline(d, title, maxw):
    """Headline lai 2 line ma balance garera fit garne. (lines, font) farkauchha."""
    for size in range(88, 43, -2):
        fh = font(F_HEAD, size)
        lines = wrap(d, title, fh, maxw)
        if len(lines) == 1:
            return lines, fh
        if len(lines) == 2:
            words = title.split()
            best, bw = None, 10**9
            for i in range(1, len(words)):
                a, b = " ".join(words[:i]), " ".join(words[i:])
                m = max(text_w(d, a, fh), text_w(d, b, fh))
                if m < bw:
                    best, bw = [a, b], m
            if bw <= maxw:
                return best, fh
    fh = font(F_HEAD, 44)
    lines = wrap(d, title, fh, maxw)[:2]
    if len(lines) < 2:
        return lines, fh
    while text_w(d, lines[1] + "…", fh) > maxw and " " in lines[1]:
        lines[1] = lines[1].rsplit(" ", 1)[0]
    lines[1] += "…"
    return lines, fh


def draw_calendar(d, x, y, s=36):
    """Date badge ko lagi calendar icon."""
    d.rounded_rectangle((x, y + 4, x + s, y + s), radius=6, outline="white", width=3)
    d.rectangle((x, y + 4, x + s, y + 14), fill="white")
    d.line((x + 9, y, x + 9, y + 8), fill="white", width=3)
    d.line((x + s - 9, y, x + s - 9, y + 8), fill="white", width=3)
    for r in range(2):
        for c in range(4):
            cx, cy = x + 6 + c * 8, y + 19 + r * 7
            d.rectangle((cx, cy, cx + 3, cy + 3), fill="white")


# ---------- card ----------
def make_card(title, photo, out):
    S = 1080
    NAVY, RED = (10, 25, 90), (200, 20, 30)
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

    # navy panel (halka banko mathi) + rato line
    curve = [(x, 692 + 24 * math.sin(math.pi * x / S)) for x in range(0, S + 1, 6)]
    d.polygon(curve + [(S, 985), (0, 985)], fill=NAVY)
    d.line(curve, fill=(225, 25, 35), width=5)

    # headline
    lines, fh = split_headline(d, title, S - 80)
    lh = int(fh.size * 1.3)
    top, bottom = 725, 985
    y = (top + bottom) / 2 - lh * (len(lines) - 1) / 2 + 4
    for i, ln in enumerate(lines):
        d.text((S / 2 + 3, y + 3), ln, font=fh, fill=(0, 0, 0), anchor="mm")
        d.text((S / 2, y), ln, font=fh,
               fill=(255, 255, 255) if i == 0 else (255, 214, 0), anchor="mm")
        y += lh

    # date badge
    fb = font(F_BOLD, 36)
    dtxt = nepali_date()
    bw = int(text_w(d, dtxt, fb)) + 120
    d.rounded_rectangle((22, 28, 22 + bw, 86), radius=29, fill=RED)
    draw_calendar(d, 40, 40, 36)
    d.text((96, 57), dtxt, font=fb, fill="white", anchor="lm")

    # footer
    d.rectangle((0, 985, S, S), fill=RED)
    d.line((0, 985, S, 985), fill=(235, 90, 90), width=2)
    cy = 1032
    d.text((58, cy), "पूरा समाचार कमेन्टमा", font=font(F_BOLD, 34),
           fill="white", anchor="lm")
    d.line((362, cy - 26, 362, cy + 26), fill="white", width=2)
    d.ellipse((412, cy - 27, 466, cy + 27), fill=(24, 119, 242))
    d.text((441, cy + 6), "f", font=font(F_HEAD, 54), fill="white", anchor="mm")
    d.text((482, cy), "ilovechitwan", font=font(F_BOLD, 36),
           fill="white", anchor="lm")
    d.line((720, cy - 26, 720, cy + 26), fill="white", width=2)
    d.text((750, cy), "सधै समाचार, सत्य समाचार", font=font(F_SEMI, 31),
           fill="white", anchor="lm")

    card.save(out, quality=95)


# ---------- facebook ----------
def post_fb(path, title, link):
    r = requests.post(
        f"https://graph.facebook.com/v19.0/{FB_PAGE_ID}/photos",
        data={"caption": f"{title}\n\nपूरा समाचार कमेन्टमा 👇",
              "access_token": FB_TOKEN},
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
        try:
            post_fb(out, title, e.link)
            done.append(e.link)
            print("Posted:", title)
        except Exception as ex:
            print("FB error:", ex)
    json.dump(done[-500:], open(PUBLISHED, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
