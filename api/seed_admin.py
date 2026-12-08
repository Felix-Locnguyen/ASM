"""Seed the first admin account for the auth system (run once).

Run from the project root:  python -m api.seed_admin
Creates admin@local.dev with a random password and prints it ONCE —
save it immediately, then change it via the Forgot-password flow.
"""
import secrets

from .auth_utils import hash_password
from .database import SessionLocal
from .models import User

ADMIN_EMAIL = "admin@local.dev"


def main():
    db = SessionLocal()
    try:
        if db.query(User).filter(User.email == ADMIN_EMAIL).first():
            print(f"[seed_admin] {ADMIN_EMAIL} already exists — nothing to do")
            return
        password = secrets.token_urlsafe(12)   # e.g. "Vx3k-9Qp2Lm7"
        db.add(User(email=ADMIN_EMAIL, password_hash=hash_password(password),
                    full_name="Administrator", role="admin", is_active=True))
        db.commit()
        print("[seed_admin] Created user:")
        print(f"    email:     {ADMIN_EMAIL}")
        print(f"    password:  {password}")
        print("    (shown only once — save it now)")
    finally:
        db.close()


if __name__ == "__main__":
    main()
