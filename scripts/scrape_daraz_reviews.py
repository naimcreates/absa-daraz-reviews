#!/usr/bin/env python3
"""
Collect electronics-category product reviews from Daraz Bangladesh (daraz.com.bd)
for aspect-based sentiment analysis (ABSA) research.

How it works
------------
1. discover : search the Daraz catalog JSON endpoint
              (https://www.daraz.com.bd/catalog/?ajax=true&q=<query>&page=<n>)
              for electronics queries across subcategories, keep products with
              high review counts -> products.json
2. collect  : paginate the public review API
              (https://my.daraz.com.bd/pdp/review/getReviewList
               ?itemId=<id>&pageSize=50&filter=0&sort=0&pageNo=<n>)
              for each selected product -> raw_reviews.jsonl (checkpointed,
              resumable; progress in progress.json)
3. build    : clean + dedupe + language-tag + stratified train/val/test split
              -> daraz_electronics_reviews.csv / .xlsx + summary.md

Politeness: realistic browser headers, ~0.8s delay between requests, retries
with backoff on transient errors, and a hard stop if Daraz returns 429/403
repeatedly (rate-limit / block) -- whatever was collected is kept.

Usage:
    python3 scrape_daraz_reviews.py discover
    python3 scrape_daraz_reviews.py collect
    python3 scrape_daraz_reviews.py build
    python3 scrape_daraz_reviews.py all
"""

import csv
import html
import json
import os
import random
import re
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta

import requests

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PRODUCTS_JSON = os.path.join(BASE_DIR, "products.json")
RAW_JSONL = os.path.join(BASE_DIR, "raw_reviews.jsonl")
PROGRESS_JSON = os.path.join(BASE_DIR, "progress.json")
CSV_OUT = os.path.join(BASE_DIR, "daraz_electronics_reviews.csv")
XLSX_OUT = os.path.join(BASE_DIR, "daraz_electronics_reviews.xlsx")
SUMMARY_OUT = os.path.join(BASE_DIR, "summary.md")
DESCRIPTIVE_CSV_OUT = os.path.join(BASE_DIR, "daraz_electronics_reviews_descriptive.csv")
PRODUCTS_CSV_OUT = os.path.join(BASE_DIR, "products.csv")
PRODUCTS_XLSX_OUT = os.path.join(BASE_DIR, "products.xlsx")
REVIEWS_RAW_CSV_OUT = os.path.join(BASE_DIR, "reviews_raw.csv")
MULTI_ASPECT_CSV_OUT = os.path.join(BASE_DIR, "daraz_electronics_reviews_multi_aspect.csv")
MULTI_ASPECT_XLSX_OUT = os.path.join(BASE_DIR, "daraz_electronics_reviews_multi_aspect.xlsx")
DESCRIPTIVE_XLSX_OUT = os.path.join(BASE_DIR, "daraz_electronics_reviews_descriptive.xlsx")
DATASET_VERSION = "1.0"
SOURCE = "Daraz Bangladesh (daraz.com.bd)"
COLLECTOR_ID = "ren-automated-script-v1"
SAMPLING_TYPE = "purposive_highest_review_products"
DESCRIPTIVE_MIN_WORDS = 8  # is_descriptive threshold (words in cleaned_text)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9,bn;q=0.8",
    "Accept": "application/json, text/plain, */*",
}
DELAY = 0.8            # seconds between requests (polite)
PAGE_SIZE = 50         # review API max effective page size (100 returns empty)
MAX_REVIEWS_PER_PRODUCT = 500
MIN_REVIEWS_TO_CONSIDER = 40
PRODUCTS_PER_SUBCATEGORY = 18
SEED = 42

# For these subcategories, select top-N products per search query (type)
# instead of top-N overall, so every appliance type is represented.
PER_QUERY_TOP = {"home_appliances": 1, "rice_cookers": 8}

# subcategory -> catalog search queries
QUERIES = {
    "mobile_phones": ["smartphone", "samsung smartphone", "xiaomi redmi phone",
                      "realme smartphone", "infinix smartphone", "itel smartphone",
                      "vivo smartphone", "oppo smartphone", "tecno smartphone",
                      "poco phone", "honor smartphone", "symphony smartphone",
                      "walton smartphone", "iphone"],
    "earbuds_headphones": ["wireless earbuds", "bluetooth headphone", "neckband earphone"],
    "smartwatches": ["smart watch", "smartwatch", "amazfit watch",
                     "smart watch men", "ultra smart watch", "calling smart watch"],
    "laptops": ["laptop", "hp laptop", "asus laptop", "lenovo laptop", "macbook",
                "gaming laptop", "asus vivobook", "lenovo ideapad"],
    "tvs": ["smart tv", "walton tv", "samsung tv", "led tv"],
    "speakers": ["bluetooth speaker"],
    "tablets": ["android tablet", "samsung galaxy tab", "ipad", "redmi pad", "android tab"],
    "cameras": ["action camera", "dslr camera"],
    "power_banks_chargers": ["power bank", "fast charger"],
    "computer_accessories": ["wireless keyboard", "gaming mouse", "pendrive"],
    "routers": ["wifi router"],
    "gaming": ["gaming headset", "game controller"],
    "home_electronics": ["rechargeable fan", "air conditioner", "electric kettle"],
    "monitors_printers": ["led monitor", "gaming monitor", "epson printer", "canon printer"],
    "rice_cookers": ["rice cooker", "electric rice cooker"],
    "home_appliances": ["blender mixer", "electric kettle", "steam iron",
                        "air fryer", "refrigerator", "washing machine"],
    "cctv_cameras": ["cctv camera", "security camera", "ip camera", "wifi camera"],
    "keyboards": ["keyboard", "gaming keyboard", "mechanical keyboard"],
    "charging_cables": ["charging cable", "type c cable", "usb cable",
                        "fast charging cable"],
    "neckbands": ["neckband", "neckband earphone"],
    "trimmers_shavers": ["trimmer", "electric shaver", "hair trimmer"],
    "tv_boxes": ["tv box", "android tv box", "mi tv stick"],
    "gamepads": ["gamepad", "game controller", "bluetooth controller"],
    "storage": ["pendrive", "memory card", "micro sd card"],
    "ssds": ["ssd", "nvme ssd", "portable ssd"],
    "drones": ["drone", "camera drone"],
    "projectors": ["projector", "mini projector"],
    "webcams": ["webcam", "web camera"],
    "hair_dryers": ["hair dryer"],
}

SUBCATEGORY_MIN_REVIEWS = {
    "mobile_phones": 3, "laptops": 2, "smartwatches": 15, "tablets": 2, "cameras": 15,
    "monitors_printers": 10, "tvs": 25,  "rice_cookers": 20, "home_appliances": 20, "cctv_cameras": 20,
    "keyboards": 30, "charging_cables": 30, "neckbands": 30,
    "trimmers_shavers": 30, "tv_boxes": 20, "gamepads": 20, "storage": 30,
    "ssds": 10, "drones": 20, "projectors": 20, "webcams": 20,
    "hair_dryers": 30,
}

SUBCATEGORY_TOP = {"mobile_phones": 16, "smartwatches": 10, "laptops": 10,
                   "cctv_cameras": 10, "keyboards": 8, "charging_cables": 8,
                   "neckbands": 6, "trimmers_shavers": 6, "tv_boxes": 6,
                   "gamepads": 6, "storage": 6, "ssds": 6, "drones": 6,
                   "projectors": 6, "webcams": 6, "hair_dryers": 6,
                   "tablets": 6}

# Per-subcategory sanity filters: (include_regex or None, min_price_bdt or 0).
# Search results contain lots of accessories/noise (stands, writing tablets,
# medicine "tablets", table brackets...), so name+price checks keep the
# dataset to actual electronics devices.
SUBCATEGORY_FILTERS = {
    "mobile_phones": (r"smartphone|mobile phone|redmi|realme|infinix|itel|galaxy|iphone|poco|vivo|oppo|tecno", 3000),
    "earbuds_headphones": (r"earbud|headphone|earphone|neckband|airpods|headset", 0),
    "smartwatches": (r"smart ?watch|amazfit|haylou", 0),
    "laptops": (r"laptop|macbook|notebook", 15000),
    "tvs": (r"\btv\b|television", 8000),
    "speakers": (r"speaker", 0),
    "tablets": (r"tablet|ipad|galaxy tab|redmi pad|\bpad\b", 5000),
    "cameras": (r"camera", 2000),
    "power_banks_chargers": (r"power ?bank|charger|charging", 0),
    "computer_accessories": (r"keyboard|mouse|pendrive|flash drive|ssd", 0),
    "routers": (r"router", 0),
    "gaming": (r"gaming|gamepad|controller|joystick", 0),
    "home_electronics": (r"fan|air conditioner|\bac\b|kettle|fridge|refrigerator|oven|blender|iron", 0),
    "monitors_printers": (r"monitor|printer", 4000),
    "rice_cookers": (r"rice cooker", 800),
    "home_appliances": (r"blender|mixer|kettle|iron|air fryer|microwave|oven|"
                        r"refrigerator|fridge|washing machine|air conditioner|"
                        r"water purifier|water filter|ceiling fan|stand fan|"
                        r"induction cooker|pressure cooker", 500),
    "cctv_cameras": (r"cctv|security camera|ip camera|wifi camera", 800),
    "keyboards": (r"keyboard", 0),
    "charging_cables": (r"cable", 0),
    "neckbands": (r"neckband", 0),
    "trimmers_shavers": (r"trimmer|shaver", 0),
    "tv_boxes": (r"tv box|tv stick|android box", 0),
    "gamepads": (r"gamepad|controller|joystick", 0),
    "storage": (r"pendrive|pen drive|memory card|sd card|flash drive", 0),
    "ssds": (r"ssd", 1200),
    "drones": (r"drone", 1000),
    "projectors": (r"projector", 1500),
    "webcams": (r"webcam|web camera", 0),
    "hair_dryers": (r"hair dryer", 0),
}

# obvious non-device accessories / search noise to exclude everywhere
EXCLUDE_NAME_PATTERNS = [
    r"\bcase\b", r"\bcover\b", r"screen protector", r"tempered glass",
    r"\bstand\b", r"\bholder\b", r"\bbracket\b", r"writing tablet",
    r"selfie stick", r"\btripod\b", r"\bbag\b", r"\bstrap\b",
    r"laptop table", r"table leg", r"hajmola", r"\btablets bottle\b",
]


class BlockedError(Exception):
    pass


def get_json(session, url, referer=None, tries=3):
    """GET JSON with retries/backoff. Raises BlockedError on 429/403."""
    headers = dict(HEADERS)
    if referer:
        headers["Referer"] = referer
    last_err = None
    for attempt in range(tries):
        try:
            r = session.get(url, headers=headers, timeout=35)
            if r.status_code in (429, 403):
                raise BlockedError(f"HTTP {r.status_code} for {url}")
            if r.status_code != 200:
                raise requests.RequestException(f"HTTP {r.status_code}")
            return r.json()
        except BlockedError:
            raise
        except Exception as e:  # transient network / proxy / JSON errors
            last_err = e
            time.sleep(2 + attempt * 3)
    raise last_err


# ---------------------------------------------------------------- discover
def discover(only_subcats=None):
    session = requests.Session()
    existing_ids = set()
    if only_subcats and os.path.exists(PRODUCTS_JSON):
        with open(PRODUCTS_JSON, encoding="utf-8") as f:
            existing_ids = {p["product_id"] for p in json.load(f)}
    found = {}  # itemId -> product dict (first subcategory wins)
    for subcat, queries in QUERIES.items():
        if only_subcats and subcat not in only_subcats:
            continue
        for q in queries:
            for page in (1, 2, 3):
                url = (
                    "https://www.daraz.com.bd/catalog/?ajax=true"
                    f"&q={requests.utils.quote(q)}&page={page}"
                )
                try:
                    data = get_json(session, url, referer="https://www.daraz.com.bd/")
                except BlockedError as e:
                    print(f"BLOCKED during discovery: {e}")
                    raise
                except Exception as e:
                    print(f"  ! query {q!r} page {page} failed: {e}")
                    time.sleep(DELAY)
                    continue
                items = data.get("mods", {}).get("listItems", []) or []
                kept = 0
                for it in items:
                    item_id = str(it.get("itemId") or it.get("nid") or "")
                    if not item_id or item_id in found or item_id in existing_ids:
                        continue
                    try:
                        review_count = int(it.get("review") or 0)
                    except (TypeError, ValueError):
                        review_count = 0
                    name = (it.get("name") or "").strip()
                    min_rev = SUBCATEGORY_MIN_REVIEWS.get(subcat, MIN_REVIEWS_TO_CONSIDER)
                    if review_count < min_rev or not name:
                        continue
                    lname = name.lower()
                    if any(re.search(p, lname) for p in EXCLUDE_NAME_PATTERNS):
                        continue
                    include_re, min_price = SUBCATEGORY_FILTERS.get(subcat, (None, 0))
                    if include_re and not re.search(include_re, lname):
                        continue
                    try:
                        price_val = float(it.get("price") or 0)
                    except (TypeError, ValueError):
                        price_val = 0
                    if price_val < min_price:
                        continue
                    found[item_id] = {
                        "product_id": item_id,
                        "product_name": name,
                        "subcategory": subcat,
                        "product_price": it.get("price"),
                        "rating_score": it.get("ratingScore"),
                        "review_count": review_count,
                        "brand": it.get("brandName"),
                        "source_query": q,
                    }
                    kept += 1
                print(f"{subcat:24s} q={q!r:24s} page={page} items={len(items)} kept_new={kept}")
                time.sleep(DELAY)

    # select top-N per subcategory by review count
    by_sub = defaultdict(list)
    for p in found.values():
        by_sub[p["subcategory"]].append(p)
    selected = []
    for subcat, plist in sorted(by_sub.items()):
        plist.sort(key=lambda x: x["review_count"], reverse=True)
        if subcat in PER_QUERY_TOP:
            per_q = defaultdict(list)
            for p in plist:
                per_q[p.get("source_query", "")].append(p)
            chosen = []
            for q, qlist in per_q.items():
                chosen.extend(qlist[:PER_QUERY_TOP[subcat]])
            chosen.sort(key=lambda x: -x["review_count"])
        else:
            chosen = plist[:SUBCATEGORY_TOP.get(subcat, PRODUCTS_PER_SUBCATEGORY)]
        selected.extend(chosen)
        print(f"{subcat:24s} candidates={len(plist):3d} selected={len(chosen):2d} "
              f"top_review_counts={[p['review_count'] for p in chosen]}")
    if os.path.exists(PRODUCTS_JSON):
        with open(PRODUCTS_JSON, encoding="utf-8") as f:
            existing = json.load(f)
        new_ids = {p["product_id"] for p in selected}
        selected = selected + [p for p in existing if p["product_id"] not in new_ids]
    selected.sort(key=lambda x: (x["subcategory"], -x["review_count"]))
    with open(PRODUCTS_JSON, "w", encoding="utf-8") as f:
        json.dump(selected, f, ensure_ascii=False, indent=1)
    print(f"\nSelected {len(selected)} products -> {PRODUCTS_JSON}")
    print(f"Sum of listed review counts: {sum(p['review_count'] for p in selected)}")
    return selected


# ----------------------------------------------------------------- collect
def load_progress():
    if os.path.exists(PROGRESS_JSON):
        with open(PROGRESS_JSON, encoding="utf-8") as f:
            return json.load(f)
    return {"done_products": [], "blocked": None}


def save_progress(progress):
    with open(PROGRESS_JSON, "w", encoding="utf-8") as f:
        json.dump(progress, f, ensure_ascii=False, indent=1)


def collect():
    with open(PRODUCTS_JSON, encoding="utf-8") as f:
        products = json.load(f)
    # Prioritize products with the most reviews first.
    products.sort(key=lambda p: -p.get("review_count", 0))
    progress = load_progress()
    done = set(progress["done_products"])
    session = requests.Session()
    total_new = 0
    consecutive_blocks = 0

    with open(RAW_JSONL, "a", encoding="utf-8") as out:
        for idx, prod in enumerate(products, 1):
            pid = prod["product_id"]
            if pid in done:
                print(f"[{idx}/{len(products)}] skip done {pid} {prod['subcategory']}")
                continue
            collected = 0
            page = 1
            total_items = None
            try:
                while collected < MAX_REVIEWS_PER_PRODUCT:
                    url = (
                        "https://my.daraz.com.bd/pdp/review/getReviewList"
                        f"?itemId={pid}&pageSize={PAGE_SIZE}&filter=0&sort=0&pageNo={page}"
                    )
                    data = get_json(
                        session, url,
                        referer=f"https://www.daraz.com.bd/products/i{pid}.html",
                    )
                    model = data.get("model", {}) or {}
                    items = model.get("items", []) or []
                    paging = model.get("paging", {}) or {}
                    if total_items is None:
                        total_items = paging.get("totalItems")
                    if not items:
                        break
                    for it in items:
                        rec = {
                            "review_id": it.get("reviewRateId"),
                            "product_id": pid,
                            "product_name": prod["product_name"],
                            "subcategory": prod["subcategory"],
                            "product_price": prod.get("product_price"),
                            "rating": it.get("rating"),
                            "review_text": it.get("reviewContent") or "",
                            "review_date_raw": it.get("reviewTime"),
                            "helpful_count": it.get("upVotes", it.get("likeCount")),
                            "verified_purchase": it.get("isPurchased"),
                        }
                        out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                        collected += 1
                    out.flush()
                    if collected >= (total_items or 0):
                        break
                    page += 1
                    time.sleep(DELAY)
                consecutive_blocks = 0
            except BlockedError as e:
                consecutive_blocks += 1
                print(f"[{idx}/{len(products)}] BLOCKED on {pid}: {e} "
                      f"(consecutive={consecutive_blocks})")
                progress["blocked"] = str(e)
                save_progress(progress)
                if consecutive_blocks >= 2:
                    print("Hard block suspected -- stopping collection, keeping data.")
                    break
                time.sleep(20)
                continue
            except Exception as e:
                print(f"[{idx}/{len(products)}] ERROR {pid}: {type(e).__name__} {e}")
                # mark done anyway to avoid infinite resume loops on a bad product;
                # partial reviews already written are kept
            done.add(pid)
            progress["done_products"] = sorted(done)
            save_progress(progress)
            total_new += collected
            print(f"[{idx}/{len(products)}] {prod['subcategory']:24s} {pid} "
                  f"listed={prod['review_count']} api_total={total_items} "
                  f"collected={collected} cumulative_new={total_new} "
                  f"| {prod['product_name'][:60]}")
            time.sleep(DELAY)
    print(f"\nCollection pass finished. New reviews this run: {total_new}")


# ------------------------------------------------------------------- build
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")
BN_RE = re.compile(r"[\u0980-\u09FF]")
LATIN_RE = re.compile(r"[A-Za-z]")
ALNUM_RE = re.compile(r"[\u0980-\u09FFA-Za-z0-9]")

# Distinctly Roman-Bangla marker words. Plain-English words that also appear
# in Banglish (delivery, quality, battery, sound, price...) are deliberately
# excluded so genuine English reviews are not mis-tagged as banglish.
BANGLISH_WORDS = {
    "bhalo", "valo", "khub", "khubi", "onek", "onk", "paichi", "paisi",
    "paise", "paisilam", "jinish", "jinis", "taka", "kine", "kinlam",
    "kinchi", "kinben", "kore", "kora", "korchi", "korsi", "korse",
    "hobe", "hoise", "hoyse", "hoyeche", "nai", "ache", "chilo",
    "bhai", "vai", "apnar", "amar", "tumi", "kemon", "keno", "kintu",
    "tobe", "gula", "gulo", "sob", "shob", "ekdom", "purai", "sundor",
    "shundor", "kharap", "bekar", "faltu", "dhonnobad", "diye", "dise",
    "diche", "pelam", "jabe", "jacche", "cholche", "cholbe", "lagche",
    "lagse", "lagtese", "lagbe", "mone", "jonno", "sathe", "theke",
    "ekhn", "ekhon", "ajke", "kalke", "somoy", "somossa", "thik",
    "thakbe", "dekhte", "dekhlam", "bujhlam", "sotti", "asole",
    "asolei", "tahole", "jodi", "hole", "holo", "joss", "chorom",
    "dorkar", "chaile", "nile", "niben", "parbo", "parlam", "dam",
    "mashallah", "alhamdulillah", "inshallah",
}


# v1.1 (12 Dec 2026 audit): the original clean_text only stripped HTML and
# normalized whitespace, leaving emoji in cleaned_text (8,658 rows). It now
# also removes emoji/decorative symbols and folds decorative letterforms
# (mathematical bold, fullwidth, circled digits) to plain ASCII. Bengali
# block is never Unicode-normalized: NFC/NFKC decompose য়/ড়/ঢ়
# (composition-excluded), silently changing Bengali spelling.
_EMOJI_RANGES = [(0x1F000, 0x1FAFF), (0x2600, 0x27BF), (0x2B00, 0x2BFF),
                 (0x2190, 0x21FF), (0x2900, 0x297F), (0x25A0, 0x25FF),
                 (0xFE00, 0xFE0F), (0xE0020, 0xE007F)]
_EMOJI_SINGLES = {0x203C, 0x2049, 0x3030, 0x303D, 0x3297, 0x3299, 0x20E3, 0xFFFD}
_KEEP_SINGLES = {0x00B0}  # degree sign: semantic in "360° camera"


def _is_emoji_or_decorative(ch):
    o = ord(ch)
    if o in _EMOJI_SINGLES:
        return True
    if any(lo <= o <= hi for lo, hi in _EMOJI_RANGES):
        return True
    # other symbols / modifier symbols; currency (Sc, incl. taka sign)
    # and basic math (+ = < >) are kept
    return unicodedata.category(ch) in ("So", "Sk") and o not in _KEEP_SINGLES


def clean_text(text):
    if not text:
        return ""
    t = html.unescape(str(text))
    t = TAG_RE.sub(" ", t)
    t = "".join(ch if ("\u0980" <= ch <= "\u09ff" or ord(ch) < 0x80)
                else unicodedata.normalize("NFKC", ch) for ch in t)
    out = []
    for i, ch in enumerate(t):
        if ch in ("\u200c", "\u200d"):  # ZWNJ/ZWJ: keep only inside Bengali words
            prev = t[i - 1] if i > 0 else ""
            nxt = t[i + 1] if i + 1 < len(t) else ""
            if "\u0980" <= prev <= "\u09ff" and "\u0980" <= nxt <= "\u09ff":
                out.append(ch)
            continue
        if unicodedata.category(ch) in ("Cc", "Cf") or _is_emoji_or_decorative(ch):
            # dropped, but keep token separation ("sound🔊bass" -> "sound bass")
            prev = out[-1] if out else ""
            nxt = t[i + 1] if i + 1 < len(t) else ""
            if prev.isalnum() and nxt.isalnum():
                out.append(" ")
            continue
        out.append(ch)
    return WS_RE.sub(" ", "".join(out)).strip()


EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"(?:\+?880|0)1[3-9][\s-]?\d{4}[\s-]?\d{4}")
URL_RE = re.compile(r"https?://\S+|www\.\S+")


def redact_pii(text):
    """Redact emails, Bangladeshi mobile numbers and URLs from review text.
    Reviewer names/usernames are never collected in the first place.
    Returns (redacted_text, n_redactions, had_spam_markers)."""
    if not text:
        return text, 0, False
    count = 0
    spam = bool(URL_RE.search(text) or PHONE_RE.search(text))
    for pattern, repl in ((EMAIL_RE, "[EMAIL]"), (PHONE_RE, "[PHONE]"),
                          (URL_RE, "[URL]")):
        text, k = pattern.subn(repl, text)
        count += k
    return text, count, spam



# Aspect lexicon: aspect group -> keyword patterns (English + Bengali script
# + banglish variants). Keyword heuristic proxy for multi-aspect content,
# NOT gold aspect annotation. Latin patterns use word boundaries; Bengali
# patterns match as substrings.
ASPECT_LEXICON = {
    "battery": [r"battery", r"backup", "ব্যাটারি", "ব্যাকআপ"],
    "sound": [r"sound", r"audio", r"volume", "সাউন্ড", "অডিও", "আওয়াজ", "ভলিউম", r"awaj"],
    "bass": [r"bass", "বেজ", "বেস"],
    "microphone": [r"microphone", r"\bmic\b", "মাইক", "মাইক্রোফোন"],
    "camera": [r"camera", r"photo", r"picture", r"video", "ক্যামেরা", "ছবি"],
    "display": [r"display", r"screen", r"brightness", "ডিসপ্লে", "স্ক্রিন", "ব্রাইটনেস"],
    "performance": [r"performance", r"speed", r"fast", r"slow", r"lag", r"hang",
                    r"smooth", r"processor", "পারফরম্যান্স", "স্পিড", "স্লো", "ল্যাগ", "হ্যাং"],
    "price_value": [r"price", r"\bdam\b", r"taka", r"budget", r"cheap",
                    r"expensive", r"worth", "দাম", "টাকা", "বাজেট"],
    "delivery": [r"delivery", r"courier", r"shipping", "ডেলিভারি", "কুরিয়ার"],
    "build_quality": [r"build quality", r"quality", r"material", r"plastic",
                      r"sturdy", "কোয়ালিটি", "ম্যাটেরিয়াল", "প্লাস্টিক"],
    "design": [r"design", r"looks?", r"stylish", r"colou?r", r"sundor",
               "ডিজাইন", "সুন্দর", "কালার"],
    "charging": [r"charging", r"charge", r"charger", "চার্জ", "চার্জিং", "চার্জার"],
    "connectivity": [r"bluetooth", r"wi-?fi", r"connection", r"connect",
                     r"pairing", r"signal", r"network", "ব্লুটুথ", "ওয়াইফাই",
                     "কানেকশন", "সিগন্যাল", "নেটওয়ার্ক"],
    "durability": [r"durable", r"durability", r"long lasting", r"damage",
                   r"scratch", r"nosto", "টেকসই", "নষ্ট", "ভেঙে"],
    "size_weight": [r"size", r"weight", r"heavy", r"compact", r"vari",
                    "সাইজ", "ওজন", "ভারী"],
    "heating": [r"heating", r"heat", r"hot", r"gorom", "গরম"],
    "software": [r"software", r"update", r"firmware", r"\bapp\b", r"bug",
                 "সফটওয়্যার", "আপডেট", "অ্যাপ"],
    "service_warranty": [r"service", r"warranty", r"customer care", r"seller",
                         r"refund", r"replacement", "সার্ভিস", "ওয়ারেন্টি", "সেলার"],
    "packaging": [r"packaging", r"package", r"packing", r"\bbox\b",
                  "প্যাকেজিং", "বক্স"],
    "comfort_fit": [r"comfortable", r"comfort", r"fitting", "আরাম"],
    "noise_cancellation": [r"noise", r"\banc\b", "নয়েজ"],
    "storage": [r"storage", r"memory", r"capacity", "স্টোরেজ", "মেমোরি"],
}
_ASPECT_RES = {
    group: [re.compile(p if any("\u0980" <= ch <= "\u09ff" for ch in p)
                       else r"\b(?:" + p + r")", re.IGNORECASE)
            for p in patterns]
    for group, patterns in ASPECT_LEXICON.items()
}


def aspect_groups_matched(text):
    """Distinct aspect groups whose keywords appear in the text."""
    return [g for g, res in _ASPECT_RES.items()
            if any(r.search(text) for r in res)]


def detect_language(text):
    bn = len(BN_RE.findall(text))
    latin = len(LATIN_RE.findall(text))
    total = bn + latin
    if total == 0:
        return "mixed"
    bn_ratio = bn / total
    if bn_ratio >= 0.7:
        return "bn"
    if bn_ratio >= 0.15:
        return "mixed"
    # mostly Latin script: English vs Banglish (Roman Bengali)
    tokens = re.findall(r"[a-z']+", text.lower())
    if not tokens:
        return "en"
    hits = sum(1 for tok in tokens if tok in BANGLISH_WORDS)
    if hits >= 2 or (hits >= 1 and hits / len(tokens) >= 0.25):
        return "banglish"
    return "en"


def parse_date(raw):
    if not raw:
        return ""
    s = str(raw).strip()
    for fmt in ("%d %b %Y", "%d %B %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    # Relative dates returned by the API for recent reviews ("3 weeks ago"):
    # resolve against the collection date.
    m = re.match(r"(\d+)\s+(minute|hour|day|week|month|year)s?\s+ago", s.lower())
    if m:
        n, unit = int(m.group(1)), m.group(2)
        days = {"minute": 0, "hour": 0, "day": n, "week": 7 * n,
                "month": 30 * n, "year": 365 * n}[unit]
        return (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    if s.lower() in ("today", "just now"):
        return datetime.now().strftime("%Y-%m-%d")
    if s.lower() == "yesterday":
        return (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    return s


def build():
    product_meta = {}
    if os.path.exists(PRODUCTS_JSON):
        with open(PRODUCTS_JSON, encoding="utf-8") as f:
            for p in json.load(f):
                product_meta[str(p["product_id"])] = p
    collected_at = datetime.now().strftime("%Y-%m-%d")

    raw = []
    with open(RAW_JSONL, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                raw.append(json.loads(line))
    raw_count = len(raw)

    rows = []
    pii_redactions = 0
    spam_flagged = 0
    seen_review_ids = set()
    seen_product_text = set()
    dropped = Counter()
    for rec in raw:
        rid = rec.get("review_id")
        if rid is not None:
            if rid in seen_review_ids:
                dropped["duplicate_review_id"] += 1
                continue
            seen_review_ids.add(rid)
        original = rec.get("review_text") or ""
        original, n_red, had_spam = redact_pii(original)
        pii_redactions += n_red
        spam_flagged += 1 if had_spam else 0
        cleaned = clean_text(original)
        if not cleaned:
            dropped["empty_text"] += 1
            continue
        if not ALNUM_RE.search(cleaned):
            dropped["emoji_or_symbol_only"] += 1
            continue
        try:
            rating = int(rec.get("rating"))
        except (TypeError, ValueError):
            dropped["bad_rating"] += 1
            continue
        if rating < 1 or rating > 5:
            dropped["bad_rating"] += 1
            continue
        dedupe_key = (rec.get("product_id"), cleaned.lower())
        if dedupe_key in seen_product_text:
            dropped["duplicate_text_same_product"] += 1
            continue
        seen_product_text.add(dedupe_key)

        try:
            price = int(float(rec.get("product_price")))
        except (TypeError, ValueError):
            price = ""
        helpful = rec.get("helpful_count")
        try:
            helpful = int(helpful)
        except (TypeError, ValueError):
            helpful = ""
        verified = rec.get("verified_purchase")
        verified = "" if verified is None else bool(verified)

        meta = product_meta.get(str(rec.get("product_id")), {})
        try:
            rating_score = float(meta.get("rating_score"))
        except (TypeError, ValueError):
            rating_score = ""
        rows.append({
            "product_id": rec.get("product_id"),
            "review_id": rid if rid is not None else "",
            "product_name": clean_text(rec.get("product_name") or ""),
            "brand": meta.get("brand") or "",
            "subcategory": rec.get("subcategory"),
            "product_price": price,
            "product_url": f"https://www.daraz.com.bd/products/i{rec.get('product_id')}.html",
            "product_rating_score": rating_score,
            "product_review_count": meta.get("review_count", ""),
            "rating": rating,
            "review_text": original,
            "cleaned_text": cleaned,
            "language": detect_language(cleaned),
            "review_length": len(cleaned.split()),
            "word_count": len(cleaned.split()),
            "is_descriptive": len(cleaned.split()) >= DESCRIPTIVE_MIN_WORDS,
            "aspect_keyword_count": len(aspect_groups_matched(cleaned)),
            "is_multi_aspect": len(aspect_groups_matched(cleaned)) >= 2,
            "review_date": parse_date(rec.get("review_date_raw")),
            "helpful_count": helpful,
            "verified_purchase": verified,
            "source": SOURCE,
            "collected_at": collected_at,
            "collector_id": COLLECTOR_ID,
            "sampling_type": SAMPLING_TYPE,
        })

    # stratified split by rating, 80/10/10, fixed seed
    rng = random.Random(SEED)
    by_rating = defaultdict(list)
    for i, row in enumerate(rows):
        by_rating[row["rating"]].append(i)
    for rating, idxs in by_rating.items():
        rng.shuffle(idxs)
        n = len(idxs)
        n_train = int(round(n * 0.8))
        n_val = int(round(n * 0.1))
        for j, i in enumerate(idxs):
            rows[i]["split"] = "train" if j < n_train else (
                "val" if j < n_train + n_val else "test")

    # deterministic final order: subcategory, product, date
    rows.sort(key=lambda r: (r["subcategory"], str(r["product_id"]),
                             r["review_date"], str(r["review_id"])))

    fieldnames = ["product_id", "review_id", "product_name", "brand",
                  "subcategory", "product_price", "product_url",
                  "product_rating_score", "product_review_count",
                  "rating", "review_text", "cleaned_text",
                  "language", "review_length", "word_count", "is_descriptive",
                  "aspect_keyword_count", "is_multi_aspect",
                  "review_date", "helpful_count",
                  "verified_purchase", "split",
                  "source", "collected_at", "collector_id", "sampling_type"]
    with open(CSV_OUT, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    # Descriptive-only subset (main training set); inherits split from full set
    descriptive_rows = [r for r in rows if r["is_descriptive"]]
    with open(DESCRIPTIVE_CSV_OUT, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(descriptive_rows)

    # Multi-aspect subset: descriptive AND >=2 aspect groups (primary ABSA set)
    multi_rows = [r for r in rows if r["is_descriptive"] and r["is_multi_aspect"]]
    with open(MULTI_ASPECT_CSV_OUT, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(multi_rows)

    # ---- Separate tables: products.csv + reviews_raw.csv ----
    raw_per_product = Counter(str(r.get("product_id")) for r in raw)
    cleaned_per_product = Counter(str(r["product_id"]) for r in rows)
    for rec in raw:
        pid = str(rec.get("product_id"))
        if pid not in product_meta:
            product_meta[pid] = {
                "product_id": pid,
                "product_name": rec.get("product_name"),
                "brand": "",
                "subcategory": rec.get("subcategory"),
                "product_price": rec.get("product_price"),
                "rating_score": "",
                "review_count": "",
            }
    product_rows = []
    for pid, meta in sorted(product_meta.items(),
                            key=lambda kv: (kv[1].get("subcategory", ""),
                                            -(kv[1].get("review_count") or 0)
                                            if isinstance(kv[1].get("review_count"), (int, float))
                                            else 0)):
        try:
            price = int(float(meta.get("product_price")))
        except (TypeError, ValueError):
            price = ""
        try:
            score = float(meta.get("rating_score"))
        except (TypeError, ValueError):
            score = ""
        product_rows.append({
            "product_id": pid,
            "product_name": clean_text(meta.get("product_name") or ""),
            "brand": meta.get("brand") or "",
            "subcategory": meta.get("subcategory"),
            "product_price": price,
            "product_url": f"https://www.daraz.com.bd/products/i{pid}.html",
            "product_rating_score": score,
            "product_review_count": meta.get("review_count", ""),
            "collected_review_count": raw_per_product.get(pid, 0),
            "cleaned_review_count": cleaned_per_product.get(pid, 0),
        })
    product_fields = ["product_id", "product_name", "brand", "subcategory",
                      "product_price", "product_url", "product_rating_score",
                      "product_review_count", "collected_review_count",
                      "cleaned_review_count"]
    with open(PRODUCTS_CSV_OUT, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=product_fields)
        writer.writeheader()
        writer.writerows(product_rows)

    # Reviews as collected, before cleaning (PII still redacted for privacy)
    raw_fields = ["review_id", "product_id", "product_name", "subcategory",
                  "product_price", "rating", "review_text", "review_date_raw",
                  "helpful_count", "verified_purchase"]
    with open(REVIEWS_RAW_CSV_OUT, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=raw_fields)
        writer.writeheader()
        for rec in raw:
            text, _, _ = redact_pii(rec.get("review_text") or "")
            writer.writerow({
                "review_id": rec.get("review_id"),
                "product_id": rec.get("product_id"),
                "product_name": rec.get("product_name"),
                "subcategory": rec.get("subcategory"),
                "product_price": rec.get("product_price"),
                "rating": rec.get("rating"),
                "review_text": text,
                "review_date_raw": rec.get("review_date_raw"),
                "helpful_count": rec.get("helpful_count"),
                "verified_purchase": rec.get("verified_purchase"),
            })

    # Excel files with same data
    def write_excel(data_rows, path, columns=None):
        import pandas as pd
        from openpyxl.utils import get_column_letter
        df = pd.DataFrame(data_rows, columns=columns or fieldnames)
        with pd.ExcelWriter(path, engine="openpyxl") as xl:
            df.to_excel(xl, index=False, sheet_name="reviews")
            ws = xl.sheets["reviews"]
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            widths = {"product_id": 14, "review_id": 16, "product_name": 45,
                      "brand": 16, "subcategory": 20, "product_price": 13,
                      "product_url": 42, "product_rating_score": 14,
                      "product_review_count": 14, "rating": 8,
                      "review_text": 70, "cleaned_text": 70, "language": 10,
                      "review_length": 13, "word_count": 11,
                      "is_descriptive": 14, "aspect_keyword_count": 16,
                      "is_multi_aspect": 14, "review_date": 12,
                      "helpful_count": 13, "verified_purchase": 16, "split": 8,
                      "source": 26, "collected_at": 12, "collector_id": 22,
                      "sampling_type": 30}
            for col_idx, col in enumerate(columns or fieldnames, 1):
                ws.column_dimensions[get_column_letter(col_idx)].width = widths.get(col, 15)

    try:
        write_excel(rows, XLSX_OUT)
        write_excel(descriptive_rows, DESCRIPTIVE_XLSX_OUT)
        write_excel(multi_rows, MULTI_ASPECT_XLSX_OUT)
        write_excel(product_rows, PRODUCTS_XLSX_OUT, columns=product_fields)
        xlsx_ok = True
    except Exception as e:
        print(f"XLSX write failed: {e}")
        xlsx_ok = False

    # ---------------- summary.md (dataset card) ----------------
    progress = load_progress()
    products = []
    if os.path.exists(PRODUCTS_JSON):
        with open(PRODUCTS_JSON, encoding="utf-8") as f:
            products = json.load(f)
    sub_counts = Counter(r["subcategory"] for r in rows)
    sub_products = defaultdict(set)
    for r in rows:
        sub_products[r["subcategory"]].add(r["product_id"])
    rating_counts = Counter(r["rating"] for r in rows)
    lang_counts = Counter(r["language"] for r in rows)
    split_counts = Counter(r["split"] for r in rows)
    dates = sorted(r["review_date"] for r in rows
                   if re.match(r"\d{4}-\d{2}-\d{2}$", r["review_date"] or ""))
    lengths = sorted(r["review_length"] for r in rows)
    n = len(rows)
    mean_len = sum(lengths) / n if n else 0
    median_len = lengths[n // 2] if n else 0
    code_mixed = lang_counts.get("banglish", 0) + lang_counts.get("mixed", 0)
    five_star_share = rating_counts.get(5, 0) / n * 100 if n else 0

    def pct(c):
        return f"{c / n * 100:.1f}%" if n else "-"

    def sample(lang_names, min_words=12):
        cands = [r for r in rows if r["language"] in lang_names
                 and r["review_length"] >= min_words]
        if not cands:
            cands = [r for r in rows if r["language"] in lang_names]
        if not cands:
            return None
        # a mid-length, representative example
        cands.sort(key=lambda r: abs(r["review_length"] - 25))
        return cands[0]

    def esc(t):
        return t.replace("|", "\\|").replace("\n", " ")[:320]

    L = []
    L.append("# Dataset Card — Daraz Bangladesh Electronics Reviews\n")
    L.append(f"**Version:** {DATASET_VERSION} · **Date:** "
             f"{datetime.now().strftime('%d %B %Y')} · **Language:** Bengali / "
             f"English / code-mixed (Banglish)\n")
    L.append("**Purpose:** raw material for aspect-based sentiment analysis (ABSA) "
             "research — dynamic aspect extraction from e-commerce product "
             "reviews (final-year project).\n")
    L.append("## Source & collection method\n")
    L.append("- **Source:** Daraz Bangladesh (daraz.com.bd), electronics category.")
    L.append(f"- **Collection date:** {datetime.now().strftime('%d %B %Y')}.")
    L.append("- **Method:** (1) Product discovery via Daraz's catalog search JSON "
             "endpoint across 29 electronics subcategories (mobile phones, "
             "earbuds/headphones, smartwatches, TVs, speakers, keyboards, "
             "CCTV cameras, charging cables, routers, gaming, trimmers, "
             "neckbands, rice cookers and more; full list in the subcategory "
             "table below); products with the "
             "highest listed review counts were prioritized, and obvious "
             "accessories (cases, covers, stands, holders) were filtered out by "
             "name/price checks. (2) Reviews fetched per product from Daraz's "
             "public review API (`my.daraz.com.bd/pdp/review/getReviewList`, "
             "50 per page, paginated), with polite request delays and retries. "
             "All reviews are genuine reviews returned by Daraz; none were "
             "fabricated. Buyer names were not collected.")
    L.append("- **Files:** `daraz_electronics_reviews.csv` / `.xlsx` (full "
             "cleaned dataset, joined with product info — training-ready, no "
             "joins needed), `daraz_electronics_reviews_descriptive.csv` / "
             "`.xlsx` (descriptive-only subset, main training set), "
             "`products.csv` / `.xlsx` (one row per product), "
             "`daraz_electronics_reviews_multi_aspect.csv` / `.xlsx` "
             "(descriptive + multi-aspect subset, primary ABSA training set), "
             "`reviews_raw.csv` (reviews as collected, before cleaning; PII "
             "redacted), this `summary.md` dataset card, "
             "`scrape_daraz_reviews.py` (discovery + collection) and "
             "`clean_dataset.py` (cleaning/packaging), and "
             "`daraz_electronics_reviews_dataset_v1.zip` containing all of "
             "the above. Tables relate via "
             "`product_id`: `products` (one row per product) joins to the "
             "review files (many rows per product) on `product_id`; the "
             "cleaned review files already carry the joined product columns.")
    L.append("- **Motivation / task:** aspect-based sentiment analysis (ABSA) "
             "with dynamic aspect extraction from real Bangladeshi e-commerce "
             "reviews, where Bengali, English and code-mixed (Banglish) text "
             "coexist — a setting under-represented in existing ABSA corpora. "
             "Electronics and home appliances were chosen because their "
             "reviews naturally discuss multiple aspects (battery, display, "
             "sound, delivery, price, durability, service).")
    L.append("\n## Size\n")
    L.append("| Item | Count |")
    L.append("|---|---:|")
    L.append(f"| Raw reviews fetched | {raw_count:,} |")
    L.append(f"| Cleaned reviews in dataset | {n:,} |")
    L.append(f"| Products selected | {len(products):,} |")
    L.append(f"| Products with >= 1 kept review | {len({r['product_id'] for r in rows}):,} |")
    L.append(f"| Subcategories represented | {len(sub_counts)} |")
    desc_n = sum(1 for r in rows if r["is_descriptive"])
    L.append(f"| Descriptive reviews (>= {DESCRIPTIVE_MIN_WORDS} words) | {desc_n:,} ({pct(desc_n)}) |")
    L.append(f"| Short reviews (< {DESCRIPTIVE_MIN_WORDS} words, kept in full set) | {n - desc_n:,} ({pct(n - desc_n)}) |")
    multi_n = sum(1 for r in rows if r["is_descriptive"] and r["is_multi_aspect"])
    L.append(f"| Multi-aspect descriptive reviews (>= 2 aspect groups) | {multi_n:,} ({pct(multi_n)}) |")
    if dates:
        L.append(f"| Review date range | {dates[0]} to {dates[-1]} |")
    L.append("\n## Fields\n")
    L.append("| Column | Description |")
    L.append("|---|---|")
    L.append("| `product_id` | Daraz item ID |")
    L.append("| `review_id` | Daraz review ID (unique per review) |")
    L.append("| `product_name` | Product title as listed on Daraz |")
    L.append("| `brand` | Brand as listed on Daraz (may be 'No Brand') |")
    L.append("| `product_url` | Daraz product page URL (standard pattern from product_id) |")
    L.append("| `product_rating_score` | Product's overall average rating on Daraz |")
    L.append("| `product_review_count` | Total listed reviews for the product at discovery |")
    L.append("| `subcategory` | Electronics subcategory (from discovery query) |")
    L.append("| `product_price` | Listed price in BDT at collection time |")
    L.append("| `rating` | Star rating given by the reviewer (1-5) |")
    L.append("| `review_text` | Original review text as fetched (PII redacted, see Ethics) |")
    L.append("| `cleaned_text` | HTML/entities stripped, whitespace normalized |")
    L.append("| `language` | Heuristic tag: `bn` (Bengali script), `en` (English), "
             "`banglish` (Roman Bengali), `mixed` (Bengali + Latin code-mixed) |")
    L.append("| `review_length` / `word_count` | Word count of `cleaned_text` |")
    L.append(f"| `is_descriptive` | True if `word_count >= {DESCRIPTIVE_MIN_WORDS}` "
             f"(substantive review; descriptive subset = main training set) |")
    L.append("| `aspect_keyword_count` | Distinct aspect groups matched by the "
             "keyword lexicon (see Multi-aspect) |")
    L.append("| `is_multi_aspect` | True if `aspect_keyword_count >= 2` |")
    L.append("| `review_date` | Date the review was posted (YYYY-MM-DD) |")
    L.append("| `helpful_count` | Up-votes the review received on Daraz |")
    L.append("| `verified_purchase` | Daraz `isPurchased` flag |")
    L.append("| `split` | `train` / `val` / `test` (~80/10/10, stratified by "
             f"rating, seed={SEED}) |")
    L.append(f"| `source` | Constant: {SOURCE} |")
    L.append("| `collected_at` | Collection date (YYYY-MM-DD) |")
    L.append(f"| `collector_id` | Constant: {COLLECTOR_ID} (automated script, not manual) |")
    L.append(f"| `sampling_type` | Constant: {SAMPLING_TYPE} (see Sampling) |")
    L.append("\n## Sampling\n")
    L.append("Purposive sampling of the highest-review electronics products "
             "per subcategory on Daraz BD: within each subcategory, products "
             "were ranked by listed review count and the top products "
             "selected (accessories filtered by name/price checks); all "
             "available text reviews per selected product were collected up "
             "to a per-product cap (350, raised to 500 mid-collection) to "
             "limit domination by a few listings. Expansion rounds added, "
             "per user direction: more smartphones and smartwatches, rice "
             "cookers, a small home-appliance selection, CCTV cameras, "
             "keyboards, charging cables, and aspect-rich types (neckband, "
             "trimmer/shaver, tablet, TV box, gamepad, pen drive/memory card, "
             "SSD, drone, projector, webcam, hair dryer). This is not a "
             "random sample of Daraz reviews; it over-represents popular "
             "products and the categories Bangladeshis review most.")
    L.append("\n## Reviews per subcategory\n")
    L.append("| Subcategory | Reviews | Share | Products |")
    L.append("|---|---:|---:|---:|")
    for sub, cnt in sub_counts.most_common():
        L.append(f"| {sub} | {cnt:,} | {pct(cnt)} | {len(sub_products[sub])} |")
    L.append("\n## Rating distribution\n")
    L.append("| Rating | Reviews | Share |")
    L.append("|---|---:|---:|")
    for rating in (5, 4, 3, 2, 1):
        cnt = rating_counts.get(rating, 0)
        L.append(f"| {rating} star | {cnt:,} | {pct(cnt)} |")
    L.append(f"\nThe distribution is strongly positive-skewed "
             f"({five_star_share:.1f}% five-star), which is typical of "
             f"e-commerce reviews; class weighting / resampling is advisable "
             f"for sentiment training.")
    L.append("\n## Language distribution\n")
    L.append("| Language | Reviews | Share |")
    L.append("|---|---:|---:|")
    lang_labels = {"bn": "Bengali (Bengali script)", "en": "English",
                   "banglish": "Banglish (Roman Bengali)",
                   "mixed": "Mixed (Bengali + Latin)"}
    for lang in ("bn", "en", "banglish", "mixed"):
        cnt = lang_counts.get(lang, 0)
        L.append(f"| {lang_labels[lang]} | {cnt:,} | {pct(cnt)} |")
    L.append(f"| **Code-mixed total (banglish + mixed)** | **{code_mixed:,}** | "
             f"**{pct(code_mixed)}** |")
    L.append("\nLanguage tags are heuristic (Bengali-script ratio + a Roman-Bangla "
             "marker-word list) and approximate — suitable for stratification/"
             "filtering, not as ground-truth labels.")
    L.append("\n## Review length (words in `cleaned_text`)\n")
    L.append("| Statistic | Words |")
    L.append("|---|---:|")
    L.append(f"| Mean | {mean_len:.1f} |")
    L.append(f"| Median | {median_len} |")
    L.append(f"| Min / Max | {lengths[0] if lengths else 0} / {lengths[-1] if lengths else 0} |")
    for threshold in (5, 10, 20):
        cnt = sum(1 for x in lengths if x >= threshold)
        L.append(f"| Reviews with >= {threshold} words | {cnt:,} ({pct(cnt)}) |")
    L.append("\n## Preprocessing pipeline\n")
    L.append("| Step | Removed / affected |")
    L.append("|---|---:|")
    L.append(f"| Raw reviews fetched | {raw_count:,} |")
    L.append(f"| Duplicate review_id removed | {dropped.get('duplicate_review_id', 0):,} |")
    L.append(f"| Exact duplicate text within same product removed | {dropped.get('duplicate_text_same_product', 0):,} |")
    L.append(f"| Empty / whitespace-only (rating-only) removed | {dropped.get('empty_text', 0):,} |")
    L.append(f"| Emoji/symbol-only removed | {dropped.get('emoji_or_symbol_only', 0):,} |")
    L.append(f"| Invalid rating (outside 1-5) removed | {dropped.get('bad_rating', 0):,} |")
    L.append(f"| Spam markers (URL / phone in text) flagged & redacted, kept | {spam_flagged:,} |")
    L.append(f"| PII redactions (email / phone / URL) | {pii_redactions:,} |")
    L.append(f"| Too-short reviews (< {DESCRIPTIVE_MIN_WORDS} words) — NOT removed, flagged `is_descriptive=False` | {n - desc_n:,} |")
    L.append(f"| **Final cleaned dataset** | **{n:,}** |")
    L.append(f"| **Descriptive subset (`is_descriptive=True`)** | **{desc_n:,}** |")
    L.append("\nAdditional steps: HTML tags/entities stripped and whitespace "
             "normalized into `cleaned_text` (original kept in `review_text`); "
             "review dates parsed to ISO format; heuristic language tag and "
             "word count added; stratified train/val/test split by rating "
             f"(~80/10/10, seed={SEED}). The descriptive subset inherits the "
             "full set's split assignments to avoid train/test leakage between "
             "the two files. Short reviews are retained in the full dataset "
             "because they still carry rating signal, but the descriptive "
             "subset is recommended as the main ABSA training set so that "
             "tiny \"very good / khub valo\" reviews do not dominate.")
    L.append("\n## Multi-aspect subset\n")
    L.append(f"Reviews mentioning >= 2 distinct aspect groups (keyword "
             f"lexicon below) and descriptive (>= {DESCRIPTIVE_MIN_WORDS} "
             f"words): **{multi_n:,}** of {n:,} ({pct(multi_n)}); descriptive "
             f"subset: {desc_n:,}. This subset is the primary ABSA training "
             f"set, since multi-aspect reviews (e.g. 'sound valo, bass valo, "
             f"microphone valo') carry the aspect-level signal; single-aspect "
             f"one-liners remain in the full/descriptive files. **Honest "
             f"note:** aspect matching is a keyword heuristic proxy, not gold "
             f"aspect annotation — it misses paraphrases and can false-match "
             f"generic words (e.g. 'quality', 'fast').")
    L.append("\nAspect lexicon (group: keywords, English/Bengali/banglish):\n")
    for group, patterns in ASPECT_LEXICON.items():
        clean_pats = [p.replace("\\b", "") for p in patterns]
        L.append(f"- **{group}**: {', '.join(clean_pats)}")
    L.append("\n## Ethics & privacy\n")
    L.append("- Reviewer names/usernames, buyer IDs and emails were **never "
             "collected**; no usernames appear in any delivered file.")
    L.append("- Emails, Bangladeshi mobile numbers and URLs appearing inside "
             "review text were redacted (`[EMAIL]` / `[PHONE]` / `[URL]`). "
             "Personal names mentioned inside free text cannot be detected "
             "reliably and may rarely remain.")
    L.append("- Reviews are publicly posted product feedback, collected at a "
             "polite rate for academic research; product IDs/names are "
             "retained for aspect/context modelling and reproducibility.")
    L.append("\n## Intended use\n")
    L.append("Training/evaluating ABSA and dynamic aspect-extraction models on "
             "Bengali/English/code-mixed e-commerce text; sentiment "
             "classification with rating as weak label; language/code-mixing "
             "analysis. Not intended for identifying or profiling individual "
             "reviewers or sellers.")
    L.append("\n## Reproducibility\n")
    L.append("```bash")
    L.append("python3 scrape_daraz_reviews.py discover   # product discovery -> products.json")
    L.append("python3 scrape_daraz_reviews.py collect    # review collection -> raw_reviews.jsonl (resumable)")
    L.append("python3 clean_dataset.py                   # cleaning/packaging -> CSV/XLSX + summary.md")
    L.append("```")
    L.append("\n## Train / validation / test split\n")
    L.append("| Split | Reviews | Share |")
    L.append("|---|---:|---:|")
    for split in ("train", "val", "test"):
        cnt = split_counts.get(split, 0)
        L.append(f"| {split} | {cnt:,} | {pct(cnt)} |")
    L.append("\n## Sample reviews\n")
    for label, langs in (("Bengali", ("bn",)), ("English", ("en",)),
                         ("Code-mixed (Banglish/mixed)", ("banglish", "mixed"))):
        s = sample(langs)
        if s:
            L.append(f"**{label}** — {s['rating']} star, {s['subcategory']}, "
                     f"{s['review_date']}:")
            L.append(f"> {esc(s['cleaned_text'])}\n")
    L.append("## Limitations (honest notes)\n")
    L.append(f"- **Positive skew:** {five_star_share:.1f}% of reviews are 5-star; "
             "negative/aspect-critical examples are comparatively scarce.")
    L.append("- **Per-product cap:** reviews were capped per product "
             "(350, raised to 500 mid-collection) and products were prioritized "
             "by review count, so a few popular listings still contribute more "
             "than niche ones; this trades completeness per product for "
             "diversity across products.")
    L.append("- **Subcategory assignment** comes from the discovery search query "
             "with name/price sanity filters; a small amount of search noise "
             "(e.g. a lens accessory) may remain.")
    L.append("- **Big-ticket scarcity:** laptops, tablets and mobile phones have "
             "very few reviews on Daraz BD, so those subcategories are small; "
             "earbuds/headphones, speakers, routers and similar accessories "
             "dominate, reflecting what Bangladeshis actually buy/review there.")
    L.append("- **Language tags are heuristic**, not annotated ground truth.")
    L.append("- **No aspect/sentiment labels yet** — this is the raw corpus for "
             "dynamic aspect extraction/annotation, not a labelled ABSA set.")
    L.append("- Reviews are as returned by Daraz's API in its default order; "
             "possible incentivized or inauthentic reviews on the platform "
             "were not independently verified. Prices/dates are as reported "
             "at collection time.")
    L.append("- Collection used polite delays and retries; "
             + (f"a block was recorded during collection: {progress.get('blocked')}."
                if progress.get("blocked") else
                "no rate-limit (429) or hard block was encountered."))
    with open(SUMMARY_OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")

    print(f"raw={raw_count} cleaned={len(rows)} dropped={dict(dropped)}")
    print(f"subcategories={dict(sub_counts)}")
    print(f"ratings={dict(sorted(rating_counts.items()))}")
    print(f"languages={dict(lang_counts)} splits={dict(split_counts)}")
    print(f"Wrote {CSV_OUT}, {XLSX_OUT if xlsx_ok else '(xlsx failed)'}, {SUMMARY_OUT}")
    return rows


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("discover", "all"):
        only = sys.argv[2].split(",") if len(sys.argv) > 2 else None
        discover(only)
    if cmd in ("collect", "all"):
        collect()
    if cmd in ("build", "all"):
        build()
