"""APIs to predict priority and fetch prediction history."""

import json
from io import BytesIO
from datetime import datetime
from typing import List

# Use a DataFrame to keep feature column names/order identical to training (typically scikit-learn).
import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

# `get_db`: provides a DB session per request and closes it when done.
from ..database import get_db
# `FEATURES`: input column names in the exact order used at training time.
# `MODEL`: the ML model already loaded into memory.
from ..ml_model import FEATURES, MODEL
# ORM model for the `predictions` table storing prediction history.
from ..models import Prediction
# Schemas validating input (`PredictIn`) and formatting output (`PredictOut`, `PredictionOut`).
from ..schemas import PredictIn, PredictOut, PredictionOut

# Group prediction and history routes under the "predictions" tag in Swagger UI (/docs).
router = APIRouter(tags=["predictions"])

MAX_CSV_BYTES = 3 * 1024 * 1024
MAX_CSV_INVOICES = 2000
CSV_COLUMNS = {
    "invoiceno": "invoice_no",
    "stockcode": "stock_code",
    "description": "description",
    "quantity": "quantity",
    "invoicedate": "invoice_date",
    "unitprice": "unit_price",
    "country": "country",
}


@router.post(
    "/api/predict",
    response_model=PredictOut,
    summary="Predict invoice priority",
    description="Turns the order into input features, calls the ML model and stores the prediction.",
)
def predict(order_in: PredictIn, db: Session = Depends(get_db)):
    """Predict High/Medium/Low, return probabilities and save the result to the DB."""
    # Fail fast with 503 (Service Unavailable) if the model has not loaded or failed at startup.
    if MODEL is None:
        raise HTTPException(status_code=503, detail="Model not loaded")

    # Unpack quantities and prices once for reuse in features, total and DB save.
    quantities = [item.quantity for item in order_in.items]
    prices = [item.unit_price for item in order_in.items]

    # Build a 1-row DataFrame in `FEATURES` column order; assumes `order_in.items`
    # always has at least 1 element (otherwise `sum(prices) / len(prices)` and
    # `max(prices)` hit a divide-by-zero or ValueError).
    features = pd.DataFrame([{
        "n_lines": len(order_in.items),
        "total_qty": sum(quantities),
        "avg_price": sum(prices) / len(prices),
        "max_price": max(prices),
        # Lowercase and trim whitespace so duplicate item names are counted correctly.
        "n_unique_items": len({i.description.strip().lower() for i in order_in.items}),
        # Weekday in UTC at call time (0 = Monday .. 6 = Sunday).
        "day_of_week": datetime.utcnow().weekday(),
        "country": order_in.country,
    }], columns=FEATURES)

    # `predict_proba(features)[0]` returns the first sample's probabilities in `MODEL.classes_` order.
    probabilities = {
        cls: round(float(p), 4)
        for cls, p in zip(MODEL.classes_, MODEL.predict_proba(features)[0])
    }

    # Highest probability wins as the final priority, with its matching confidence.
    priority = max(probabilities, key=probabilities.get)
    confidence = probabilities[priority]

    # Order total = sum(quantity * unit_price) per line, rounded to 2 decimals.
    total_amount = round(sum(q * p for q, p in zip(quantities, prices)), 2)

    # Save the prediction; serialize `probabilities` to a JSON string for the DB column.
    row = Prediction(
        country=order_in.country,
        n_items=len(order_in.items),
        total_qty=sum(quantities),
        total_amount=total_amount,
        priority=priority,
        confidence=confidence,
        probabilities=json.dumps(probabilities),
    )
    db.add(row)
    db.commit()  # Persist to the DB so `row.id` is generated.
    db.refresh(row)  # Reload the latest record state from the DB.

    return PredictOut(
        id=row.id,
        priority=priority,
        confidence=confidence,
        probabilities=probabilities,
        total_amount=total_amount,
        n_items=row.n_items,
        total_qty=row.total_qty,
    )


@router.post(
    "/api/predict/upload",
    summary="Predict invoice priorities from a CSV file",
    description=(
        "Upload a raw transaction CSV with Online Retail columns. Rows are grouped "
        "by invoice and returned without being saved to prediction history."
    ),
)
async def predict_csv(file: UploadFile = File(...)):
    """Predict all valid invoices in a small raw transaction CSV."""
    if MODEL is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file")

    content = await file.read(MAX_CSV_BYTES + 1)
    await file.close()
    if len(content) > MAX_CSV_BYTES:
        raise HTTPException(
            status_code=413,
            detail="CSV file is too large. Maximum upload size is 3 MiB.",
        )
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded CSV file is empty")

    try:
        raw = pd.read_csv(BytesIO(content), dtype=str, keep_default_na=False)
    except (UnicodeDecodeError, pd.errors.EmptyDataError, pd.errors.ParserError) as exc:
        raise HTTPException(
            status_code=422,
            detail="Could not read the CSV. Save it as UTF-8 CSV and try again.",
        ) from exc

    normalized_columns = [
        str(column).strip().casefold().replace("_", "").replace(" ", "")
        for column in raw.columns
    ]
    if len(normalized_columns) != len(set(normalized_columns)):
        raise HTTPException(status_code=422, detail="CSV contains duplicate columns")
    rename = {
        column: CSV_COLUMNS[normalized]
        for column, normalized in zip(raw.columns, normalized_columns)
        if normalized in CSV_COLUMNS
    }
    required = set(CSV_COLUMNS.values())
    missing = sorted(required - set(rename.values()))
    if missing:
        raise HTTPException(
            status_code=422,
            detail=(
                "CSV is missing required columns: "
                + ", ".join(column.replace("_", " ").title() for column in missing)
            ),
        )
    raw = raw.rename(columns=rename)

    if raw.empty:
        raise HTTPException(status_code=422, detail="The CSV has no transaction rows")

    raw["invoice_no"] = raw["invoice_no"].str.strip()
    raw["stock_code"] = raw["stock_code"].str.strip()
    raw["description"] = raw["description"].str.strip()
    raw["country"] = raw["country"].str.strip().replace("", "Unspecified")
    raw["quantity"] = pd.to_numeric(raw["quantity"], errors="coerce")
    raw["unit_price"] = pd.to_numeric(raw["unit_price"], errors="coerce")
    raw["invoice_date"] = pd.to_datetime(raw["invoice_date"], errors="coerce")

    valid = (
        raw["invoice_no"].ne("")
        & ~raw["invoice_no"].str.upper().str.startswith("C")
        & raw["description"].ne("")
        & raw["quantity"].notna()
        & np.isfinite(raw["quantity"])
        & raw["quantity"].gt(0)
        & raw["unit_price"].notna()
        & np.isfinite(raw["unit_price"])
        & raw["unit_price"].gt(0)
        & raw["invoice_date"].notna()
    )
    cleaned = raw.loc[valid].copy()
    if cleaned.empty:
        raise HTTPException(
            status_code=422,
            detail="No valid transactions found. Check invoice, item, quantity, price, and date fields.",
        )

    cleaned["line_amount"] = cleaned["quantity"] * cleaned["unit_price"]
    cleaned = cleaned.loc[np.isfinite(cleaned["line_amount"])].copy()
    if cleaned.empty:
        raise HTTPException(
            status_code=422,
            detail="No valid transactions with finite quantity and price values were found.",
        )
    invoices = cleaned.groupby("invoice_no", as_index=False, sort=False).agg(
        country=("country", "first"),
        invoice_date=("invoice_date", "min"),
        n_lines=("line_amount", "size"),
        total_qty=("quantity", "sum"),
        avg_price=("unit_price", "mean"),
        max_price=("unit_price", "max"),
        n_unique_items=("stock_code", "nunique"),
        total_amount=("line_amount", "sum"),
    )
    invoices = invoices.loc[invoices["total_amount"].gt(0)].reset_index(drop=True)
    if invoices.empty:
        raise HTTPException(status_code=422, detail="No invoices with a positive total were found")
    if len(invoices) > MAX_CSV_INVOICES:
        raise HTTPException(
            status_code=413,
            detail=f"CSV contains too many invoices. Maximum is {MAX_CSV_INVOICES}.",
        )

    invoices["day_of_week"] = invoices["invoice_date"].dt.day_of_week
    features = invoices[FEATURES]
    probabilities = MODEL.predict_proba(features)
    classes = list(MODEL.classes_)

    results = []
    for invoice, row_probabilities in zip(invoices.itertuples(index=False), probabilities):
        class_probabilities = {
            cls: round(float(probability), 4)
            for cls, probability in zip(classes, row_probabilities)
        }
        priority = max(class_probabilities, key=class_probabilities.get)
        results.append({
            "invoice_no": invoice.invoice_no,
            "country": invoice.country,
            "invoice_date": invoice.invoice_date.isoformat(),
            "n_lines": int(invoice.n_lines),
            "total_qty": float(invoice.total_qty),
            "total_amount": round(float(invoice.total_amount), 2),
            "priority": priority,
            "confidence": class_probabilities[priority],
            "probabilities": class_probabilities,
        })

    return {
        "filename": file.filename,
        "rows_received": int(len(raw)),
        "rows_used": int(len(cleaned)),
        "rows_ignored": int(len(raw) - len(cleaned)),
        "invoice_count": len(results),
        "results": results,
    }


@router.get(
    "/api/predictions",
    response_model=List[PredictionOut],
    summary="Get prediction history",
    description="Returns the most recent predictions, capped at 100 records.",
)
def list_predictions(limit: int = 20, db: Session = Depends(get_db)):
    """Get prediction history, newest first."""
    # Order by `id` descending (assumes `id` grows with creation time) and cap at 100 records.
    # Note: if the client sends a negative or 0 `limit`, `min(limit, 100)` keeps it;
    # for strict validation use `Query(20, ge=1, le=100)` like the invoice list endpoint.
    return (db.query(Prediction)
            .order_by(Prediction.id.desc())
            .limit(limit)
            .all())
