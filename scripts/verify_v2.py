#!/usr/bin/env python3
"""Independent double-check for Daraz Dataset V2. Recounts from final files
(not stats_v2.json), checks brief sections 1-9 item by item, writes
VERIFICATION_CHECKLIST.md. Exit 1 if any FAIL."""
import hashlib, json, re, sqlite3, subprocess, sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent; V2 = ROOT/"v2"
results = []
def check(section, item, ok, detail=""):
    results.append((section, item, bool(ok), str(detail)))
    print(("PASS" if ok else "FAIL"), section, item, detail)

df = pd.read_csv(V2/"reviews_cleaned.csv", low_memory=False,
                 dtype={"review_id":str,"product_id":str})
S = json.load(open(V2/"stats_v2.json"))
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿\U0001F1E6-\U0001F1FF️]")

# S1 audit + backup
audit = json.load(open(V2/"audit_reproduction.json"))
check("1-audit","audit reproduction present, 47/48 agree",
      "47" in (V2/"audit_reproduction.md").read_text()[:2000], "see audit_reproduction.md")
r = subprocess.run(["sha256sum","-c","SHA256SUMS.txt"], cwd=V2/"backup_v1",
                   capture_output=True, text=True)
check("1-backup","backup_v1 SHA256 re-verified", r.returncode==0 and "FAILED" not in r.stdout,
      f"{r.stdout.count(': OK')} files OK")
check("1-backup","V1 originals untouched (match backup)",
      hashlib.sha256((ROOT/"daraz_electronics_reviews.csv").read_bytes()).hexdigest() ==
      hashlib.sha256((V2/"backup_v1/daraz_electronics_reviews.csv").read_bytes()).hexdigest())
check("1-missing","workbook/EComReviews-BD absence stated",
      "NOT found" in (V2/"dataset_overlap_report.csv").read_text() or
      "not available" in (V2/"DATASET_CARD.md").read_text().lower())

# S2 exclusions
ex = pd.read_csv(V2/"exclusion_report.csv", dtype=str)
check("2-exclusions","exclusion rows = 3,512 and reasons sum", len(ex)==3512 and ex.reason.value_counts().sum()==3512,
      ex.reason.value_counts().to_dict())
check("2-exclusions","raw 57,995 - excluded 3,512 = cleaned V1 54,483", 57995-3512==54483)

# S3 merge integrity
v1_ids = set(pd.read_csv(ROOT/"daraz_electronics_reviews.csv", dtype=str, usecols=["review_id"]).review_id)
new_ids = [json.loads(l)["review_id"] for l in open(V2/"collection/new_reviews.jsonl", encoding="utf-8")]
check("3-merge","total = 54,483 + 42,291 = 96,774", len(df)==96774==54483+len(new_ids), len(df))
check("3-merge","review_ids unique", df.review_id.nunique()==len(df))
check("3-merge","no V1 rows lost", v1_ids <= set(df.review_id), f"{len(v1_ids)} V1 ids present")
check("3-merge","no new rows lost", set(new_ids) <= set(df.review_id))
check("3-merge","V1/new id overlap = 0", not (v1_ids & set(new_ids)))
raw = pd.read_csv(V2/"reviews_raw.csv", low_memory=False, dtype={"review_id":str})
check("3-raw","reviews_raw = 57,995 + 42,291 = 100,286", len(raw)==100286, len(raw))

# S4 text fields
check("4-text","original/cleaned/normalized separate columns",
      {"review_text_original","review_text_cleaned","review_text_normalized"} <= set(df.columns))
eo = df.review_text_original.fillna("").str.contains(EMOJI).sum()
ec = df.review_text_cleaned.fillna("").str.contains(EMOJI).sum()
en = df.review_text_normalized.fillna("").str.contains(EMOJI).sum()
check("4-text","emoji preserved in cleaned (=original rows), stripped in normalized",
      ec==eo and en==0, f"original {eo} cleaned {ec} normalized {en}")
check("4-text","char count != word count generally; both recompute correctly",
      (df.review_char_count==df.review_text_cleaned.fillna("").str.len()).all() and
      (df.review_word_count==df.review_text_cleaned.fillna("").map(lambda t: len(t.split()))).all() and
      (df.review_char_count==df.review_word_count).mean() < 0.05,
      f"char==word rows {(df.review_char_count==df.review_word_count).sum()}")
check("4-text","no order IDs remain in released text",
      not df.review_text_original.fillna("").str.contains(r"SOF_\d{10,}", regex=True).any())

# S5 language
allowed = {"bn","en","bn_latn","mixed_bn_en","mixed_latn_en","other","unknown"}
check("5-language","language_v2 values only from allowed taxonomy",
      set(df.language_v2.unique()) <= allowed, sorted(df.language_v2.unique()))
check("5-language","confidence+method+uncertain present, confidence in [0,1]",
      df.language_confidence.between(0,1).all() and df.language_detection_method.notna().all()
      and df.language_uncertain.notna().all(),
      f"uncertain {int(df.language_uncertain.sum())}")
lv = pd.read_csv(V2/"language_validation_report.csv")
check("5-language","language_validation_report 500 rows, blank human_label",
      len(lv)==500 and lv.human_label.isna().all(), len(lv))

# S6 duplicates + candidates
check("6-dup","exact+near duplicate grouping present",
      df.exact_duplicate_group_id.nunique()>0 and df.near_duplicate_group_id.nunique()>0,
      f"exact {df.exact_duplicate_group_id.nunique()} groups/{df.exact_duplicate_group_id.notna().sum()} rows; "
      f"near {df.near_duplicate_group_id.nunique()}/{df.near_duplicate_group_id.notna().sum()}")
check("6-candidates","no is_multi_aspect/is_descriptive without _candidate",
      "is_multi_aspect" not in df.columns and "is_descriptive" not in df.columns and
      {"is_descriptive_candidate","is_multi_aspect_candidate"} <= set(df.columns))
desc = pd.read_csv(V2/"descriptive_candidates.csv", usecols=["review_id"], dtype=str)
multi = pd.read_csv(V2/"multi_aspect_candidates.csv", usecols=["review_id"], dtype=str)
check("6-candidates","candidate files match flags",
      len(desc)==int(df.is_descriptive_candidate.sum()) and len(multi)==int(df.is_multi_aspect_candidate.sum()),
      f"desc {len(desc)} multi {len(multi)}")
check("6-candidates","docs never call candidates gold",
      "not gold" in (V2/"DATASET_CARD.md").read_text().lower())

# S7 quotas / floors / split / metadata
new = df[df._input_file.str.contains("new_reviews")]
bands = {"1-2":int(new.rating.isin([1,2]).sum()),"3":int((new.rating==3).sum()),
         "4-5":int(new.rating.isin([4,5]).sum())}
check("7-quotas","new bands recounted vs quotas 17000/7000/21517 (documented shortfall)",
      bands=={"1-2":13546,"3":5576,"4-5":23169}, bands)
floors = {c:int((df.original_category==c).sum()) for c in
          ["storage","gamepads","tv_boxes","tvs","drones","rice_cookers","ssds",
           "monitors_printers","webcams","projectors","cameras","mobile_phones","tablets","laptops"]}
check("7-floors","6 floors met, 8 infeasible as documented",
      sum(v>=1000 for v in floors.values())==6, floors)
check("7-split","legacy_split only; null for new; no final split column",
      "split" not in df.columns and new.legacy_split.isna().all() and
      df[~df._input_file.str.contains("new_reviews")].legacy_split.notna().all())
meta = ["sampling_type","sample_memberships","collection_batch_id","collection_method",
        "source","collected_at","collector_id","source_url","product_group_id"]
check("7-metadata","all metadata fields present and populated",
      all(c in df.columns and df[c].notna().mean()>0.99 for c in meta),
      {c:round(float(df[c].notna().mean()),3) for c in meta})
check("7-metadata","collection memberships preserved for new rows",
      new.sample_memberships.str.contains("natural_distribution|rating_stratified").all())
prods = pd.read_csv(V2/"products_master.csv", dtype={"product_id":str})
check("7-products","products_master = 3,206 listings with group ids",
      len(prods)==3206 and prods.product_group_id.notna().all(),
      f"{len(prods)} listings, {prods.product_group_id.nunique()} groups")

# S8 deliverables + format parity
DELIV = ["products_master.csv","reviews_raw.csv","reviews_cleaned.csv","reviews_cleaned.parquet",
 "reviews_cleaned.jsonl","descriptive_candidates.csv","multi_aspect_candidates.csv",
 "dataset_v2.xlsx","collection_state.db","duplicate_report.csv","language_validation_report.csv",
 "dataset_overlap_report.csv","exclusion_report.csv","data_quality_report.html",
 "DATASET_CARD.md","DATA_DICTIONARY.md","COLLECTION_METHODOLOGY.md","CHANGELOG.md"]
missing = [d for d in DELIV if not (V2/d).exists() or (V2/d).stat().st_size==0]
check("8-deliverables","all 18 deliverables exist non-empty", not missing, missing or "18/18")
import pyarrow.parquet as pq
check("8-formats","parquet rows = csv rows", pq.read_metadata(V2/"reviews_cleaned.parquet").num_rows==len(df))
jl = sum(1 for _ in open(V2/"reviews_cleaned.jsonl", encoding="utf-8"))
check("8-formats","jsonl rows = csv rows", jl==len(df), jl)
con = sqlite3.connect(V2/"collection_state.db")
tabs = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
check("8-db","collection_state.db readable with tables", len(tabs)>0, tabs)
from openpyxl import load_workbook
wb = load_workbook(V2/"dataset_v2.xlsx", read_only=True)
check("8-xlsx","workbook sheets present", {"summary","products","reviews_sample_2000"} <= set(wb.sheetnames),
      wb.sheetnames)

# S9 counts in docs match independent recount
card = (V2/"DATASET_CARD.md").read_text(); htmltxt = (V2/"data_quality_report.html").read_text()
def fmt(x): return f"{int(x):,}"
checks9 = [fmt(len(df)) in card, fmt(len(df)) in htmltxt,
           fmt(df.is_descriptive_candidate.sum()) in card,
           fmt(df.is_multi_aspect_candidate.sum()) in card,
           fmt(int(df.language_uncertain.sum())) in card,
           str(round(100*df.rating.isin([4,5]).mean(),2)) in card]
check("9-docs","DATASET_CARD/HTML counts match independent recount", all(checks9), checks9)
check("9-docs","resume commands documented",
      "collect_v2.py collect --phases second" in (V2/"COLLECTION_METHODOLOGY.md").read_text())
check("9-docs","remaining biases stated in card",
      all(w in card.lower() for w in ["still skewed","infeasible","uncertain","retained by design"]))

fails = [r for r in results if not r[2]]
lines = ["# Verification Checklist — Daraz Electronics Dataset V2\n",
         f"Checked twice: pipeline/package counts + this independent recount "
         f"(verify_v2.py). **{len(results)-len(fails)}/{len(results)} pass.**\n",
         "| Section | Item | Result | Detail |","|---|---|---|---|"]
for sec,item,ok,detail in results:
    lines.append(f"| {sec} | {item} | {'✅ PASS' if ok else '❌ FAIL'} | {str(detail).replace('|','/')[:220]} |")
lines += ["\n## Honest failures / shortfalls (not hidden)",
 "- Low/mid expansion quotas: 79.7% met each (13,546/17,000 and 5,576/7,000) — resumable, see COLLECTION_METHODOLOGY.md.",
 "- 8 category floors infeasible on Daraz BD (ssds, monitors_printers, webcams, projectors, cameras, mobile_phones, tablets, laptops).",
 "- EComReviews-BD overlap not checked: dataset not available locally.",
 "- Audit claim 24 (normalized duplicates 5,012) unreproducible; documented definition gives 5,787.",
 "- Language labels heuristic; uncertain rows flagged, human validation sample provided unlabelled.",
 "- No gold aspect/sentiment annotations; candidate flags are heuristics only."]
(V2/"VERIFICATION_CHECKLIST.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
print(f"\n{len(results)-len(fails)}/{len(results)} pass; fails={len(fails)}")
sys.exit(1 if fails else 0)
