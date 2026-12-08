"""Shared API config: project root, DB URL and model path."""

import sys
from pathlib import Path

# Absolute path, then go up 2 levels to the project root (from api/config.py)
ROOT_DIR = Path(__file__).resolve().parents[1]

# Add the project root to sys.path so the `ml` package imports when run directly
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Reuse the `ml` layer's DB URL builder to keep API and training in sync
from ASM.ASM.ml.common import database_url

# Database connection string for the API
DATABASE_URL = database_url()

# Path to the trained model file
MODEL_PATH = ROOT_DIR / "ml" / "model.pkl"
