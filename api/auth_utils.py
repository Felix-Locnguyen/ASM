"""Auth helpers: password hashing (bcrypt), opaque session tokens, OTP codes.

Everything secret is stored only as a hash:
  password      -> bcrypt (salted, cost 12)
  session token -> SHA-256 (client keeps the raw token)
  OTP code      -> SHA-256 (email carries the raw 6-digit code)
"""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

import bcrypt

BCRYPT_ROUNDS = 12
OTP_TTL_MIN = 10        # OTP + reset-token lifetime (minutes)
SESSION_DAYS = 7        # login session lifetime (days)
OTP_MAX_ATTEMPTS = 5    # failed verify-otp calls before the code is invalidated

# Pre-computed hash so a login with an unknown email still costs one bcrypt
# check (keeps response time identical -> harder to enumerate accounts)
_DUMMY_HASH = bcrypt.hashpw(b"timing-equalizer", bcrypt.gensalt(BCRYPT_ROUNDS)).decode()


def hash_password(password: str) -> str:
    """bcrypt salt+hash — the plaintext password is never stored."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(BCRYPT_ROUNDS)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    """Constant-time bcrypt comparison; False on a malformed/missing hash."""
    try:
        return bcrypt.checkpw(password.encode(), (password_hash or "").encode())
    except (ValueError, TypeError):
        return False


def dummy_check(password: str) -> bool:
    """Run a real bcrypt check against a throwaway hash (anti-enumeration)."""
    return verify_password(password, _DUMMY_HASH)


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def generate_token() -> tuple[str, str]:
    """Return (raw token to send the client, hash to store in the DB)."""
    raw = secrets.token_urlsafe(32)
    return raw, sha256_hex(raw)


def generate_otp() -> str:
    """6-digit numeric code (000000-999999), uniform and unpredictable."""
    return f"{secrets.randbelow(1_000_000):06d}"


def check_otp(code_hash: str, code: str) -> bool:
    """Constant-time comparison of the submitted code against its hash."""
    return hmac.compare_digest(code_hash, sha256_hex(code))


def expires_in(minutes: int) -> datetime:
    """Naive UTC datetime `minutes` from now (matches the DateTime columns)."""
    return datetime.utcnow() + timedelta(minutes=minutes)
