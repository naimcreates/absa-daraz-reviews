# Dataset Card — Daraz Electronics Reviews Dataset V2

## Summary
96,774 product reviews from Daraz Bangladesh (daraz.com.bd) electronics
listings, in Bengali script, English, Roman Bangla (Banglish) and code-mixed
forms. Built for aspect-based sentiment analysis (ABSA) / dynamic aspect
extraction research. V2 = V1 cleaned set (54,483) + V2 expansion collection
(42,291 new unique reviews), reprocessed through one pipeline.
**Candidate flags are heuristics, not gold annotations. No aspect/sentiment
gold labels are included; annotation is still required before supervised
ABSA training.**

## Composition (actual final counts, independently recounted)
- Reviews: **96,774** (unique review_ids: 96,774)
- Product listings: **3,206** in **2,114** product groups
  (1,605 listings have ≥1 review in the dataset)
- Original subcategories: 29 (see category_mapping.csv for parent/standardized taxonomy)
- Raw merged file: 100,286 rows (V1 raw 57,995 incl. 3,512
  later-excluded + V2 new 42,291)

### Rating distribution
| Rating | Reviews | Share |
|---|---:|---:|
| 1★ | 13,041 | 13.5% |
| 2★ | 3,842 | 4.0% |
| 3★ | 7,218 | 7.5% |
| 4★ | 5,694 | 5.9% |
| 5★ | 66,979 | 69.2% |

4–5★ share is **75.1%** (V1: 90.86%) — improved but **still skewed**;
5★ alone is 69.21%. Class weighting / stratified sampling is advisable.

### Expansion quotas (new collection vs target; final band totals)
| Band | New collected | Quota | % of quota | Final total (share) |
|---|---:|---:|---:|---:|
| 1-2 | 13,546 | 17,000 | 79.7% | 16,883 (17.4%) |
| 3 | 5,576 | 7,000 | 79.7% | 7,218 (7.5%) |
| 4-5 | 23,169 | 21,517 | 107.7% | 72,673 (75.1%) |

Low/mid quotas were **not fully met** (79.7% each); collection stopped at
diminishing yield and is resumable (see COLLECTION_METHODOLOGY.md).

### Language (language_v2, heuristic — see limitations)
| Language | Reviews | Share |
|---|---:|---:|
| bn | 44,558 | 46.0% |
| en | 30,636 | 31.7% |
| bn_latn | 13,998 | 14.5% |
| mixed_latn_en | 5,479 | 5.7% |
| unknown | 1,137 | 1.2% |
| mixed_bn_en | 814 | 0.8% |
| other | 152 | 0.2% |

`language_uncertain` = 10,003 rows (10.3%).
Validate with language_validation_report.csv (blank human_label column).

### Category distribution (original_category)
| Category | Reviews | Share |
|---|---:|---:|
| earbuds_headphones | 17,072 | 17.6% |
| trimmers_shavers | 13,169 | 13.6% |
| computer_accessories | 8,974 | 9.3% |
| speakers | 7,753 | 8.0% |
| charging_cables | 6,844 | 7.1% |
| home_electronics | 5,831 | 6.0% |
| routers | 3,838 | 4.0% |
| power_banks_chargers | 3,676 | 3.8% |
| neckbands | 3,495 | 3.6% |
| home_appliances | 3,449 | 3.6% |
| smartwatches | 3,274 | 3.4% |
| gaming | 3,192 | 3.3% |
| hair_dryers | 2,907 | 3.0% |
| keyboards | 2,523 | 2.6% |
| storage | 1,746 | 1.8% |
| gamepads | 1,374 | 1.4% |
| cctv_cameras | 1,258 | 1.3% |
| tv_boxes | 1,045 | 1.1% |
| drones | 1,006 | 1.0% |
| tvs | 1,006 | 1.0% |
| rice_cookers | 1,004 | 1.0% |
| ssds | 641 | 0.7% |
| monitors_printers | 472 | 0.5% |
| webcams | 442 | 0.5% |
| projectors | 302 | 0.3% |
| cameras | 265 | 0.3% |
| mobile_phones | 184 | 0.2% |
| tablets | 20 | 0.0% |
| laptops | 12 | 0.0% |

### Underrepresented-category floor (≥1,000 reviews)
| Category | Final reviews | Floor |
|---|---:|---|
| storage | 1,746 | ✅ met |
| gamepads | 1,374 | ✅ met |
| tv_boxes | 1,045 | ✅ met |
| tvs | 1,006 | ✅ met |
| drones | 1,006 | ✅ met |
| rice_cookers | 1,004 | ✅ met |
| ssds | 641 | ❌ infeasible on Daraz BD (listed-review sum < 1,000) |
| monitors_printers | 472 | ❌ infeasible on Daraz BD (listed-review sum < 1,000) |
| webcams | 442 | ❌ infeasible on Daraz BD (listed-review sum < 1,000) |
| projectors | 302 | ❌ infeasible on Daraz BD (listed-review sum < 1,000) |
| cameras | 265 | ❌ infeasible on Daraz BD (listed-review sum < 1,000) |
| mobile_phones | 184 | ❌ infeasible on Daraz BD (listed-review sum < 1,000) |
| tablets | 20 | ❌ infeasible on Daraz BD (listed-review sum < 1,000) |
| laptops | 12 | ❌ infeasible on Daraz BD (listed-review sum < 1,000) |

The 8 infeasible categories genuinely have very few reviews on Daraz BD
(e.g. laptops: 15 listed reviews across all discovered listings). Do not
expect phone/laptop/tablet aspect models from this data.

### Candidate subsets (heuristic, NOT gold)
- descriptive_candidates.csv: 58,397 rows (≥8 words)
- multi_aspect_candidates.csv: 12,476 rows
  (≥2 aspect-keyword categories matched)
- both: 10,775 rows — the suggested starting pool for annotation

### Duplicates (retained by design, grouped — never deleted)
- Exact normalized-text duplicate groups: 2,196 groups, 14,838 rows
- Near-duplicate groups (3-gram Jaccard ≥0.80): 526 groups, 1,254 rows
- Dedupe / group-aware splitting is required before training to avoid leakage.

## Splits
**No new final split is assigned.** `legacy_split` carries the V1
train/val/test assignment for V1 rows only (train 43,587, val 5,447,
test 5,449; null for all 42,291 new rows). The legacy split leaks:
all 5,449 legacy test reviews' products also appear in legacy
train, and 686 test texts appear verbatim
(normalized) in train. Create a fresh split grouped by `product_group_id`
(and ideally exact_duplicate_group_id) before training.

## Privacy
Buyer names/IDs were never stored. Emails, Bangladeshi mobile numbers and
URLs in review text were redacted upstream (`[EMAIL]`/`[PHONE]`/`[URL]`);
V2 additionally redacts Daraz order IDs (`[ORDER_ID]`, 12 rows). Review text
is otherwise preserved, including emoji in `review_text_original` and
`review_text_cleaned` (13,877 rows contain emoji).

## Limitations / remaining biases (honest list)
1. Rating skew remains: 75.1% 4–5★; 4★ is scarce (5,694).
2. Low/mid expansion quotas unmet (79.7%); rating-filtered collection means
   the new sample is **not** a natural distribution sample — use
   `sample_memberships`/`sampling_type` to reconstruct subsets
   (natural_distribution membership: 23,486 rows).
3. 8 category floors infeasible on Daraz BD (table above); category mix is
   dominated by trimmers/earbuds/computer accessories.
4. Language labels are heuristic; 10,003 rows uncertain,
   1,137 unknown. Roman-Bangla vs English
   boundary is genuinely fuzzy for short reviews.
5. Duplicate/generic texts retained by design (14,838 rows in
   exact-duplicate groups); must dedupe or group-split before training.
6. Brand metadata weak: 22,030 rows missing brand,
   63,152 rows labelled "No Brand".
7. Rating ≠ gold sentiment (5★ with negative text and vice versa occur).
8. Candidate flags are keyword heuristics — precision/recall unmeasured
   against human annotation.
9. EComReviews-BD overlap could **not** be checked: that dataset was not
   available locally. Internal V1-vs-new review_id overlap is 0
   (dataset_overlap_report.csv).
10. Product grouping (title Jaccard ≥0.60) and model_name extraction are
    heuristic; largest group has 44 listings — inspect before group-splitting.

## Files
See DATA_DICTIONARY.md. Main table: reviews_cleaned.csv / .parquet / .jsonl
(45 columns). Workbook dataset_v2.xlsx contains summary, full
products, and deterministic samples (full 96,774×45 sheet is impractical in
Excel; use CSV/parquet for full data).
