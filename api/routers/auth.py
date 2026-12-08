"""Authentication: login / logout / me + the 3-step OTP password reset.

Flow:
    POST /api/auth/login            bcrypt check -> 7-day session token
    GET  /api/auth/me               current user (validates the Bearer token)
    POST /api/auth/logout           delete the session
    POST /api/auth/forgot-password  Step 1: email a fresh 6-digit code (1/min)
    POST /api/auth/verify-otp       Step 2: check the code -> single-use reset token
    POST /api/auth/reset-password   Step 3: set the new password, revoke sessions
"""
from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from .. import schemas
from .. import models
from ..auth_utils import (OTP_MAX_ATTEMPTS, OTP_TTL_MIN, SESSION_DAYS,
                          check_otp, dummy_check, expires_in, generate_otp,
                          generate_token, hash_password, sha256_hex,
                          verify_password)
from ..database import get_db
from ..email_utils import send_otp_email

router = APIRouter(prefix="/auth", tags=["auth"])

# Same answer for every forgot-password request -> an attacker cannot use the
# response to find out whether an account exists
FORGOT_OK = schemas.MessageOut(
    message="If an account exists for that email, a 6-digit code has been sent."
)

_THROTTLE_SECONDS = 60   # min gap between two OTP emails for the same user


def _find_user(db: Session, email: str) -> models.User | None:
    return db.query(models.User).filter(models.User.email == email).first()


def _current_user(authorization: str = Header(default=""),
                  db: Session = Depends(get_db)) -> models.User:
    """Resolve 'Authorization: Bearer <token>' to a live user (401 otherwise)."""
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    token = authorization.split(" ", 1)[1].strip()
    session = (db.query(models.UserSession)
               .filter(models.UserSession.token_hash == sha256_hex(token),
                       models.UserSession.expires_at > datetime.utcnow())
               .first())
    if not session:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    user = db.get(models.User, session.user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Account is inactive")
    return user


# ---------- Login / session ----------
@router.post("/login", response_model=schemas.AuthOut)
def login(body: schemas.LoginIn, db: Session = Depends(get_db)):
    """Check credentials -> create a session and return its raw token."""
    user = _find_user(db, body.email)
    # Always run one bcrypt check (dummy hash when the email is unknown)
    # so response time does not reveal which accounts exist
    ok = (verify_password(body.password, user.password_hash)
          if user else dummy_check(body.password))
    if user is None or not user.is_active or not ok:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    raw, token_hash = generate_token()
    db.add(models.UserSession(user_id=user.id, token_hash=token_hash,
                              expires_at=expires_in(SESSION_DAYS * 24 * 60)))
    db.commit()
    return schemas.AuthOut(token=raw, user=schemas.UserOut.model_validate(user))


@router.get("/me", response_model=schemas.UserOut)
def me(user: models.User = Depends(_current_user)):
    """Current user — the web calls this on load to restore the login state."""
    return schemas.UserOut.model_validate(user)


@router.post("/logout", response_model=schemas.MessageOut)
def logout(authorization: str = Header(default=""),
           db: Session = Depends(get_db)):
    """Delete the current session (safe to call with an already-dead token)."""
    if authorization.lower().startswith("bearer "):
        token_hash = sha256_hex(authorization.split(" ", 1)[1].strip())
        (db.query(models.UserSession)
         .filter(models.UserSession.token_hash == token_hash)
         .delete(synchronize_session=False))
        db.commit()
    return schemas.MessageOut(message="Signed out")


# ---------- Password reset: step 1 ----------
@router.post("/forgot-password", response_model=schemas.MessageOut)
def forgot_password(body: schemas.ForgotIn, db: Session = Depends(get_db)):
    """Step 1 — email a fresh 6-digit code (throttled to one per minute)."""
    user = _find_user(db, body.email)
    if user and user.is_active:
        last = (db.query(models.OtpCode)
                .filter(models.OtpCode.user_id == user.id,
                        models.OtpCode.purpose == "password_reset")
                .order_by(models.OtpCode.id.desc()).first())
        throttled = (last is not None
                     and (datetime.utcnow() - last.created_at).total_seconds()
                     < _THROTTLE_SECONDS)
        if not throttled:
            # A new code cancels everything that was still outstanding:
            # unused OTPs AND any reset token issued by a previous verify
            (db.query(models.OtpCode)
             .filter(models.OtpCode.user_id == user.id,
                     models.OtpCode.is_used.is_(False))
             .update({"is_used": True}, synchronize_session=False))
            (db.query(models.OtpCode)
             .filter(models.OtpCode.user_id == user.id,
                     models.OtpCode.reset_token_hash.isnot(None))
             .update({"reset_token_hash": None, "reset_expires_at": None},
                     synchronize_session=False))

            code = generate_otp()
            db.add(models.OtpCode(
                user_id=user.id, code_hash=sha256_hex(code),
                purpose="password_reset", expires_at=expires_in(OTP_TTL_MIN),
                attempts=0, is_used=False,
            ))
            db.commit()
            try:
                send_otp_email(user.email, code)
            except RuntimeError as exc:      # SMTP not configured -> dev fallback
                # Still complete the flow locally: the code shows up in the
                # server log instead of an email (never do this in production)
                print(f"[auth] {exc}")
                print(f"[auth] DEV ONLY — code for {user.email}: {code}")
            except Exception as exc:          # SMTP host/login failure
                print(f"[auth] OTP email failed for {user.email}: {exc}")
                raise HTTPException(
                    status_code=502,
                    detail="Could not send the email — please try again later.")
    return FORGOT_OK


# ---------- Password reset: step 2 ----------
@router.post("/verify-otp")
def verify_otp(body: schemas.VerifyOtpIn, db: Session = Depends(get_db)):
    """Step 2 — check the code; on success consume it and issue a reset token."""
    user = _find_user(db, body.email)
    otp = None
    if user:
        otp = (db.query(models.OtpCode)
               .filter(models.OtpCode.user_id == user.id,
                       models.OtpCode.purpose == "password_reset",
                       models.OtpCode.is_used.is_(False),
                       models.OtpCode.expires_at > datetime.utcnow())
               .order_by(models.OtpCode.id.desc()).first())
    if otp is None:
        raise HTTPException(status_code=400,
                            detail="Invalid or expired code — request a new one")
    if otp.attempts >= OTP_MAX_ATTEMPTS:
        otp.is_used = True                    # lock the code for good
        db.commit()
        raise HTTPException(status_code=400,
                            detail="Too many attempts — request a new code")

    if not check_otp(otp.code_hash, body.code):
        otp.attempts += 1                     # +1 failed attempt (max 5)
        if otp.attempts >= OTP_MAX_ATTEMPTS:
            otp.is_used = True
        db.commit()
        raise HTTPException(status_code=400,
                            detail="Invalid or expired code — request a new one")

    # Success: burn the OTP and hand out a single-use reset token (10 min)
    raw_token, token_hash = generate_token()
    otp.is_used = True
    otp.reset_token_hash = token_hash
    otp.reset_expires_at = expires_in(OTP_TTL_MIN)
    db.commit()
    return {"reset_token": raw_token, "expires_in": OTP_TTL_MIN * 60}


# ---------- Password reset: step 3 ----------
@router.post("/reset-password", response_model=schemas.MessageOut)
def reset_password(body: schemas.ResetPasswordIn, db: Session = Depends(get_db)):
    """Step 3 — set the new password, burn the token, revoke every session."""
    otp = (db.query(models.OtpCode)
           .filter(models.OtpCode.reset_token_hash == sha256_hex(body.reset_token),
                   models.OtpCode.reset_expires_at > datetime.utcnow())
           .first())
    if otp is None:
        raise HTTPException(status_code=400,
                            detail="Reset link invalid or expired — start again")
    user = db.get(models.User, otp.user_id)
    if user is None:
        raise HTTPException(status_code=400,
                            detail="Reset link invalid or expired — start again")

    user.password_hash = hash_password(body.new_password)
    user.updated_at = datetime.utcnow()
    otp.reset_token_hash = None              # single use
    otp.reset_expires_at = None
    (db.query(models.UserSession)            # force re-login everywhere
     .filter(models.UserSession.user_id == user.id)
     .delete(synchronize_session=False))
    db.commit()
    return schemas.MessageOut(message="Password updated — you can sign in now.")
