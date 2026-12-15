# Dynamic Aspect Extraction — Experiment on 100 Reviews (Dataset V2.4)

Date: 14 Dec 2026. Existing dataset, baselines and XLM-RoBERTa model untouched. No large-scale annotation, no new model trained. This is a 100-review pilot only.

## 1. Sample
Stratified from descriptive candidates (8–60 words), seed-fixed:
- Language: Bangla 35, English 30, Banglish (bn_latn) 20, code-mixed 15 (mixed_latn_en 11 + mixed_bn_en 4)
- Rating spread (deliberately flatter than corpus 75.1% 4–5★): 1★ 20, 2★ 11, 3★ 14, 4★ 12, 5★ 43
- Files: `sample_100.csv`, `annotations_100.json`, `annotations_100.csv` (224 annotation rows)

## 2. Method
LLM annotation, open extraction — no predefined categories given. Per review: aspect term (as written/implied), opinion expression, aspect-level sentiment (pos/neg/neu), and a proposed normalized aspect label.
Second method for comparison: the existing 15-aspect keyword lexicon (from the baseline notebook) run on the same 100 reviews.

## 3. Results
- **224 aspect annotations, mean 2.24/review** (1 aspect: 23 reviews, 2: 46, 3: 17, 4: 12, 5: 2). No review had zero extractable aspects.
- **125 unique aspect terms → 72 unique normalized labels.** Long tail: most labels occur 1–3 times.
- Sentiment: pos 102 (45.5%), neg 106 (47.3%), neu 16 (7.1%). The flat rating sampling surfaces far more negative aspects than the corpus skew would.
- Top normalized aspects: price_value 18, sound 15, build_quality 14, overall_quality 14, battery_backup 13, seller_service 10, product_condition 10, charging 9, delivery_speed 9, durability 7, functionality 6.
- Emergent clusters (post-hoc grouping): product quality/condition/authenticity 55, delivery+seller service 31, battery+charging 24, sound/audio 22, price/value 21, performance/function 20, design/size/colour 14, packaging/accessories 8, connectivity 5, safety/heating 4.
- Language-wise: aspects/review — mixed 2.73, Banglish 2.35, Bangla 2.20, English 1.97. Unique normalized labels per language: bn 37/35 reviews, bn_latn 31/20, en 28/30, mixed 27/15 — Banglish/mixed produce the most label variety per review (spelling variation + code-switching).

## 4. Coverage vs existing 15 categories
Mapping the 224 extracted aspects onto the old 15 (sound, bass, battery, camera, display, performance, build_quality, price_value, delivery, packaging, connectivity, comfort_fit, durability, charging, service_warranty), allowing close synonyms (e.g. battery_backup→battery, seller_service→service_warranty):
- **167/224 (74.6%) map to the old 15; 57/224 (25.4%) are genuinely new.**
- Biggest new aspects: overall_quality 14 (implicit aspect — "valo product" with no specific feature), colour_match 4, authenticity_spec 4 (fake/duplicate/spec mismatch), wrong_product 3, accessories_included 3, design 3, size 3, product_match 3 (got what was pictured/ordered), heating 2, feature_missing 2, plus singletons: safety_fire, backlight, touch_control, invoice, cable_length, brand_mismatch, blade_design, clip_function, coating_durability, capacity, availability, compatibility, heat_settings, safety_auto_off.
- Interpretation: the 15 cover the product-feature core, but miss the *transaction* layer that dominates Daraz reviews — wrong/fake product, colour/size mismatch, missing accessories, overall judgement. A dynamic taxonomy should add roughly 8–12 categories (overall, authenticity, wrong_product, colour/size match, accessories, design, heating/safety, feature_missing) rather than stay fully open.

## 5. Lexicon baseline vs LLM (same 100)
Review×aspect sets, LLM mapped labels as reference: lexicon found 124, LLM 157, overlap 82 → **precision 0.66, recall 0.52**.
Lexicon misses Banglish spellings ("crg", "beckup", "bhalo"), implicit aspects, and negation scope; it false-fires on words like "charge" in complaints vs praise alike and cannot assign sentiment at all. It is a weak-label generator, not an extractor.

## 6. Errors and limitations (observed)
- **Star–text mismatch is real and frequent in this sample:** 6/100 reviews where aspect sentiment majority contradicts the star rating, all 4–5★ with negative text. Examples: sample 6 (review 55677510613868, 5★, 4 negative aspects: packaging/quality/seller/mic), sample 23 (57667201513868, 5★, "won't turn on, won't charge"), sample 92 (56550043750409, 5★, regret over size/price). No 1–2★-but-positive case in this sample. → Rating-derived sentiment labels are noisy; aspect-level text sentiment must come from the text, confirming that rating and text sentiment can diverge.
- **Implicit aspects:** 14 annotations are overall_quality with no explicit term — annotation guideline must decide: keep as `overall` or drop. This choice changes counts materially.
- **Ambiguous sentiment:** "motamuti valo" (okay-ish), "dam onujai thik ache" — coded neu; another annotator may code pos. Neutral is the least reliable class (16/224).
- **Banglish spelling variance:** beckup/bhalo/vlo/crg/nosto — LLM handled all in this sample; lexicon and token models will not without normalization.
- **Sarcasm/abuse/shorthand:** samples 40-style abuse and "ostir product" slang need cultural reading; LLM coped here but consistency at scale is unproven.
- **Single-annotator pilot:** no inter-annotator agreement measured. LLM labels here are *silver*, not gold. Hallucination risk was low because terms were anchored to text, but opinion paraphrases (e.g. "packaging not good (implied)", sample 31) show inference creep — guideline: mark inferred vs explicit.
- **Category-specific aspects** (airflow, blade, backlight, clip) won't generalize across product types; taxonomy needs a core + category-extension structure.

## 7. Recommendation
**Best approach: LLM-assisted annotation with human verification, then distill.**
1. Freeze an emergent taxonomy from this pilot: old 15 + ~10 new (overall, authenticity_spec, wrong_product, colour_match, size, design, accessories_included, heating_safety, feature_missing, product_match) ≈ 25 labels, with written guidelines (implicit aspect rule, neutral rule, inferred marking).
2. LLM-annotate 1,500–2,000 stratified reviews (same language/rating strata); human-verify/correct all (this becomes gold). At pilot density (~2.24 aspects/review) that is ~3,400–4,500 aspect annotations. Estimate: LLM pass is minutes-to-hours of API/agent time; human verification is the bottleneck — roughly 1–2 min/review → 25–65 hours for one annotator, so split across team members and double-annotate ~200 for Cohen's kappa.
3. Fine-tune XLM-RoBERTa (existing checkpoint as start) on gold for aspect+sentiment; evaluate against held-out gold — this replaces weak-label scores with real ones.
4. Full corpus (96,774): do NOT LLM-annotate everything first. Use the fine-tuned extractor; LLM only for low-confidence/long-tail reviews. Full-corpus LLM annotation would be ~217k aspect labels — feasible technically but wasteful and unverifiable; model-first is cheaper and reproducible for the paper.
5. Clustering (embeddings of extracted terms) is useful only for taxonomy discovery on the gold set's long tail, not as the primary extractor — Banglish spelling variance fragments clusters.

## 8. Next steps (subject to supervisor approval)
- Approve emergent ~25-label taxonomy + guidelines.
- Decide overall_quality keep/drop and neutral definition.
- Start gold annotation 1,500–2,000 with LLM pre-labels + human correction; double-annotate 200.
- Then fine-tune and report gold-based metrics vs baselines.
