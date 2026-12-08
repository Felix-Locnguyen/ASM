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

# Supabase via IPv4 pooler (direct db.*.supabase.co is IPv6-only); @ must be %40 in URLs.
# Override with env DATABASE_URL, e.g. local: postgresql+psycopg2://postgres:123456@localhost:5432/ASM
DEFAULT_DATABASE_URL = (
    "postgresql+psycopg2://postgres.xugpppvdpbhuiiclqmkz:Locnguyenapp%402007"
    "@aws-1-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=require"
)


def database_url() -> str:
    return os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)


def get_engine():
    return create_engine(database_url(), pool_pre_ping=True)


def psycopg2_dsn() -> str:
    """DSN for psycopg2 (strips the +psycopg2 driver suffix if present)."""
    return database_url().replace("postgresql+psycopg2://", "postgresql://", 1)


def connect():
    return psycopg2.connect(psycopg2_dsn())
