"""Cấu hình chung cho API: thư mục gốc dự án, chuỗi kết nối DB và đường dẫn file model."""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]

# Thêm thư mục gốc dự án vào sys.path để có thể import package `ml` khi chạy file trực tiếp
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Tái sử dụng hàm tạo DB URL của tầng `ml` để giữ đồng bộ giữa API và quá trình huấn luyện (training)
from ml.common import database_url

# Chuỗi kết nối cơ sở dữ liệu (Database connection string) dùng cho API
DATABASE_URL = database_url()

# Đường dẫn tới file model đã huấn luyện
MODEL_PATH = ROOT_DIR / "ml" / "model.pkl"