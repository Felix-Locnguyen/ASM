"""Khởi tạo (seed) tài khoản admin đầu tiên cho hệ thống xác thực (chỉ cần chạy một lần).

Chạy từ thư mục gốc dự án:  python -m api.seed_admin
Tạo tài khoản admin@local.dev với mật khẩu ngẫu nhiên và in ra MỘT LẦN DUY NHẤT —
hãy lưu lại ngay, sau đó đổi mật khẩu qua luồng Quên mật khẩu (Forgot-password).
"""
import secrets

from .auth_utils import hash_password
from .database import SessionLocal
from .models import User

ADMIN_EMAIL = "admin@local.dev"


def main():
    # Mở một session kết nối tới cơ sở dữ liệu
    db = SessionLocal()
    try:
        # Kiểm tra xem tài khoản admin đã tồn tại chưa để tránh tạo trùng
        if db.query(User).filter(User.email == ADMIN_EMAIL).first():
            print(f"[seed_admin] {ADMIN_EMAIL} already exists — nothing to do")
            return

        # Sinh mật khẩu ngẫu nhiên an toàn bằng secrets (ví dụ: "Vx3k-9Qp2Lm7")
        password = secrets.token_urlsafe(12)
        # Tạo bản ghi User với quyền admin (mật khẩu được băm trước khi lưu)
        db.add(User(email=ADMIN_EMAIL, password_hash=hash_password(password),
                    full_name="Administrator", role="admin", is_active=True))
        db.commit()

        # In thông tin đăng nhập ra terminal một lần duy nhất vì mật khẩu không được lưu dạng thuần
        print("[seed_admin] Created user:")
        print(f"    email:     {ADMIN_EMAIL}")
        print(f"    password:  {password}")
        print("    (shown only once — save it now)")
    finally:
        # Luôn đóng session DB dù chạy thành công hay gặp lỗi
        db.close()


if __name__ == "__main__":
    main()