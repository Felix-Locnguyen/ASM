"""Database connection (SQLAlchemy + PostgreSQL)."""
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Central DATABASE_URL comes from config.py
from .config import DATABASE_URL

# Create the engine; pool_pre_ping=True checks the connection is alive before use
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

# Session factory: autocommit/autoflush off so transactions are controlled manually
SessionLocal = sessionmaker(autocommit=False, bind=engine)

# Base class for all ORM models
Base = declarative_base()


def get_db():
    """Create one DB session per request and close it automatically when done."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
