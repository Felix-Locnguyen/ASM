"""Database tables."""
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text

from .database import Base


class Invoice(Base):
    """One row per invoice (created by ml/clean_data.py)."""

    # invoices table
    # invoice_no: invoice number (primary key)
    # customer_id: customer id
    # country: country/region of the transaction
    # invoice_date: invoice timestamp
    # n_lines: total detail lines on the invoice
    # total_qty: total quantity of products sold
    # avg_price: average unit price on the invoice
    # max_price: highest unit price on the invoice
    # n_unique_items: number of distinct items (SKUs)
    # total_amount: total invoice value
    # priority: target label (High | Medium | Low)

    __tablename__ = "invoices"

    invoice_no = Column(String(32), primary_key=True)       
    customer_id = Column(String(64), nullable=False)        
    country = Column(String(128), nullable=False)      
    invoice_date = Column(DateTime, nullable=False)        
    n_lines = Column(Integer, nullable=False)               
    total_qty = Column(Integer, nullable=False)             
    avg_price = Column(Float, nullable=False)               
    max_price = Column(Float, nullable=False)               
    n_unique_items = Column(Integer, nullable=False)        
    total_amount = Column(Float, nullable=False)            
    priority = Column(String(16), nullable=False)           


class Prediction(Base):
    """Stores each POST /api/predict call for display on the web UI."""

    # predictions table
    # id: auto-increment primary key
    # country: input country of the prediction request
    # n_items: input number of items
    # total_qty: input total quantity
    # total_amount: input total value
    # priority: predicted priority label
    # confidence: confidence of the top predicted label
    # probabilities: per-class probabilities as a JSON string
    # created_at: record creation time (UTC)
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, autoincrement=True) 
    country = Column(String(128), nullable=False)              
    n_items = Column(Integer, nullable=False)
    total_qty = Column(Integer, nullable=False, default=0)
    total_amount = Column(Float, nullable=False)               
    priority = Column(String(16), nullable=False)              
    confidence = Column(Float, nullable=False)                
    probabilities = Column(Text, nullable=False)           
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow) 


class User(Base):
    """Login account. Passwords are bcrypt hashes — never plaintext."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(128), nullable=False)       # bcrypt, 60 chars
    full_name = Column(String(128), nullable=False, default="")
    role = Column(String(16), nullable=False, default="user")  # admin | user
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow,
                        onupdate=datetime.utcnow)


class OtpCode(Base):
    """One row per password-reset OTP; the code is stored only as a SHA-256 hash."""

    __tablename__ = "otp_codes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    code_hash = Column(String(64), nullable=False)            # sha256 of the 6-digit code
    purpose = Column(String(32), nullable=False, default="password_reset")
    expires_at = Column(DateTime, nullable=False)             # +10 minutes
    attempts = Column(Integer, nullable=False, default=0)     # max 5 failed verifies
    is_used = Column(Boolean, nullable=False, default=False)  # consumed or invalidated
    reset_token_hash = Column(String(64), nullable=True)      # set after a successful verify
    reset_expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class UserSession(Base):
    """Browser sessions: the client holds the raw token, we store its SHA-256."""

    __tablename__ = "user_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    token_hash = Column(String(64), unique=True, nullable=False)
    expires_at = Column(DateTime, nullable=False)             # +7 days
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)