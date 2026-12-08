"""Step 5: Analyze the dataset + evaluate the model -> ml/evaluation.json.

Run: python ml/evaluate.py
Uses the SAME data and split as train_model.py (random_state=42) so the
numbers match, then writes chart data consumed by GET /api/evaluation
(web/analysis.html).

evaluation.json contains:
    dataset    -> class distribution, imbalance check, missing values, feature summary
    evaluation -> confusion matrix, Precision/Recall/F1, ROC-AUC (one-vs-rest),
                  ROC curves with the optimal threshold (Youden's J), PR curves
"""
import json
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (average_precision_score, classification_report,
                             confusion_matrix, precision_recall_curve,
                             roc_auc_score, roc_curve)
from sklearn.model_selection import train_test_split

if __package__:
    from ml.common import MODEL_PATH, ROOT, get_engine
else:
    from common import MODEL_PATH, ROOT, get_engine

CLASSES = ["High", "Medium", "Low"]
FEATURES = ["n_lines", "total_qty", "avg_price", "max_price",
            "n_unique_items", "day_of_week", "country"]
# Columns of the invoices table we summarize (total_amount = target source, not a feature)
NUMERIC = ["n_lines", "total_qty", "avg_price", "max_price",
           "n_unique_items", "total_amount"]
TARGET = "priority"
OUT_PATH = ROOT / "ml" / "evaluation.json"
MAX_POINTS = 150   # downsample long curves so the JSON stays small


def _missing_count(series: pd.Series, coerce: str | None = None) -> int:
    """Rows that are NULL/empty, plus values failing numeric/date conversion.

    raw_orders is a TEXT table straight from the CSV, so "bad" numbers such as
    'abc' are not NULL until we try to convert them.
    """
    miss = series.isna() | (series.str.strip() == "")
    if coerce == "numeric":
        miss = miss | pd.to_numeric(series, errors="coerce").isna()
    elif coerce == "date":
        miss = miss | pd.to_datetime(series, errors="coerce").isna()
    return int(miss.sum())


def analyze_dataset() -> dict:
    """Class balance, missing values and feature summaries (from the DB)."""
    engine = get_engine()
    with engine.connect() as conn:
        inv = pd.read_sql("SELECT * FROM invoices", conn)
        raw_exists = conn.exec_driver_sql(
            "SELECT to_regclass('raw_orders') IS NOT NULL").scalar()
        raw = pd.read_sql("SELECT * FROM raw_orders", conn) if raw_exists else None
    if inv.empty:
        raise RuntimeError("invoices is empty -> run python ml/clean_data.py first")

    # --- Class distribution + imbalance check -------------------------------
    counts, total = inv[TARGET].value_counts(), len(inv)
    distribution = [
        {"priority": c,
         "count": int(counts.get(c, 0)),
         "percentage": round(100 * counts.get(c, 0) / total, 2)}
        for c in CLASSES
    ]
    minority = int(counts.min())
    ratio = round(int(counts.max()) / minority, 2) if minority else None
    imbalance = {
        "majority": str(counts.idxmax()),
        "minority": str(counts.idxmin()),
        "ratio": ratio,
        "is_imbalanced": bool(ratio and ratio >= 2.0),  # common rule of thumb
    }

    # --- Missing values in the RAW data (where NULLs actually live) ---------
    COERCE = {"quantity": "numeric", "unit_price": "numeric", "invoice_date": "date"}
    missing = []
    if raw is not None:
        for col in raw.columns:
            n = _missing_count(raw[col], COERCE.get(col))
            missing.append({"column": col, "missing": n,
                            "percent": round(100 * n / len(raw), 2) if len(raw) else 0.0})
        missing.sort(key=lambda m: -m["missing"])

    # --- Key feature summaries (min / quartiles / mean / max) ---------------
    desc = inv[NUMERIC].describe(percentiles=[0.25, 0.5, 0.75]).T
    features = [
        {"feature": f,
         "min": round(float(desc.loc[f, "min"]), 4),
         "q25": round(float(desc.loc[f, "25%"]), 4),
         "median": round(float(desc.loc[f, "50%"]), 4),
         "mean": round(float(desc.loc[f, "mean"]), 4),
         "q75": round(float(desc.loc[f, "75%"]), 4),
         "max": round(float(desc.loc[f, "max"]), 4)}
        for f in NUMERIC
    ]

    return {"n_invoices": total, "class_distribution": distribution,
            "imbalance": imbalance, "missing_values": missing,
            "feature_summary": features}


def _sample(xs, ys, extra_idx: int | None = None) -> list[list[float]]:
    """Evenly downsample a curve to MAX_POINTS, always keeping the marker point."""
    n = len(xs)
    idx = (np.arange(n) if n <= MAX_POINTS
           else np.unique(np.linspace(0, n - 1, MAX_POINTS).astype(int)))
    if extra_idx is not None:
        idx = np.unique(np.append(idx, extra_idx))
    return [[round(float(xs[i]), 5), round(float(ys[i]), 5)] for i in idx]


def evaluate_model() -> dict:
    """Confusion matrix, metrics and ROC/PR curves on the held-out test set."""
    if not MODEL_PATH.is_file():
        raise FileNotFoundError("No model -> run python ml/train_model.py first")

    model = joblib.load(MODEL_PATH)
    with get_engine().connect() as conn:
        df = pd.read_sql("SELECT *, invoice_date::date AS d FROM invoices", conn)
    df["day_of_week"] = pd.to_datetime(df["d"]).dt.day_of_week  # Monday=0

    # Same split as train_model.py / test_model.py -> identical test samples
    _, X_test, _, y_test = train_test_split(
        df[FEATURES], df[TARGET], test_size=0.2, random_state=42, stratify=df[TARGET]
    )
    y_pred = model.predict(X_test)
    # model.classes_ is alphabetical (High, Low, Medium) -> reorder to CLASSES
    proba = model.predict_proba(X_test)[:, [list(model.classes_).index(c) for c in CLASSES]]

    # 1) Confusion matrix (rows = true, cols = predicted)
    cm = confusion_matrix(y_test, y_pred, labels=CLASSES)

    # 2) Precision / Recall / F1 per class + macro & weighted averages
    report = classification_report(y_test, y_pred, labels=CLASSES,
                                   output_dict=True, zero_division=0)
    metrics = [
        {"class": c,
         "precision": round(report[c]["precision"], 4),
         "recall": round(report[c]["recall"], 4),
         "f1": round(report[c]["f1-score"], 4),
         "support": int(report[c]["support"])}
        for c in CLASSES
    ] + [
        {"class": name,
         "precision": round(report[name]["precision"], 4),
         "recall": round(report[name]["recall"], 4),
         "f1": round(report[name]["f1-score"], 4),
         "support": int(report[name]["support"])}
        for name in ("macro avg", "weighted avg")
    ]

    # 3) ROC-AUC one-vs-rest per class + macro average
    y_true = (y_test.to_numpy()[:, None] == np.array(CLASSES)).astype(int)
    roc_auc = {c: round(float(roc_auc_score(y_true[:, i], proba[:, i])), 4)
               for i, c in enumerate(CLASSES)}
    roc_auc["macro"] = round(float(roc_auc_score(y_true, proba, average="macro")), 4)

    # 4) ROC curves + optimal threshold (Youden's J = max tpr - fpr)
    roc_curves, pr_curves = [], []
    for i, c in enumerate(CLASSES):
        fpr, tpr, thr = roc_curve(y_true[:, i], proba[:, i])
        best = int(np.argmax(tpr - fpr))
        threshold = float(thr[best])
        if not np.isfinite(threshold):        # keep the JSON strictly valid
            threshold = float(proba[:, i].max())
        roc_curves.append({
            "class": c,
            "points": _sample(fpr, tpr, extra_idx=best),
            "optimal": {"threshold": round(threshold, 4),
                        "fpr": round(float(fpr[best]), 4),
                        "tpr": round(float(tpr[best]), 4),
                        "youden_j": round(float((tpr - fpr)[best]), 4)},
        })

        # 5) Precision-Recall curve + average precision
        prec, rec, _ = precision_recall_curve(y_true[:, i], proba[:, i])
        pr_curves.append({
            "class": c,
            "points": _sample(rec, prec),   # recall decreases along the curve
            "average_precision": round(
                float(average_precision_score(y_true[:, i], proba[:, i])), 4),
        })

    return {"n_test": len(y_test),
            "accuracy": round(float((y_pred == y_test.to_numpy()).mean()), 4),
            "confusion_matrix": {"labels": CLASSES, "matrix": cm.tolist()},
            "metrics": metrics, "roc_auc": roc_auc,
            "roc": roc_curves, "pr": pr_curves}


def main():
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **analyze_dataset(),
        **evaluate_model(),
    }
    OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(f"[evaluate] {payload['n_invoices']:,} invoices, "
          f"imbalance {payload['imbalance']['ratio']}:1 ({payload['imbalance']['majority']} vs {payload['imbalance']['minority']})")
    print(f"[evaluate] test {payload['n_test']:,} samples, accuracy {payload['accuracy']:.4f}, "
          f"macro ROC-AUC {payload['roc_auc']['macro']:.4f}")
    for m in payload["metrics"][:3]:
        print(f"    {m['class']:<7} P={m['precision']:.3f} R={m['recall']:.3f} F1={m['f1']:.3f}")
    print(f"[evaluate] Wrote {OUT_PATH.name}")


if __name__ == "__main__":
    main()
