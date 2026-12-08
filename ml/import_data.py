"""Step 1: Import the CSV file into Postgres (table: raw_orders).

Run: python ml/import_data.py
"""
if __package__:
    from ml.common import DATA_CSV, connect
else:
    from common import DATA_CSV, connect


def main():
    if not DATA_CSV.is_file():
        raise FileNotFoundError(f"Dataset not found: {DATA_CSV}")

    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute("DROP TABLE IF EXISTS raw_orders")
        cur.execute(
            """
            CREATE TABLE raw_orders (
                invoice_no TEXT, stock_code TEXT, description TEXT,
                quantity TEXT, invoice_date TEXT, unit_price TEXT,
                customer_id TEXT, country TEXT
            )
            """
        )
        # COPY is a fast way to load a big CSV. Empty fields become NULL.
        with DATA_CSV.open(encoding="utf-8-sig", newline="") as f:
            cur.copy_expert("COPY raw_orders FROM STDIN WITH (FORMAT csv, HEADER true)", f)
        conn.commit()

        cur.execute("SELECT COUNT(*) FROM raw_orders")
        print(f"[import_data] OK - copied {cur.fetchone()[0]:,} rows into raw_orders")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
