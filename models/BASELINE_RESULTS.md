# Baseline Results — run locally 14 Dec 2026 (CPU, full data, no subsampling)

Dataset: V2.3 `reviews_cleaned_v2.3.csv` (96,774 rows; same schema as V2.2, extra privacy redactions — V2.3 folder appeared during this work, so baselines were run on the newest privacy-clean file).
Split: product-family group-disjoint ~80/10/10, seed 42 → train 77,418 / val 8,399 / test 8,269 after dropping 2,688 val/test rows whose exact normalized text appears in train (leakage control). TF-IDF: 60,000 features, word 1–2 grams, Bangla-safe tokenizer. Runtime 157.7 s total. Full detail: `baseline_results.json`.

> ⚠️ Weak labels: sentiment from star rating, aspects from keyword lexicon. **Not gold accuracy.** Aspect F1 is very high because keyword labels are easy for a keyword-feature model to copy — say this to madam before she asks.

## Sentiment (3-class, all reviews) — TEST

| Model | Macro-F1 | Accuracy | bn | en | bn_latn | mixed |
|---|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.5806 | 0.7250 | 0.5549 | 0.6225 | 0.5617 | 0.6110 |
| Complement NB | 0.5415 | 0.7532 | 0.5189 | 0.5884 | 0.5390 | 0.5267 |
| Linear SVM | **0.5828** | **0.7627** | 0.5571 | 0.6367 | 0.5558 | 0.5976 |

Per-class F1 (LogReg, test): positive 0.824, negative 0.647, **neutral 0.270** — neutral (3★) is the hard class, as expected.
Per-language: English strongest; Bangla and Banglish close behind (~0.55–0.56 macro-F1) — multilingual pipeline works, with a real gap to close. Test n per language: bn 3,960 / en 2,343 / bn_latn 1,215 / mixed 667 / other-unknown 84.

## Aspect multi-label (15 aspects, multi-aspect candidates) — TEST

Rows: 24,525 candidates with ≥1 lexicon aspect (train 18,701 / val 2,978 / test 2,846).

| Model | Macro-F1 | Micro-F1 | bn | en | bn_latn | mixed |
|---|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.9446 | 0.9737 | 0.8733 | 0.9412 | 0.8984 | 0.9587 |
| Complement NB | 0.4384 | 0.6855 | 0.3547 | 0.4232 | 0.3591 | 0.4120 |
| Linear SVM | **0.9454** | **0.9788** | 0.8745 | 0.9598 | 0.9029 | 0.9507 |

Weakest aspects (LogReg): comfort_fit 0.780, display 0.857, bass 0.929. Strongest: sound 0.989, build_quality 0.985, delivery 0.982.
Complement NB is clearly unsuitable for the multi-label aspect task here — that itself is a reportable baseline finding.

## Honest reading

1. Sentiment macro-F1 ~0.58 is the meaningful baseline number; neutral class and Bangla/Banglish are the improvement targets.
2. Aspect macro-F1 ~0.94 mostly proves the pipeline + tokenizer work in all languages; true aspect quality is unknown until gold labels exist.
3. Transformer (XLM-R) must beat sentiment 0.583 / aspect 0.945 on the same split to justify itself — and gold evaluation is the paper-grade test.
