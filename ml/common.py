"""Shared definitions for ML modules: paths, DB connection."""
import os
from pathlib import Path

import psycopg2
from sqlalchemy import create_engine

ROOT = Path(__file__).resolve().parents[1]
DATA_CSV = ROOT / "data" / "data-raw" / "online_retail.csv"
MODEL_PATH = ROOT / "ml" / "model.pkl"
METRICS_PATH = ROOT / "ml" / "metrics.json"
TESTSET_PATH = ROOT / "ml" / "test_set.pkl"


def database_url() -> str:
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is required; set it in your environment.")
    return url


def get_engine():
    return create_engine(database_url(), pool_pre_ping=True)


def psycopg2_dsn() -> str:
    """DSN for psycopg2 (strips the +psycopg2 driver suffix if present)."""
    return database_url().replace("postgresql+psycopg2://", "postgresql://", 1)


def connect():
    return psycopg2.connect(psycopg2_dsn())
