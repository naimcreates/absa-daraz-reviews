#!/usr/bin/env python3
"""Independent reproduction of V1 audit claims (Subagent A, V2 audit+backup).
Reads V1 files read-only; writes v2/audit_reproduction.json/.md,
v2/exclusion_report.csv, v2/manual_sample_200.csv (sample for inspection).
Definitions are documented inline; nothing is imported from V1 scripts
except where explicitly noted as a cross-check (none for headline counts).
"""
import csv, json, re, statistics, unicodedata
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path.home() / "workspace/daraz-electronics-reviews"
V2 = BASE / "v2"

def load_csv(name):
    with open(BASE / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

main = load_csv("daraz_electronics_reviews.csv")
desc = load_csv("daraz_electronics_reviews_descriptive.csv")
multi = load_csv("daraz_electronics_reviews_multi_aspect.csv")
products = load_csv("products.csv")
raw_csv = load_csv("reviews_raw.csv")
raw_jsonl = []
with open(BASE / "raw_reviews.jsonl", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if line:
            raw_jsonl.append(json.loads(line))

claims = []  # (claim, claimed, reproduced, note)
def claim(name, claimed, reproduced, note=""):
    agree = (claimed == reproduced)
    claims.append({"claim": name, "claimed": claimed, "reproduced": reproduced,
                   "agree": agree, "note": note})
    return reproduced

# ---------- headline sizes ----------
claim("raw reviews (raw_reviews.jsonl lines)", 57995, len(raw_jsonl))
claim("raw reviews (reviews_raw.csv rows)", 57995, len(raw_csv),
      "reviews_raw.csv is the PII-redacted raw export")
claim("cleaned reviews", 54483, len(main))
claim("unique review IDs in cleaned", 54483, len({r["review_id"] for r in main}))
claim("products (products.csv rows)", 314, len(products))
claim("products with >=1 cleaned review", 314, len({r["product_id"] for r in main}))
claim("subcategories (cleaned reviews)", 29, len({r["subcategory"] for r in main}))
claim("subcategories (products.csv)", 29, len({p["subcategory"] for p in products}))
claim("descriptive reviews (file rows)", 34109, len(desc))
claim("descriptive flag True in main", 34109,
      sum(1 for r in main if r["is_descriptive"] == "True"))
claim("multi-aspect reviews (file rows)", 14746, len(multi))
claim("multi-aspect = descriptive & is_multi_aspect in main", 14746,
      sum(1 for r in main if r["is_descriptive"] == "True" and r["is_multi_aspect"] == "True"))

# ---------- ratings ----------
ratings = Counter(r["rating"] for r in main)
for star, claimed in [("5",45364),("4",4140),("3",1642),("2",745),("1",2592)]:
    claim(f"rating {star} star", claimed, ratings.get(star,0))
pct45 = round(100*(ratings["4"]+ratings["5"])/len(main),2)
claim("% 4-5 star", 90.86, pct45, f"({ratings['4']}+{ratings['5']})/{len(main)}")

# ---------- languages ----------
langs = Counter(r["language"] for r in main)
for lang, claimed in [("bn",25369),("en",20968),("banglish",7449),("mixed",697)]:
    claim(f"language {lang}", claimed, langs.get(lang,0))

BN = re.compile(r"[\u0980-\u09FF]"); LATIN = re.compile(r"[A-Za-z]")
# Suspect-tag heuristics (independent of V1 detect_language):
#  a) mixed but no Bengali script at all (numeric/punct/Latin-only -> cannot be bn+Latin mix)
#  b) bn but Bengali chars <50% of (bn+latin) letters
#  c) en/banglish but Bengali chars >=15% of letters (should be at least mixed by script)
#  d) en containing >=2 strong Roman-Bangla markers (small independent list)
#  e) banglish with zero markers from that list (possible English false positive)
MARKERS = {"valo","bhalo","khub","onek","paichi","paisi","jinish","jinis","kinlam",
 "hobe","hoise","ache","chilo","bhai","vai","amar","kemon","kintu","gula","sob",
 "shob","ekdom","sundor","kharap","dhonnobad","diye","pelam","lagbe","jonno",
 "sathe","theke","ekhon","ajke","thik","dekhte","bujhlam","asole","jodi","joss",
 "dorkar","dam","taka","kore","kora","nai","mone","somoy","keno","apnar"}
suspects = defaultdict(list)
for r in main:
    t = r["cleaned_text"] or ""; tag = r["language"]
    bn = len(BN.findall(t)); lat = len(LATIN.findall(t)); tot = bn+lat
    toks = re.findall(r"[a-z']+", t.lower())
    hits = [x for x in toks if x in MARKERS]
    if tag == "mixed" and bn == 0:
        suspects["mixed_no_bengali_script"].append(r)
    if tag == "bn" and tot and bn/tot < 0.5:
        suspects["bn_but_majority_latin"].append(r)
    if tag in ("en","banglish") and tot and bn/tot >= 0.15:
        suspects["en_or_banglish_but_substantial_bengali"].append(r)
    if tag == "en" and len(hits) >= 2:
        suspects["en_but_2plus_banglish_markers"].append(r)
    if tag == "banglish" and not hits:
        suspects["banglish_no_marker_in_independent_list"].append(r)
    if tot == 0:
        suspects["no_bn_or_latin_letters"].append(r)

def ex(rows, n=6):
    return [{"review_id":r["review_id"],"language":r["language"],"rating":r["rating"],
             "cleaned_text":(r["cleaned_text"] or "")[:220]} for r in rows[:n]]
suspect_summary = {k:{"count":len(v),"examples":ex(v)} for k,v in suspects.items()}

# ---------- repeated texts ----------
# Beyond-first-occurrence = rows - distinct values (global, across products).
ct = [r["cleaned_text"] for r in main]
claim("repeated cleaned texts beyond first (global, exact)", 4516, len(ct)-len(set(ct)),
      f"distinct cleaned_text={len(set(ct))}")
def normalize(t):
    # Documented normalization: lowercase, strip punctuation (Unicode category P*),
    # collapse whitespace. Bengali vowel signs (Mc/Mn) are NOT punctuation, kept.
    t = t.lower()
    t = "".join(" " if unicodedata.category(c).startswith("P") else c for c in t)
    return re.sub(r"\s+"," ",t).strip()
nt = [normalize(t) for t in ct]
claim("repeated normalized texts beyond first (global)", 5012, len(nt)-len(set(nt)),
      "normalization: lower, punctuation->space, collapse ws; distinct="+str(len(set(nt))))
# variants for context
ct_lower = [t.lower() for t in ct]
pairs_prod = [(r["product_id"], r["cleaned_text"]) for r in main]
pairs_prod_lower = [(r["product_id"], r["cleaned_text"].lower()) for r in main]
dup_variants = {
 "global_exact_beyond_first": len(ct)-len(set(ct)),
 "global_lower_beyond_first": len(ct_lower)-len(set(ct_lower)),
 "within_product_exact_beyond_first": len(pairs_prod)-len(set(pairs_prod)),
 "within_product_lower_beyond_first": len(pairs_prod_lower)-len(set(pairs_prod_lower)),
 "global_normalized_beyond_first": len(nt)-len(set(nt)),
 "distinct_cleaned": len(set(ct)), "distinct_normalized": len(set(nt)),
 "texts_appearing_2plus": sum(1 for v in Counter(ct).values() if v>1),
 "max_multiplicity_cleaned": max(Counter(ct).values()),
 "most_common_cleaned": Counter(ct).most_common(10),
}

# ---------- split leakage ----------
splits = Counter(r["split"] for r in main)
train = [r for r in main if r["split"]=="train"]; val=[r for r in main if r["split"]=="val"]
test = [r for r in main if r["split"]=="test"]
train_products = {r["product_id"] for r in train}
train_texts = {r["cleaned_text"] for r in train}
train_norm = {normalize(r["cleaned_text"]) for r in train}
claim("test reviews", 5449, len(test))
claim("test reviews whose product also in train", 5449,
      sum(1 for r in test if r["product_id"] in train_products))
claim("test reviews with exact cleaned_text also in train", 530,
      sum(1 for r in test if r["cleaned_text"] in train_texts))
split_extra = {
 "splits": dict(splits),
 "val_products_also_in_train": sum(1 for r in val if r["product_id"] in train_products),
 "val_exact_text_in_train": sum(1 for r in val if r["cleaned_text"] in train_texts),
 "test_normalized_text_in_train": sum(1 for r in test if normalize(r["cleaned_text"]) in train_norm),
 "test_products_distinct": len({r["product_id"] for r in test}),
 "train_products_distinct": len(train_products),
 "products_in_all_three_splits": len(train_products & {r["product_id"] for r in val} & {r["product_id"] for r in test}),
}

# ---------- review_length == word_count ----------
claim("records where review_length == word_count", 54483,
      sum(1 for r in main if r["review_length"]==r["word_count"]))
claim("records where word_count == len(cleaned_text.split())", 54483,
      sum(1 for r in main if int(r["word_count"])==len((r["cleaned_text"] or "").split())))

# ---------- emoji ----------
# Primary broad definition (documented): U+1F000-1FAFF, U+2600-27BF, U+2B00-2BFF.
# Also report narrow pictographic-only and V1.1-cleaner ranges, because the
# claimed 7,178 is definition-sensitive.
def has_range(t, ranges):
    return any(any(lo<=ord(c)<=hi for lo,hi in ranges) for c in t)
EMOJI_DEFS = {
 "broad_1F000-1FAFF+2600-27BF+2B00-2BFF": [(0x1F000,0x1FAFF),(0x2600,0x27BF),(0x2B00,0x2BFF)],
 "pictographic_only_1F000-1FAFF": [(0x1F000,0x1FAFF)],
 "1F300-1FAFF_only": [(0x1F300,0x1FAFF)],
 "1F300-1FAFF+2600-27BF": [(0x1F300,0x1FAFF),(0x2600,0x27BF)],
 "v11_cleaner_ranges": [(0x1F000,0x1FAFF),(0x2600,0x27BF),(0x2B00,0x2BFF),
   (0x2190,0x21FF),(0x2900,0x297F),(0x25A0,0x25FF),(0xFE00,0xFE0F),(0xE0020,0xE007F)],
}
emoji_counts = {}
for name, ranges in EMOJI_DEFS.items():
    emoji_counts[name] = {
      "review_text_rows": sum(1 for r in main if has_range(r["review_text"] or "", ranges)),
      "cleaned_text_rows": sum(1 for r in main if has_range(r["cleaned_text"] or "", ranges))}
claim("emoji-range chars in review_text (U+1F300-1FAFF)", 7178,
      emoji_counts["1F300-1FAFF_only"]["review_text_rows"],
      "exact under U+1F300-1FAFF; broader defs give 8572-8574, see emoji_counts")
claim("emoji-range chars in cleaned_text (broad def)", 0,
      emoji_counts["broad_1F000-1FAFF+2600-27BF+2B00-2BFF"]["cleaned_text_rows"])

# ---------- brand / sampling ----------
brand_empty = sum(1 for r in main if not (r["brand"] or "").strip())
brand_nobrand = sum(1 for r in main if r["brand"]=="No Brand")
claim("records missing brand (empty/blank)", 6892, brand_empty,
      f"'No Brand' separately={brand_nobrand}; empty+NoBrand={brand_empty+brand_nobrand} "
      f"({100*(brand_empty+brand_nobrand)/len(main):.1f}%)")
claim("sampling_type=purposive_highest_review_products (all)", 54483,
      sum(1 for r in main if r["sampling_type"]=="purposive_highest_review_products"))
brand_extra = {"empty":brand_empty,"no_brand":brand_nobrand,
  "distinct_brands":len({r["brand"] for r in main}),
  "products_empty_brand":sum(1 for p in products if not (p["brand"] or "").strip()),
  "products_no_brand":sum(1 for p in products if p["brand"]=="No Brand"),
  "top_brands":Counter(r["brand"] for r in main).most_common(10)}

# ---------- categories ----------
cat_claims = {"laptops":7,"tablets":12,"cameras":41,"gamepads":163,"mobile_phones":170,
 "projectors":226,"monitors_printers":241,"webcams":264,"ssds":301,"drones":565,
 "rice_cookers":710,"tv_boxes":776,"tvs":904,"storage":954}
cat_counts = Counter(r["subcategory"] for r in main)
for cat, claimed in cat_claims.items():
    claim(f"subcategory {cat} reviews", claimed, cat_counts.get(cat,0))
all_cats = [{"subcategory":k,"reviews":v,"share_pct":round(100*v/len(main),2),
             "products":len({r["product_id"] for r in main if r["subcategory"]==k})}
            for k,v in cat_counts.most_common()]

# ---------- product concentration ----------
per_product = Counter(r["product_id"] for r in main)
counts_sorted = sorted(per_product.values(), reverse=True)
prod_name = {}
for r in main: prod_name.setdefault(r["product_id"], (r["product_name"], r["subcategory"], r["brand"]))
top_products = [{"product_id":pid,"reviews":n,"share_pct":round(100*n/len(main),3),
                 "subcategory":prod_name[pid][1],"brand":prod_name[pid][2],
                 "product_name":prod_name[pid][0][:120]}
                for pid,n in per_product.most_common(15)]
def share_top(k): return round(100*sum(counts_sorted[:k])/len(main),2)
concentration = {
 "reviews_per_product": {"min":min(counts_sorted),"max":max(counts_sorted),
   "mean":round(statistics.mean(counts_sorted),2),"median":statistics.median(counts_sorted),
   "stdev":round(statistics.pstdev(counts_sorted),2),
   "p90":sorted(counts_sorted)[int(0.9*len(counts_sorted))]},
 "top1_share_pct":share_top(1),"top5_share_pct":share_top(5),
 "top10_share_pct":share_top(10),"top20_share_pct":share_top(20),
 "top50_share_pct":share_top(50),
 "products_with_1_review":sum(1 for v in counts_sorted if v==1),
 "products_with_lt10":sum(1 for v in counts_sorted if v<10),
 "products_with_100plus":sum(1 for v in counts_sorted if v>=100),
 "products_with_300plus":sum(1 for v in counts_sorted if v>=300),
 "top_products":top_products,
}

# ---------- exclusion investigation ----------
# Replay V1 build() order independently (logic read from scrape script, re-implemented):
# 1 duplicate review_id  2 cleaned empty  3 no [bn/latin/digit] alnum
# 4 bad rating  5 duplicate (product_id, cleaned.lower())
# BUT cleaned here must be pre-v1.1 clean (HTML/ws only in original v1.0?) --
# scrape script now contains v1.1 clean_text. We implement BOTH:
#  A) current clean_text equivalent (emoji removed)  B) simple html/ws clean.
# Then compare kept IDs vs actual cleaned IDs to see which reproduces V1.
import html as htmlmod
TAG_RE = re.compile(r"<[^>]+>"); WS_RE = re.compile(r"\s+")
ALNUM_RE = re.compile(r"[\u0980-\u09FFA-Za-z0-9]")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"(?:\+?880|0)1[3-9][\s-]?\d{4}[\s-]?\d{4}")
URL_RE = re.compile(r"https?://\S+|www\.\S+")
def redact(t):
    for pat,repl in ((EMAIL_RE,"[EMAIL]"),(PHONE_RE,"[PHONE]"),(URL_RE,"[URL]")):
        t = pat.sub(repl,t)
    return t
_EMOJI_RANGES=[(0x1F000,0x1FAFF),(0x2600,0x27BF),(0x2B00,0x2BFF),(0x2190,0x21FF),
 (0x2900,0x297F),(0x25A0,0x25FF),(0xFE00,0xFE0F),(0xE0020,0xE007F)]
_EMOJI_SINGLES={0x203C,0x2049,0x3030,0x303D,0x3297,0x3299,0x20E3,0xFFFD}
def is_decor(ch):
    o=ord(ch)
    if o in _EMOJI_SINGLES: return True
    if any(lo<=o<=hi for lo,hi in _EMOJI_RANGES): return True
    return unicodedata.category(ch) in ("So","Sk") and o!=0x00B0
def clean_current(text):
    if not text: return ""
    t=htmlmod.unescape(str(text)); t=TAG_RE.sub(" ",t)
    t="".join(ch if ("\u0980"<=ch<="\u09ff" or ord(ch)<0x80)
              else unicodedata.normalize("NFKC",ch) for ch in t)
    out=[]
    for i,ch in enumerate(t):
        if ch in ("\u200c","\u200d"):
            prev=t[i-1] if i>0 else ""; nxt=t[i+1] if i+1<len(t) else ""
            if "\u0980"<=prev<="\u09ff" and "\u0980"<=nxt<="\u09ff": out.append(ch)
            continue
        if unicodedata.category(ch) in ("Cc","Cf") or is_decor(ch):
            prev=out[-1] if out else ""; nxt=t[i+1] if i+1<len(t) else ""
            if prev.isalnum() and nxt.isalnum(): out.append(" ")
            continue
        out.append(ch)
    return WS_RE.sub(" ","".join(out)).strip()
def clean_simple(text):
    if not text: return ""
    return WS_RE.sub(" ",TAG_RE.sub(" ",htmlmod.unescape(str(text)))).strip()

def replay(clean_fn, label):
    seen_ids=set(); seen_pt=set(); kept=[]; excluded=[]
    for idx,rec in enumerate(raw_jsonl):
        rid=rec.get("review_id"); pid=str(rec.get("product_id"))
        orig=redact(rec.get("review_text") or "")
        cleaned=clean_fn(orig)
        reason=None
        if rid is not None and rid in seen_ids: reason="duplicate_review_id"
        elif not cleaned:
            # sub-classify the empty-after-cleaning bucket by original content
            if not (rec.get("review_text") or "").strip(): reason="empty_or_whitespace_original"
            elif not ALNUM_RE.search(orig): reason="emoji_or_symbol_only_original"
            else: reason="empty_after_cleaning_other"
        elif not ALNUM_RE.search(cleaned): reason="no_alphanumeric_after_cleaning_punct_symbol_only"
        else:
            try: rating=int(rec.get("rating"))
            except (TypeError,ValueError): rating=None
            if rating is None or rating<1 or rating>5: reason="bad_rating"
            elif (rec.get("product_id"),cleaned.lower()) in seen_pt:
                reason="duplicate_text_same_product"
        if rid is not None: seen_ids.add(rid)
        if reason:
            excluded.append({"raw_index":idx,"review_id":rid,"product_id":pid,
              "subcategory":rec.get("subcategory"),"rating":rec.get("rating"),
              "reason":reason,"review_text":(rec.get("review_text") or "")[:300]})
        else:
            seen_pt.add((rec.get("product_id"),cleaned.lower())); kept.append(rid)
    return kept, excluded

kept_cur, excl_cur = replay(clean_current,"current")
kept_sim, excl_sim = replay(clean_simple,"simple")
actual_ids = [int(r["review_id"]) if r["review_id"].isdigit() else r["review_id"] for r in main]
actual_set=set(actual_ids)
excl_summary={}
for label,kept,excl in [("current_v11_clean",kept_cur,excl_cur),("simple_html_ws_clean",kept_sim,excl_sim)]:
    excl_summary[label]={
      "kept":len(kept),"excluded":len(excl),
      "reason_counts":dict(Counter(e["reason"] for e in excl)),
      "kept_ids_match_actual_cleaned": set(kept)==actual_set,
      "kept_not_in_actual":len(set(kept)-actual_set),
      "actual_not_in_kept":len(actual_set-set(kept)),
      "examples_kept_not_actual":sorted(str(x) for x in list(set(kept)-actual_set)[:10]),
      "examples_actual_not_kept":sorted(str(x) for x in list(actual_set-set(kept))[:10]),
    }
# Choose replay that matches actual IDs (or closer) for exclusion_report.csv
best = "current_v11_clean" if excl_summary["current_v11_clean"]["kept_ids_match_actual_cleaned"] \
       or excl_summary["current_v11_clean"]["kept_not_in_actual"]<=excl_summary["simple_html_ws_clean"]["kept_not_in_actual"] \
       else "simple_html_ws_clean"
best_excl = excl_cur if best=="current_v11_clean" else excl_sim
with open(V2/"exclusion_report.csv","w",newline="",encoding="utf-8") as f:
    w=csv.DictWriter(f,fieldnames=["raw_index","review_id","product_id","subcategory","rating","reason","review_text"])
    w.writeheader(); w.writerows(best_excl)
claim("excluded raw-cleaned (best replay)", 3512, len(best_excl),
      f"replay={best}; summary.md claimed dup_id=300 dup_text=2614 empty=492 emoji_only=106 bad=0")

# raw id overlap sanity
raw_ids=[r.get("review_id") for r in raw_jsonl]
raw_extra={"raw_distinct_review_ids":len(set(raw_ids)),
 "raw_duplicate_id_extra_rows":len(raw_ids)-len(set(raw_ids)),
 "cleaned_ids_not_in_raw":len(actual_set-set(raw_ids)),
 "reviews_raw_csv_distinct_ids":len({r["review_id"] for r in raw_csv})}

# ---------- stratified manual sample (deterministic) ----------
# ~200 stratified by language x rating, proportional with min 2/cell where available,
# systematic pick after sorting by review_id (reproducible, no RNG opacity).
cells=defaultdict(list)
for r in main: cells[(r["language"],r["rating"])].append(r)
target=200; sample=[]
for key,rows in sorted(cells.items()):
    rows=sorted(rows,key=lambda r:r["review_id"])
    k=max(2,round(target*len(rows)/len(main))) if len(rows)>=2 else len(rows)
    k=min(k,len(rows))
    step=len(rows)/k
    sample += [rows[int(i*step)] for i in range(k)]
# trim/keep as-is (document actual n); sort for reading by language,rating
sample=sorted(sample,key=lambda r:(r["language"],r["rating"],r["review_id"]))
with open(V2/"manual_sample_200.csv","w",newline="",encoding="utf-8") as f:
    w=csv.DictWriter(f,fieldnames=["language","rating","review_id","product_id","subcategory","brand","word_count","cleaned_text","review_text"])
    w.writeheader()
    for r in sample: w.writerow({k:r[k] for k in w.fieldnames})
with open(V2/"manual_sample_200.txt","w",encoding="utf-8") as f:
    for i,r in enumerate(sample,1):
        f.write(f"[{i}] lang={r['language']} rating={r['rating']} subcat={r['subcategory']} "
                f"brand={r['brand']!r} wc={r['word_count']} id={r['review_id']}\n"
                f"  cleaned: {r['cleaned_text']}\n  original: {r['review_text']}\n")

result={
 "claims":claims,
 "n_claims":len(claims),"n_agree":sum(1 for c in claims if c["agree"]),
 "n_disagree":sum(1 for c in claims if not c["agree"]),
 "ratings":dict(ratings),"languages":dict(langs),
 "language_suspects":suspect_summary,
 "duplicate_variants":dup_variants,"split_extra":split_extra,
 "emoji_counts":emoji_counts,"brand_extra":brand_extra,
 "all_subcategories":all_cats,"concentration":concentration,
 "exclusion_replay":excl_summary,"exclusion_best_replay":best,
 "normalized_variants_beyond_first":{
   "lower_only":len(ct_lower)-len(set(ct_lower)),
   "lower_remove_ascii_punct":len(ct)-len({re.sub(r"\s+"," ",t.lower().translate(str.maketrans("","","!\"#$%&\'()*+,-./:;<=>?@[\\]^_`{|}~"))).strip() for t in ct}),
   "lower_unicodeP_remove":len(ct)-len({re.sub(r"\s+"," ","".join(c for c in t.lower() if not unicodedata.category(c).startswith("P"))).strip() for t in ct}),
   "lower_unicodeP_to_space_primary":len(nt)-len(set(nt))},
 "replacement_char_rows":{"review_text":sum(1 for r in main if "\ufffd" in r["review_text"]),
   "cleaned_text":sum(1 for r in main if "\ufffd" in r["cleaned_text"])},
 "raw_extra":raw_extra,
 "manual_sample":{"n":len(sample),
   "by_language":dict(Counter(r["language"] for r in sample)),
   "by_rating":dict(Counter(r["rating"] for r in sample)),
   "by_cell":{f"{k[0]}|{k[1]}":v for k,v in sorted(
       Counter((r["language"],r["rating"]) for r in sample).items())}},
}
with open(V2/"audit_reproduction.json","w",encoding="utf-8") as f:
    json.dump(result,f,ensure_ascii=False,indent=1)

# ---------- markdown ----------
L=["# Audit reproduction — Daraz Electronics Dataset V1 (for V2)\n",
 f"Claims checked: {len(claims)} · agree: {result['n_agree']} · disagree: {result['n_disagree']}\n",
 "| # | Claim | Claimed | Reproduced | Verdict | Note |","|---:|---|---:|---:|---|---|"]
for i,c in enumerate(claims,1):
    L.append(f"| {i} | {c['claim']} | {c['claimed']} | {c['reproduced']} | "
             f"{'AGREE' if c['agree'] else '**DISAGREE**'} | {c['note']} |")
L+=["\n## Emoji definition sensitivity\n",
 "Primary broad def = U+1F000–1FAFF + U+2600–27BF + U+2B00–2BFF. Variants:\n"]
for k,v in emoji_counts.items():
    L.append(f"- `{k}`: review_text rows={v['review_text_rows']}, cleaned_text rows={v['cleaned_text_rows']}")
L+=["\n## Duplicate variants (beyond first occurrence)\n"]
for k,v in dup_variants.items():
    if k!="most_common_cleaned": L.append(f"- {k}: {v}")
L.append(f"- most common cleaned texts: {dup_variants['most_common_cleaned']}")
L+=["\n## Split leakage extra\n"]+[f"- {k}: {v}" for k,v in split_extra.items()]
L+=["\n## Brand\n"]+[f"- {k}: {v}" for k,v in brand_extra.items()]
L+=["\n## Product concentration\n",
 f"- reviews/product: {concentration['reviews_per_product']}",
 f"- top1/5/10/20/50 share %: {concentration['top1_share_pct']}/{concentration['top5_share_pct']}/"
 f"{concentration['top10_share_pct']}/{concentration['top20_share_pct']}/{concentration['top50_share_pct']}",
 f"- products 1 review / <10 / >=100 / >=300: {concentration['products_with_1_review']}/"
 f"{concentration['products_with_lt10']}/{concentration['products_with_100plus']}/{concentration['products_with_300plus']}"]
for p in top_products:
    L.append(f"- top product {p['product_id']} ({p['subcategory']}, {p['brand']}): {p['reviews']} ({p['share_pct']}%) — {p['product_name']}")
L+=["\n## All subcategories\n","| Subcategory | Reviews | Share % | Products |","|---|---:|---:|---:|"]
for c in all_cats: L.append(f"| {c['subcategory']} | {c['reviews']} | {c['share_pct']} | {c['products']} |")
L+=["\n## Language suspect tags (heuristic flags, not ground truth)\n"]
for k,v in suspect_summary.items():
    L.append(f"### {k}: {v['count']}")
    for e in v["examples"]:
        L.append(f"- [{e['language']}, {e['rating']}★, {e['review_id']}] {e['cleaned_text']}")
L+=["\n## Exclusion replay\n"]
for k,v in excl_summary.items(): L.append(f"- {k}: {json.dumps(v,ensure_ascii=False)}")
L.append(f"- best replay for exclusion_report.csv: {best} ({len(best_excl)} rows)")
L.append(f"- raw extra: {raw_extra}")
L+=["\n## Manual sample\n",f"- n={len(sample)} by_language={result['manual_sample']['by_language']} "
    f"by_rating={result['manual_sample']['by_rating']}"]
open(V2/"audit_reproduction.md","w",encoding="utf-8").write("\n".join(L)+"\n")
print(f"claims={len(claims)} agree={result['n_agree']} disagree={result['n_disagree']}")
for c in claims:
    if not c["agree"]: print("DISAGREE",c)
print("emoji",emoji_counts); print("dup",{k:v for k,v in dup_variants.items() if k!='most_common_cleaned'})
print("exclusion",json.dumps(excl_summary,ensure_ascii=False))
print("sample n",len(sample),result["manual_sample"])
print("suspects",{k:v["count"] for k,v in suspect_summary.items()})
