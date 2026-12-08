"""APIs to predict priority and fetch prediction history."""

import json
from datetime import datetime
from typing import List

# Use a DataFrame to keep feature column names/order identical to training (typically scikit-learn).
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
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
