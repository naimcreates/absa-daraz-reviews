# Dataset Summary for Supervisor Review — Daraz Electronics Reviews V2.4

**Project:** Aspect-Based Customer Feedback Analysis for E-commerce Product Reviews
**Prepared:** 14 December 2026 · Supersedes the V2.1 summary (13 Dec) after privacy audits and baseline runs
**Full detail:** `CHANGELOG.md` (this folder), `../v2.3/THIRD_PRIVACY_CHECK.md`, `../v2.1/DATASET_CARD.md`, `../model-training-v2/BASELINE_RESULTS.md`

## What was collected
- **96,774 reviews** from Daraz Bangladesh electronics listings, in Bengali, English, Banglish (Romanized Bangla), and code-mixed text — languages kept as written, not translated.
- 1,605 product listings with reviews in the cleaned set; 1,110 product-family groups; 1,307 product-model groups; 28 standardized categories (earbuds/headphones, smartwatches, keyboards, speakers, chargers, CCTV, power banks, routers, etc. prioritised, per the dynamic-aspect-extraction direction).
- Each review carries rating, product/brand/price/URL, review and product IDs, standardized date, language label, and collection provenance. Buyer names were never collected.

## Sampling (stated honestly)
The corpus is **not** an unbiased sample of Daraz reviews. It combines purposive highest-review products (54,483), a rating-stratified expansion targeting 1–3★ reviews (18,805), a category expansion (3,449), and an unfiltered pass run after the rating phase (20,037). Ratings are still skewed: **75.1% are 4–5★** (down from 90.9% in V1). Class weighting is used in training.

## Cleaning and quality correction (V2 → V2.1)
- Original, minimally-cleaned, and normalized text are kept as **separate fields**; emoji, punctuation, and negation are preserved in the cleaned text.
- A critical Bangla Unicode bug was found and fixed: 45,372 reviews had lost Bengali vowel signs/virama in the normalized field; V2.1 onwards loses marks in **0 rows** (31/31 verification checks and 18/18 regression tests passed).
- Duplicate groups regenerated on corrected text (2,157 exact groups, 584 near groups in V2.1; exact groups regenerated again in V2.4: 2,159 groups / 14,460 rows) — flagged, never deleted, so group-disjoint train/test splits avoid leakage. The old split is kept only as `legacy_split`, **not** as the final training split.
- Language identification is a 7-class heuristic (Bengali 43,534 · English 31,889 · Banglish 13,196 · mixed 6,700 · unknown/other 1,455). Its confidence score is uncalibrated — **not** measured accuracy; a 1,000-row stratified sample is prepared for human validation.
- Multi-aspect candidates are keyword-lexicon heuristics, **not gold labels**: 25,104 candidates total, with Bengali candidates rising from 305 to 12,483 after the normalization fix. A language-balanced candidate set (9,857 rows) is flagged for annotation sampling.

## Privacy — three adversarial audit passes (V2.2 → V2.3 → V2.4)
Following your direction that no one's privacy be harassed and no names appear, the dataset went through **three independent adversarial privacy checks**, each using new methods, and each pass found something the previous one missed:
1. **V2.2:** Bangla-digit phone numbers, order IDs, URLs, and social handles that ASCII-only redaction had missed were removed.
2. **V2.3:** separator-formatted phone numbers (e.g. with dashes/spaces/dots), seller names, channel names, and a Wi-Fi password were removed.
3. **V2.4 (final):** 40 personal-name mentions (sellers, riders, delivery men, reviewer signatures), 6 named small shops, 2 channel/group names, 1 partial order number, and 1 hash-like ID were removed (46 rows changed; no new collection; 96,774 rows in/out).

The full adversarial suite re-run on V2.4: **phone-like numbers 0, emails 0**, remaining name-list hits verified as false positives only (common words/place names). Honest residual: generic seller mentions and town/district-level locations remain, and verbatim review text is in principle searchable back to Daraz — the dataset is **de-identified, not anonymous**. **V2.4 is the version to use; V2.1–V2.3 are superseded.**

## Baseline models — run (14 Dec 2026, per your "small baselines first" direction)
TF-IDF (60,000 features, Bangla-safe tokenizer) with Logistic Regression / ComplementNB / Linear SVM, product-family group-disjoint split ~80/10/10 (train 77,418 / val 8,399 / test 8,269; identical text never crosses splits — asserted). Labels are **weak labels** (sentiment from star rating, aspects from keyword lexicon) — **not gold accuracy**.

| Task (TEST) | Best model | Macro-F1 | Note |
|---|---|---:|---|
| Sentiment, 3-class | Linear SVM | **0.5828** (acc 0.7627) | LogReg 0.5806, ComplementNB 0.5415. Neutral (3★) is the hard class (F1 0.270). Per-language (SVM): en 0.6367, mixed 0.5976, bn 0.5571, bn_latn 0.5558 |
| Aspect multi-label, 15 aspects | Linear SVM | **0.9454** | LogReg 0.9446; ComplementNB 0.4384 (unsuitable here). **Caveat:** this mainly shows the model copies the keyword rule — true aspect quality is unknown until gold labels exist |

The meaningful baseline is sentiment macro-F1 ≈ 0.58; Bangla/Banglish and the neutral class are the improvement targets. A multilingual transformer (XLM-RoBERTa, Google Colab) must beat these numbers on the same split to justify itself.

## Known limitations
Rating skew (75.1% 4–5★); heuristic language ID with unmeasured accuracy (10,999 uncertain rows); **no gold aspect annotations yet** — all aspect/sentiment results above are weak-label; 8 categories below 1,000 reviews (documented as infeasible on Daraz BD); brand metadata weak; overlap with EComReviews-BD unchecked (dataset not available locally); de-identified, not anonymous (see Privacy).

## Next steps (for discussion)
1. **Gold aspect annotation** on a language-balanced sample (~1,500–2,000 reviews) — the step that makes the paper possible and turns the aspect F1 into a real measurement.
2. Multilingual transformer (XLM-RoBERTa) on Google Colab, compared against the baselines above on the same group-disjoint split; then dynamic aspect extraction as the paper's novelty.
3. Human validation of the language-ID sample to report measured accuracy.
4. License / redistribution terms for any dataset release — needs your decision.
