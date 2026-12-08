"""Kết nối cơ sở dữ liệu (SQLAlchemy + PostgreSQL)."""
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Lấy DATABASE_URL tập trung từ config.py
from .config import DATABASE_URL

# Khởi tạo engine; pool_pre_ping=True kiểm tra kết nối còn sống trước khi sử dụng
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

# Session factory: tắt autocommit để quản lý transaction thủ công
SessionLocal = sessionmaker(autocommit=False, bind=engine)

# Class cơ sở cho tất cả các ORM model
Base = declarative_base()


def get_db():
    """Tạo một DB session cho mỗi request và tự động đóng khi xử lý xong."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()