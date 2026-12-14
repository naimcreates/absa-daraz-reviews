# Model Training Ready Guide — Baselines First (Multilingual)

**Project:** ABSA on Daraz Bangladesh electronics reviews. **Madam's direction:** test small baseline models first, then transformer.
**Dataset used:** V2.4 (`reviews_cleaned_v2.4.csv`, 96,774 reviews) — same columns as V2.2, with extra privacy redactions from the second check. If the file changes again, change only `CSV_NAME` in the notebook / `DATA_PATH` in `run_baselines.py`.

> বাংলা সারাংশ: আগে ছোট baseline মডেল (TF-IDF + Logistic Regression / Naive Bayes / SVM), পরে transformer। মডেলটা **multilingual** — বাংলা, English, Banglish তিনটাই পড়তে পারে, আর result প্রতিটা ভাষার জন্য আলাদা করে দেখানো হয়।

## 1. What to keep ready (রেডি রাখবে যা যা)

| Item | Where |
|---|---|
| Dataset CSV | `reviews_cleaned_v2.4.csv` (~126 MB) — keep in Google Drive `MyDrive/absa/` so Colab never needs re-upload |
| Notebook | `absa_baselines_colab_v2.ipynb` (this folder) |
| Baseline script (local, optional) | `run_baselines.py` + results `baseline_results.json` |
| Google account | For Colab + Drive |
| This guide | Run order + what to screenshot |

Your PC does not need to be powerful. Baselines even run on CPU; the transformer needs Colab's free T4 GPU.

## 2. Multilingual — how it works (সহজ করে)

Your reviews are ~45% Bangla script (`bn`), ~33% English (`en`), ~14% Banglish (`bn_latn`, Bangla in English letters), rest mixed.

- **Baseline tokenizer:** a custom token pattern keeps Bangla words whole — the default pattern shreds ব্যাটারি into single letters because Bangla vowel signs are combining marks. Our pattern matches Bangla-script words **and** English/Banglish words, so all three languages become features.
- **Keyword lexicon** for aspect weak labels contains English + Bangla + Banglish words (battery / ব্যাটারি / backup).
- **Per-language results:** every table breaks F1 down by `bn / en / bn_latn / mixed`, so if the model is weak in Bangla, you will see it — it cannot hide behind English.
- **Transformer:** `xlm-roberta-base` is multilingual (100 languages incl. Bangla) and handles code-mixing. BanglaBERT alone would miss English/Banglish; comparing the two later is a good paper experiment.

## 3. Honest label warning (madam-কে এটাই বলবে)

There are **no gold (human) labels yet**.

- Sentiment label = star rating (4–5★ positive, 3★ neutral, 1–2★ negative). A 5★ review can still say "battery kharap".
- Aspect label = keyword match (heuristic candidate, not truth).

So baseline F1 partly means "model copied the star/keyword rule". That is fine for a first milestone and a demo; paper-grade numbers come after gold annotation (Section 8).

## 4. Split — no leakage

- **Do not use `legacy_split`** (same product + identical texts were in train and test).
- New split: whole product families (`product_family_group_id`) in one split only, ~80/10/10, seed 42.
- Identical generic texts ("good product") appear under hundreds of products, so val/test rows whose exact normalized text appears in train are dropped and counted. Identical text never crosses splits.

## 5. Environment checklist — FIRST (আগে environment একদম ready, তারপর বাকি সব)

Notebook Section 0 does all of this; do not skip ahead. Training cells refuse to run until the smoke test passes.

- [ ] **Runtime → Change runtime type → T4 GPU → Save** (transformer needs it; baselines run on CPU too)
- [ ] **Pinned installs** run (scikit-learn / pandas / numpy / transformers / accelerate — exact versions in the cell; if a pin is unavailable, remove that `==version`, re-run, and note the printed version)
- [ ] **Version printout** visible: Python, pandas, numpy, scikit-learn, torch, transformers — screenshot this too, it is your reproducibility record
- [ ] **Seeds fixed** (42: random, numpy, torch) — same split and results every run
- [ ] **GPU check** prints the GPU name, or the CPU warning if GPU is off
- [ ] **Drive mounted**, folders created: `MyDrive/absa/data`, `checkpoints`, `models`, `results`
- [ ] **Dataset in place:** `reviews_cleaned_v2.4.csv` inside `MyDrive/absa/data/` (or set `USE_DRIVE = False` and upload manually)
- [ ] **Dataset verified:** row-count assert passes (96,774) and all required columns present
- [ ] **Smoke test prints `SMOKE TEST PASSED`** (Bangla tokenizer, split leakage, labels, tiny end-to-end train)

Only after every box: baselines → screenshot → transformer → demo → save.

## 6. Run order — Colab (exact steps)

1. Go to **colab.research.google.com**, sign in.
2. **File → Upload notebook** → `absa_baselines_colab_v2.ipynb`.
3. Work through the environment checklist above (Section 0 of the notebook), top to bottom (**Shift+Enter** per cell).
4. Baseline section prints sentiment + aspect tables with per-language F1. **Screenshot those two TEST tables for madam.**
5. Transformer section: let it train (~10–25 min estimate on T4 for 3 epochs), keep the tab open.
6. Inference demo: type your own Bangla / English / Banglish reviews.
7. Save cell writes the model to Drive `MyDrive/absa/models/`.

Common errors: GPU not enabled (slow), CUDA out of memory (batch 16 → 8), session disconnect (re-run setup + load cells; checkpoints are in Drive), CSV not found (re-upload / use Drive).

## 7. Local baseline results (already run for you)

Run on this machine, CPU only, full data (no subsampling), scikit-learn, seed 42.
Full numbers: `baseline_results.json`. Summary: `BASELINE_RESULTS.md` (same folder).

How to read the numbers:

- **Precision:** model said "battery" — how often right? (বললে কতবার ঠিক?)
- **Recall:** truly mentions battery — how many caught? (আসলগুলোর কতগুলো ধরল?)
- **F1:** balance of the two. **Macro-F1** averages classes equally (rare classes count) — this is your headline, because 75% of reviews are 4–5★ and accuracy alone lies.
- Per-language F1 shows whether Bangla/Banglish lag behind English.

## 8. Next step — gold annotation (paper-er asol kaj)

1. Hand-label ~1,500–2,000 reviews, stratified by language + rating (not the first 2,000 rows).
2. Spreadsheet or Label Studio: per aspect `pos / neg / neu / blank`.
3. One-page annotation guideline with edge cases; keep it for the paper.
4. Two annotators on the same 200 reviews → Cohen's kappa (>0.6 decent, >0.8 strong).
5. Evaluate weak-trained models on gold test; fine-tune on gold train. Never train on gold test.
6. Then dynamic aspect extraction (embeddings + clustering) as the paper novelty.

## 9. What to show madam

1. Baseline TEST tables (sentiment + aspect) **with per-language lines** — screenshot.
2. Say clearly: weak labels, group-disjoint leakage-safe split, class weighting for the 75% positive skew.
3. One honest weakness from the per-language / per-class table (e.g. neutral class, or a language lagging).
4. Next: gold annotation plan + transformer comparison (XLM-R vs BanglaBERT).
