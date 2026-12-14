#!/usr/bin/env python3
"""Deep audit of the Daraz electronics reviews dataset. Read-only; prints counts."""
import csv, re, sys, unicodedata
from collections import Counter
from datetime import date

BASE = "/home/hatch/workspace/daraz-electronics-reviews"
sys.path.insert(0, BASE)
from scrape_daraz_reviews import aspect_groups_matched, detect_language

def load(name):
    with open(f"{BASE}/{name}", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

main = load("daraz_electronics_reviews.csv")
desc = load("daraz_electronics_reviews_descriptive.csv")
multi = load("daraz_electronics_reviews_multi_aspect.csv")
products = load("products.csv")
raw = load("reviews_raw.csv")
print(f"rows: main={len(main)} descriptive={len(desc)} multi_aspect={len(multi)} "
      f"products={len(products)} raw={len(raw)}")

# --- character classes ---
def is_emoji(ch):
    o = ord(ch)
    return (0x1F000 <= o <= 0x1FAFF or 0x2600 <= o <= 0x27BF or
            o in (0x2764, 0x2B50, 0x203C, 0x2049, 0x3030, 0x303D, 0x3297, 0x3299) or
            0xFE00 <= o <= 0xFE0F or o == 0x200D or 0x1F1E6 <= o <= 0x1F1FF)

def char_report(rows, col):
    emoji_rows = symbol_rows = control_rows = repl_rows = 0
    emoji_chars = Counter(); other_scripts = Counter()
    for r in rows:
        t = r[col] or ""
        has_e = has_s = has_c = False
        for ch in t:
            if is_emoji(ch):
                has_e = True; emoji_chars[ch] += 1
            cat = unicodedata.category(ch)
            if cat.startswith("S") and ch not in "$+<=>^`|~" and not is_emoji(ch):
                has_s = True
            if cat == "Cc" and ch not in "\t\n\r":
                has_c = True
            if ch == "\ufffd":
                repl_rows += 1
            if cat.startswith("L") and not ("\u0980" <= ch <= "\u09ff") and ord(ch) > 0x250:
                other_scripts[unicodedata.name(ch, "?").split()[0]] += 1
        emoji_rows += has_e; symbol_rows += has_s; control_rows += has_c
    print(f"{col}: rows_with_emoji={emoji_rows} rows_with_other_symbols={symbol_rows} "
          f"rows_with_control_chars={control_rows} replacement_char_occurrences={repl_rows}")
    print(f"  top emoji: {[(c, hex(ord(c)), n) for c, n in emoji_chars.most_common(12)]}")
    print(f"  other-script letters: {other_scripts.most_common(10)}")

char_report(main, "cleaned_text")
char_report(main, "review_text")

# --- empties / whitespace ---
for col in ("review_text", "cleaned_text"):
    empty = sum(1 for r in main if not (r[col] or "").strip())
    leadtrail = sum(1 for r in main if r[col] != (r[col] or "").strip())
    doublespace = sum(1 for r in main if "  " in (r[col] or ""))
    newline = sum(1 for r in main if "\n" in (r[col] or "") or "\r" in (r[col] or ""))
    print(f"{col}: empty={empty} leading/trailing_ws={leadtrail} double_space={doublespace} newline={newline}")

# --- ratings ---
bad_rating = [r for r in main if r["rating"] not in ("1", "2", "3", "4", "5")]
print(f"rating: distribution={dict(sorted(Counter(r['rating'] for r in main).items()))} bad={len(bad_rating)}")

# --- duplicates ---
rids = Counter(r["review_id"] for r in main)
print(f"duplicate review_id values: {sum(1 for k, v in rids.items() if v > 1)} "
      f"(extra rows {sum(v-1 for v in rids.values() if v > 1)}); blank review_id={rids.get('', 0)}")
pairs = Counter((r["product_id"], r["cleaned_text"]) for r in main)
print(f"exact duplicate (product_id, cleaned_text): groups={sum(1 for v in pairs.values() if v > 1)} "
      f"extra rows={sum(v-1 for v in pairs.values() if v > 1)}")
pairs_rt = Counter((r["product_id"], r["review_text"]) for r in main)
print(f"exact duplicate (product_id, review_text): extra rows={sum(v-1 for v in pairs_rt.values() if v > 1)}")

# --- derived field correctness ---
wc_bad = rl_bad = desc_bad = multi_bad = aspect_bad = 0
for r in main:
    words = len((r["cleaned_text"] or "").split())
    if int(r["word_count"]) != words: wc_bad += 1
    if int(r["review_length"]) != words: rl_bad += 1
    if (r["is_descriptive"] == "True") != (words >= 8): desc_bad += 1
    n_aspect = len(aspect_groups_matched(r["cleaned_text"] or ""))
    if int(r["aspect_keyword_count"]) != n_aspect: aspect_bad += 1
    if (r["is_multi_aspect"] == "True") != (n_aspect >= 2): multi_bad += 1
print(f"word_count wrong={wc_bad} review_length wrong={rl_bad} is_descriptive wrong={desc_bad} "
      f"aspect_keyword_count wrong={aspect_bad} is_multi_aspect wrong={multi_bad}")

# --- subsets exactness ---
main_by_id = {r["review_id"]: r for r in main}
def subset_check(rows, name, predicate):
    ids = [r["review_id"] for r in rows]
    missing = sum(1 for i in ids if i not in main_by_id)
    diff = sum(1 for r in rows if r["review_id"] in main_by_id and r != main_by_id[r["review_id"]])
    expected = {r["review_id"] for r in main if predicate(r)}
    print(f"{name}: rows={len(rows)} ids_not_in_main={missing} rows_differing_from_main={diff} "
          f"expected_by_flags={len(expected)} extra_vs_flags={len(set(ids) - expected)} "
          f"missing_vs_flags={len(expected - set(ids))} dup_ids={len(ids) - len(set(ids))}")
subset_check(desc, "descriptive", lambda r: r["is_descriptive"] == "True")
subset_check(multi, "multi_aspect",
             lambda r: r["is_descriptive"] == "True" and r["is_multi_aspect"] == "True")

# --- split ---
print(f"split: {dict(Counter(r['split'] for r in main))}")
for s in ("train", "val", "test"):
    print(f"  {s} rating dist: {dict(sorted(Counter(r['rating'] for r in main if r['split'] == s).items()))}")

# --- language sanity ---
print(f"language: {dict(Counter(r['language'] for r in main))}")
BN = re.compile(r"[\u0980-\u09ff]")
lang_mismatch = 0; examples = []
for r in main:
    t = r["cleaned_text"] or ""
    bn_chars = len(BN.findall(t)); latin = len(re.findall(r"[A-Za-z]", t))
    tag = r["language"]
    suspicious = ((tag == "bn" and bn_chars == 0) or
                  (tag in ("en", "banglish") and bn_chars > latin) or
                  (tag == "mixed" and bn_chars == 0))
    recomputed = detect_language(t)
    if recomputed != tag:
        lang_mismatch += 1
        if len(examples) < 5: examples.append((tag, recomputed, t[:60]))
    if suspicious and len(examples) < 10:
        examples.append(("SUSPECT", tag, t[:60]))
print(f"language tag != recomputed detect_language: {lang_mismatch}; examples={examples}")

# --- products join + counts ---
prod_ids = {p["product_id"] for p in products}
orphans = sum(1 for r in main if r["product_id"] not in prod_ids)
actual = Counter(r["product_id"] for r in main)
count_mismatch = [(p["product_id"], p["cleaned_review_count"], actual.get(p["product_id"], 0))
                  for p in products if int(p["cleaned_review_count"]) != actual.get(p["product_id"], 0)]
print(f"products={len(products)} orphan_reviews={orphans} cleaned_count_mismatches={len(count_mismatch)} {count_mismatch[:5]}")
# product fields consistency between main rows and products.csv
prod_by_id = {p["product_id"]: p for p in products}
field_diff = Counter()
for r in main:
    p = prod_by_id.get(r["product_id"])
    if not p: continue
    for f in ("product_name", "brand", "subcategory", "product_price",
              "product_url", "product_rating_score", "product_review_count"):
        if r[f] != p[f]: field_diff[f] += 1
print(f"main-vs-products field diffs: {dict(field_diff)}")

# --- numeric sanity ---
def num_report(rows, col, lo=None, hi=None):
    vals, bad = [], 0
    for r in rows:
        try: vals.append(float(r[col]))
        except (ValueError, TypeError): bad += 1
    if vals:
        print(f"{col}: n={len(vals)} unparseable={bad} min={min(vals)} max={max(vals)} "
              f"zeros={sum(1 for v in vals if v == 0)} negatives={sum(1 for v in vals if v < 0)}")
num_report(products, "product_price"); num_report(products, "product_rating_score")
num_report(products, "product_review_count"); num_report(main, "helpful_count")
print(f"verified_purchase values: {dict(Counter(r['verified_purchase'] for r in main))}")
print(f"brand blank={sum(1 for p in products if not p['brand'].strip())} "
      f"'No Brand'={sum(1 for p in products if p['brand'] == 'No Brand')} "
      f"subcategory blank={sum(1 for p in products if not p['subcategory'].strip())}")
print(f"subcategory dist: {dict(Counter(p['subcategory'] for p in products).most_common())}")

# --- dates ---
today = date.today().isoformat()
bad_date = future = blank_date = 0; date_examples = []
for r in main:
    d = (r["review_date"] or "").strip()
    if not d: blank_date += 1; continue
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        bad_date += 1
        if len(date_examples) < 5: date_examples.append(d)
    elif d > today:
        future += 1
        if len(date_examples) < 5: date_examples.append(d)
print(f"review_date: blank={blank_date} non-ISO={bad_date} future={future} examples={date_examples} "
      f"min={min(r['review_date'] for r in main if r['review_date'])} max={max(r['review_date'] for r in main)}")
print(f"collected_at values: {dict(Counter(r['collected_at'] for r in main))}")
print(f"source values: {dict(Counter(r['source'] for r in main))}")
print(f"collector_id values: {dict(Counter(r['collector_id'] for r in main))}")
print(f"sampling_type values: {dict(Counter(r['sampling_type'] for r in main))}")

# --- PII / HTML / entities / mojibake ---
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"(?:\+?880|0)1[3-9][\s-]?\d{4}[\s-]?\d{4}")
URL = re.compile(r"https?://\S+|www\.\S+")
TAG = re.compile(r"<[a-zA-Z/][^>]*>")
ENTITY = re.compile(r"&(?:amp|lt|gt|quot|#\d+|nbsp);")
MOJI = re.compile(r"Ã[\x80-\xbf]|à¦|â€")
for col in ("review_text", "cleaned_text", "product_name"):
    print(f"{col}: email={sum(1 for r in main if EMAIL.search(r[col] or ''))} "
          f"phone={sum(1 for r in main if PHONE.search(r[col] or ''))} "
          f"url={sum(1 for r in main if URL.search(r[col] or ''))} "
          f"html_tag={sum(1 for r in main if TAG.search(r[col] or ''))} "
          f"entity={sum(1 for r in main if ENTITY.search(r[col] or ''))} "
          f"mojibake={sum(1 for r in main if MOJI.search(r[col] or ''))} "
          f"redaction_markers={sum(1 for r in main if '[PHONE]' in (r[col] or '') or '[EMAIL]' in (r[col] or '') or '[URL]' in (r[col] or ''))}")

# --- raw file ---
print(f"raw: rows={len(raw)} dup review_id extra={len(raw) - len({r['review_id'] for r in raw})} "
      f"empty text={sum(1 for r in raw if not (r['review_text'] or '').strip())} "
      f"rating dist={dict(sorted(Counter(r['rating'] for r in raw).items()))}")
raw_emoji = sum(1 for r in raw if any(is_emoji(c) for c in (r["review_text"] or "")))
print(f"raw rows with emoji in review_text: {raw_emoji}")
