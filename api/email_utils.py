"""Send OTP emails through Gmail SMTP.

Configuration (env / .env):
    SMTP_HOST     default smtp.gmail.com
    SMTP_PORT     default 587 (STARTTLS)
    SMTP_USER     your Gmail address
    SMTP_PASSWORD Gmail App Password (Google Account -> 2-Step Verification -> App passwords)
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
    """Email the 6-digit reset code. Raises on failure (caller shows the error)."""
    if not SMTP_USER or not SMTP_PASSWORD:
        raise RuntimeError(
            "SMTP not configured — set SMTP_USER and SMTP_PASSWORD in .env"
        )

    msg = EmailMessage()
    msg["From"] = SMTP_USER
    msg["To"] = to_email
    msg["Subject"] = "Your password reset code"
    msg.set_content(
        f"Hi,\n\n"
        f"Your password reset code is: {code}\n\n"
        f"It expires in {OTP_TTL_MIN} minutes and can be used once. "
        f"If you did not request this, you can ignore this email.\n"
    )

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.starttls()
        server.login(SMTP_USER, SMTP_PASSWORD)
        server.send_message(msg)
