"""Create or reset the default admin account with a password entered securely.

Run from the project root: python -m api.seed_admin
"""
from getpass import getpass

from .auth_utils import hash_password
from .database import SessionLocal
from .models import User, UserSession

ADMIN_EMAIL = "admin@local.dev"


def _prompt_password() -> str:
    while True:
        password = getpass("New admin password (8-128 characters): ")
        if not 8 <= len(password) <= 128:
            print("Password must be between 8 and 128 characters.")
            continue

        confirmation = getpass("Confirm admin password: ")
        if password != confirmation:
            print("Passwords do not match. Try again.")
            continue
        return password


def main() -> None:
    password_hash = hash_password(_prompt_password())
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == ADMIN_EMAIL).first()
        if user is None:
            user = User(email=ADMIN_EMAIL)
            db.add(user)
            action = "Created"
        else:
            action = "Updated"

        user.password_hash = password_hash
        user.full_name = "Administrator"
        user.role = "admin"
        user.is_active = True

        if user.id is not None:
            (db.query(UserSession)
             .filter(UserSession.user_id == user.id)
             .delete(synchronize_session=False))

        db.commit()
        print(f"[seed_admin] {action} admin account: {ADMIN_EMAIL}")
        print("[seed_admin] Existing sessions have been revoked.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
