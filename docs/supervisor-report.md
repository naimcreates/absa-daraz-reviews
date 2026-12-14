# Aspect-Based Customer Feedback Analysis for E-commerce Product Reviews

**Final-Year Project — Progress Report for Co-Supervisor Review** · CSE, United International University (UIU) · 14 December 2026 · Dataset V2.4 (privacy-checked)

## 1. Overview

This project studies **aspect-based sentiment analysis (ABSA)** on Daraz Bangladesh reviews: instead of one overall label per review, detect *which aspects* a customer mentions (battery, sound, camera, delivery, price…) and the sentiment toward each. Reviews are naturally multilingual — Bengali, English, Banglish (Roman Bangla) and code-mixed. The research direction is **dynamic aspect extraction**: discovering aspects from the reviews themselves, not only a fixed list.

Following your direction, completed so far: **(1) dataset first, (2) small baseline models, (3) a multilingual transformer** compared on the same split. Work is paused for your guideline on next steps (Section 5).

## 2. Dataset at a Glance

| Item | Value |
|---|---|
| Reviews | **96,774** (all IDs unique), 2017–2026 |
| Product listings / product-family groups | 1,605 / 1,110 |
| Standardized categories | 28 |
| Fields per review | 55 |

**Ratings:** 1★ 13,041 (13.5%) · 2★ 3,842 (4.0%) · 3★ 7,218 (7.5%) · 4★ 5,694 (5.9%) · 5★ 66,979 (69.2%). 4–5★ = **75.1%**, so class weighting is used in training.

**Languages** (heuristic labels, text kept exactly as written, nothing translated): Bengali 43,534 · English 31,889 · Banglish 13,196 · Mixed 6,700 · Unknown/other 1,455.

**Categories (28, reviews):** earbuds/headphones 17,072 · trimmers/shavers 13,169 · home appliances 9,280 · computer accessories 8,974 · speakers 7,753 · charging cables 6,844 · routers 3,838 · power banks/chargers 3,676 · neckbands 3,495 · smartwatches 3,274 · gaming accessories 3,192 · hair dryers 2,907 · keyboards 2,523 · storage devices 1,746 · gamepads 1,374 · CCTV cameras 1,258 · TV boxes 1,045 · drones 1,006 · TVs 1,006 · rice cookers 1,004 · SSDs 641 · monitors/printers 472 · webcams 442 · projectors 302 · cameras 265 · mobile phones 184 · tablets 20 · laptops 12.

Categories suited to aspect extraction were prioritised. Fridge/refrigerator (~61 reviews) and washing machine (~347) sit inside *home appliances* in small numbers, alongside fans, irons and blenders. Eight categories are below 1,000 reviews; repeated collection attempts found few such reviews on Daraz Bangladesh (especially phones/laptops/tablets).

**What each record contains (55 fields, grouped):** review ID, rating, standardized date, helpful count, verified purchase · three text versions (original / cleaned / normalized; emoji and negation preserved) · product name, brand, price, category, product URL, product rating/review count · language label + confidence/uncertain flag · candidate flags (descriptive, multi-aspect; keyword counts) · duplicate-group and product-family/model-group IDs (leakage control) · provenance (source, sampling type, collection batch/time).

## 3. How It Was Built — Collection, Cleaning, Privacy

- **Collection:** Daraz public review endpoints, rate-limited, no login/access control bypassed. Phased: most-reviewed products first, then rating-stratified expansion toward 1–3★ to reduce positive skew, then under-represented categories. The corpus is *not* an unbiased sample; sampling type is recorded per review. Buyer names were **never collected**.
- **Cleaning/quality:** original/cleaned/normalized text kept separate; a Bangla Unicode bug (vowel signs lost in normalized text) was fixed and verified — 0 rows affected now. Duplicates are grouped, not silently deleted, so identical text cannot leak across train/test splits; product-family grouping allows testing on unseen products. Dates standardized, estimated dates flagged. 25,104 reviews are keyword-flagged as likely multi-aspect — heuristics, not gold labels.
- **Privacy:** three independent audits, each fixing what the previous missed (phone numbers in Bangla digits/separator formats, order IDs, URLs, handles, personal/shop/channel names). Final V2.4: **phone-like numbers 0, emails 0**; remaining name hits manually checked as false positives. Honest residual: generic seller mentions and town-level locations remain, and verbatim text is in principle searchable — the dataset is **de-identified, not anonymous**, and the paper will state this. Earlier versions are superseded and should not be shared.

## 4. Models and Results

Classical baselines (Logistic Regression, Complement Naive Bayes, Linear SVM) and XLM-RoBERTa were run on Google Colab. The split keeps product families separate across train/validation/test; after removing exact-text overlap, 94,086 reviews were evaluated (train 77,418 / validation 8,399 / test 8,269). Aspect detection uses 24,525 of the multi-aspect candidates after the same overlap removal (18,701 / 2,978 / 2,846).

> **Weak-label caveat:** there are **no gold (human) annotations yet**. Sentiment labels come from star ratings (4–5 positive, 3 neutral, 1–2 negative) and aspect labels from a keyword lexicon. Scores below show how well models learn these weak signals — a baseline to beat, **not gold accuracy**. Stars also sometimes mismatch the text; gold annotation must trust the text.

| Task (test set) | Best baseline | XLM-RoBERTa |
|---|---|---|
| Sentiment, 3-class | Linear SVM macro-F1 **0.5831**, acc. 0.7630 (LogReg 0.5794, NB 0.5415) | — |
| Aspect detection, 15 aspects, multi-label | Linear SVM macro-F1 **0.9454**, micro 0.9788 (LogReg 0.9449, NB 0.4382) | **0.9787** macro-F1 |

Per-language: sentiment (SVM) English 0.6365, mixed 0.5971, Bengali 0.5573, Banglish 0.5575; neutral class hardest (F1 ≈ 0.27). Aspect (XLM-RoBERTa) English 0.9939, Banglish 0.9886, mixed 0.9782, Bengali 0.9596. The high aspect scores partly reflect keyword labels being easy to copy; true aspect quality is unknown until gold labels exist.

**Limitations:** rating skew (75.1% 4–5★, not unbiased) · no gold labels yet · heuristic language ID (10,999 rows uncertain) · 8 categories <1,000 · weak brand metadata (many blank/"No Brand") · de-identified, not anonymous · no license/release plan yet.

## 5. Seeking Your Guideline — Options for the Next Phase

No option will be started without your guideline; options can be combined or replaced.

| Decision | Options |
|---|---|
| **A. Annotation** | **A1 Fixed** 15 aspects — simpler, comparable to baselines, no new aspects. **A2 Dynamic/open** — annotators extract aspect + opinion freely; matches project direction, harder to keep consistent. **A3 Hybrid** — open extraction, then group into an emergent taxonomy (~25 labels) for training. |
| **A. Size & process** | Pilot 100 reviews first (guideline + agreement), then gold 1,500–2,000 — or your preferred size. Independent annotation, a subset double-annotated for agreement, star ratings hidden so sentiment is judged from text. |
| **B. Model** | **B1** Fine-tune XLM-RoBERTa on gold labels vs. baselines. **B2** Baselines only, paper focused on dataset. **B3** Both, reported side by side on gold. |
| **C. License/release** | **C1** Private, project-only. **C2** Research release with license/terms + de-identified caveat. **C3** Decide later. |
| **D. Corrections** | Any corrections to dataset, privacy handling, results or this report — additions, removals, changes — before we proceed. |

## 6. Links and Files

**Please start with the Google Sheet** (summary + samples); the Colab notebook shows the model work.

- **Google Sheet (V2.4 summary + labeled samples):** https://docs.google.com/spreadsheets/d/1CBiMqMpjlv8UFLYXI2eOlNBM-mwrqj8TfHHqGftvw9E/edit
- **Colab notebook (environment, baselines, transformer):** https://colab.research.google.com/drive/1hN2DerZsmPB_Y_3FNhFB8MMNpL4Xm9Mi
- **Full dataset** (`reviews_cleaned_v2.4.csv`, `dataset_v2.4.xlsx`, `daraz_electronics_dataset_v2.4.zip`) is on Google Drive; access will be shared with you directly so the files open correctly. The full CSV (~126 MB) is above Google Sheets' import limit — the Sheet holds summary + samples, the CSV is for download/Colab.
- **Trained model:** saved (XLM-RoBERTa, Section 4); can be shared on request.
