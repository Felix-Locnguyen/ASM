"""Các hàm hỗ trợ xác thực (Auth helpers): băm mật khẩu (bcrypt), token phiên (opaque session tokens), mã OTP.

Mọi dữ liệu bí mật chỉ được lưu dưới dạng mã băm (hash):
  mật khẩu (password)   -> bcrypt (có salt, độ phức tạp/cost 12)
  token phiên (session) -> SHA-256 (client giữ token gốc)
  mã OTP                -> SHA-256 (email gửi mã 6 chữ số gốc)
"""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

import bcrypt

BCRYPT_ROUNDS = 12
OTP_TTL_MIN = 10        # Thời hạn hiệu lực của OTP + token đặt lại mật khẩu (tính bằng phút)
SESSION_DAYS = 7        # Thời hạn hiệu lực của phiên đăng nhập (tính bằng ngày)
OTP_MAX_ATTEMPTS = 5    # Số lần gọi verify-otp thất bại tối đa trước khi mã bị vô hiệu hóa

# Mã băm tính toán sẵn để khi đăng nhập bằng email không tồn tại vẫn tốn đúng 1 lần kiểm tra bcrypt
# (giữ thời gian phản hồi đồng nhất -> gây khó khăn cho việc dò tìm/liệt kê tài khoản)
_DUMMY_HASH = bcrypt.hashpw(b"timing-equalizer", bcrypt.gensalt(BCRYPT_ROUNDS)).decode()


def hash_password(password: str) -> str:
    """Tạo salt và băm bằng bcrypt — mật khẩu dạng văn bản thuần (plaintext) không bao giờ được lưu trữ."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(BCRYPT_ROUNDS)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    """So sánh bcrypt theo thời gian hằng số (constant-time); trả về False nếu mã băm bị lỗi định dạng hoặc trống."""
    try:
        return bcrypt.checkpw(password.encode(), (password_hash or "").encode())
    except (ValueError, TypeError):
        return False


def dummy_check(password: str) -> bool:
    """Chạy một lượt kiểm tra bcrypt thực tế với mã băm giả (chống dò tìm tài khoản - anti-enumeration)."""
    return verify_password(password, _DUMMY_HASH)


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def generate_token() -> tuple[str, str]:
    """Trả về bộ (token gốc để gửi cho client, mã băm để lưu vào cơ sở dữ liệu)."""
    raw = secrets.token_urlsafe(32)
    return raw, sha256_hex(raw)


def generate_otp() -> str:
    """Mã số gồm 6 chữ số (000000-999999), phân phối đều và không thể đoán trước."""
    return f"{secrets.randbelow(1_000_000):06d}"


def check_otp(code_hash: str, code: str) -> bool:
    """So sánh mã OTP được gửi lên với mã băm của nó theo thời gian hằng số (chống timing attack)."""
    return hmac.compare_digest(code_hash, sha256_hex(code))


def expires_in(minutes: int) -> datetime:
    """Trả về thời gian UTC dạng naive (không kèm múi giờ) sau `minutes` phút kể từ hiện tại (khớp với các cột DateTime)."""
    return datetime.utcnow() + timedelta(minutes=minutes)