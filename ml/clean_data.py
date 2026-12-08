"""Step 2: Clean the data and label the target.

Run: python ml/clean_data.py
Reads raw_orders, keeps only valid invoices, then writes one row per
invoice into `invoices` and saves the label thresholds.

TARGET = priority, cut from total_amount by percentile p50 / p90:
    total_amount <= p50          -> "Low"
    total_amount <= p90          -> "Medium"
    otherwise                    -> "High"
"""
import pandas as pd

if __package__:
    from ml.common import get_engine
else:
    from common import get_engine


def main():
    engine = get_engine()
    with engine.connect() as conn:
        raw = pd.read_sql("SELECT * FROM raw_orders", conn)

    print(f"[clean_data] Read {len(raw):,} rows")

    # --- Turn text columns into numbers / dates (bad values become NaN) -------
    raw["quantity"] = pd.to_numeric(raw["quantity"], errors="coerce")
    raw["unit_price"] = pd.to_numeric(raw["unit_price"], errors="coerce")
    raw["invoice_date"] = pd.to_datetime(raw["invoice_date"], errors="coerce")
    raw["description"] = raw["description"].str.strip()
    raw["customer_id"] = raw["customer_id"].str.strip()

    # --- Keep only valid rows -------------------------------------------------
    is_cancel = raw["invoice_no"].str.startswith("C", na=False)  # cancelled orders
    valid = (
        ~is_cancel
        & raw["description"].notna() & (raw["description"] != "")
        & raw["quantity"].notna() & (raw["quantity"] > 0)
        & raw["unit_price"].notna() & (raw["unit_price"] > 0)
        & raw["invoice_date"].notna()
    )
    df = raw.loc[valid].copy()
    print(f"[clean_data] After cleaning: {len(df):,} rows "
          f"(dropped {len(raw) - len(df):,} cancelled/invalid rows)")

    # CustomerID was NULL in 25% of rows -> keep them with a placeholder
    df["customer_id"] = df["customer_id"].fillna("unknown")

    # --- One row per invoice ---------------------------------------------------
    df["line_amount"] = df["quantity"] * df["unit_price"]
    inv = df.groupby("invoice_no", as_index=False).agg(
        customer_id=("customer_id", "first"),
        country=("country", "first"),
        invoice_date=("invoice_date", "min"),
        n_lines=("line_amount", "size"),
        total_qty=("quantity", "sum"),
        avg_price=("unit_price", "mean"),
        max_price=("unit_price", "max"),
        n_unique_items=("stock_code", "nunique"),
        total_amount=("line_amount", "sum"),
    )
    inv = inv[inv["total_amount"] > 0]

    # --- Assign the target label ------------------------------------------------
    p50 = float(inv["total_amount"].quantile(0.50))
    p90 = float(inv["total_amount"].quantile(0.90))
    inv["priority"] = pd.cut(
        inv["total_amount"],
        bins=[-float("inf"), p50, p90, float("inf")],
        labels=["Low", "Medium", "High"],
    ).astype(str)

    print(f"[clean_data] Labels: Low <= {p50:.2f} < Medium <= {p90:.2f} < High")
    print(f"[clean_data] {inv['priority'].value_counts().to_dict()}")

    # --- Write to Postgres -------------------------------------------------------
    with engine.begin() as conn:
        inv.to_sql("invoices", conn, if_exists="replace", index=False)
        pd.DataFrame([{"p50": p50, "p90": p90}]).to_sql(
            "label_thresholds", conn, if_exists="replace", index=False
        )
    print(f"[clean_data] OK - wrote {len(inv):,} invoices + label_thresholds")


if __name__ == "__main__":
    main()
