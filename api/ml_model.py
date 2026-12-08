"""
Load and declare the Machine Learning model used for prediction.

FEATURES must keep the exact feature order the model was trained with.
"""

# `joblib`: the preferred library for reading/writing saved NumPy/scikit-learn
# objects (such as `.pkl` files).
import joblib

# Model file path defined centrally in the config layer.
from .config import MODEL_PATH

# Input column names in the exact order used at training time:
# - `n_lines`: total number of line items in the order.
# - `total_qty`: total quantity of products.
# - `avg_price`: average unit price across line items.
# - `max_price`: highest unit price in the order.
# - `n_unique_items`: number of distinct items.
# - `day_of_week`: weekday the order was placed.
# - `country`: country of the order.
# Changing names or order here so it no longer matches the training pipeline/model
# can skew results or raise errors when calling `.predict_proba(...)`.
FEATURES = [
    "n_lines", "total_qty", "avg_price", "max_price",
    "n_unique_items", "day_of_week", "country",
]

# Only load the model if the file exists on disk, so a missing `.pkl` does not
# crash the process at import time; otherwise `MODEL` is `None` and the API layer
# (e.g. `/api/health` or `/api/predict`) handles/reports it appropriately.
MODEL = joblib.load(MODEL_PATH) if MODEL_PATH.is_file() else None
