# Collection Methodology — Daraz Electronics Reviews Dataset V2

## Sources and ethics
Public Daraz Bangladesh (daraz.com.bd) product/review endpoints only, polite
rate (≥0.85 s between requests in V2 collection, retries with backoff, hard
stop on 429/403 — never triggered; no access restriction was encountered).
Buyer names/IDs are never stored. Emails, Bangladeshi mobile numbers, URLs
and (in V2 processing) order IDs in review text are redacted.

## V1 collection (54,483 cleaned reviews)
Purposive sampling of highest-review-count listings across 29 electronics
subcategories (314 listings), unfiltered relevance sort. Raw 57,995
reviews → 54,483 cleaned; 3,512 excluded
(exclusion_report.csv: duplicate_text_same_product 2,614,
empty_or_whitespace_original 492,
duplicate_review_id 300,
no_alphanumeric_after_cleaning 106).

## V2 expansion collection (42,291 new unique reviews)
1. **Discovery** — catalog JSON endpoint, 261 queries across 29 subcategories,
   up to 4 pages/query, V1 name/price/accessory sanity filters. Result:
   2,892 new listings (total 3,206).
2. **Category expansion** — unfiltered newest-first collection for
   underrepresented categories until the 1,000-review floor or listings
   exhausted. 6 of 14 floors met; 8 infeasible (listed-review sums <1,000).
3. **Rating-stratified expansion** — the review endpoint's `filter`
   parameter supports rating filtering (filter=1: 1★, 2: 1+2★, 3: 3★,
   4: 4★, 5: 5★; purity verified). Pagination caps at 20 pages × 50 =
   1,000 reviews per product/filter/sort. Per-product caps for diversity.
4. **Natural + high fill** — unfiltered newest-first pages on new listings
   (natural_distribution membership), filling the 4–5★ quota.
5. **Second pass** — smaller listings ordered by expected low/mid yield;
   stopped by operator at diminishing yield (~60 new/min, declining).

Usable = non-empty text, rating 1–5, review_id not in V1/new, not an exact
duplicate cleaned text within the same product. Fetched 55,468 records;
12,510 duplicates and 667 empty/invalid skipped. Quotas: low/mid reached
79.7% each, high 107.7% (see DATASET_CARD). Sampling types in final data:
purposive_highest_review_products 54,483, natural 20,037, rating_stratified_expansion 18,805, category_expansion 3,449.
(Note: collection_report.md's sampling-type counts sum to 42,144, 147 short
of the file; the counts here are recounted from the actual final file —
rating_stratified_expansion is 18,805, not 18,658.)

## V2 processing pipeline
`pipeline/build_v2.py` on merged inputs (prepare_inputs.py maps
collection/new_reviews.jsonl + V1 CSV to pipeline schema; legacy_split null
for new rows, memberships/batch/method preserved). Text fields separated
(original/cleaned/normalized), emoji preserved in cleaned, char and word
counts computed separately, 7-class heuristic language ID with confidence,
taxonomy mapping, candidate flags (renamed with `_candidate`; heuristics,
not gold), exact/near duplicate grouping (flagged, never deleted),
product grouping, order-ID redaction (12 rows). No new split assigned.

## Reproduce / resume commands
```bash
cd ~/workspace/daraz-electronics-reviews/v2
~/workspace/.v2-env/bin/python prepare_inputs.py
~/workspace/.v2-env/bin/python pipeline/build_v2.py \
    --inputs inputs/v1_for_pipeline.csv inputs/new_reviews_for_pipeline.csv \
    --products inputs/merged_products_input.csv \
    --outdir final_build --prefix reviews_cleaned
~/workspace/.v2-env/bin/python package_v2.py
~/workspace/.v2-env/bin/python make_docs.py
~/workspace/.v2-env/bin/python verify_v2.py
```
Resume collection (continues low/mid second pass from checkpoint):
```bash
cd ~/workspace/daraz-electronics-reviews/v2/collection && python3 -u collect_v2.py collect --phases second
# then, to top up via natural deepening:
python3 -u collect_v2.py all
```
After any resumed collection, re-run prepare_inputs → pipeline → package →
make_docs → verify; do not hand-edit final files.
