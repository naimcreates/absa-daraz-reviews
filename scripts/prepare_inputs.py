#!/usr/bin/env python3
"""Prepare merged V1 + V2-collection inputs for build_v2.py. Honest mapping:
- new_reviews.jsonl -> inputs/new_reviews_for_pipeline.csv
  * sample_memberships: JSON list -> ';'-joined string (preserved)
  * source_url in JSONL is the review-API URL; renamed collection_source_url
    so product_url maps to final source_url exactly as in V1. API URL is
    preserved in reviews_raw.csv, not in the 45-col cleaned table.
  * legacy_split / aspect_keyword_count / cleaned_text / is_* : absent -> null
    (legacy_split MUST stay null for new rows; no new split is assigned)
  * collection_method: derived from sampling_type per collection_report.md
    method section (documented derivation, not invented per-row data):
      rating_stratified_expansion -> api_rating_filter_newest
      category_expansion          -> api_unfiltered_newest_category_expansion
      natural                     -> api_unfiltered_newest
- V1 daraz_electronics_reviews.csv -> inputs/v1_for_pipeline.csv
  * adds collection_method=api_unfiltered_relevance (V1 used sort=0
    relevance, per collection_report.md), sample_memberships/collection_batch_id
    empty (pipeline derives batch from collector_id+collected_at).
  * all other V1 columns byte-identical values.
- products: V1 products.csv + new_products.jsonl -> inputs/merged_products_input.csv
  * rating_score->product_rating_score, review_count->product_review_count.
"""
import csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
V2 = ROOT / "v2"
OUT = V2 / "inputs"; OUT.mkdir(exist_ok=True)

METHOD = {
    "rating_stratified_expansion": "api_rating_filter_newest",
    "category_expansion": "api_unfiltered_newest_category_expansion",
    "natural": "api_unfiltered_newest",
}

new_rows = [json.loads(l) for l in open(V2/"collection/new_reviews.jsonl", encoding="utf-8")]
cols = ["product_id","review_id","product_name","brand","subcategory","product_price",
        "product_url","product_rating_score","product_review_count","rating",
        "review_text","language","word_count","review_date","helpful_count",
        "verified_purchase","legacy_split","source","collected_at","collector_id",
        "sampling_type","collection_batch_id","collection_method","sample_memberships",
        "collection_source_url"]
with open(OUT/"new_reviews_for_pipeline.csv","w",newline="",encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
    for r in new_rows:
        w.writerow({
            **{c: r.get(c,"") for c in cols if c in r},
            "legacy_split": "",                      # null for new rows, by design
            "collection_method": METHOD[r["sampling_type"]],
            "sample_memberships": ";".join(r["sample_memberships"]),
            "collection_source_url": r.get("source_url",""),
        })
print("new rows", len(new_rows))

with open(ROOT/"daraz_electronics_reviews.csv", newline="", encoding="utf-8") as f:
    v1 = list(csv.DictReader(f)); v1_cols = list(v1[0].keys())
with open(OUT/"v1_for_pipeline.csv","w",newline="",encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=v1_cols+["collection_method","sample_memberships","collection_batch_id"])
    w.writeheader()
    for r in v1:
        w.writerow({**r, "collection_method":"api_unfiltered_relevance",
                    "sample_memberships":"legacy_v1_sample", "collection_batch_id":""})
print("v1 rows", len(v1))

with open(ROOT/"products.csv", newline="", encoding="utf-8") as f:
    vp = list(csv.DictReader(f))
newp = [json.loads(l) for l in open(V2/"collection/new_products.jsonl", encoding="utf-8")]
pcols = ["product_id","product_name","brand","subcategory","product_price","product_url",
         "product_rating_score","product_review_count","collected_review_count","cleaned_review_count"]
with open(OUT/"merged_products_input.csv","w",newline="",encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=pcols); w.writeheader()
    for r in vp: w.writerow({c: r.get(c,"") for c in pcols})
    for r in newp:
        w.writerow({"product_id":r["product_id"],"product_name":r["product_name"],
                    "brand":r["brand"],"subcategory":r["subcategory"],
                    "product_price":r["product_price"],"product_url":r["product_url"],
                    "product_rating_score":r["rating_score"],
                    "product_review_count":r["review_count"],
                    "collected_review_count":"","cleaned_review_count":""})
print("products", len(vp), "+", len(newp), "=", len(vp)+len(newp))
