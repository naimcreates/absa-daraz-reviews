#!/usr/bin/env python3
"""v1.1 fix pass (12 Dec 2026 audit): remove emoji/decorative symbols from
cleaned_text (the original clean_text never did), recompute derived fields,
align 1 product price + 1 subcategory inconsistency, regenerate CSV/XLSX,
summary.md numbers, and the zip. review_text untouched. No rows dropped
unless cleaned_text becomes empty (reported). Splits preserved."""
import csv, html, re, statistics, sys, unicodedata, zipfile
from collections import Counter

BASE = "/home/hatch/workspace/daraz-electronics-reviews"
sys.path.insert(0, BASE)
from scrape_daraz_reviews import aspect_groups_matched, detect_language

# ---------- new cleaned_text definition ----------
EMOJI_RANGES = [(0x1F000, 0x1FAFF), (0x2600, 0x27BF), (0x2B00, 0x2BFF),
                (0x2190, 0x21FF), (0x2900, 0x297F), (0x25A0, 0x25FF),
                (0xFE00, 0xFE0F), (0xE0020, 0xE007F)]
EMOJI_SINGLES = {0x203C, 0x2049, 0x3030, 0x303D, 0x3297, 0x3299, 0x20E3, 0xFFFD}
KEEP_SINGLES = {0x00B0}  # degree sign: semantic in "360° camera"

def _is_emoji_or_decorative(ch):
    o = ord(ch)
    if o in EMOJI_SINGLES:
        return True
    if any(lo <= o <= hi for lo, hi in EMOJI_RANGES):
        return True
    # other symbols / modifier symbols (stars, hearts, checks, etc.);
    # currency (Sc, incl. taka sign) and basic math (+ = < >) are kept
    if unicodedata.category(ch) in ("So", "Sk") and ord(ch) not in KEEP_SINGLES:
        return True
    return False

def clean_v2(text):
    t = html.unescape(str(text or ""))
    t = re.sub(r"<[^>]+>", " ", t)
    # Fold decorative letterforms (mathematical bold, fullwidth, circled
    # digits, ligatures...) to plain ASCII, per character. Bengali block is
    # never normalized: NFC/NFKC decompose য়/ড়/ঢ় (composition-excluded),
    # which would silently change Bengali spelling vs review_text and break
    # Bengali aspect-keyword substring matching.
    folded = []
    for ch in t:
        if "\u0980" <= ch <= "\u09ff" or ord(ch) < 0x80:
            folded.append(ch)
        else:
            folded.append(unicodedata.normalize("NFKC", ch))
    t = "".join(folded)
    out = []
    for i, ch in enumerate(t):
        cat = unicodedata.category(ch)
        if ch in ("\u200c", "\u200d"):  # ZWNJ/ZWJ: keep only inside Bengali words
            prev = t[i - 1] if i > 0 else ""
            nxt = t[i + 1] if i + 1 < len(t) else ""
            if "\u0980" <= prev <= "\u09ff" and "\u0980" <= nxt <= "\u09ff":
                out.append(ch)
            continue
        if cat in ("Cc", "Cf") or _is_emoji_or_decorative(ch):
            # control/format chars (ZWSP, BOM, LRM...) and emoji/decorative
            # symbols are dropped, but keep token separation:
            # "sound🔊bass" -> "sound bass", not "soundbass"
            prev = out[-1] if out else ""
            nxt = t[i + 1] if i + 1 < len(t) else ""
            if prev.isalnum() and nxt.isalnum():
                out.append(" ")
            continue
        out.append(ch)
    return re.sub(r"\s+", " ", "".join(out)).strip()

# ---------- load ----------
def load(name):
    with open(f"{BASE}/{name}", newline="", encoding="utf-8") as f:
        rdr = csv.DictReader(f)
        return rdr.fieldnames, list(rdr)

fields, main = load("daraz_electronics_reviews.csv")
pfields, products = load("products.csv")
print(f"loaded main={len(main)} products={len(products)}")

# ---------- fix products subcategory (TECNO tablet mislabelled) ----------
sub_fixes = 0
for p in products:
    if p["product_id"] == "1583008431" and p["subcategory"] != "tablets":
        p["subcategory"] = "tablets"; sub_fixes += 1
print(f"products subcategory fixes: {sub_fixes}")

# ---------- fix review rows ----------
prod_by_id = {p["product_id"]: p for p in products}
changed_text = price_fixes = lang_changes = desc_changes = multi_changes = 0
wc_delta = Counter(); flip_dir = Counter()
kept, dropped_empty = [], []
for r in main:
    old_cleaned = r["cleaned_text"]
    new_cleaned = clean_v2(r["review_text"])  # derive from original, not from old cleaned
    if new_cleaned != old_cleaned:
        changed_text += 1
    if not new_cleaned:
        dropped_empty.append(r["review_id"])
        continue
    # align price with products table (1 product differed)
    p = prod_by_id[r["product_id"]]
    if r["product_price"] != p["product_price"]:
        r["product_price"] = p["product_price"]; price_fixes += 1
    words = len(new_cleaned.split())
    wc_delta[words - int(r["word_count"])] += 1
    new_lang = detect_language(new_cleaned)
    if new_lang != r["language"]:
        lang_changes += 1
    n_aspect = len(aspect_groups_matched(new_cleaned))
    new_desc = words >= 8
    new_multi = n_aspect >= 2
    if new_desc != (r["is_descriptive"] == "True"):
        desc_changes += 1
        flip_dir[f"desc_{r['is_descriptive']}->{new_desc}"] += 1
    if new_multi != (r["is_multi_aspect"] == "True"):
        multi_changes += 1
        flip_dir[f"multi_{r['is_multi_aspect']}->{new_multi}"] += 1
    r["cleaned_text"] = new_cleaned
    r["language"] = new_lang
    r["review_length"] = str(words)
    r["word_count"] = str(words)
    r["is_descriptive"] = str(new_desc)
    r["aspect_keyword_count"] = str(n_aspect)
    r["is_multi_aspect"] = str(new_multi)
    kept.append(r)

print(f"cleaned_text changed rows: {changed_text}")
print(f"dropped (empty after cleaning): {len(dropped_empty)} {dropped_empty[:5]}")
print(f"price aligned rows: {price_fixes}; language tag changes: {lang_changes}")
print(f"is_descriptive flips: {desc_changes}; is_multi_aspect flips: {multi_changes}; directions: {dict(flip_dir)}")
print(f"word_count delta distribution: {dict(sorted(wc_delta.items()))}")

# duplicate collisions created by emoji removal (rows kept per instruction)
pairs = Counter((r["product_id"], r["cleaned_text"].lower()) for r in kept)
coll_groups = sum(1 for v in pairs.values() if v > 1)
coll_extra = sum(v - 1 for v in pairs.values() if v > 1)
print(f"duplicate (product_id, cleaned_text.lower()) after fix: groups={coll_groups} extra_rows={coll_extra}")

desc = [r for r in kept if r["is_descriptive"] == "True"]
multi = [r for r in kept if r["is_descriptive"] == "True" and r["is_multi_aspect"] == "True"]
print(f"final: main={len(kept)} descriptive={len(desc)} multi_aspect={len(multi)}")

# products counts refresh (in case of drops)
cleaned_per = Counter(r["product_id"] for r in kept)
for p in products:
    p["cleaned_review_count"] = str(cleaned_per.get(p["product_id"], 0))

# ---------- write CSVs ----------
def write_csv(name, fieldnames, rows):
    with open(f"{BASE}/{name}", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader(); w.writerows(rows)
    print(f"wrote {name}: {len(rows)} rows")

write_csv("daraz_electronics_reviews.csv", fields, kept)
write_csv("daraz_electronics_reviews_descriptive.csv", fields, desc)
write_csv("daraz_electronics_reviews_multi_aspect.csv", fields, multi)
write_csv("products.csv", pfields, products)

# ---------- write XLSX (tidy: bold header, freeze, filter, widths) ----------
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

WIDTHS = {"product_id": 14, "review_id": 16, "product_name": 45, "brand": 16,
          "subcategory": 20, "product_price": 13, "product_url": 42,
          "product_rating_score": 14, "product_review_count": 14, "rating": 8,
          "review_text": 70, "cleaned_text": 70, "language": 10,
          "review_length": 13, "word_count": 11, "is_descriptive": 14,
          "aspect_keyword_count": 16, "is_multi_aspect": 14, "review_date": 12,
          "helpful_count": 13, "verified_purchase": 16, "split": 8,
          "source": 26, "collected_at": 12, "collector_id": 22,
          "sampling_type": 30, "collected_review_count": 16,
          "cleaned_review_count": 16}
INT_COLS = {"product_price", "product_review_count", "rating", "review_length",
            "word_count", "aspect_keyword_count", "helpful_count",
            "collected_review_count", "cleaned_review_count"}
FLOAT_COLS = {"product_rating_score"}
BOOL_COLS = {"is_descriptive", "is_multi_aspect", "verified_purchase"}

def cell_value(col, v):
    if v == "" or v is None:
        return None
    if col in INT_COLS:
        try: return int(float(v))
        except ValueError: return v
    if col in FLOAT_COLS:
        try: return float(v)
        except ValueError: return v
    if col in BOOL_COLS:
        return v == "True"
    return v

def write_xlsx(name, sheet, fieldnames, rows):
    wb = Workbook()
    ws = wb.active
    ws.title = sheet
    header_fill = PatternFill("solid", fgColor="D9E2F3")
    header_font = Font(bold=True)
    ws.append(fieldnames)
    for c in ws[1]:
        c.fill = header_fill; c.font = header_font
    for r in rows:
        ws.append([cell_value(col, r[col]) for col in fieldnames])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for i, col in enumerate(fieldnames, 1):
        ws.column_dimensions[get_column_letter(i)].width = WIDTHS.get(col, 15)
    wb.save(f"{BASE}/{name}")
    print(f"wrote {name}: {len(rows)} rows, sheet={sheet}")

write_xlsx("daraz_electronics_reviews.xlsx", "reviews", fields, kept)
write_xlsx("daraz_electronics_reviews_descriptive.xlsx", "descriptive", fields, desc)
write_xlsx("daraz_electronics_reviews_multi_aspect.xlsx", "multi_aspect", fields, multi)
write_xlsx("products.xlsx", "products", pfields, products)

# ---------- stats for summary.md / sheet ----------
n = len(kept)
lang_counts = Counter(r["language"] for r in kept)
words_list = [int(r["word_count"]) for r in kept]
stats = {
    "n": n, "desc": len(desc), "multi": len(multi), "short": n - len(desc),
    "lang": dict(lang_counts),
    "mean_words": round(statistics.mean(words_list), 1),
    "median_words": statistics.median(words_list),
    "min_words": min(words_list), "max_words": max(words_list),
    "ge5": sum(1 for w in words_list if w >= 5),
    "ge10": sum(1 for w in words_list if w >= 10),
    "ge20": sum(1 for w in words_list if w >= 20),
    "split": dict(Counter(r["split"] for r in kept)),
    "rating": dict(Counter(r["rating"] for r in kept)),
}
import json
with open("/tmp/daraz_fix_stats.json", "w") as f:
    json.dump(stats, f, indent=1)
print(json.dumps(stats, indent=1))
