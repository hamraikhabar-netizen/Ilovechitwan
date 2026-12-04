#!/usr/bin/env python3
"""Hamro Chitwan hourly Facebook news-card automation.
Three image-backed cards per run; no photo means skip.
Sources: Onlinekhabar, Setopati and Ujyalo Online RSS.
"""
import os, re, json, html, time, hashlib, logging
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin
import requests, feedparser
from PIL import Image
from io import BytesIO
from make_image import make_card

NPT = timezone(timedelta(hours=5, minutes=45))
UA = {"User-Agent": "Mozilla/5.0 (compatible; HamroChitwanNewsBot/1.0)"}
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
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

FB_PAGE_ID = os.getenv("FB_PAGE_ID", "").strip()
FB_TOKEN = os.getenv("FB_PAGE_TOKEN", "").strip()
FB_VERSION = os.getenv("FB_API_VERSION", "v24.0")
NO_POST = os.getenv("NO_POST", "0") == "1"

CHITWAN = ["चितवन", "भरतपुर", "रत्ननगर", "खैरहनी", "माडी", "कालिका नगरपालिका",
           "राप्ती नगरपालिका", "इच्छाकामना", "मुग्लिन", "नारायणगढ", "सौराहा"]
NEPAL_POL = ["प्रधानमन्त्री", "मन्त्री", "सरकार", "संसद", "प्रतिनिधिसभा", "राष्ट्रिय सभा",
             "कांग्रेस", "एमाले", "माओवादी", "रास्वपा", "राप्रपा", "निर्वाचन", "चुनाव",
             "राष्ट्रपति", "सभामुख", "सर्वोच्च अदालत", "संविधान", "बजेट", "मुख्यमन्त्री",
             "सांसद", "राजनीति", "मन्त्रिपरिषद"]
INTL_POL = ["अमेरिका", "ट्रम्प", "चीन", "भारत", "रुस", "युक्रेन", "इजरायल", "गाजा",
            "इरान", "पाकिस्तान", "बंगलादेश", "संयुक्त राष्ट्र", "युरोप", "जापान",
            "बेलायत", "फ्रान्स", "जर्मनी", "पुटिन", "मोदी", "अन्तर्राष्ट्रिय", "विश्व"]
SPORTS = ["क्रिकेट", "फुटबल", "खेलकुद", "खेलाडी", "विश्वकप", "गोल", "म्याच",
          "एशिया कप", "पदक", "टी-२०", "टी२०", "ओडीआई", "एन्फा", "मेस्सी",
          "रोनाल्डो", "ओलम्पिक", "टेनिस", "भलिबल", "लिग"]
SKIP = ["मनोरञ्जन", "राशिफल", "फोटो फिचर", "विचार", "ब्लग", "रेसिपी",
        "जीवनशैली", "टिप्स", "साहित्य", "विज्ञापन", "प्रायोजित"]

def clean(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", html.unescape(value)).strip()

def get_image_url(entry):
    for key in ("media_content", "media_thumbnail"):
        for item in entry.get(key, []) or []:
            url = item.get("url")
            if url: return url
    for link in entry.get("links", []) or []:
        if link.get("type", "").startswith("image") and link.get("href"):
            return link["href"]
    body = (entry.get("summary") or "")
    if entry.get("content"):
        body += " " + entry["content"][0].get("value", "")
    m = re.search(r"""<img[^>]+(?:src|data-src)=["']([^"']+)""", body, re.I)
    return html.unescape(m.group(1)) if m else None

def article_image(url):
    try:
        r = requests.get(url, headers=UA, timeout=25)
        r.raise_for_status()
        page = r.text
        patterns = [
            r"""<meta[^>]+property=["']og:image["'][^>]+content=["']([^"']+)""",
            r"""<meta[^>]+content=["']([^"']+)["'][^>]+property=["']og:image""",
            r"""<meta[^>]+name=["']twitter:image["'][^>]+content=["']([^"']+)""",
        ]
        for pattern in patterns:
            m = re.search(pattern, page, re.I)
            if m:
                return urljoin(url, html.unescape(m.group(1)))
        m = re.search(r"""<img[^>]+(?:data-src|src)=["']([^"']+)""", page, re.I)
        if m: return urljoin(url, html.unescape(m.group(1)))
    except Exception as ex:
        logging.warning("article image lookup failed: %s", str(ex)[:120])
    return None

def download_photo(url):
    if not url or not url.startswith("http"): return None
    try:
        r = requests.get(url, headers=UA, timeout=30)
        r.raise_for_status()
        if len(r.content) > 15_000_000: return None
        im = Image.open(BytesIO(r.content))
        im.load()
        if im.width < 480 or im.height < 270: return None
        return im.convert("RGB")
    except Exception as ex:
        logging.warning("photo rejected: %s", str(ex)[:100])
        return None

def classify(title, summary):
    text = (title + " " + summary).lower()
    if any(x in text for x in SKIP): return None
    if any(x in text for x in CHITWAN): return "chitwan"
    if any(x in text for x in NEPAL_POL): return "nepal_politics"
    if any(x in text for x in INTL_POL): return "international_politics"
    if any(x in text for x in SPORTS): return "sports"
    return None

def fetch_items(now):
    cutoff = now - timedelta(hours=MAX_AGE_HOURS)
    items, seen_links = [], set()
    for source, feed_url in FEEDS:
        try:
            response = requests.get(feed_url, headers=UA, timeout=30)
            response.raise_for_status()
            parsed = feedparser.parse(response.content)
            count = 0
            for entry in parsed.entries:
                title = clean(entry.get("title", ""))
                link = entry.get("link", "")
                if not title or not link or link in seen_links: continue
                ts = entry.get("published_parsed") or entry.get("updated_parsed")
                if ts:
                    published = datetime(*ts[:6], tzinfo=timezone.utc)
                else:
                    published = now - timedelta(hours=1)
                if published < cutoff: continue
                summary = clean(entry.get("summary", ""))
                category = classify(title, summary)
                if not category: continue
                image_url = get_image_url(entry)
                if not image_url: image_url = article_image(link)
                photo = download_photo(image_url)
                if photo is None:
                    logging.info("skip (no usable photo): %s", title)
                    continue
                key = hashlib.sha256(link.encode("utf-8")).hexdigest()[:20]
                items.append({"id": key, "title": title, "summary": summary,
                              "link": link, "source": source, "published": published,
                              "category": category, "photo": photo})
                seen_links.add(link)
                count += 1
            logging.info("feed %s: %d usable stories", source, count)
        except Exception as ex:
            logging.error("feed failed %s: %s", source, ex)
    return items

def load_state():
    """Load duplicate history and migrate older dict-based entries to story IDs."""
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return []
    except Exception as ex:
        logging.warning("Could not read %s; starting with empty history: %s", STATE_FILE, ex)
        return []

    # Older versions may have saved full story dictionaries instead of ID strings.
    if isinstance(data, dict):
        data = data.get("published", data.get("items", data.get("history", [])))
    if not isinstance(data, list):
        logging.warning("Unexpected duplicate-history format; starting with empty history.")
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
                ids.append(hashlib.sha256(str(link).encode("utf-8")).hexdigest()[:20])
    # Remove duplicates while preserving history order.
    return list(dict.fromkeys(ids))[-1000:]

def save_state(ids):
    # Keep a bounded history so the repository state stays small.
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(ids[-1000:], f, ensure_ascii=False, indent=2)

def shorten_title(title, max_chars=78):
    title = re.sub(r"\s+", " ", title).strip(" ।|—-")
    title = re.sub(r"^(काठमाडौं|काठमाडौँ|चितवन|भरतपुर)[, ।:–-]+", "", title)
    if len(title) <= max_chars: return title
    # Prefer a complete clause; otherwise shorten at a word boundary.
    for sep in ("।", ":", "—", "–", ","):
        part = title.split(sep, 1)[0].strip()
        if 24 <= len(part) <= max_chars: return part
    return title[:max_chars].rsplit(" ", 1)[0].rstrip(" ,।") + "…"

def category_hashtag(cat):
    return {
        "chitwan": "#Chitwan #ChitwanNews",
        "nepal_politics": "#NepalPolitics #Nepal",
        "international_politics": "#WorldPolitics #InternationalNews",
        "sports": "#Sports #NepalSports",
    }.get(cat, "#NepalNews")

def facebook_photo_post(image_path, caption):
    if not FB_PAGE_ID or not FB_TOKEN:
        raise RuntimeError("FB_PAGE_ID or FB_PAGE_TOKEN is missing in GitHub Secrets.")
    url = f"https://graph.facebook.com/{FB_VERSION}/{FB_PAGE_ID}/photos"
    with open(image_path, "rb") as image_file:
        response = requests.post(url, data={
            "access_token": FB_TOKEN,
            "caption": caption,
            "published": "true",
        }, files={"source": image_file}, timeout=180)
    logging.info("Facebook response: %s %s", response.status_code, response.text[:400])
    response.raise_for_status()
    payload = response.json()
    if not payload.get("id"):
        raise RuntimeError("Facebook did not return a photo ID.")
    return payload["id"]

def choose_three(items, published_ids):
    fresh = [x for x in items if x["id"] not in published_ids]
    # Priority: Chitwan, Nepal politics, international politics, sports.
    order = {"chitwan": 0, "nepal_politics": 1, "international_politics": 2, "sports": 3}
    fresh.sort(key=lambda x: (order.get(x["category"], 9), -x["published"].timestamp()))
    chosen, counts = [], {}
    # First pass: avoid filling all three with one topic if alternatives exist.
    for item in fresh:
        cat = item["category"]
        if counts.get(cat, 0) >= 2: continue
        chosen.append(item)
        counts[cat] = counts.get(cat, 0) + 1
        if len(chosen) >= MAX_POSTS: break
    return chosen

def main():
    now = datetime.now(timezone.utc)
    now_npt = now.astimezone(NPT)
    logging.info("Hamro Chitwan card run: %s NPT", now_npt.strftime("%Y-%m-%d %H:%M"))
    state = load_state()
    used = set(state)
    items = fetch_items(now)
    logging.info("photo-backed eligible news: %d", len(items))
    chosen = choose_three(items, used)
    if not chosen:
        logging.warning("No fresh photo-backed stories. Nothing will be posted.")
        return
    newly_published = []
    for number, item in enumerate(chosen, 1):
        safe_title = shorten_title(item["title"])
        out = os.path.join(WORK, f"card_{number}_{item['id']}.png")
        make_card(safe_title, item["photo"], out)
        hashtags = category_hashtag(item["category"])
        caption = (
            f"{safe_title}\n\n"
            f"पूरा समाचार: {item['link']}\n\n"
            f"#HamroChitwan #I Love Chitwan {hashtags}"
        )
        if NO_POST:
            logging.info("NO_POST=1; generated %s (not uploaded)", out)
            newly_published.append(item["id"])
            continue
        post_id = facebook_photo_post(out, caption)
        logging.info("posted %d/%d: %s (photo id %s)", number, len(chosen), safe_title, post_id)
        newly_published.append(item["id"])
        time.sleep(3)
    save_state(state + newly_published)

if __name__ == "__main__":
    main()
