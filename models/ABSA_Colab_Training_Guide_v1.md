# ABSA Model Training Guide — Google Colab (Beginner-Friendly)

**Project:** Aspect-Based Sentiment Analysis (ABSA) with dynamic aspect extraction from Daraz Bangladesh electronics reviews (final-year project).
**Dataset:** v1.1, collected 12 December 2026. **Notebook:** `absa_training_colab.ipynb` (in this same folder).
**Your PC does not matter.** All training runs on Google Colab's free GPU. Your computer only needs a browser.

> বাংলা সারাংশ: এই গাইডে ধাপে ধাপে দেখানো হয়েছে কীভাবে ফ্রি Google Colab GPU দিয়ে তোমার Daraz রিভিউ ডেটাসেট দিয়ে একটা ABSA মডেল ট্রেন করবে। প্রথমে সহজ baseline, তারপর transformer মডেল। একটা গুরুত্বপূর্ণ সত্য কথা নিচে পরিষ্কার করে বলা আছে — ডেটাসেটে এখনো মানুষের হাতে করা (gold) লেবেল নেই, তাই প্রথম মডেলটা হবে weak label দিয়ে; পেপারের জন্য ছোট একটা gold সেট বানাতে হবে।

---

## 1. What will the model do?

Normal sentiment analysis answers one question: *"Is this review positive or negative?"*

**ABSA (Aspect-Based Sentiment Analysis)** answers a better question: *"Which parts (aspects) of the product is the reviewer talking about, and how do they feel about each part?"*

Example review (Banglish):

> "sound valo, bass valo, but battery backup khub kharap, delivery o late hoise"

A normal model says: mixed/negative. An ABSA model says:

| Aspect | Sentiment |
|---|---|
| sound | positive |
| bass | positive |
| battery | negative |
| delivery | negative |

That is much more useful for a seller, a buyer, and a research paper. Your project's special idea is **dynamic aspect extraction**: instead of only using a fixed list of aspects, the system should discover aspect groups from the reviews themselves (explained in Section 9).

> বাংলা: Aspect মানে পণ্যের একটা দিক/অংশ — যেমন ব্যাটারি, সাউন্ড, ক্যামেরা, ডেলিভারি। ABSA মডেল রিভিউ পড়ে বলে দেয় কোন কোন দিক নিয়ে কথা হয়েছে আর প্রতিটা দিক নিয়ে মতামত ভালো না খারাপ।

---

## 2. Your dataset at a glance (real numbers, v1.1)

| File | Rows | Use |
|---|---:|---|
| `daraz_electronics_reviews.csv` | 54,483 | Full cleaned dataset |
| `daraz_electronics_reviews_descriptive.csv` | 34,109 | Reviews with ≥ 8 words |
| `daraz_electronics_reviews_multi_aspect.csv` | **14,746** | **Primary training set** (descriptive + mentions ≥ 2 aspect groups) |
| `products.csv` | 314 products, 29 subcategories | Product info |

Key columns you will use: `cleaned_text` (the review text, emoji removed), `rating` (1–5 stars), `language` (`bn` / `en` / `banglish` / `mixed`), `subcategory`, `split` (`train` / `val` / `test`, already made for you, stratified by rating).

Language mix (full set): Bengali 46.6%, English 38.5%, Banglish 13.7%, mixed 1.3%.
Rating mix: **83.3% five-star** — this is called *class imbalance* (একটা ক্লাস অনেক বেশি, বাকিগুলো কম). The notebook handles it with class weighting, explained in Section 7.

The multi-aspect file already has splits: train 11,892 / val 1,376 / test 1,478. **Always train on `train`, tune on `val`, and report final numbers on `test`.** Never train on test — that is like seeing the exam questions before the exam (পরীক্ষার প্রশ্ন আগে দেখে নেওয়া).

---

## 3. ⚠️ The most important honesty point: there are no gold labels yet

Read this before you train anything, and before you talk to your co-supervisor.

- The dataset has **no human-made (gold) aspect or sentiment labels**.
- `aspect_keyword_count` and `is_multi_aspect` come from a **keyword lexicon** (a list of words like "battery", "ব্যাটারি", "backup"). If a keyword appears, we *guess* that aspect is mentioned. This is a heuristic (আন্দাজভিত্তিক নিয়ম), not ground truth. It misses paraphrases ("charge thake na" with no battery keyword) and can false-match ("fast delivery" matching performance).
- `rating` is the reviewer's overall star score, not per-aspect sentiment. A 5-star review can still say "battery kharap".

So how do we train a first model? With **weak labels** (দুর্বল/আন্দাজভিত্তিক লেবেল):

1. **Aspect weak label:** aspect is "present" if any of its keywords appear in `cleaned_text`.
2. **Sentiment weak label:** from stars — 4–5★ = positive, 3★ = neutral, 1–2★ = negative.

This gives you a **working first model and a pipeline you can demo**. But be honest about what the metrics mean: if you train on keyword labels and test on keyword labels, a high F1 partly means "the model learned to copy the keyword rule", not "the model truly understands aspects". That is fine for a first milestone; it is **not** enough for a publishable paper.

**The proper path (Section 8):** manually annotate a gold sample of ~1,500–2,000 reviews. Then:
- Train on weak labels (big data) → evaluate on gold (truth). This is a legitimate research setup called *weak supervision*.
- Or fine-tune further on the gold training part and test on gold test part.

> বাংলা: Gold label মানে মানুষ নিজে পড়ে ঠিক করে দিয়েছে কোন aspect আছে আর sentiment কী। এখন আমাদের কাছে সেটা নেই — আছে keyword দিয়ে বানানো weak label। প্রথম মডেল weak label দিয়েই হবে, কিন্তু পেপারের জন্য ছোট একটা gold সেট নিজে annotate করতে হবে। Madam-কে এটা পরিষ্কার করে বললে তিনি খুশি হবেন, কারণ এটা সৎ আর বৈজ্ঞানিক পদ্ধতি।

---

## 4. Aspect taxonomy (the fixed list we start with)

The dataset's keyword lexicon (in `summary.md`) has 22 aspect groups. For a first model, 22 is a lot — some are rare and the model will learn them poorly. The notebook uses these **15 core aspects**:

| # | Aspect | Meaning | Example keywords (en / bn / banglish) |
|---|---|---|---|
| 1 | `sound` | Overall sound/audio quality | sound, audio, volume, সাউন্ড, আওয়াজ, awaj |
| 2 | `bass` | Bass depth | bass, বেজ, বেস |
| 3 | `battery` | Battery life/backup | battery, backup, ব্যাটারি, ব্যাকআপ |
| 4 | `camera` | Camera/photo/video | camera, photo, ক্যামেরা, ছবি |
| 5 | `display` | Screen quality | display, screen, brightness, ডিসপ্লে, স্ক্রিন |
| 6 | `performance` | Speed/smoothness | performance, fast, slow, lag, স্পিড, ল্যাগ |
| 7 | `build_quality` | Material/overall quality | quality, material, plastic, কোয়ালিটি |
| 8 | `price_value` | Price / value for money | price, dam, taka, worth, দাম, টাকা |
| 9 | `delivery` | Delivery/courier experience | delivery, courier, ডেলিভারি, কুরিয়ার |
| 10 | `packaging` | Box/packing | packaging, packing, box, প্যাকেজিং, বক্স |
| 11 | `connectivity` | Bluetooth/Wi-Fi/network | bluetooth, wifi, signal, ব্লুটুথ, সিগন্যাল |
| 12 | `comfort_fit` | Comfort/fitting | comfortable, comfort, fitting, আরাম |
| 13 | `durability` | How long it lasts | durable, long lasting, nosto, টেকসই, নষ্ট |
| 14 | `charging` | Charging speed/charger | charging, charge, charger, চার্জ, চার্জার |
| 15 | `service_warranty` | Seller service/warranty | service, warranty, seller, refund, সার্ভিস, ওয়ারেন্টি |

The other 7 lexicon groups (`microphone`, `design`, `size_weight`, `heating`, `software`, `noise_cancellation`, `storage`) can be added later once the pipeline works. Adding an aspect = adding keywords to the lexicon in the notebook and re-running. **Discuss the final taxonomy with your co-supervisor** — she may want it merged/split differently, and her approval makes your paper stronger.

> বাংলা: Taxonomy মানে aspect-গুলোর সাজানো তালিকা। প্রথমে ১৫টা মূল aspect নিয়ে শুরু করো; পরে দরকার হলে বাড়ানো যাবে।

---

## 5. Google Colab setup, step by step

Colab is Google's free online notebook service with a free GPU (usually a **Tesla T4, 16 GB**). You write/run Python in cells (ছোট ছোট ব্লক) in your browser.

1. Go to **colab.research.google.com** and sign in with your Google account.
2. **File → Upload notebook** → choose `absa_training_colab.ipynb` from this folder.
   (Alternative: upload the notebook to Google Drive and double-click it — it opens in Colab.)
3. **Turn on the GPU:** menu **Runtime → Change runtime type → Hardware accelerator: T4 GPU → Save.**
   Without this, training runs on CPU and will be painfully slow.
4. Run cells **top to bottom**, one by one: click a cell, press **Shift+Enter**. Read the markdown (text) cell above each code cell first — it explains what the code does and why.
5. **Data upload:** when the notebook asks, upload `daraz_electronics_reviews_multi_aspect.csv` (from your dataset zip, ~15 MB) using the file-picker button that appears. Better for repeated sessions: put the CSV in Google Drive once (e.g. `MyDrive/absa/`) and use the Drive option in the notebook — then you never re-upload.
6. First run downloads the transformer model (~1.1 GB for XLM-R base). This is normal; it takes a few minutes on Colab's fast network.

**Free Colab limits you must know:**
- A session disconnects after ~12 hours max, and much sooner if idle (~90 min). **Save checkpoints to Google Drive** (the notebook does this) so a disconnect does not destroy your work.
- GPU quota is not unlimited; if Colab says no GPU available, wait a few hours or use the CPU baseline cells meanwhile.
- Files uploaded to the session (not Drive) are deleted when the session ends.

> বাংলা: Colab মানে Google-এর ফ্রি অনলাইন কম্পিউটার, যেখানে GPU ফ্রি পাওয়া যায়। Runtime থেকে T4 GPU চালু করতে ভুলো না। মাঝে মাঝে disconnect হতে পারে, তাই মডেল Drive-এ save করা জরুরি — notebook-এ সেটা করাই আছে।

---

## 6. What the notebook does, section by section

| Section | What happens | Why |
|---|---|---|
| 0. Setup | Installs `transformers`, checks GPU | Confirm T4 is on |
| 1. Load data | Upload/Drive CSV → pandas table | Get the 14,746 reviews in |
| 2. Quick EDA | Rating/language/split counts + chart | Know your data before modelling |
| 3. Weak labels | Keyword lexicon → 15 aspect labels; stars → sentiment | Create training targets (Section 3 caveat!) |
| 4. Baseline | TF-IDF + Logistic Regression (aspects + sentiment) | Fast, strong, honest baseline — runs in ~1 minute |
| 5. Transformer | Fine-tune XLM-RoBERTa-base, multi-label aspect head | The real model; understands Bangla+English+Banglish |
| 6. Evaluation | Per-aspect precision/recall/F1 on test split | See which aspects are easy/hard |
| 7. Inference demo | Type any review → aspects + sentiment | The demo you show madam |
| 8. Save/export | Save model to Drive / download zip | Keep your trained model safe |

**Why XLM-RoBERTa-base and not BanglaBERT?** Your data is only ~47% Bengali script; 38.5% is English and ~15% is Banglish/mixed. `csebuetnlp/banglabert` is excellent for Bengali script but was not trained on Roman Banglish or much English. `xlm-roberta-base` is multilingual (100 languages incl. Bengali) and handles code-mixing better. For your paper, comparing the two is actually a nice experiment — the notebook makes swapping the model name a one-line change.

**Why a baseline first?** TF-IDF + Logistic Regression is the classic strong baseline. If your transformer cannot beat it, something is wrong. Papers are expected to report a baseline. (Baseline মানে সহজ মডেল যার সাথে তুলনা করে দেখাতে হয় নতুন মডেল আসলেই ভালো।)

---

## 7. Training details, in simple words

- **Multi-label classification:** one review can have several aspects at once, so the model outputs 15 probabilities (one per aspect), each between 0 and 1. Above 0.5 → aspect present. (Multi-label মানে একসাথে অনেকগুলো উত্তর হতে পারে।)
- **Fine-tuning:** XLM-R already "knows" language from pre-training on huge text. Fine-tuning (আগে থেকে শেখা মডেলকে নিজের ডেটা দিয়ে আরেকটু শেখানো) teaches it your specific task with your 11,892 training reviews. This is why you do not need a powerful PC or millions of rows.
- **Epoch:** one full pass over the training data. The notebook uses **3 epochs** — enough for fine-tuning; more usually overfits (মুখস্থ করে ফেলে, নতুন ডেটায় খারাপ করে).
- **Batch size 16, learning rate 2e-5, max length 160 tokens:** safe settings for a free T4. Median review is 10 words, so 160 tokens covers almost everything.
- **Class weighting / pos_weight:** because 83.3% of reviews are 5-star and some aspects are rare, the loss function is told "rare classes matter more". Without this, the model learns to always say "positive / no aspect" and still looks accurate — a trap. (Accuracy একা দেখলে ধোঁকা খাবে; F1 দেখতে হয়।)
- **Checkpoints to Drive:** after each epoch the model is saved to Drive. If Colab disconnects, you restart from the checkpoint, not from zero.
- **Expected time:** baseline ~1–2 min. Transformer fine-tuning on T4: roughly **10–25 minutes** for 3 epochs on ~12k short reviews. (Estimate — actual time depends on Colab's GPU that day.)

### Evaluation, simply

For each aspect, on the test set:

- **Precision:** of the reviews where the model *said* "battery", how often was it right? (বললে কতবার ঠিক?)
- **Recall:** of the reviews that *truly* mention battery, how many did the model catch? (আসলগুলোর কতগুলো ধরতে পারল?)
- **F1:** the balance of the two (harmonic mean). **This is your headline number**, per aspect and averaged (macro-F1 = average over aspects, so rare aspects count equally; micro-F1 = overall).

Expect: frequent, keyword-clear aspects (delivery, price, battery) → higher F1. Vague aspects (build_quality, comfort) → lower F1. And remember Section 3: these F1s are measured against weak labels until you have gold data.

---

## 8. Gold annotation: the step that makes it a paper

Plan for ~**1,500–2,000 manually annotated reviews**. That is realistic for a student team and enough for a solid test set + fine-tuning boost.

**How:**
1. Sample stratified by language and rating (so negatives and Banglish are represented — do not just take the first 2,000 rows). The notebook's weak-label output can pre-fill suggested aspects to make annotation faster; the human corrects them.
2. Annotate in a spreadsheet (Google Sheets is fine) or **Label Studio** (free, nicer). Columns: `review_id`, `cleaned_text`, then for each aspect: sentiment (`pos` / `neg` / `neu` / blank = aspect absent). One row per review.
3. Write a one-page **annotation guideline** with examples and edge cases ("fast delivery" = delivery, not performance; sarcasm; aspect mentioned but no opinion = neutral). Keep it — papers must describe it.
4. If possible, two people annotate the same 200 reviews independently and compute **Cohen's kappa** (agreement score). Kappa > 0.6 is decent, > 0.8 is strong. Report it in the paper.
5. Split gold data into gold-train / gold-test (e.g. 70/30) and **never** train on gold-test.

**Time estimate:** ~1–2 minutes per review once practiced → 1,500 reviews ≈ 25–50 hours total, split across team members and days. Start with 500 to learn the process, show madam, then scale.

> বাংলা: Annotation মানে মানুষ নিজে রিভিউ পড়ে লেবেল দেওয়া। ১,৫০০–২,০০০ রিভিউ annotate করলেই পেপারের জন্য যথেষ্ট gold ডেটা হবে। এটাই তোমার প্রজেক্টের সবচেয়ে মূল্যবান অংশ হতে পারে, কারণ বাংলা/Banglish ABSA gold ডেটা খুব কম আছে।

---

## 9. Dynamic aspect extraction (your research direction)

Fixed taxonomy (Section 4) asks: *"Which of my 15 aspects appear?"*
Dynamic extraction asks: *"What aspects exist in these reviews at all — including ones I did not list?"*

A practical pipeline to try after the fixed-taxonomy model works:

1. **Extract aspect terms:** noun phrases / candidate words from reviews (e.g. with POS tagging or by taking words near sentiment words).
2. **Embed them:** convert each term/review into a vector with a multilingual sentence embedding model (e.g. `sentence-transformers` multilingual MiniLM — runs on Colab easily).
3. **Cluster:** group similar vectors (KMeans or HDBSCAN). Clusters often emerge as "battery/backup/charge thake", "delivery/courier/late", "sound/bass/awaj" — including Banglish variants a keyword list would miss.
4. **Name clusters** by their most central terms; compare discovered clusters vs your 15-aspect taxonomy; report new aspects found (e.g. "heating", "app/software") as a finding.
5. **Attach sentiment** per cluster using your sentiment model or rating weak labels, then gold-check a sample.

This gives your paper a clear story: *weakly-supervised ABSA + dynamic aspect discovery for Bengali/English/code-mixed e-commerce reviews* — a genuinely under-served setting.

---

## 10. Common Colab errors and fixes

| Problem | Cause | Fix |
|---|---|---|
| Training extremely slow | GPU not enabled | Runtime → Change runtime type → T4 GPU; re-run GPU-check cell (`torch.cuda.is_available()` must print `True`) |
| `CUDA out of memory` (OOM) | Batch too big | Reduce `per_device_train_batch_size` 16 → 8 → 4 |
| Session disconnected / runtime died | Idle timeout or quota | Reconnect, re-run setup + load cells, load checkpoint from Drive (notebook Section 8) |
| `FileNotFoundError` for CSV | Upload expired with session | Re-upload, or keep CSV in Drive and use Drive path |
| Drive mount asks for permission | Normal first time | Allow it — it is your own Drive |
| Model download stalls | Network hiccup | Re-run the cell; Hugging Face caches partial downloads |
| Loss = nan / exploding | Learning rate too high | Keep 2e-5; do not raise above 5e-5 for fine-tuning |
| F1 = 0 for a rare aspect | Too few examples / threshold | Check label counts (notebook prints them); try threshold 0.3–0.4 tuned on val; merge rare aspects |
| Everything predicted positive | Class imbalance | Confirm class weighting is on; look at per-class F1, not accuracy |

> বাংলা: সবচেয়ে সাধারণ ভুল হলো GPU চালু না করা। আর disconnect হলে ভয় পেয়ো না — Drive-এ checkpoint থাকলে সেখান থেকে আবার শুরু করা যায়।

---

## 11. What to show your co-supervisor (madam)

Bring these, in this order:

1. **Dataset card** (`summary.md`): 54,483 reviews, 314 products, language/rating distribution, collection method. Already presentable.
2. **The honesty slide:** no gold labels yet → weak-supervision plan + gold annotation plan (Sections 3 and 8). Supervisors respect this clarity.
3. **Baseline results table** (TF-IDF + Logistic Regression per-aspect F1) and **transformer results** next to it.
4. **Live inference demo:** type 3 reviews live — one Bengali, one English, one Banglish, ideally one with mixed sentiment ("camera valo but battery kharap") — and show aspect + sentiment output.
5. **Error examples:** 3–5 reviews the model got wrong, with your guess why. This shows research maturity.
6. **Next steps:** gold annotation size/timeline, dynamic aspect clustering experiment, taxonomy approval request.

Ask her specifically: (a) Is the 15-aspect taxonomy acceptable, or should it change? (b) Is 1,500–2,000 gold annotations enough? (c) Weak-supervision framing for the paper — okay?

---

## 12. Roadmap to the paper

1. **Now:** run the notebook end-to-end; get baseline + transformer weak-label results. (1–2 days)
2. **Gold annotation:** guideline → 500 pilot → kappa check → scale to 1,500–2,000. (2–4 weeks part-time)
3. **Proper evaluation:** weak-trained model vs gold test; then fine-tune on gold-train; compare XLM-R vs BanglaBERT. (1 week)
4. **Dynamic aspects:** embedding + clustering experiment; compare discovered vs fixed taxonomy. (1–2 weeks)
5. **Application:** simple dashboard (aspect-wise sentiment per product/subcategory) — your planned app. (Parallel)
6. **Write:** dataset paper angle (Bengali/Banglish ABSA resource) + method results. Release dataset for research use (Kaggle/Zenodo) with the dataset card; do not sell raw scraped reviews (Daraz ToS / reviewer copyright — research release is the norm).

---

## 13. Your first 5 steps (do these in order)

1. Unzip the dataset zip; keep `daraz_electronics_reviews_multi_aspect.csv` ready. Optionally upload it to Google Drive (`MyDrive/absa/`).
2. Open `absa_training_colab.ipynb` in Colab; set Runtime → T4 GPU.
3. Run cells top to bottom through the **baseline** section; screenshot the baseline F1 table.
4. Continue through transformer training; let it run (keep the tab open); confirm the model saved to Drive.
5. Run the inference demo with your own Bangla/English/Banglish examples; note 3 failures. Then show madam (Section 11) and start gold annotation planning.

Good luck — dataset is done, pipeline is ready; annotation is the real research work now.
