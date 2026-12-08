"""Step 3: Train the model.

Run: python ml/train_model.py
Reads the `invoices` table, trains a RandomForest pipeline and
saves it to ml/model.pkl (the only file the API needs).

Features (total_amount is NOT used -> it would leak the target):
    n_lines, total_qty, avg_price, max_price, n_unique_items,
    day_of_week, country
Target:
    priority  (High | Medium | Low)
"""
import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

if __package__:
    from ml.common import MODEL_PATH, get_engine
else:
    from common import MODEL_PATH, get_engine

NUMERIC = ["n_lines", "total_qty", "avg_price", "max_price", "n_unique_items"]
CATEGORICAL = ["country"]
FEATURES = NUMERIC + ["day_of_week"] + CATEGORICAL
TARGET = "priority"


def main():
    with get_engine().connect() as conn:
        df = pd.read_sql(
            "SELECT *, invoice_date::date AS d FROM invoices", conn
        )
    if df.empty:
        raise RuntimeError("invoices is empty -> run python ml/clean_data.py first")

    df["day_of_week"] = pd.to_datetime(df["d"]).dt.day_of_week  # Monday=0
    X, y = df[FEATURES], df[TARGET]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    print(f"[train] {len(X_train):,} train / {len(X_test):,} test samples")
    print(f"[train] Target counts: {y.value_counts().to_dict()}")

    model = Pipeline([
        ("preprocess", ColumnTransformer([
            ("num", StandardScaler(), NUMERIC),
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
        ])),
        ("clf", RandomForestClassifier(
            n_estimators=300, min_samples_leaf=2,
            class_weight="balanced", random_state=42, n_jobs=-1,
        )),
    ])
    model.fit(X_train, y_train)

    # Evaluate on the held-out test set
    y_pred = model.predict(X_test)
    print(f"[train] Test accuracy: {accuracy_score(y_test, y_pred):.4f}")
    report = classification_report(y_test, y_pred, output_dict=True, zero_division=0)
    for cls in ("High", "Medium", "Low"):
        print(f"    {cls:<7} f1={report[cls]['f1-score']:.3f}")

    cm = confusion_matrix(y_test, y_pred, labels=["High", "Medium", "Low"])
    print("[train] Confusion matrix (rows=true, cols=predicted):")
    for label, row in zip(("High", "Medium", "Low"), cm):
        print(f"    {label:<7} {list(row)}")

    joblib.dump(model, MODEL_PATH)
    print(f"[train] Saved {MODEL_PATH.name}")


if __name__ == "__main__":
    main()
