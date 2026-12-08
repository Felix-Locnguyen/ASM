"""Step 4: Test the trained model.

Run: python ml/test_model.py
Loads ml/model.pkl, rebuilds the SAME test split as train_model.py
(same data + random_state=42 -> identical split) and prints the score.
"""
import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.model_selection import train_test_split

if __package__:
    from ml.common import MODEL_PATH, get_engine
else:
    from common import MODEL_PATH, get_engine

FEATURES = ["n_lines", "total_qty", "avg_price", "max_price",
            "n_unique_items", "day_of_week", "country"]
TARGET = "priority"


def main():
    if not MODEL_PATH.is_file():
        raise FileNotFoundError("No model -> run python ml/train_model.py first")

    model = joblib.load(MODEL_PATH)
    with get_engine().connect() as conn:
        df = pd.read_sql("SELECT *, invoice_date::date AS d FROM invoices", conn)
    df["day_of_week"] = pd.to_datetime(df["d"]).dt.day_of_week

    # Same split as train_model.py (random_state=42)
    _, X_test, _, y_test = train_test_split(
        df[FEATURES], df[TARGET], test_size=0.2, random_state=42, stratify=df[TARGET]
    )
    y_pred = model.predict(X_test)

    print(f"[test] Test samples: {len(X_test):,}")
    print(f"[test] Accuracy: {accuracy_score(y_test, y_pred):.4f}")

    cm = pd.DataFrame(
        confusion_matrix(y_test, y_pred, labels=["High", "Medium", "Low"]),
        index=["High", "Medium", "Low"],
        columns=["High", "Medium", "Low"],
    )
    print("[test] Confusion matrix (rows=true, cols=predicted):")
    print(cm.to_string())

    print("[test] Recall per class:")
    for cls in ("High", "Medium", "Low"):
        total = (y_test == cls).sum()
        hit = ((y_test == cls) & (y_pred == cls)).sum()
        print(f"    {cls:<7} {hit:,}/{total:,} = {hit / total:.3f}")


if __name__ == "__main__":
    main()
