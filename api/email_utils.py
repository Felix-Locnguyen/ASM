"""Gửi email mã OTP qua Gmail SMTP.

Cấu hình (biến môi trường / file .env):
    SMTP_HOST     mặc định smtp.gmail.com
    SMTP_PORT     mặc định 587 (STARTTLS)
    SMTP_USER     địa chỉ Gmail của bạn
    SMTP_PASSWORD Mật khẩu ứng dụng Gmail (App Password: Google Account -> 2-Step Verification -> App passwords)
"""
import os
import smtplib
from email.message import EmailMessage

from .auth_utils import OTP_TTL_MIN

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")


def send_otp_email(to_email: str, code: str) -> None:
    """Gửi mã đặt lại mật khẩu 6 chữ số qua email. Sẽ ném lỗi nếu thất bại (nơi gọi sẽ xử lý/hiển thị lỗi)."""
    if not SMTP_USER or not SMTP_PASSWORD:
        raise RuntimeError(
            "SMTP not configured — set SMTP_USER and SMTP_PASSWORD in .env"
        )

    # Khởi tạo đối tượng email và thiết lập các trường tiêu đề (headers)
    msg = EmailMessage()
    msg["From"] = SMTP_USER
    msg["To"] = to_email
    msg["Subject"] = "Your password reset code"
    # Nội dung văn bản thuần (plain text) kèm thời hạn hiệu lực của mã OTP
    msg.set_content(
        f"Hi,\n\n"
        f"Your password reset code is: {code}\n\n"
        f"It expires in {OTP_TTL_MIN} minutes and can be used once. "
        f"If you did not request this, you can ignore this email.\n"
    )

    # Kết nối SMTP, mã hóa kênh truyền bằng STARTTLS, xác thực và gửi email
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.starttls()
        server.login(SMTP_USER, SMTP_PASSWORD)
        server.send_message(msg)