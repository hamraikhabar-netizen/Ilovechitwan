
#!/usr/bin/env python3
"""Hamro Chitwan hourly Facebook news-card automation."""

import os
import re
import json
import html
import time
import hashlib
import logging
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin

import requests
import feedparser
from PIL import Image
from io import BytesIO

from make_image import make_card


# ==========================================
# SETTINGS
# ==========================================

NPT = timezone(timedelta(hours=5, minutes=45))

UA = {
    "User-Agent": "Mozilla/5.0 (compatible; HamroChitwanNewsBot/1.0)"
}

FEEDS = [
    ("onlinekhabar", "https://www.onlinekhabar.com/feed"),
    ("setopati", "https://www.setopati.com/feed"),
    ("ujyaalo", "https://ujyaaloonline.com/rss"),
]

MAX_AGE_HOURS = int(os.getenv("MAX_AGE_HOURS", "18"))
MAX_POSTS = int(os.getenv("MAX_POSTS_PER_RUN", "3"))

STATE_FILE = os.getenv("STATE_FILE", "published_news.json")
WORK = "work_cards"

os.makedirs(WORK, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

FB_PAGE_ID = os.getenv("FB_PAGE_ID", "").strip()
FB_TOKEN = os.getenv("FB_PAGE_TOKEN", "").strip()
FB_VERSION = os.getenv("FB_API_VERSION", "v24.0")

NO_POST = os.getenv("NO_POST", "0") == "1"


# ==========================================
# NEWS KEYWORDS
# ==========================================

CHITWAN = [
    "चितवन", "भरतपुर", "रत्ननगर", "खैरहनी",
    "माडी", "कालिका नगरपालिका", "राप्ती नगरपालिका",
    "इच्छाकामना", "मुग्लिन", "नारायणगढ",
    "सौराहा", "मेघौली", "पटिहानी",
    "देवघाट", "शक्तिखोर", "चौबिसकोठी"
]

NEPAL_POL = [
    "प्रधानमन्त्री", "मन्त्री", "सरकार", "संसद",
    "प्रतिनिधिसभा", "राष्ट्रिय सभा", "कांग्रेस",
    "एमाले", "माओवादी", "रास्वपा", "राप्रपा",
    "निर्वाचन", "चुनाव", "राष्ट्रपति", "सभामुख",
    "सर्वोच्च अदालत", "संविधान", "बजेट",
    "मुख्यमन्त्री", "सांसद", "राजनीति",
    "मन्त्रिपरिषद", "मन्त्रिपरिषद्"
]

INTL_POL = [
    "अमेरिका", "ट्रम्प", "चीन", "भारत", "रुस",
    "युक्रेन", "इजरायल", "गाजा", "इरान",
    "पाकिस्तान", "बंगलादेश", "संयुक्त राष्ट्र",
    "युरोप", "जापान", "बेलायत", "फ्रान्स",
    "जर्मनी", "पुटिन", "मोदी", "अन्तर्राष्ट्रिय",
    "विश्व राजनीति", "विदेश नीति"
]

SPORTS = [
    "क्रिकेट", "फुटबल", "खेलकुद", "खेलाडी",
    "विश्वकप", "गोल", "म्याच", "एशिया कप",
    "पदक", "टी-२०", "टी२०", "ओडीआई",
    "एन्फा", "मेस्सी", "रोनाल्डो",
    "ओलम्पिक", "टेनिस", "भलिबल", "लिग"
]

SKIP = [
    "मनोरञ्जन", "राशिफल", "फोटो फिचर",
    "विचार", "ब्लग", "रेसिपी", "जीवनशैली",
    "टिप्स", "साहित्य", "विज्ञापन",
    "प्रायोजित", "Sponsored", "Horoscope"
]


# ==========================================
# CLEAN TEXT
# ==========================================

def clean(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(
        r"\s+", " ", html.unescape(value)
    ).strip()


# ==========================================
# IMAGE EXTRACTION
# ==========================================

def get_image_url(entry):

    for key in ("media_content", "media_thumbnail"):

        for item in entry.get(key, []) or []:
            url = item.get("url")

            if url:
                return url

    for link in entry.get("links", []) or []:

        if (
            link.get("type", "").startswith("image")
            and link.get("href")
        ):
            return link["href"]

    body = entry.get("summary") or ""

    if entry.get("content"):
        body += " " + entry["content"][0].get("value", "")

    match = re.search(
        r"""<img[^>]+(?:src|data-src)=["']([^"']+)""",
        body,
        re.I
    )

    return html.unescape(match.group(1)) if match else None


def article_image(url):

    try:
        response = requests.get(
            url,
            headers=UA,
            timeout=25
        )

        response.raise_for_status()
        page = response.text

        patterns = [
            r"""<meta[^>]+property=["']og:image["'][^>]+content=["']([^"']+)""",
            r"""<meta[^>]+content=["']([^"']+)["'][^>]+property=["']og:image""",
            r"""<meta[^>]+name=["']twitter:image["'][^>]+content=["']([^"']+)""",
        ]

        for pattern in patterns:

            match = re.search(pattern, page, re.I)

            if match:
                return urljoin(
                    url,
                    html.unescape(match.group(1))
                )

        match = re.search(
            r"""<img[^>]+(?:data-src|src)=["']([^"']+)""",
            page,
            re.I
        )

        if match:
            return urljoin(
                url,
                html.unescape(match.group(1))
            )

    except Exception as ex:
        logging.warning(
            "Article image lookup failed: %s",
            str(ex)[:120]
        )

    return None


def download_photo(url):

    if not url or not url.startswith("http"):
        return None

    try:
        response = requests.get(
            url,
            headers=UA,
            timeout=30
        )

        response.raise_for_status()

        if len(response.content) > 15_000_000:
            return None

        image = Image.open(BytesIO(response.content))
        image.load()

        if image.width < 480 or image.height < 270:
            return None

        return image.convert("RGB")

    except Exception as ex:
        logging.warning(
            "Photo rejected: %s",
            str(ex)[:100]
        )

        return None


# ==========================================
# NEWS CLASSIFICATION
# ==========================================

def classify(title, summary):

    text = (title + " " + summary).lower()

    if any(word.lower() in text for word in SKIP):
        return None

    # Chitwan always gets first priority.
    if any(word.lower() in text for word in CHITWAN):
        return "chitwan"

    if any(word.lower() in text for word in NEPAL_POL):
        return "nepal_politics"

    if any(word.lower() in text for word in INTL_POL):
        return "international_politics"

    if any(word.lower() in text for word in SPORTS):
        return "sports"

    return None


# ==========================================
# FETCH NEWS
# ==========================================

def fetch_items(now):

    cutoff = now - timedelta(hours=MAX_AGE_HOURS)

    items = []
    seen_links = set()

    for source, feed_url in FEEDS:

        try:
            response = requests.get(
                feed_url,
                headers=UA,
                timeout=30
            )

            response.raise_for_status()

            parsed = feedparser.parse(response.content)

            count = 0

            for entry in parsed.entries:

                title = clean(entry.get("title", ""))
                link = entry.get("link", "").strip()

                if not title or not link:
                    continue

                if link in seen_links:
                    continue

                if not link.startswith("http"):
                    continue

                ts = (
                    entry.get("published_parsed")
                    or entry.get("updated_parsed")
                )

                if ts:
                    published = datetime(
                        *ts[:6],
                        tzinfo=timezone.utc
                    )
                else:
                    published = now - timedelta(hours=1)

                if published > now + timedelta(minutes=10):
                    continue

                if published < cutoff:
                    continue

                summary = clean(entry.get("summary", ""))

                category = classify(title, summary)

                if not category:
                    continue

                image_url = get_image_url(entry)

                if not image_url:
                    image_url = article_image(link)

                photo = download_photo(image_url)

                if photo is None:
                    logging.info(
                        "Skip no usable photo: %s",
                        title
                    )
                    continue

                key = hashlib.sha256(
                    link.encode("utf-8")
                ).hexdigest()[:20]

                items.append({
                    "id": key,
                    "title": title,
                    "summary": summary,
                    "link": link,
                    "source": source,
                    "published": published,
                    "category": category,
                    "photo": photo
                })

                seen_links.add(link)
                count += 1

            logging.info(
                "Feed %s: %d usable stories",
                source,
                count
            )

        except Exception as ex:

            logging.error(
                "Feed failed %s: %s",
                source,
                ex
            )

    return items


# ==========================================
# DUPLICATE HISTORY
# ==========================================

def load_state():

    try:
        with open(
            STATE_FILE,
            "r",
            encoding="utf-8"
        ) as file:
            data = json.load(file)

    except FileNotFoundError:
        return []

    except Exception as ex:

        logging.warning(
            "Could not read history: %s",
            ex
        )

        return []

    if isinstance(data, dict):
        data = data.get(
            "published",
            data.get("items", data.get("history", []))
        )

    if not isinstance(data, list):
        return []

    ids = []

    for item in data:

        if isinstance(item, str):

            if item:
                ids.append(item)

        elif isinstance(item, dict):

            story_id = item.get("id")
            link = item.get("link") or item.get("url")

            if story_id:
                ids.append(str(story_id))

            elif link:
                ids.append(
                    hashlib.sha256(
                        str(link).encode("utf-8")
                    ).hexdigest()[:20]
                )

    return list(dict.fromkeys(ids))[-1000:]


def save_state(ids):

    with open(
        STATE_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            ids[-1000:],
            file,
            ensure_ascii=False,
            indent=2
        )


# ==========================================
# HEADLINE
# ==========================================

def shorten_title(title, max_chars=78):

    title = re.sub(
        r"\s+",
        " ",
        title
    ).strip(" ।|—-")

    title = re.sub(
        r"^(काठमाडौं|काठमाडौँ|चितवन|भरतपुर)[, ।:–-]+",
        "",
        title
    )

    if len(title) <= max_chars:
        return title

    for separator in ("।", ":", "—", "–", ","):

        part = title.split(separator, 1)[0].strip()

        if 24 <= len(part) <= max_chars:
            return part

    return (
        title[:max_chars]
        .rsplit(" ", 1)[0]
        .rstrip(" ,।")
        + "…"
    )


# ==========================================
# ENGLISH HASHTAGS
# ==========================================

def category_hashtag(category):

    tags = {
        "chitwan":
            "#Chitwan #ChitwanNews",

        "nepal_politics":
            "#NepalPolitics #NepalNews",

        "international_politics":
            "#WorldPolitics #InternationalNews",

        "sports":
            "#Sports #NepalSports"
    }

    return tags.get(
        category,
        "#NepalNews"
    )


# ==========================================
# FACEBOOK PHOTO POST
# ==========================================

def facebook_photo_post(image_path, caption):

    if not FB_PAGE_ID or not FB_TOKEN:

        raise RuntimeError(
            "FB_PAGE_ID or FB_PAGE_TOKEN is missing."
        )

    url = (
        f"https://graph.facebook.com/"
        f"{FB_VERSION}/{FB_PAGE_ID}/photos"
    )

    with open(image_path, "rb") as image_file:

        response = requests.post(
            url,
            data={
                "access_token": FB_TOKEN,
                "caption": caption,
                "published": "true"
            },
            files={
                "source": image_file
            },
            timeout=180
        )

    logging.info(
        "Facebook photo response: %s %s",
        response.status_code,
        response.text[:400]
    )

    response.raise_for_status()

    payload = response.json()

    if not payload.get("id"):
        raise RuntimeError(
            "Facebook did not return a photo ID."
        )

    return payload


# ==========================================
# FIRST COMMENT - NEWS LINK ONLY
# ==========================================

def facebook_first_comment(post_id, news_link):

    if not post_id or not news_link:
        raise RuntimeError(
            "Post ID or news link missing."
        )

    url = (
        f"https://graph.facebook.com/"
        f"{FB_VERSION}/{post_id}/comments"
    )

    response = requests.post(
        url,
        data={
            "access_token": FB_TOKEN,
            "message": news_link
        },
        timeout=60
    )

    logging.info(
        "Facebook comment response: %s %s",
        response.status_code,
        response.text[:400]
    )

    response.raise_for_status()

    result = response.json()

    if not result.get("id"):
        raise RuntimeError(
            "Facebook did not confirm comment ID."
        )

    return result["id"]


# ==========================================
# SELECT THREE NEWS
# ==========================================

def choose_three(items, published_ids):

    fresh = [
        item for item in items
        if item["id"] not in published_ids
    ]

    order = {
        "chitwan": 0,
        "nepal_politics": 1,
        "international_politics": 2,
        "sports": 3
    }

    fresh.sort(
        key=lambda item: (
            order.get(item["category"], 9),
            -item["published"].timestamp()
        )
    )

    chosen = []
    counts = {}

    # Avoid more than two stories from the same category
    # when other categories have available stories.

    for item in fresh:

        category = item["category"]

        if counts.get(category, 0) >= 2:
            continue

        chosen.append(item)

        counts[category] = (
            counts.get(category, 0) + 1
        )

        if len(chosen) >= MAX_POSTS:
            break

    return chosen


# ==========================================
# MAIN AUTOMATION
# ==========================================

def main():

    now = datetime.now(timezone.utc)

    now_npt = now.astimezone(NPT)

    logging.info(
        "Hamro Chitwan News Card Run: %s NPT",
        now_npt.strftime("%Y-%m-%d %H:%M")
    )

    state = load_state()
    used = set(state)

    items = fetch_items(now)

    logging.info(
        "Photo-backed eligible news: %d",
        len(items)
    )

    chosen = choose_three(items, used)

    if not chosen:

        logging.warning(
            "No fresh photo-backed stories. Nothing posted."
        )

        return

    newly_published = []

    for number, item in enumerate(chosen, 1):

        safe_title = shorten_title(item["title"])

        output = os.path.join(
            WORK,
            f"card_{number}_{item['id']}.png"
        )

        try:

            # Existing image design remains unchanged.
            make_card(
                safe_title,
                item["photo"],
                output
            )

            hashtags = category_hashtag(
                item["category"]
            )

            # NO NEWS URL IN FACEBOOK POST CAPTION.
            caption = (
                f"{safe_title}\n\n"
                f"#HamroChitwan #ILoveChitwan "
                f"{hashtags}"
            )

            if NO_POST:

                logging.info(
                    "NO_POST=1; generated %s, not uploaded",
                    output
                )

                continue

            # Publish photo first.
            result = facebook_photo_post(
                output,
                caption
            )

            logging.info(
                "PHOTO SUCCESS: %s",
                result.get("id")
            )

            # Use the feed post ID when available.
            post_id = (
                result.get("post_id")
                or result.get("id")
            )

            # Put actual news URL in first comment only.
            try:

                comment_id = facebook_first_comment(
                    post_id,
                    item["link"]
                )

                logging.info(
                    "NEWS LINK COMMENT SUCCESS: %s",
                    comment_id
                )

            except Exception as ex:

                logging.error(
                    "PHOTO POST SUCCESS BUT COMMENT FAILED: %s",
                    ex
                )

            # Prevent duplicate photo posts on next run.
            newly_published.append(item["id"])

            logging.info(
                "POST SUCCESS %d/%d: %s",
                number,
                len(chosen),
                safe_title
            )

            time.sleep(3)

        except Exception as ex:

            logging.exception(
                "POST FAILED: %s | %s",
                safe_title,
                ex
            )

    save_state(
        state + newly_published
    )

    logging.info(
        "Run completed. New published stories: %d",
        len(newly_published)
    )


if __name__ == "__main__":
    main()
