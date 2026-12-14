import json
from pathlib import Path

def md(s): return {"cell_type":"markdown","metadata":{},"source":s.strip().splitlines(True)}
def code(s): return {"cell_type":"code","execution_count":None,"metadata":{},"outputs":[],"source":s.strip().splitlines(True)}

cells = [
md("""# ABSA Baselines First — Daraz Reviews V2.4 (V2.2 schema) (Multilingual)
### Final-year project: aspect-based sentiment analysis, Bangla + English + Banglish

**Order of work (co-supervisor direction): small baseline models FIRST, transformer after.**

> ⚠️ **Weak-label honesty:** there are **no gold (human) labels yet**. Sentiment labels come from star ratings (4–5★ positive, 3★ neutral, 1–2★ negative) and aspect labels from a keyword lexicon. Baseline F1 therefore partly measures "the model copied the keyword/star rule", not true understanding. It is a working pipeline + demo milestone. Paper-grade numbers need the gold annotation step at the end.

> বাংলা: প্রথমে ছোট baseline মডেল, তারপর transformer। লেবেলগুলো এখন weak (star + keyword দিয়ে বানানো), gold না — এই কথাটা madam-কে পরিষ্কার করে বলবে।"""),
md("""## 0. Environment setup — FIRST, before anything (আগে environment একদম ঠিকভাবে ready)
Run this whole section first. Do not run training cells until the smoke test at the end of Section 3 prints **SMOKE TEST PASSED**.
Checklist: pinned packages → version printout → seeds fixed → GPU check → Drive folders → dataset verified."""),
code("""# --- 0.1 Pinned installs (same versions every run = reproducible results) ---
!pip install -q "scikit-learn==1.10.0" "pandas==3.1.2" "numpy==2.5.5" "transformers==4.57.3" "accelerate==1.12.0"
# If a pin is unavailable in your Colab runtime, remove that ==version and re-run;
# the version printout below is what you report to madam either way."""),
code("""# --- 0.2 Versions + seeds + GPU check ---
import sys, random
import numpy as np, pandas as pd, sklearn, torch, transformers
print("Python      :", sys.version.split()[0])
print("pandas      :", pd.__version__)
print("numpy       :", np.__version__)
print("scikit-learn:", sklearn.__version__)
print("torch       :", torch.__version__)
print("transformers:", transformers.__version__)
SEED = 42
random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
if torch.cuda.is_available():
    torch.cuda.manual_seed_all(SEED)
    print("GPU         :", torch.cuda.get_device_name(0), "| CUDA OK — transformer section ready")
else:
    print("GPU         : NOT AVAILABLE — baselines still run on CPU.")
    print("              For transformer: Runtime -> Change runtime type -> T4 GPU -> Save, then re-run from here.")"""),
code("""# --- 0.3 Drive mount + folder structure (skip if you will upload the CSV manually) ---
import os
USE_DRIVE = True   # <-- False = upload CSV by hand in Section 1 instead
CSV_NAME = "reviews_cleaned_v2.4.csv"   # one variable; V2.2 file works too (same columns)
EXPECTED_ROWS = 96774

if USE_DRIVE:
    from google.colab import drive
    drive.mount("/content/drive")
    BASE = "/content/drive/MyDrive/absa"
    for sub in ["data", "checkpoints", "models", "results"]:
        os.makedirs(f"{BASE}/{sub}", exist_ok=True)
    print("Drive folders ready:", [f"{BASE}/{d}" for d in ["data","checkpoints","models","results"]])
    DATA_PATH = f"{BASE}/data/{CSV_NAME}"
    if not os.path.exists(DATA_PATH):
        DATA_PATH = f"{BASE}/{CSV_NAME}"   # also accept CSV directly in MyDrive/absa/
    assert os.path.exists(DATA_PATH), f"Dataset not found at {DATA_PATH} — upload {CSV_NAME} to MyDrive/absa/data/ first"
    print("Dataset found:", DATA_PATH, "| size MB:", round(os.path.getsize(DATA_PATH)/1e6, 1))
else:
    DATA_PATH = None
    print("Manual upload mode: Section 1 will ask for the CSV.")"""),
md("""## 1. Load dataset
Path was set in Section 0.3. This cell verifies row count and columns before anything trains."""),
code("""# --- 1. Load + verify dataset (row count + required columns are asserted) ---
if DATA_PATH is None:
    from google.colab import files
    print("Choose the dataset CSV from your computer:")
    DATA_PATH = list(files.upload().keys())[0]

df = pd.read_csv(DATA_PATH, low_memory=False)
REQUIRED = ["review_text_cleaned", "rating", "language_v2", "is_multi_aspect_candidate",
            "is_descriptive_candidate", "product_family_group_id", "exact_duplicate_group_id",
            "normalized_text_hash"]
missing = [c for c in REQUIRED if c not in df.columns]
assert not missing, f"Missing columns: {missing} — wrong file?"
assert len(df) == EXPECTED_ROWS, f"Row count {len(df)} != expected {EXPECTED_ROWS} — wrong/truncated file?"
assert df["review_text_cleaned"].notna().all()
print(f"Dataset verified: {len(df)} rows, {len(df.columns)} columns, all required columns present.")
df[["review_text_cleaned", "rating", "language_v2", "is_multi_aspect_candidate"]].head(5)"""),
md("""## 2. Quick look — rating skew + languages (multilingual!)
About 75% of reviews are 4–5★, so accuracy alone will lie; we use class weighting and macro-F1.
Languages: `bn` (Bangla script), `en`, `bn_latn` (Banglish), `mixed_*`. We report F1 **per language** so a model that only works in English cannot hide."""),
code("""print(df["rating"].value_counts().sort_index())
print(df["language_v2"].value_counts())
print("Multi-aspect candidates:", int(df["is_multi_aspect_candidate"].sum()))"""),
md("""## 3. Group-disjoint split (leakage-safe) + weak labels
**Do NOT use `legacy_split`** — the same product (and identical texts) appeared in train and test there.
Here whole product families (`product_family_group_id`) go to one split only, and families sharing an exact-duplicate text are merged first, so identical review text cannot leak across splits. Split ≈ 80/10/10, seed 42."""),
code("""import numpy as np

TEXT_COL = "review_text_cleaned"
df[TEXT_COL] = df[TEXT_COL].fillna("").astype(str)
df["sentiment"] = np.where(df.rating >= 4, "positive", np.where(df.rating == 3, "neutral", "negative"))
df["lang_group"] = df["language_v2"].map(
    {"bn":"bn","en":"en","bn_latn":"bn_latn","mixed_bn_en":"mixed","mixed_latn_en":"mixed"}
).fillna("other/unknown")

# Row-balanced group split: whole product families in one split only (~80/10/10).
sizes = df.groupby("product_family_group_id").size()
order = sizes.sample(frac=1, random_state=42).sort_values(ascending=False)
targets = {"train": .8*len(df), "val": .1*len(df), "test": .1*len(df)}
cur = {k: 0 for k in targets}; assign = {}
for fam, n in order.items():
    s = max(targets, key=lambda k: (targets[k]-cur[k])/targets[k])
    assign[fam] = s; cur[s] += n
df["split"] = df["product_family_group_id"].map(assign)
print("Before exact-duplicate drop:"); print(df["split"].value_counts())

# Identical texts (generic reviews under many products) must not leak:
# drop val/test rows whose normalized text appears in train (val also vs test).
train_hash = set(df[df.split=="train"]["normalized_text_hash"])
test_hash = set(df[df.split=="test"]["normalized_text_hash"])
drop = ((df.split=="test") & df.normalized_text_hash.isin(train_hash)) | \
       ((df.split=="val") & df.normalized_text_hash.isin(train_hash | test_hash))
print("Eval rows dropped (exact-duplicate text):", int(drop.sum()))
df = df[~drop].reset_index(drop=True)
print(df["split"].value_counts())
hashes = {s: set(df[df.split==s]["normalized_text_hash"]) for s in ["train","val","test"]}
assert not (hashes["train"] & hashes["val"] or hashes["train"] & hashes["test"] or hashes["val"] & hashes["test"])
print("Leakage check passed: no identical text across splits.")"""),
md("""### Aspect weak labels (15 core aspects, keyword lexicon: English + Bangla + Banglish words)"""),
code("""import re

ASPECT_LEXICON = {
    "sound": ["sound","audio","volume","সাউন্ড","অডিও","আওয়াজ","ভলিউম","awaj"],
    "bass": ["bass","বেজ","বেস"],
    "battery": ["battery","backup","ব্যাটারি","ব্যাকআপ"],
    "camera": ["camera","photo","picture","video","ক্যামেরা","ছবি"],
    "display": ["display","screen","brightness","ডিসপ্লে","স্ক্রিন","ব্রাইটনেস"],
    "performance": ["performance","speed","fast","slow","lag","hang","smooth","processor","পারফরম্যান্স","স্পিড","স্লো","ল্যাগ","হ্যাং"],
    "build_quality": ["build quality","quality","material","plastic","sturdy","কোয়ালিটি","ম্যাটেরিয়াল","প্লাস্টিক"],
    "price_value": ["price","dam","taka","budget","cheap","expensive","worth","দাম","টাকা","বাজেট"],
    "delivery": ["delivery","courier","shipping","ডেলিভারি","কুরিয়ার"],
    "packaging": ["packaging","package","packing","box","প্যাকেজিং","বক্স"],
    "connectivity": ["bluetooth","wifi","wi-fi","connection","connect","pairing","signal","network","ব্লুটুথ","ওয়াইফাই","কানেকশন","সিগন্যাল","নেটওয়ার্ক"],
    "comfort_fit": ["comfortable","comfort","fitting","আরাম"],
    "durability": ["durable","durability","long lasting","damage","scratch","nosto","টেকসই","নষ্ট","ভেঙে"],
    "charging": ["charging","charge","charger","চার্জ","চার্জিং","চার্জার"],
    "service_warranty": ["service","warranty","customer care","seller","refund","replacement","সার্ভিস","ওয়ারেন্টি","সেলার"],
}
ASPECTS = list(ASPECT_LEXICON)
PATTERNS = {}
for a, kws in ASPECT_LEXICON.items():
    parts = [(r"\\b"+re.escape(k)+r"\\b") if re.fullmatch(r"[a-z0-9 \\-]+", k) else re.escape(k) for k in kws]
    PATTERNS[a] = re.compile("|".join(parts), re.IGNORECASE)

cand = df[df["is_multi_aspect_candidate"] == True].copy()
Y = np.array([[1 if PATTERNS[a].search(t) else 0 for a in ASPECTS] for t in cand[TEXT_COL]])
keep = Y.sum(axis=1) >= 1
cand, Y = cand[keep].reset_index(drop=True), Y[keep]
print("Aspect training rows:", len(cand))
print(pd.Series(Y.sum(axis=0), index=ASPECTS).sort_values(ascending=False))"""),
md("""## 3.5 Smoke test — MUST PASS before training (এটা pass না হলে সামনে যাবে না)"""),
code("""# --- Smoke test: tokenizer, split leakage, labels, tiny end-to-end train ---
import re as _re
assert _re.findall(r"[\\u0980-\\u09FF]+|[A-Za-z]+", "ব্যাটারি ব্যাকআপ ভালো sound valo") == ["ব্যাটারি", "ব্যাকআপ", "ভালো", "sound", "valo"], "Bangla tokenizer broken"
_fams = {s: set(df[df.split==s]["product_family_group_id"]) for s in ["train","val","test"]}
assert not (_fams["train"] & _fams["test"]), "product family leaked across splits"
assert len(cand) > 10000 and Y.shape[1] == 15 and Y.sum() > 0
from sklearn.feature_extraction.text import TfidfVectorizer as _TV
from sklearn.linear_model import LogisticRegression as _LR
_small = df[df.split=="train"].head(2000)
_X = _TV(token_pattern=r"[\\u0980-\\u09FF]+|[A-Za-z]+", max_features=5000).fit_transform(_small[TEXT_COL])
_LR(max_iter=200, class_weight="balanced").fit(_X, _small["sentiment"])
ENV_READY = True
print("SMOKE TEST PASSED — environment, data, tokenizer, split and a tiny train all work. Baselines next.")"""),
md("""## 4. Baselines — TF-IDF + 3 small models
**Tokenizer note (important for Bangla):** the default TF-IDF token pattern shreds Bangla words (ব্যাটারি → single letters) because vowel signs are combining marks. Our `token_pattern` keeps Bangla-script words whole and also matches English/Banglish words — that is what makes the baseline truly multilingual.
Models: Logistic Regression, Complement Naive Bayes, Linear SVM. Class weighting fights the 75% positive skew."""),
code("""assert globals().get("ENV_READY"), "Run Section 0 + smoke test first!"
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import ComplementNB
from sklearn.svm import LinearSVC
from sklearn.multiclass import OneVsRestClassifier
from sklearn.multioutput import MultiOutputClassifier
from sklearn.metrics import classification_report, f1_score, accuracy_score

TOKEN_PATTERN = r"[\\u0980-\\u09FF]+|[A-Za-z]+"
tr, va, te = (df[df.split == s] for s in ["train", "val", "test"])
vec = TfidfVectorizer(token_pattern=TOKEN_PATTERN, lowercase=True, ngram_range=(1, 2),
                      min_df=2, max_features=60000, sublinear_tf=True)
Xtr, Xva, Xte = vec.fit_transform(tr[TEXT_COL]), vec.transform(va[TEXT_COL]), vec.transform(te[TEXT_COL])
print("TF-IDF features:", Xtr.shape[1])

def per_language_sentiment(frame, pred):
    tmp = frame.assign(_p=pred)
    for lang, g in tmp.groupby("lang_group"):
        print(f"  {lang:14s} n={len(g):6d}  macroF1={f1_score(g.sentiment, g._p, average='macro', zero_division=0):.4f}  acc={accuracy_score(g.sentiment, g._p):.4f}")

sentiment_models = {
    "LogisticRegression": LogisticRegression(max_iter=1000, class_weight="balanced", C=4),
    "ComplementNB": ComplementNB(),
    "LinearSVM": LinearSVC(class_weight="balanced", C=0.5),
}
for name, clf in sentiment_models.items():
    clf.fit(Xtr, tr.sentiment)
    pred = clf.predict(Xte)
    print(f"\\n=== SENTIMENT {name} — TEST macroF1={f1_score(te.sentiment, pred, average='macro'):.4f} acc={accuracy_score(te.sentiment, pred):.4f}")
    print(classification_report(te.sentiment, pred, zero_division=0))
    print("Per-language (test):"); per_language_sentiment(te, pred)"""),
code("""# Aspect multi-label baselines on multi-aspect candidates (same split, same TF-IDF)
idx = {s: cand.index[cand.split == s].to_numpy() for s in ["train", "val", "test"]}
Xc = {s: vec.transform(cand.loc[idx[s], TEXT_COL]) for s in idx}
Yc = {s: Y[idx[s]] for s in idx}
print("Aspect split sizes:", {s: len(idx[s]) for s in idx})

def per_language_aspect(frame, Y_true, Y_pred):
    frame = frame.reset_index(drop=True)
    for lang, rows in frame.groupby("lang_group").groups.items():
        pos = frame.index.get_indexer(rows)
        print(f"  {lang:14s} n={len(pos):6d}  macroF1={f1_score(Y_true[pos], Y_pred[pos], average='macro', zero_division=0):.4f}  microF1={f1_score(Y_true[pos], Y_pred[pos], average='micro', zero_division=0):.4f}")

aspect_models = {
    "LogisticRegression": OneVsRestClassifier(LogisticRegression(max_iter=1000, class_weight="balanced", C=4)),
    "ComplementNB": MultiOutputClassifier(ComplementNB()),
    "LinearSVM": OneVsRestClassifier(LinearSVC(class_weight="balanced", C=0.5)),
}
for name, clf in aspect_models.items():
    clf.fit(Xc["train"], Yc["train"])
    pred = np.asarray(clf.predict(Xc["test"]))
    print(f"\\n=== ASPECT {name} — TEST macroF1={f1_score(Yc['test'], pred, average='macro', zero_division=0):.4f} microF1={f1_score(Yc['test'], pred, average='micro', zero_division=0):.4f}")
    print(classification_report(Yc["test"], pred, target_names=ASPECTS, zero_division=0))
    print("Per-language (test):"); per_language_aspect(cand.loc[idx["test"]], Yc["test"], pred)"""),
md("""📸 **Screenshot for madam:** the two TEST tables above (sentiment + aspect, with per-language lines).
Remember to say: weak labels, group-disjoint split, per-language breakdown included."""),
md("""## 5. Transformer — XLM-RoBERTa-base (multilingual)
Why XLM-R and not BanglaBERT: data is ~45% Bangla script, ~33% English, rest Banglish/mixed. XLM-R was pre-trained on 100 languages including Bangla and handles code-mixing; BanglaBERT is Bangla-script only. Comparing both later is a good paper experiment (one-line model-name swap).
Trains on multi-aspect candidates with the 15 weak aspect labels. Needs T4 GPU."""),
code("""from transformers import (AutoTokenizer, AutoModelForSequenceClassification,
                          Trainer, TrainingArguments)
import torch

MODEL_NAME = "xlm-roberta-base"   # multilingual; swap to csebuetnlp/banglabert to compare
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
model = AutoModelForSequenceClassification.from_pretrained(
    MODEL_NAME, num_labels=len(ASPECTS), problem_type="multi_label_classification",
    id2label={i: a for i, a in enumerate(ASPECTS)},
    label2id={a: i for i, a in enumerate(ASPECTS)})"""),
code("""class AspectDataset(torch.utils.data.Dataset):
    def __init__(self, frame, labels):
        self.texts = frame[TEXT_COL].tolist()
        self.labels = labels.astype(float)
    def __len__(self): return len(self.texts)
    def __getitem__(self, i):
        enc = tokenizer(self.texts[i], truncation=True, max_length=160, padding="max_length")
        enc = {k: torch.tensor(v) for k, v in enc.items()}
        enc["labels"] = torch.tensor(self.labels[i])
        return enc

train_ds = AspectDataset(cand.loc[idx["train"]], Yc["train"])
val_ds = AspectDataset(cand.loc[idx["val"]], Yc["val"])
test_ds = AspectDataset(cand.loc[idx["test"]], Yc["test"])
print(len(train_ds), len(val_ds), len(test_ds))"""),
code("""# pos_weight: rare aspects count more in the loss (class imbalance)
pos = Yc["train"].sum(axis=0); neg = len(Yc["train"]) - pos
pos_weight = torch.tensor(neg / np.maximum(pos, 1), dtype=torch.float)

class WeightedTrainer(Trainer):
    def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):
        labels = inputs.pop("labels")
        outputs = model(**inputs)
        loss = torch.nn.functional.binary_cross_entropy_with_logits(
            outputs.logits, labels, pos_weight=pos_weight.to(outputs.logits.device))
        return (loss, outputs) if return_outputs else loss

args = TrainingArguments(
    output_dir="/content/drive/MyDrive/absa/checkpoints" if USE_DRIVE else "./checkpoints",
    per_device_train_batch_size=16, per_device_eval_batch_size=32,
    num_train_epochs=3, learning_rate=2e-5, fp16=torch.cuda.is_available(),
    eval_strategy="epoch", save_strategy="epoch", load_best_model_at_end=True,
    metric_for_best_model="eval_loss", logging_steps=50, report_to=[])
trainer = WeightedTrainer(model=model, args=args, train_dataset=train_ds, eval_dataset=val_ds)
trainer.train()"""),
md("""## 6. Transformer evaluation — per aspect + per language (test)"""),
code("""out = trainer.predict(test_ds)
probs = 1 / (1 + np.exp(-out.predictions))
pred = (probs >= 0.5).astype(int)
print("Transformer TEST macroF1:", round(f1_score(Yc["test"], pred, average="macro", zero_division=0), 4))
print(classification_report(Yc["test"], pred, target_names=ASPECTS, zero_division=0))
print("Per-language (test):"); per_language_aspect(cand.loc[idx["test"]], Yc["test"], pred)"""),
md("""## 7. Inference demo — type your own review (Bangla / English / Banglish)"""),
code("""device = "cuda" if torch.cuda.is_available() else "cpu"
model.to(device).eval()

def predict_review(text, threshold=0.5):
    enc = tokenizer(text, return_tensors="pt", truncation=True, max_length=160).to(device)
    with torch.no_grad():
        probs = torch.sigmoid(model(**enc).logits)[0].cpu().numpy()
    found = [(ASPECTS[i], round(float(probs[i]), 3)) for i in range(len(ASPECTS)) if probs[i] >= threshold]
    print(text); print("Aspects:", found if found else "none above threshold")

predict_review("sound valo, bass valo, but battery backup khub kharap, delivery o late hoise")
predict_review("ক্যামেরা ভালো, কিন্তু ব্যাটারি ব্যাকআপ একদম খারাপ")
predict_review("Great build quality for the price, charging is fast")"""),
md("""## 8. Save model"""),
code("""SAVE_DIR = "/content/drive/MyDrive/absa/models/absa_model" if USE_DRIVE else "./absa_model"
model.save_pretrained(SAVE_DIR); tokenizer.save_pretrained(SAVE_DIR)
print("Saved to", SAVE_DIR)"""),
md("""## 9. Next steps (paper path)
1. **Gold annotation:** hand-label ~1,500–2,000 stratified reviews (aspect + per-aspect sentiment); double-annotate 200 for Cohen's kappa.
2. Evaluate weak-trained models on gold test; fine-tune on gold train.
3. Compare XLM-R vs BanglaBERT; per-language results in every table.
4. **Dynamic aspect extraction:** embed aspect terms (multilingual sentence embeddings) → cluster → name clusters → compare with the 15-aspect taxonomy. This is the paper's novelty — after fixed-aspect works."""),
]

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
      "language_info": {"name": "python", "version": "3.12"}, "accelerator": "GPU"},
      "nbformat": 4, "nbformat_minor": 5}
out = Path(__file__).resolve().parent / "absa_baselines_colab_v2.ipynb"
out.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
# validate: JSON round-trip + every code cell compiles (strip shell lines)
nb2 = json.loads(out.read_text(encoding="utf-8"))
for i, c in enumerate(nb2["cells"]):
    if c["cell_type"] == "code":
        src = "\n".join(l for l in "".join(c["source"]).splitlines() if not l.strip().startswith("!"))
        compile(src, f"cell{i}", "exec")
print("notebook OK:", out, len(nb2["cells"]), "cells")
