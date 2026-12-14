# Data Dictionary — Daraz Electronics Reviews Dataset V2

## reviews_cleaned.csv / .parquet / .jsonl (also descriptive_candidates.csv, multi_aspect_candidates.csv)

| Column | Type (parquet) | Missing (null/empty) | Description |
|---|---|---:|---|
| `platform_review_id` | large_string | 0 | Platform (Daraz) review identifier; same value as review_id. |
| `review_id` | large_string | 0 | Unique review identifier (string). Unique across all 96,774 rows. |
| `product_id` | large_string | 0 | Daraz listing identifier (string). |
| `product_group_id` | large_string | 0 | Heuristic group of listings judged to be the same product (same standardized category + title-token Jaccard ≥0.60). Use for leakage-safe splitting. |
| `model_name` | large_string | 47,897 | Conservative model-like token extracted from product title; null where none is reliable. |
| `product_name` | large_string | 0 | Listing title as collected. |
| `brand` | large_string | 11,015 | Brand label as collected; may be empty or 'No Brand'. |
| `parent_category` | large_string | 0 | Parent in V2 taxonomy (see category_mapping.csv). |
| `standardized_category` | large_string | 0 | Standardized category in V2 taxonomy (home_electronics/home_appliances merged; gaming→gaming_accessories; storage→storage_devices). |
| `original_category` | large_string | 0 | Original V1/V2-collection subcategory label, always preserved. |
| `product_price` | double | 0 | Listing price (BDT) at collection time. |
| `source_url` | large_string | 0 | Product page URL on daraz.com.bd. (Review-API URL for new rows is in reviews_raw.csv: collection_source_url.) |
| `product_rating_score` | double | 145 | Listing's overall rating score at collection time. |
| `product_review_count` | double | 145 | Listing's total listed review count at collection time. |
| `rating` | int64 | 0 | Reviewer's star rating, 1–5. Not gold sentiment. |
| `review_text_original` | large_string | 0 | Review text as collected (PII-redacted: email/phone/URL/order-ID placeholders). Emoji preserved. |
| `review_text_cleaned` | large_string | 0 | Light clean only: HTML stripped, whitespace normalized. Emoji, punctuation, negation, Banglish spelling preserved. |
| `review_text_normalized` | large_string | 7 | Lowercase, punctuation/emoji stripped, whitespace collapsed. For hashing/dedupe only — do not train on it. |
| `review_char_count` | int64 | 0 | Character count of review_text_cleaned. |
| `review_word_count` | int64 | 0 | Whitespace-token count of review_text_cleaned (separate from char count; fixes V1 review_length bug). |
| `language_v1` | large_string | 0 | Legacy 4-class heuristic label (bn/en/banglish/mixed) from collection time. |
| `language_v2` | large_string | 0 | V2 language label: bn, en, bn_latn, mixed_bn_en, mixed_latn_en, other, or unknown. Heuristic. |
| `language_confidence` | double | 0 | Heuristic confidence 0–1 (evidence + margin); NOT a calibrated probability. |
| `language_detection_method` | large_string | 0 | How language_v2 was decided (script shares / lexicon scoring / langdetect fallback). |
| `language_uncertain` | bool | 0 | True when confidence <0.65 or evidence-free/tied. |
| `is_descriptive_candidate` | bool | 0 | Heuristic candidate flag: ≥8 words. NOT a gold annotation. |
| `aspect_keyword_count` | int64 | 0 | Number of distinct aspect-keyword categories matched (V2 lexicon). Heuristic. |
| `legacy_aspect_keyword_count` | double | 42,291 | V1 aspect_keyword_count where available (null for new rows). |
| `is_multi_aspect_candidate` | bool | 0 | Heuristic candidate flag: aspect_keyword_count ≥2. NOT a gold annotation. |
| `normalized_text_hash` | large_string | 7 | SHA-256 of review_text_normalized (null for empty normalized text). |
| `exact_duplicate_group_id` | large_string | 81,936 | Group id for identical normalized texts (ED-######); null for singletons/empty. |
| `near_duplicate_group_id` | large_string | 95,520 | Group id for near-duplicate texts (word 3-gram Jaccard ≥0.80, ≥5 words); null otherwise. |
| `raw_review_date` | large_string | 0 | Review date string exactly as returned by the API. |
| `helpful_count` | int64 | 0 | Helpful votes as returned by the API. |
| `verified_purchase` | bool | 0 | Verified-purchase flag as returned by the API. |
| `legacy_split` | string | 42,291 | V1 train/val/test for V1 rows only; null for new rows. No new final split is assigned in V2. Legacy split leaks (see DATASET_CARD). |
| `quality_flags` | large_string | 17,349 | Semicolon-joined flags: very_short, emoji_only, duplicate_text, near_duplicate, language_uncertain, missing_brand, no_brand_label, repeated_chars, duplicate_review_id, empty_text. |
| `sample_memberships` | large_string | 0 | Semicolon-joined memberships: collection memberships preserved from collector (natural_distribution / rating_stratified; legacy_v1_sample for V1 rows) plus descriptive_candidate / multi_aspect_candidate where flagged. |
| `sampling_type` | large_string | 0 | How the row was sampled (purposive_highest_review_products for V1; natural / rating_stratified_expansion / category_expansion for new). |
| `collection_batch_id` | large_string | 0 | Collection batch identifier (supplied for new rows; derived collector_id+collected_at for V1 rows). |
| `collection_method` | large_string | 0 | Collection method (api_unfiltered_relevance V1; api_unfiltered_newest / api_rating_filter_newest / api_unfiltered_newest_category_expansion new). |
| `source` | large_string | 0 | Source platform label. |
| `collected_at` | large_string | 0 | Collection timestamp/date. |
| `collector_id` | large_string | 0 | Collector script identifier. |
| `_input_file` | large_string | 0 | Pipeline input file the row came from (v1_for_pipeline.csv or new_reviews_for_pipeline.csv) — provenance. |

## products_master.csv

| Column | Description |
|---|---|
| `product_id` | Daraz listing identifier. |
| `product_group_id` | Heuristic same-product group (see above). |
| `model_name` | Extracted model token or null. |
| `product_name` | Listing title. |
| `brand` | Brand label (may be empty/'No Brand'). |
| `parent_category` | V2 taxonomy parent. |
| `standardized_category` | V2 standardized category. |
| `original_category` | Original subcategory. |
| `product_price` | Price (BDT) at collection. |
| `source_url` | Product page URL. |
| `product_rating_score` | Overall listing rating at collection. |
| `product_review_count` | Listed review count at collection. |
| `review_count_in_dataset` | Reviews for this listing in reviews_cleaned.csv. |
| `collected_review_count` | V1 only: reviews collected in V1 (null for new listings). |
| `cleaned_review_count` | V1 only: reviews kept after V1 cleaning (null for new listings). |

## reviews_raw.csv

Raw merged rows (V1 raw incl. later-excluded + V2 new), original text (PII/order-ID redacted). Columns: review_id, product_id, product_name, brand, subcategory, product_price, product_url, product_rating_score, product_review_count, rating, review_text, language (legacy heuristic), word_count, review_date, helpful_count, verified_purchase, collected_at, collection_batch_id, sampling_type, sample_memberships, collection_source_url (review-API URL, new rows), source, collector_id, origin (v1_raw / v2_new), included_in_cleaned (whether the review_id is in reviews_cleaned.csv). Fields not captured for V1 raw rows are null — never back-filled.

## Reports

- duplicate_report.csv: one row per exact/near duplicate group (group_type, group_id, group_size, n_products, example_review_ids, example_text).
- language_validation_report.csv: stratified 500-row sample for human language labelling (human_label blank).
- exclusion_report.csv: 3,512 V1 raw rows excluded from V1 cleaned, with reason.
- dataset_overlap_report.csv: overlap metrics; EComReviews-BD not available locally (stated, not estimated).
- category_mapping.csv: original → parent/standardized taxonomy with counts.
- collection_state.db: SQLite collector state (products, tasks, discovery log, counters, events) for resuming collection.
