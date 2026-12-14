# Aspect-Based Customer Feedback Analysis for E-commerce Product Reviews

**Final-year project · CSE, United International University (UIU)**
**Status:** Dataset V2.4 complete · Baselines + XLM-RoBERTa trained · Human (gold) annotation next
**Repository visibility:** 🔒 Private — dataset license/release is pending supervisor decision. Please do not redistribute.

---

## What is this project?

Most sentiment analysis gives one label per review: positive or negative. Real reviews are more specific:

> *"Camera valo, kintu battery backup ekdom kharap."*
> (The camera is good, but the battery backup is terrible.)

**Aspect-Based Sentiment Analysis (ABSA)** detects *which aspects* a customer mentions — battery, sound, camera, delivery, price — and the sentiment toward **each one separately**.

This project builds ABSA for **Daraz Bangladesh** electronics reviews, which are naturally multilingual: **Bengali, English, Banglish (Roman Bangla), and code-mixed** text, exactly as customers write it. The research direction is **dynamic aspect extraction** — discovering aspects from the reviews themselves instead of only using a fixed list.

## Highlights

- 📦 **96,774 reviews** collected, cleaned, and privacy-checked (Dataset V2.4)
- 🌐 **4 language varieties** kept as-written — nothing translated
- 🔐 **3 privacy audits** — phone numbers and emails: **0** in the final dataset
- 📊 **Classical baselines** (Logistic Regression, Complement NB, Linear SVM)
- 🤖 **XLM-RoBERTa** fine-tuned on Google Colab (aspect macro-F1 **0.9787** on weak labels)
- 🔍 **Dynamic-aspect pilot** on 100 reviews: 25.4% of aspects fall outside the fixed 15 categories
- ✍️ **Human annotation** workbooks ready for 6 annotators (100-review pilot, 20 double-annotated)

> ⚠️ **Honest caveat:** there are **no gold (human) labels yet**. Sentiment labels come from star ratings and aspect labels from a keyword lexicon, so current scores measure how well models learn these *weak* signals — they are baselines to beat, **not gold accuracy**. Star ratings sometimes mismatch the review text (e.g. 5★ with a complaint), which gold annotation will fix by trusting the text.

---

## Dataset at a Glance (V2.4)

| Item | Value |
|---|---|
| Reviews | **96,774** (all IDs unique), 2017–2026 |
| Product listings / product-family groups | 1,605 / 1,110 |
| Standardized categories | 28 |
| Fields per review | 55 |

**Star ratings**

| Rating | Reviews | Share |
|---|---:|---:|
| 1★ | 13,041 | 13.5% |
| 2★ | 3,842 | 4.0% |
| 3★ | 7,218 | 7.5% |
| 4★ | 5,694 | 5.9% |
| 5★ | 66,979 | 69.2% |

4–5★ reviews are **75.1%** of the corpus, so class weighting is used in training. The corpus is *not* an unbiased sample — collection was phased (most-reviewed products first, then rating-stratified expansion toward 1–3★), and the sampling type is recorded per review.

**Languages** (heuristic labels; text kept exactly as written)

| Language | Reviews |
|---|---:|
| Bengali | 43,534 |
| English | 31,889 |
| Banglish (Roman Bangla) | 13,196 |
| Mixed / code-mixed | 6,700 |
| Unknown / other | 1,455 |

**Top categories:** earbuds/headphones 17,072 · trimmers/shavers 13,169 · home appliances 9,280 · computer accessories 8,974 · speakers 7,753 · charging cables 6,844 · routers 3,838 · power banks/chargers 3,676 · neckbands 3,495 · smartwatches 3,274 · … (28 categories in total; see the [supervisor report](docs/supervisor-report.md) for the full list.)

**What each record contains (55 fields, grouped):** review ID, rating, standardized date, helpful count, verified purchase · three text versions (original / cleaned / normalized; emoji and negation preserved) · product name, brand, price, category, product URL, product rating/review count · language label + confidence/uncertain flag · candidate flags (descriptive, multi-aspect) · duplicate-group and product-family/model-group IDs (leakage control) · provenance (source, sampling type, collection batch/time).

### Getting the data

| File | What it is |
|---|---|
| [`data/daraz_electronics_dataset_v2.4.zip`](data/daraz_electronics_dataset_v2.4.zip) | Full dataset bundle: CSV + Parquet + Excel + changelog (~45 MB) |
| [`data/dataset_v2.4.xlsx`](data/dataset_v2.4.xlsx) | Excel version for quick viewing |
| [`data/reviews_sample_2000.csv`](data/reviews_sample_2000.csv) | First 2,000 rows — peek without downloading everything |

The full CSV (`reviews_cleaned_v2.4.csv`, ~126 MB) is inside the zip; it exceeds GitHub's per-file limit and Google Sheets' import limit, so it is not committed loose. A summary + labeled samples are also on [Google Sheets](https://docs.google.com/spreadsheets/d/1CBiMqMpjlv8UFLYXI2eOlNBM-mwrqj8TfHHqGftvw9E/edit).

## Privacy

Buyer names were **never collected**. Three independent privacy audits were run, each fixing what the previous missed (phone numbers in Bangla digits and separator formats, order IDs, URLs, handles, personal/shop/channel names). Final V2.4: **phone-like numbers 0, emails 0**; remaining name hits were manually checked as false positives.

Honest residual: generic seller mentions and town-level locations remain, and verbatim text is in principle searchable — the dataset is **de-identified, not anonymous**, and the paper will state this. Earlier dataset versions are superseded and should not be shared.

## Models and Results

Classical baselines and XLM-RoBERTa were run on Google Colab. The split keeps product families separate across train/validation/test; after removing exact-text overlap, 94,086 reviews were evaluated (train 77,418 / validation 8,399 / test 8,269). Aspect detection uses 24,525 multi-aspect candidates (18,701 / 2,978 / 2,846).

| Task (test set) | Best baseline | XLM-RoBERTa |
|---|---|---|
| Sentiment, 3-class | Linear SVM macro-F1 **0.5831**, accuracy 0.7630 | — |
| Aspect detection, 15 aspects, multi-label | Linear SVM macro-F1 **0.9454**, micro 0.9788 | **0.9787** macro-F1 |

**Per-language:** sentiment (SVM) English 0.6365, mixed 0.5971, Bengali 0.5573, Banglish 0.5575 — the neutral class is hardest (F1 ≈ 0.27). Aspect (XLM-RoBERTa) English 0.9939, Banglish 0.9886, mixed 0.9782, Bengali 0.9596. The high aspect scores partly reflect keyword labels being easy to copy; true aspect quality is unknown until gold labels exist.

Full detail: [`models/BASELINE_RESULTS.md`](models/BASELINE_RESULTS.md) · [`models/baseline_results.json`](models/baseline_results.json)

## Dynamic Aspect Pilot

A 100-review pilot extracted aspects **without any predefined categories**: 224 aspect annotations (2.24/review), 125 unique terms → 72 normalized labels. The fixed 15 categories cover **74.6%**; the missing **25.4%** are mostly the *transaction layer* of Daraz reviews — overall quality, colour/size mismatch, fake/wrong product, missing accessories. Star–text mismatch appeared in 6/100 reviews.

Full report: [`annotation/dynamic-aspect-pilot/EXPERIMENT_REPORT.md`](annotation/dynamic-aspect-pilot/EXPERIMENT_REPORT.md)

## Human Annotation (Next Step)

Blank workbooks for **6 annotators** are ready in [`annotation/human-annotation/`](annotation/human-annotation/): all 100 pilot reviews assigned, 20 double-annotated independently for agreement measurement, star ratings and AI predictions hidden, sentiment/aspect-type dropdowns, and a Bengali guideline with explicit vs. implicit aspect examples. Annotation fields are blank — no human labels exist yet.

> 🔒 `annotation/ai-reference-private/` holds AI-generated pilot labels for later comparison only. **Do not share it with annotators** — annotation must stay independent.

**Planned path:** pilot annotation → agreement check → gold set of 1,500–2,000 reviews (LLM pre-label + human verification) → fine-tune XLM-RoBERTa on gold → report gold-based metrics against the baselines. Final direction follows the co-supervisor's guideline (options in the [supervisor report](docs/supervisor-report.md)).

## How to Run

**Google Colab (recommended — free T4 GPU is enough):**

1. Open the notebook: [`models/absa_baselines_colab_v2.ipynb`](models/absa_baselines_colab_v2.ipynb) — or the live copy: https://colab.research.google.com/drive/1hN2DerZsmPB_Y_3FNhFB8MMNpL4Xm9Mi
2. Run the environment section first (pinned installs, seed 42, GPU check, Drive mount).
3. Point it at the dataset CSV (unzip `data/daraz_electronics_dataset_v2.4.zip`, or use the copy on Drive).
4. Run the smoke test — it must pass before training.
5. Run baselines, then the XLM-RoBERTa section.

Step-by-step guide: [`models/BASELINE_GUIDE.md`](models/BASELINE_GUIDE.md)

**Locally (baselines, CPU):**

```bash
pip install -r requirements.txt
python models/run_baselines.py
```

## Repository Structure

```
.
├── README.md                  ← you are here
├── requirements.txt
├── data/
│   ├── daraz_electronics_dataset_v2.4.zip   full dataset bundle (CSV+Parquet+Excel)
│   ├── dataset_v2.4.xlsx                    Excel version
│   └── reviews_sample_2000.csv              2,000-row sample
├── docs/
│   ├── supervisor-report.md / .pdf          progress report for co-supervisor
│   ├── supervisor-summary.md
│   ├── dataset-card.md
│   ├── data-dictionary.md
│   ├── collection-methodology.md
│   └── dataset-changelog-v2.4.md
├── models/
│   ├── absa_baselines_colab_v2.ipynb        Colab notebook (baselines + XLM-RoBERTa)
│   ├── BASELINE_GUIDE.md                    how to run, step by step
│   ├── BASELINE_RESULTS.md                  results + honest reading
│   ├── baseline_results.json
│   └── run_baselines.py
├── annotation/
│   ├── dynamic-aspect-pilot/                100-review pilot + experiment report
│   ├── human-annotation/                    6 blank annotator workbooks + Bengali guideline
│   └── ai-reference-private/                🔒 AI pilot labels — do not share with annotators
└── scripts/
    ├── scrape_daraz_reviews.py              collection
    ├── clean_dataset.py · fix_dataset.py    cleaning
    └── audit_dataset.py · verify_v2.py …    audits & verification
```

## Limitations

- Rating skew (75.1% 4–5★); corpus is not an unbiased sample
- No gold (human) labels yet — all scores are against weak labels
- Heuristic language ID (10,999 rows flagged uncertain)
- 8 of 28 categories have fewer than 1,000 reviews (phones/laptops/tablets are rare on Daraz BD)
- Weak brand metadata (many blank / "No Brand")
- De-identified, not anonymous
- No license/release plan yet — pending supervisor decision

## License

**Not yet decided.** This repository is private and the dataset must not be redistributed until the co-supervisor decides on licensing/release (private project-only vs. research release with terms). Review text originates from Daraz Bangladesh public review pages; collection was rate-limited with no login or access-control bypass.

---

*Dataset V2.4 · 14 December 2026 · CSE, United International University*
