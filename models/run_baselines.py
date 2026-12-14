"""Run small multilingual ABSA baselines on Daraz dataset V2.2 (CPU only).

Weak labels only: sentiment from star rating, aspects from keyword lexicon.
These numbers measure agreement with those rules, NOT gold-label accuracy.
"""
import json, re, time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import ComplementNB
from sklearn.svm import LinearSVC
from sklearn.multiclass import OneVsRestClassifier
from sklearn.multioutput import MultiOutputClassifier
from sklearn.metrics import classification_report, f1_score, accuracy_score
from sklearn.model_selection import GroupShuffleSplit

# ---- ONE variable to change if a V2.3 file replaces V2.2 ----
DATA_PATH = Path(__file__).resolve().parent.parent / "v2.4" / "reviews_cleaned_v2.4.csv"
OUT = Path(__file__).resolve().parent / "baseline_results.json"
SEED = 42
TEXT_COL = "review_text_cleaned"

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
    parts = [(r"\b"+re.escape(k)+r"\b") if re.fullmatch(r"[a-z0-9 \-]+", k) else re.escape(k) for k in kws]
    PATTERNS[a] = re.compile("|".join(parts), re.IGNORECASE)

# Token pattern that keeps Bangla words whole (vowel signs are combining marks,
# so the default \w pattern shreds e.g. ব্যাটারি) and also matches Banglish/English.
TOKEN_PATTERN = r"[\u0980-\u09FF]+|[A-Za-z]+"

def lang_group(x):
    return {"bn":"bn","en":"en","bn_latn":"bn_latn",
            "mixed_bn_en":"mixed","mixed_latn_en":"mixed"}.get(x, "other/unknown")

def make_split(df):
    """Group-disjoint ~80/10/10 by product family (row-balanced greedy, seed 42).
    NOTE: merging families that share an exact-duplicate text chains into one
    94,583-row mega-group (generic texts like "good product" appear under
    hundreds of products), so instead we split by family, then DROP val/test
    rows whose normalized text also appears in train (and val rows appearing
    in test). Dropped counts are reported; identical text never leaks."""
    sizes = df.groupby("product_family_group_id").size()
    order = sizes.sample(frac=1, random_state=SEED).sort_values(ascending=False)
    targets = {"train": .8*len(df), "val": .1*len(df), "test": .1*len(df)}
    cur = {k: 0 for k in targets}; assign = {}
    for fam, n in order.items():
        s = max(targets, key=lambda k: (targets[k]-cur[k])/targets[k])
        assign[fam] = s; cur[s] += n
    df["split"] = df["product_family_group_id"].map(assign)
    before = df.split.value_counts().to_dict()
    train_hash = set(df[df.split=="train"]["normalized_text_hash"])
    test_hash = set(df[df.split=="test"]["normalized_text_hash"])
    drop = ((df.split=="test") & df.normalized_text_hash.isin(train_hash)) | \
           ((df.split=="val") & df.normalized_text_hash.isin(train_hash | test_hash))
    df = df[~drop].reset_index(drop=True)
    df.attrs["split_before_dedup"] = {k: int(v) for k, v in before.items()}
    df.attrs["eval_rows_dropped_exact_dup"] = int(drop.sum())
    fams = {s: set(df[df.split==s]["product_family_group_id"]) for s in ["train","val","test"]}
    assert not (fams["train"] & fams["val"] or fams["train"] & fams["test"] or fams["val"] & fams["test"])
    hashes = {s: set(df[df.split==s]["normalized_text_hash"]) for s in ["train","val","test"]}
    assert not (hashes["train"] & hashes["val"] or hashes["train"] & hashes["test"] or hashes["val"] & hashes["test"])
    return df

def per_language_sentiment(frame, y_true, y_pred):
    out = {}
    tmp = frame.assign(_t=y_true, _p=y_pred)
    for lang, g in tmp.groupby("lang_group"):
        out[lang] = {"n": int(len(g)),
                     "macro_f1": round(float(f1_score(g._t, g._p, average="macro", zero_division=0)), 4),
                     "accuracy": round(float(accuracy_score(g._t, g._p)), 4)}
    return out

def per_language_aspect(frame, Y_true, Y_pred):
    out = {}
    for lang, idx in frame.groupby("lang_group").groups.items():
        pos = frame.index.get_indexer(idx)
        out[lang] = {"n": int(len(pos)),
                     "macro_f1": round(float(f1_score(Y_true[pos], Y_pred[pos], average="macro", zero_division=0)), 4),
                     "micro_f1": round(float(f1_score(Y_true[pos], Y_pred[pos], average="micro", zero_division=0)), 4)}
    return out

def main():
    t0 = time.time()
    cols = [TEXT_COL, "rating", "language_v2", "is_multi_aspect_candidate",
            "product_family_group_id", "exact_duplicate_group_id", "normalized_text_hash"]
    df = pd.read_csv(DATA_PATH, usecols=cols, low_memory=False)
    df[TEXT_COL] = df[TEXT_COL].fillna("").astype(str)
    df["lang_group"] = df["language_v2"].map(lang_group)
    df["sentiment"] = np.where(df.rating >= 4, "positive", np.where(df.rating == 3, "neutral", "negative"))
    df = make_split(df)
    results = {"data_path": str(DATA_PATH), "rows": int(len(df)), "seed": SEED,
               "split_sizes": {k:int(v) for k,v in df.split.value_counts().items()},
               "split_before_exact_dup_drop": df.attrs.get("split_before_dedup"),
               "eval_rows_dropped_exact_dup": df.attrs.get("eval_rows_dropped_exact_dup"),
               "split_rating_positive_share": {s: round(float((g.rating>=4).mean()),4) for s,g in df.groupby("split")},
               "language_counts": df.lang_group.value_counts().to_dict(),
               "caveat": "Weak labels: sentiment from stars, aspects from keywords. Not gold accuracy."}
    print(results["split_sizes"], results["language_counts"], flush=True)

    tr, va, te = (df[df.split==s] for s in ["train","val","test"])
    vec = TfidfVectorizer(token_pattern=TOKEN_PATTERN, lowercase=True,
                          ngram_range=(1,2), min_df=2, max_features=60000, sublinear_tf=True)
    Xtr, Xva, Xte = vec.fit_transform(tr[TEXT_COL]), vec.transform(va[TEXT_COL]), vec.transform(te[TEXT_COL])
    results["tfidf_features"] = int(Xtr.shape[1])
    print("tfidf", Xtr.shape, flush=True)

    # ---------- (a) Sentiment baselines, all rows ----------
    models = {
        "logistic_regression": LogisticRegression(max_iter=1000, class_weight="balanced", C=4),
        "complement_nb": ComplementNB(),
        "linear_svm": LinearSVC(class_weight="balanced", C=0.5),
    }
    results["sentiment"] = {}
    for name, clf in models.items():
        t = time.time(); clf.fit(Xtr, tr.sentiment)
        entry = {"train_seconds": round(time.time()-t, 1)}
        for split_name, X, frame in [("val", Xva, va), ("test", Xte, te)]:
            pred = clf.predict(X)
            entry[split_name] = {
                "macro_f1": round(float(f1_score(frame.sentiment, pred, average="macro")), 4),
                "accuracy": round(float(accuracy_score(frame.sentiment, pred)), 4),
                "per_class": classification_report(frame.sentiment, pred, output_dict=True, zero_division=0),
                "per_language": per_language_sentiment(frame, frame.sentiment.values, pred),
            }
        results["sentiment"][name] = entry
        print(name, "sentiment test macroF1", entry["test"]["macro_f1"], entry["test"]["per_language"], flush=True)

    # ---------- (b) Aspect multi-label baselines, multi-aspect candidates ----------
    cand = df[df.is_multi_aspect_candidate == True].copy()  # noqa: E712
    Y_all = np.array([[1 if PATTERNS[a].search(t) else 0 for a in ASPECTS] for t in cand[TEXT_COL]])
    keep = Y_all.sum(axis=1) >= 1
    cand, Y_all = cand[keep].reset_index(drop=True), Y_all[keep]
    results["aspect_rows"] = int(len(cand))
    results["aspect_label_counts"] = {a: int(Y_all[:,i].sum()) for i,a in enumerate(ASPECTS)}
    ctr, cva, cte = (cand[cand.split==s] for s in ["train","val","test"])
    idx = {s: cand.index[cand.split==s].to_numpy() for s in ["train","val","test"]}
    # cand rows are a subset of df; reuse the same TF-IDF vocabulary
    Xc = {s: vec.transform(cand.loc[idx[s], TEXT_COL]) for s in idx}
    Yc = {s: Y_all[idx[s]] for s in idx}
    results["aspect_split_sizes"] = {s: int(len(idx[s])) for s in idx}
    aspect_models = {
        "logistic_regression": OneVsRestClassifier(LogisticRegression(max_iter=1000, class_weight="balanced", C=4)),
        "complement_nb": MultiOutputClassifier(ComplementNB()),
        "linear_svm": OneVsRestClassifier(LinearSVC(class_weight="balanced", C=0.5)),
    }
    results["aspect"] = {}
    for name, clf in aspect_models.items():
        t = time.time(); clf.fit(Xc["train"], Yc["train"])
        entry = {"train_seconds": round(time.time()-t, 1)}
        for split_name in ["val","test"]:
            pred = np.asarray(clf.predict(Xc[split_name]))
            if pred.ndim == 1: pred = pred.reshape(-1, len(ASPECTS))
            frame = cand.loc[idx[split_name]].reset_index(drop=True)
            entry[split_name] = {
                "macro_f1": round(float(f1_score(Yc[split_name], pred, average="macro", zero_division=0)), 4),
                "micro_f1": round(float(f1_score(Yc[split_name], pred, average="micro", zero_division=0)), 4),
                "per_aspect": classification_report(Yc[split_name], pred, target_names=ASPECTS, output_dict=True, zero_division=0),
                "per_language": per_language_aspect(frame, Yc[split_name], pred),
            }
        results["aspect"][name] = entry
        print(name, "aspect test macroF1", entry["test"]["macro_f1"], entry["test"]["per_language"], flush=True)

    results["total_seconds"] = round(time.time()-t0, 1)
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved", OUT, "in", results["total_seconds"], "s")

if __name__ == "__main__":
    main()
