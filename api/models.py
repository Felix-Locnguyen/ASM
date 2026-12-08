"""Các bảng trong cơ sở dữ liệu."""
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text

from .database import Base


class Invoice(Base):
    """Mỗi dòng tương ứng một hóa đơn (được tạo bởi ml/clean_data.py)."""

    # Bảng invoices
    # invoice_no: mã hóa đơn (khóa chính)
    # customer_id: mã khách hàng
    # country: quốc gia/khu vực của giao dịch
    # invoice_date: thời điểm lập hóa đơn
    # n_lines: tổng số dòng chi tiết trên hóa đơn
    # total_qty: tổng số lượng sản phẩm đã bán
    # avg_price: đơn giá trung bình trên hóa đơn
    # max_price: đơn giá cao nhất trên hóa đơn
    # n_unique_items: số lượng mặt hàng khác nhau (SKUs)
    # total_amount: tổng giá trị hóa đơn
    # priority: nhãn mục tiêu (High | Medium | Low)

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
    """Lưu lại từng lượt gọi POST /api/predict để hiển thị trên giao diện web."""

    # Bảng predictions
    # id: khóa chính tự tăng
    # country: quốc gia đầu vào của yêu cầu dự đoán
    # n_items: số lượng mặt hàng đầu vào
    # total_qty: tổng số lượng đầu vào
    # total_amount: tổng giá trị đầu vào
    # priority: nhãn mức độ ưu tiên được dự đoán
    # confidence: độ tin cậy của nhãn dự đoán cao nhất
    # probabilities: xác suất của từng lớp dưới dạng chuỗi JSON
    # created_at: thời điểm tạo bản ghi (UTC)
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
    """Tài khoản đăng nhập. Mật khẩu lưu dưới dạng hash bcrypt — không bao giờ lưu dạng thuần."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(128), nullable=False)       # hash bcrypt, dài 60 ký tự
    full_name = Column(String(128), nullable=False, default="")
    role = Column(String(16), nullable=False, default="user")  # quyền: admin | user
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow,
                        onupdate=datetime.utcnow)  # tự cập nhật khi bản ghi thay đổi


class OtpCode(Base):
    """Mỗi dòng là một mã OTP đặt lại mật khẩu; mã chỉ được lưu dưới dạng hash SHA-256."""

    __tablename__ = "otp_codes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    code_hash = Column(String(64), nullable=False)            # sha256 của mã OTP 6 chữ số
    purpose = Column(String(32), nullable=False, default="password_reset")
    expires_at = Column(DateTime, nullable=False)             # thời điểm hết hạn (+10 phút)
    attempts = Column(Integer, nullable=False, default=0)     # số lần xác thực sai (tối đa 5)
    is_used = Column(Boolean, nullable=False, default=False)  # đã dùng hoặc đã bị vô hiệu hóa
    reset_token_hash = Column(String(64), nullable=True)      # hash token đặt lại mật khẩu (tạo sau khi xác thực OTP thành công)
    reset_expires_at = Column(DateTime, nullable=True)        # thời điểm hết hạn của reset token
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class UserSession(Base):
    """Phiên đăng nhập của trình duyệt: client giữ token gốc, server lưu hash SHA-256."""

    __tablename__ = "user_sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    token_hash = Column(String(64), unique=True, nullable=False)
    expires_at = Column(DateTime, nullable=False)             # thời điểm hết hạn (+7 ngày)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)