#!/usr/bin/env python3
"""Final packaging for Daraz Electronics Dataset V2. Reads final_build/
pipeline outputs, writes the 18 deliverables into v2/ + stats_v2.json.
All numbers in docs/HTML come from the actual final files."""
import hashlib, html as htmllib, json, re, shutil, sqlite3
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
V2 = ROOT / "v2"; FB = V2 / "final_build"
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿\U0001F1E6-\U0001F1FF️]")
ORDER_ID = re.compile(r"(?i)(order\s*id\s*[:#-]?\s*)(?:SOF_)?\d{10,}|\bSOF_\d{10,}(?:_FP\d+)?")
def redact(t):
    if not isinstance(t, str): return t
    return ORDER_ID.sub(lambda m: (m.group(1)+"[ORDER_ID]") if m.group(1) else "[ORDER_ID]", t)

df = pd.read_csv(FB/"reviews_cleaned.csv", low_memory=False,
                 dtype={"review_id":str,"product_id":str,"platform_review_id":str})
prods = pd.read_csv(FB/"products_master_draft.csv", low_memory=False, dtype={"product_id":str})
S = {}
S["total"] = len(df); S["cols"] = list(df.columns); S["n_cols"] = len(df.columns)
S["unique_review_ids"] = int(df.review_id.nunique())
S["origin"] = df._input_file.value_counts().to_dict()
S["rating"] = {int(k):int(v) for k,v in df.rating.value_counts().sort_index().items()}
S["bands"] = {"1-2": S["rating"].get(1,0)+S["rating"].get(2,0),
              "3": S["rating"].get(3,0), "4-5": S["rating"].get(4,0)+S["rating"].get(5,0)}
S["pct_45"] = round(100*S["bands"]["4-5"]/S["total"],2)
S["pct_5"] = round(100*S["rating"][5]/S["total"],2)
new = df[df._input_file.str.contains("new_reviews")]
S["new_total"] = len(new)
S["new_bands"] = {"1-2": int(new.rating.isin([1,2]).sum()), "3": int((new.rating==3).sum()),
                  "4-5": int(new.rating.isin([4,5]).sum())}
S["quotas"] = {"1-2":17000,"3":7000,"4-5":21517}
S["language_v2"] = df.language_v2.value_counts().to_dict()
S["language_v1"] = df.language_v1.value_counts(dropna=False).astype(str).to_dict()
S["language_uncertain"] = int(df.language_uncertain.sum())
S["category_original"] = df.original_category.value_counts().to_dict()
S["category_standardized"] = df.standardized_category.value_counts().to_dict()
S["parent_category"] = df.parent_category.value_counts().to_dict()
FLOOR_CATS = ["storage","gamepads","tv_boxes","tvs","drones","rice_cookers","ssds",
              "monitors_printers","webcams","projectors","cameras","mobile_phones",
              "tablets","laptops"]
INFEASIBLE = ["ssds","monitors_printers","webcams","projectors","cameras",
              "mobile_phones","tablets","laptops"]
S["floors"] = {c: int(S["category_original"].get(c,0)) for c in FLOOR_CATS}
S["infeasible"] = INFEASIBLE
S["listings"] = len(prods); S["product_groups"] = int(prods.product_group_id.nunique())
S["products_with_reviews"] = int((prods.review_count_in_dataset>0).sum())
S["descriptive_candidates"] = int(df.is_descriptive_candidate.sum())
S["multi_aspect_candidates"] = int(df.is_multi_aspect_candidate.sum())
S["both_candidates"] = int((df.is_descriptive_candidate & df.is_multi_aspect_candidate).sum())
S["exact_dup_groups"] = int(df.exact_duplicate_group_id.nunique())
S["exact_dup_rows"] = int(df.exact_duplicate_group_id.notna().sum())
S["near_dup_groups"] = int(df.near_duplicate_group_id.nunique())
S["near_dup_rows"] = int(df.near_duplicate_group_id.notna().sum())
S["missing"] = {c:int(df[c].isna().sum()) for c in df.columns}
S["emoji_rows_original"] = int(df.review_text_original.fillna("").str.contains(EMOJI).sum())
S["emoji_rows_cleaned"] = int(df.review_text_cleaned.fillna("").str.contains(EMOJI).sum())
S["emoji_rows_normalized"] = int(df.review_text_normalized.fillna("").str.contains(EMOJI).sum())
S["char_eq_word"] = int((df.review_char_count==df.review_word_count).sum())
S["legacy_split"] = df.legacy_split.value_counts(dropna=False).astype(str).to_dict()
S["sampling_type"] = df.sampling_type.value_counts(dropna=False).astype(str).to_dict()
S["collection_method"] = df.collection_method.value_counts(dropna=False).astype(str).to_dict()
S["collector"] = df.collector_id.value_counts(dropna=False).astype(str).to_dict()
from collections import Counter
S["quality_flags"] = dict(Counter(f for fl in df.quality_flags.fillna("") for f in fl.split(";") if f))
S["memberships"] = dict(Counter(m for ms in df.sample_memberships.fillna("") for m in ms.split(";") if m))
pc = df.product_id.value_counts()
S["top_product_reviews"] = int(pc.iloc[0]); S["top10_share_pct"] = round(100*pc.head(10).sum()/len(df),2)
S["top50_share_pct"] = round(100*pc.head(50).sum()/len(df),2)
S["products_ge100"] = int((pc>=100).sum()); S["products_1_review"] = int((pc==1).sum())
# leakage potential in legacy split
leg = df[df.legacy_split.notna()]
tr = leg[leg.legacy_split=="train"]
S["legacy_test_product_in_train"] = int(leg[leg.legacy_split=="test"].product_id.isin(set(tr.product_id)).sum())
S["legacy_test_hash_in_train"] = int(leg[leg.legacy_split=="test"].normalized_text_hash.isin(set(tr.normalized_text_hash.dropna())).sum())
S["legacy_test_n"] = int((leg.legacy_split=="test").sum())
# V1 vs new overlap
v1d = df[~df._input_file.str.contains("new_reviews")]
S["overlap_review_ids"] = len(set(v1d.review_id) & set(new.review_id))
S["overlap_hash_rows_new"] = int(new.normalized_text_hash.isin(set(v1d.normalized_text_hash.dropna())).sum())
S["overlap_product_ids"] = len(set(v1d.product_id) & set(new.product_id))
ex = pd.read_csv(V2/"exclusion_report.csv", dtype=str)
S["exclusions"] = ex.reason.value_counts().to_dict(); S["exclusions_total"] = len(ex)
S["word_count_median"] = float(df.review_word_count.median())
S["word_count_mean"] = round(float(df.review_word_count.mean()),2)
S["verified_pct"] = round(100*df.verified_purchase.astype(str).str.lower().isin(["true","1"]).mean(),2)
S["brand_missing"] = int(df.brand.isna().sum() + (df.brand.fillna("").str.strip()=="").sum())
S["brand_no_brand"] = int((df.brand.fillna("").str.strip().str.lower()=="no brand").sum())

# ---- copy pipeline outputs to final names
for src, dst in [("reviews_cleaned.csv","reviews_cleaned.csv"),
                 ("reviews_cleaned.parquet","reviews_cleaned.parquet"),
                 ("reviews_cleaned.jsonl","reviews_cleaned.jsonl"),
                 ("products_master_draft.csv","products_master.csv"),
                 ("duplicate_report.csv","duplicate_report.csv"),
                 ("language_validation_report.csv","language_validation_report.csv"),
                 ("category_mapping.csv","category_mapping.csv"),
                 ("pipeline_report.md","pipeline_report_merged.md")]:
    shutil.copyfile(FB/src, V2/dst)
shutil.copyfile(V2/"collection/collection_state.db", V2/"collection_state.db")

# ---- candidate subsets (heuristic candidates, NOT gold annotations)
df[df.is_descriptive_candidate].to_csv(V2/"descriptive_candidates.csv", index=False)
df[df.is_multi_aspect_candidate].to_csv(V2/"multi_aspect_candidates.csv", index=False)

# ---- reviews_raw.csv: V1 raw (57,995 incl. later-excluded) + new (42,291)
raw1 = pd.read_csv(ROOT/"reviews_raw.csv", dtype=str, low_memory=False)
cleaned_ids = set(df.review_id)
raw1_out = pd.DataFrame({
    "review_id": raw1.review_id, "product_id": raw1.product_id,
    "product_name": raw1.product_name, "brand": None,
    "subcategory": raw1.subcategory, "product_price": raw1.product_price,
    "product_url": None, "product_rating_score": None, "product_review_count": None,
    "rating": raw1.rating, "review_text": raw1.review_text.map(redact),
    "language": None, "word_count": None, "review_date": raw1.review_date_raw,
    "helpful_count": raw1.helpful_count, "verified_purchase": raw1.verified_purchase,
    "collected_at": None, "collection_batch_id": None, "sampling_type": None,
    "sample_memberships": None, "collection_source_url": None,
    "source": "Daraz Bangladesh (daraz.com.bd)", "collector_id": "ren-automated-script-v1",
    "origin": "v1_raw", "included_in_cleaned": raw1.review_id.isin(cleaned_ids)})
new_raw = [json.loads(l) for l in open(V2/"collection/new_reviews.jsonl", encoding="utf-8")]
nr = pd.DataFrame(new_raw)
nr_out = pd.DataFrame({
    "review_id": nr.review_id, "product_id": nr.product_id, "product_name": nr.product_name,
    "brand": nr.brand, "subcategory": nr.subcategory, "product_price": nr.product_price,
    "product_url": nr.product_url, "product_rating_score": nr.product_rating_score,
    "product_review_count": nr.product_review_count, "rating": nr.rating,
    "review_text": nr.review_text.map(redact), "language": nr.language,
    "word_count": nr.word_count, "review_date": nr.review_date,
    "helpful_count": nr.helpful_count, "verified_purchase": nr.verified_purchase,
    "collected_at": nr.collected_at, "collection_batch_id": nr.collection_batch_id,
    "sampling_type": nr.sampling_type,
    "sample_memberships": nr.sample_memberships.map(lambda x: ";".join(x)),
    "collection_source_url": nr.source_url, "source": nr.source,
    "collector_id": nr.collector_id, "origin": "v2_new", "included_in_cleaned": True})
raw_all = pd.concat([raw1_out, nr_out], ignore_index=True)
raw_all.to_csv(V2/"reviews_raw.csv", index=False)
S["raw_total"] = len(raw_all); S["raw_v1"] = len(raw1_out); S["raw_new"] = len(nr_out)
S["raw_not_in_cleaned"] = int((~raw_all.included_in_cleaned.astype(bool)).sum())

# ---- overlap report
rows = [
 ("ecomreviews_bd_available_locally","no","EComReviews-BD was NOT found locally; no external overlap check was possible. Stated plainly, not estimated."),
 ("v1_cleaned_reviews", len(v1d), "from daraz_electronics_reviews.csv"),
 ("v2_new_reviews", len(new), "from collection/new_reviews.jsonl"),
 ("review_id_overlap_v1_new", S["overlap_review_ids"], "exact platform review_id intersection"),
 ("product_id_overlap_v1_new_reviews", S["overlap_product_ids"], "listings appearing in both V1 and new reviews"),
 ("new_rows_normalized_text_also_in_v1", S["overlap_hash_rows_new"], "same normalized text somewhere in V1 (generic texts like 'good product'); retained and grouped via exact_duplicate_group_id, not deleted"),
 ("exact_duplicate_groups_final", S["exact_dup_groups"], f"{S['exact_dup_rows']} rows in groups"),
 ("near_duplicate_groups_final", S["near_dup_groups"], f"{S['near_dup_rows']} rows in groups"),
]
pd.DataFrame(rows, columns=["metric","value","note"]).to_csv(V2/"dataset_overlap_report.csv", index=False)

json.dump(S, open(V2/"stats_v2.json","w"), indent=1, ensure_ascii=False, default=str)
print(json.dumps({k:S[k] for k in ["total","rating","bands","pct_45","new_bands","language_v2",
      "language_uncertain","floors","listings","product_groups","descriptive_candidates",
      "multi_aspect_candidates","both_candidates","exact_dup_groups","near_dup_groups",
      "raw_total","overlap_review_ids","overlap_hash_rows_new"]}, indent=1))
