
import os
import re
import io
import json
import math
import datetime as dt

import requests
import feedparser
import nepali_datetime

from bs4 import BeautifulSoup
from PIL import Image, ImageDraw, ImageFont


# ==================================================
# SETTINGS
# ==================================================

FEEDS = {
    "onlinekhabar": "https://www.onlinekhabar.com/feed",
    "setopati": "https://www.setopati.com/feed",
}

PER_RUN = 3
PUBLISHED = "published_news.json"
MAX_HISTORY = 500

FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
FB_TOKEN = os.environ.get("FB_PAGE_TOKEN", "").strip()

GRAPH_VERSION = "v19.0"

HDR = {
    "User-Agent": "Mozilla/5.0"
}

F_HEAD = "fonts/Mukta-ExtraBold.ttf"
F_BOLD = "fonts/Mukta-Bold.ttf"
F_SEMI = "fonts/Mukta-SemiBold.ttf"

LOGO = "assets/file_00000000b28c8208bbcc5d31991825cf.png"

NAVY = (10, 25, 90)
RED = (200, 20, 30)
YELLOW = (255, 214, 0)

MONTHS = [
    "बैशाख", "जेठ", "असार", "श्रावण",
    "भदौ", "असोज", "कार्तिक", "मंसिर",
    "पौष", "माघ", "फागुन", "चैत"
]

DIG = str.maketrans(
    "0123456789",
    "०१२३४५६७८९"
)


# ==================================================
# POLITICAL NEWS FILTER
# ==================================================

POLITICAL_KEYWORDS = [
    "प्रधानमन्त्री", "राष्ट्रपति", "उपराष्ट्रपति",
    "मन्त्री", "मन्त्रिपरिषद्", "सरकार",
    "संसद", "प्रतिनिधि सभा", "राष्ट्रिय सभा",
    "निर्वाचन", "चुनाव", "राजनीतिक", "राजनीति",
    "कांग्रेस", "एमाले", "माओवादी", "रास्वपा",
    "विपक्षी", "सत्तापक्ष", "सभामुख", "सांसद",
    "राजनीतिक दल", "अध्यादेश", "संविधान",
    "कूटनीति", "राजदूत", "कूटनीतिक",
    "शासक", "नेता", "नेतृत्व", "गठबन्धन",
    "सरकार गठन", "विश्व नेता", "विदेशमन्त्री",
    "रक्षामन्त्री", "गृहमन्त्री", "विदेश नीति",
    "ट्रम्प", "मोदी", "पुटिन", "बाइडेन",
    "सी जिनपिङ", "प्रधानमन्त्रीको",
    "government", "president", "prime minister",
    "parliament", "election", "political",
    "politics", "minister", "senate",
    "congress", "diplomacy", "diplomatic",
    "politician", "opposition", "cabinet",
    "white house", "foreign minister",
    "presidential", "republican", "democrat"
]

NATIONAL_KEYWORDS = [
    "नेपाल", "नेपाली", "काठमाडौं", "काठमाडौँ",
    "चितवन", "भरतपुर", "प्रदेश", "संघीय",
    "नेपाली कांग्रेस", "नेकपा", "एमाले",
    "रास्वपा", "माओवादी", "नेपाल सरकार",
    "नेपालको संसद", "नेपाली राजनीति",
    "नेपालका प्रधानमन्त्री", "नेपालका राष्ट्रपति"
]

INTERNATIONAL_KEYWORDS = [
    "अमेरिका", "चीन", "भारत", "रुस", "रूस",
    "युक्रेन", "इजरायल", "इजराइल", "पाकिस्तान",
    "बंगलादेश", "बङ्गलादेश", "बेलायत", "जापान",
    "अष्ट्रेलिया", "अस्ट्रेलिया", "इरान", "इराक",
    "फ्रान्स", "जर्मनी", "संयुक्त राष्ट्र",
    "युरोप", "ट्रम्प", "मोदी", "पुटिन",
    "सी जिनपिङ", "बाइडेन", "अन्तर्राष्ट्रिय",
    "अमेरिकी राष्ट्रपति", "भारतीय प्रधानमन्त्री",
    "चिनियाँ राष्ट्रपति", "विदेशी नेता",
    "world", "international", "united states",
    "white house", "washington", "beijing",
    "new delhi", "moscow", "london"
]


def classify_political_news(title, summary=""):
    text = (title + " " + summary).lower()

    political = any(
        word.lower() in text
        for word in POLITICAL_KEYWORDS
    )

    if not political:
        return None

    national = any(
        word.lower() in text
        for word in NATIONAL_KEYWORDS
    )

    international = any(
        word.lower() in text
        for word in INTERNATIONAL_KEYWORDS
    )

    # Nepal-related political news takes priority
    if national:
        return "national"

    if international:
        return "international"

    return None


# ==================================================
# ENGLISH HASHTAGS ONLY
# ==================================================

def make_hashtags(title, summary="", category="national"):

    text = (title + " " + summary).lower()

    if category == "international":
        tags = ["#WorldPolitics"]
    else:
        tags = ["#NepalPolitics"]

    keyword_tags = [
        (
            ["निर्वाचन", "चुनाव", "election"],
            "#Election"
        ),
        (
            ["प्रधानमन्त्री", "राष्ट्रपति", "prime minister", "president"],
            "#Government"
        ),
        (
            ["संसद", "सांसद", "parliament"],
            "#Parliament"
        ),
        (
            ["कूटनीति", "राजदूत", "diplomacy"],
            "#Diplomacy"
        ),
        (
            ["ट्रम्प", "अमेरिका", "trump", "america"],
            "#USPolitics"
        ),
        (
            ["भारत", "मोदी", "india", "modi"],
            "#IndiaPolitics"
        ),
        (
            ["चीन", "सी जिनपिङ", "china", "xi jinping"],
            "#ChinaPolitics"
        ),
        (
            ["युक्रेन", "रुस", "रूस", "ukraine", "russia"],
            "#WorldNews"
        ),
        (
            ["कांग्रेस", "एमाले", "माओवादी"],
            "#NepalGovernment"
        )
    ]

    for keywords, tag in keyword_tags:

        if any(k.lower() in text for k in keywords):
            if tag not in tags:
                tags.append(tag)

        if len(tags) >= 3:
            break

    if len(tags) < 3:
        tags.append("#BreakingNews")

    return " ".join(tags[:3])


# ==================================================
# DATE AND FONT
# ==================================================

def font(path, size):
    return ImageFont.truetype(
        path,
        size,
        layout_engine=ImageFont.Layout.RAQM
    )


def nepali_date():
    now = dt.datetime.utcnow() + dt.timedelta(
        hours=5,
        minutes=45
    )

    n = nepali_datetime.date.from_datetime_date(
        now.date()
    )

    return (
        f"{n.day} {MONTHS[n.month - 1]} {n.year}"
    ).translate(DIG)


# ==================================================
# PUBLISHED NEWS HISTORY
# ==================================================

def load_published():

    if not os.path.exists(PUBLISHED):
        return []

    try:
        with open(PUBLISHED, "r", encoding="utf-8") as f:
            data = json.load(f)

        return data if isinstance(data, list) else []

    except Exception as ex:
        print("History error:", ex)
        return []


def save_published(done):

    with open(PUBLISHED, "w", encoding="utf-8") as f:
        json.dump(
            done[-MAX_HISTORY:],
            f,
            ensure_ascii=False,
            indent=2
        )


# ==================================================
# NEWS IMAGE
# ==================================================

def get_image_url(link, entry):

    try:
        response = requests.get(
            link,
            headers=HDR,
            timeout=20
        )

        soup = BeautifulSoup(
            response.text,
            "html.parser"
        )

        og = soup.find(
            "meta",
            property="og:image"
        )

        if og and og.get("content"):
            return og["content"]

    except Exception as ex:
        print("Image page error:", ex)

    for key in ["media_content", "media_thumbnail"]:

        for item in entry.get(key, []):

            if item.get("url"):
                return item["url"]

    return None


# ==================================================
# FETCH POLITICAL NEWS
# ==================================================

def collect_news(done):

    national_news = []
    international_news = []

    seen = set(done)

    for name, url in FEEDS.items():

        try:
            response = requests.get(
                url,
                headers=HDR,
                timeout=20
            )

            response.raise_for_status()

            feed = feedparser.parse(response.content)

            print(
                "Feed:",
                name,
                "total:",
                len(feed.entries)
            )

            for e in feed.entries:

                link = e.get("link", "")

                if not link or link in seen:
                    continue

                title = re.sub(
                    r"\s+",
                    " ",
                    e.get("title", "")
                ).strip()

                if not title:
                    continue

                summary = BeautifulSoup(
                    e.get("summary", ""),
                    "html.parser"
                ).get_text(" ", strip=True)

                category = classify_political_news(
                    title,
                    summary
                )

                if not category:
                    continue

                e["political_category"] = category
                e["source_name"] = name

                if category == "national":
                    national_news.append(e)
                else:
                    international_news.append(e)

                seen.add(link)

        except Exception as ex:
            print("Feed error:", name, ex)

    print(
        "National political news:",
        len(national_news)
    )

    print(
        "International political news:",
        len(international_news)
    )

    # Alternate national and international news
    picked = []

    while (
        len(picked) < PER_RUN
        and (national_news or international_news)
    ):

        if national_news and len(picked) < PER_RUN:
            picked.append(national_news.pop(0))

        if international_news and len(picked) < PER_RUN:
            picked.append(international_news.pop(0))

        if not national_news and not international_news:
            break

    print("Selected news:", len(picked))

    return picked


# ==================================================
# IMAGE HELPERS
# ==================================================

def crop_logo(img):

    w, h = img.size

    return img.crop((
        int(w * 0.03),
        int(h * 0.05),
        int(w * 0.97),
        int(h * 0.88)
    ))


def cover(img, tw, th):

    w, h = img.size

    s = max(
        tw / w,
        th / h
    )

    img = img.resize(
        (
            int(w * s) + 1,
            int(h * s) + 1
        ),
        Image.LANCZOS
    )

    l = (img.width - tw) // 2
    t = (img.height - th) // 2

    return img.crop((
        l,
        t,
        l + tw,
        t + th
    ))


def text_w(d, t, f):
    return d.textlength(t, font=f)


def fit_font(d, path, text, target, hi=80):

    for s in range(hi, 11, -1):

        f = font(path, s)

        if text_w(d, text, f) <= target:
            return f

    return font(path, 12)


def best_split(d, words, fh):

    best = None
    bw = 10**9

    for i in range(1, len(words)):

        a = " ".join(words[:i])
        b = " ".join(words[i:])

        m = max(
            text_w(d, a, fh),
            text_w(d, b, fh)
        )

        if m < bw:
            best = [a, b]
            bw = m

    return best, bw


def trim(d, line, fh, maxw):

    while (
        text_w(d, line + "…", fh) > maxw
        and " " in line
    ):
        line = line.rsplit(" ", 1)[0]

    return line + "…"


def split_headline(d, title, maxw=980):

    words = title.split()

    for size in range(90, 45, -2):

        fh = font(F_HEAD, size)

        if len(words) == 1:

            if text_w(d, title, fh) <= maxw:
                return [title], fh

            continue

        best, bw = best_split(
            d,
            words,
            fh
        )

        if bw <= maxw:
            return best, fh

    fh = font(F_HEAD, 46)

    if len(words) == 1:
        return [trim(d, title, fh, maxw)], fh

    best, bw = best_split(
        d,
        words,
        fh
    )

    return [
        trim(d, line, fh, maxw)
        if text_w(d, line, fh) > maxw
        else line
        for line in best
    ], fh


def draw_calendar(d, x, y, s=34):

    d.rounded_rectangle(
        (x, y + 4, x + s, y + s),
        radius=6,
        outline="white",
        width=3
    )

    d.rectangle(
        (x, y + 4, x + s, y + 14),
        fill="white"
    )

    d.line(
        (x + 9, y, x + 9, y + 8),
        fill="white",
        width=3
    )

    d.line(
        (x + s - 9, y, x + s - 9, y + 8),
        fill="white",
        width=3
    )

    for r in range(2):
        for c in range(4):

            cx = x + 5 + c * 8
            cy = y + 19 + r * 7

            d.rectangle(
                (cx, cy, cx + 3, cy + 3),
                fill="white"
            )


# ==================================================
# NEWS CARD DESIGN
# ==================================================

def make_card(title, photo, out):

    S = 1080

    card = Image.new(
        "RGB",
        (S, S),
        NAVY
    )

    d = ImageDraw.Draw(card)

    # Photo / Logo
    PH = 730

    if photo:

        card.paste(
            cover(
                crop_logo(photo),
                S,
                PH
            ),
            (0, 0)
        )

    else:

        bg = Image.new(
            "RGB",
            (S, PH),
            (255, 255, 255)
        )

        try:

            logo = Image.open(LOGO).convert("RGBA")

            maxw = int(S * 0.7)
            maxh = int(PH * 0.6)

            scale = min(
                maxw / logo.width,
                maxh / logo.height
            )

            logo = logo.resize(
                (
                    int(logo.width * scale),
                    int(logo.height * scale)
                ),
                Image.LANCZOS
            )

            bg.paste(
                logo,
                (
                    (S - logo.width) // 2,
                    (PH - logo.height) // 2
                ),
                logo
            )

        except Exception as ex:
            print("Logo error:", ex)

        card.paste(bg, (0, 0))

    # Navy headline panel
    curve = [
        (
            x,
            690 + 30 * math.sin(math.pi * x / S)
        )
        for x in range(0, S + 1, 6)
    ]

    d.polygon(
        curve + [
            (S, 985),
            (0, 985)
        ],
        fill=NAVY
    )

    d.line(
        curve,
        fill=(225, 25, 35),
        width=5
    )

    # Headline
    lines, fh = split_headline(
        d,
        title
    )

    pitch = int(fh.size * 1.15)

    y = 850 - pitch * (len(lines) - 1) / 2

    for i, line in enumerate(lines):

        d.text(
            (S / 2 + 3, y + 3),
            line,
            font=fh,
            fill=(0, 0, 0),
            anchor="mm"
        )

        d.text(
            (S / 2, y),
            line,
            font=fh,
            fill=(
                (255, 255, 255)
                if i == 0
                else YELLOW
            ),
            anchor="mm"
        )

        y += pitch

    # Nepali date
    dtxt = nepali_date()

    fd = fit_font(
        d,
        F_BOLD,
        dtxt,
        169
    )

    tw = text_w(
        d,
        dtxt,
        fd
    )

    d.rounded_rectangle(
        (22, 27, 96 + tw + 25, 85),
        radius=29,
        fill=RED
    )

    draw_calendar(
        d,
        42,
        38,
        34
    )

    d.text(
        (96, 57),
        dtxt,
        font=fd,
        fill="white",
        anchor="lm"
    )

    # Footer
    d.rectangle(
        (0, 985, S, S),
        fill=RED
    )

    d.line(
        (0, 985, S, 985),
        fill=(235, 90, 90),
        width=2
    )

    cy = 1033

    t1 = "पूरा समाचार कमेन्टमा"
    t2 = "ilovechitwan"
    t3 = "सधै समाचार, सत्य समाचार"

    d.text(
        (58, cy),
        t1,
        font=fit_font(d, F_BOLD, t1, 242),
        fill="white",
        anchor="lm"
    )

    d.line(
        (362, cy - 26, 362, cy + 26),
        fill="white",
        width=2
    )

    d.ellipse(
        (412, cy - 27, 466, cy + 27),
        fill=(24, 119, 242)
    )

    d.text(
        (441, cy + 22),
        "f",
        font=font(F_HEAD, 56),
        fill="white",
        anchor="ms"
    )

    d.text(
        (480, cy),
        t2,
        font=fit_font(d, F_BOLD, t2, 188),
        fill="white",
        anchor="lm"
    )

    d.line(
        (720, cy - 26, 720, cy + 26),
        fill="white",
        width=2
    )

    d.text(
        (750, cy),
        t3,
        font=fit_font(d, F_SEMI, t3, 300),
        fill="white",
        anchor="lm"
    )

    card.save(
        out,
        quality=95
    )


# ==================================================
# FACEBOOK PUBLISHING
# ==================================================

def post_fb(path, caption, link):

    if not FB_PAGE_ID or not FB_TOKEN:
        raise Exception(
            "FB_PAGE_ID or FB_PAGE_TOKEN is missing"
        )

    url = (
        f"https://graph.facebook.com/"
        f"{GRAPH_VERSION}/{FB_PAGE_ID}/photos"
    )

    with open(path, "rb") as image_file:

        r = requests.post(
            url,
            data={
                "caption": caption,
                "access_token": FB_TOKEN
            },
            files={
                "source": image_file
            },
            timeout=60
        )

    if not r.ok:
        raise Exception(
            f"Facebook photo error: {r.status_code} {r.text}"
        )

    result = r.json()

    pid = result.get("post_id")

    if not pid:
        pid = result.get("id")

    if not pid:
        raise Exception(
            "Facebook did not return a post ID"
        )

    comment_url = (
        f"https://graph.facebook.com/"
        f"{GRAPH_VERSION}/{pid}/comments"
    )

    c = requests.post(
        comment_url,
        data={
            "message": link,
            "access_token": FB_TOKEN
        },
        timeout=30
    )

    if not c.ok:
        print(
            "Comment error:",
            c.status_code,
            c.text
        )
    else:
        print("News link comment published successfully")

    return pid


# ==================================================
# MAIN
# ==================================================

def main():

    if not FB_PAGE_ID:
        raise Exception("FB_PAGE_ID is missing")

    if not FB_TOKEN:
        raise Exception("FB_PAGE_TOKEN is missing")

    done = load_published()

    news = collect_news(done)

    if not news:
        print(
            "No new national or international political news."
        )
        return

    posted_count = 0

    for n, e in enumerate(news, 1):

        title = re.sub(
            r"\s+",
            " ",
            e.get("title", "")
        ).strip()

        if not title:
            continue

        summary = BeautifulSoup(
            e.get("summary", ""),
            "html.parser"
        ).get_text(" ", strip=True)[:200]

        link = e.get("link", "")

        category = e.get(
            "political_category",
            "national"
        )

        if not link:
            continue

        print(
            f"Preparing card {n}: {title}"
        )

        # Download news image
        photo = None

        image_url = get_image_url(
            link,
            e
        )

        if image_url:

            try:

                response = requests.get(
                    image_url,
                    headers=HDR,
                    timeout=30
                )

                response.raise_for_status()

                photo = Image.open(
                    io.BytesIO(response.content)
                ).convert("RGB")

            except Exception as ex:

                print(
                    "Photo download error:",
                    ex
                )

                photo = None

        # Create card
        out = f"card_{n}.jpg"

        make_card(
            title,
            photo,
            out
        )

        # English hashtags
        hashtags = make_hashtags(
            title,
            summary,
            category
        )

        caption = (
            f"{title}\n\n"
            f"पूरा समाचार कमेन्टमा 👇\n\n"
            f"{hashtags}"
        )

        # Publish
        try:

            post_fb(
                out,
                caption,
                link
            )

            done.append(link)

            save_published(done)

            posted_count += 1

            print(
                "POST SUCCESS:",
                title
            )

        except Exception as ex:

            print(
                "FACEBOOK ERROR:",
                ex
            )

    print(
        f"Finished. Successfully published: "
        f"{posted_count}/{len(news)}"
    )


if __name__ == "__main__":
    main()
