"""Schemas: định nghĩa cấu trúc dữ liệu JSON đầu vào (request) và đầu ra (response)."""
import json
from datetime import datetime
from typing import List

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ---------- Predict ----------
class ItemIn(BaseModel):
    description: str = Field(min_length=1, max_length=500)
    quantity: int = Field(gt=0)
    unit_price: float = Field(gt=0)


class PredictIn(BaseModel):
    country: str = Field(min_length=1, max_length=100)
    items: List[ItemIn] = Field(min_length=1)


class PredictOut(BaseModel):
    id: int
    priority: str               # Nhãn mức độ ưu tiên: High | Medium | Low
    confidence: float
    probabilities: dict[str, float]
    total_amount: float
    n_items: int
    total_qty: int


# ---------- Invoices ----------
class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # đọc trực tiếp các thuộc tính từ object ORM của SQLAlchemy

    invoice_no: str
    customer_id: str
    country: str
    invoice_date: datetime
    n_lines: int
    total_qty: int
    avg_price: float
    max_price: float
    n_unique_items: int
    total_amount: float
    priority: str


class InvoicePage(BaseModel):
    items: List[InvoiceOut]
    total: int
    page: int
    limit: int


class LineOut(BaseModel):
    stock_code: str
    description: str
    quantity: int
    unit_price: float


class InvoiceDetail(InvoiceOut):
    lines: List[LineOut] = []


# ---------- Stats ----------
class PriorityCount(BaseModel):
    priority: str
    count: int
    percentage: float


class CountryStat(BaseModel):
    country: str
    invoices: int
    revenue: float


class MonthStat(BaseModel):
    month: str
    revenue: float


class LabelThresholds(BaseModel):
    """Ý nghĩa của nhãn mục tiêu `priority`: ngưỡng phân tách Low / Medium / High."""
    target: str        # luôn là "priority"
    low_max: float     # total_amount <= low_max   -> Low
    medium_max: float  # total_amount <= medium_max -> Medium (lớn hơn medium_max -> High)


class StatsOut(BaseModel):
    total_invoices: int
    total_revenue: float
    avg_invoice: float
    priority_distribution: List[PriorityCount]
    top_countries: List[CountryStat]
    monthly_revenue: List[MonthStat]
    label_thresholds: LabelThresholds


# ---------- Predictions (history) ----------
class PredictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    country: str
    n_items: int
    total_qty: int
    total_amount: float
    priority: str
    confidence: float
    probabilities: dict[str, float]
    created_at: datetime

    @field_validator("probabilities", mode="before")
    @classmethod
    def parse_json(cls, v):
        # probabilities lưu ở DB dạng chuỗi text -> chuyển sang dict trước khi validate
        if isinstance(v, str):
            try:
                return json.loads(v)
            except (ValueError, TypeError):
                return {}
        return v


# ---------- Auth ----------
class EmailIn(BaseModel):
    """Schema cơ sở cho các request có email: cắt khoảng trắng, viết thường và kiểm tra định dạng cơ bản."""

    email: str = Field(min_length=5, max_length=255)

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.rsplit("@", 1)[-1]:
            raise ValueError("Invalid email address")
        return v


class LoginIn(EmailIn):
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    is_active: bool


class AuthOut(BaseModel):
    token: str          # token phiên bản gốc (raw) -> client lưu lại để gửi kèm các request sau
    user: UserOut


class ForgotIn(EmailIn):
    pass


class VerifyOtpIn(EmailIn):
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class ResetPasswordIn(BaseModel):
    reset_token: str = Field(min_length=16, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class MessageOut(BaseModel):
    status: str = "ok"
    message: str