"""
Tải và khai báo model Machine Learning dùng để dự đoán.

FEATURES phải giữ đúng thứ tự đặc trưng (feature) mà model đã được huấn luyện.
"""

# `joblib`: thư viện ưu tiên để đọc/ghi các đối tượng NumPy/scikit-learn đã lưu (như file `.pkl`).
import joblib

# Đường dẫn file model được định nghĩa tập trung ở tầng config.
from .config import MODEL_PATH

# Tên các cột đầu vào theo đúng thứ tự lúc huấn luyện:
# - `n_lines`: tổng số dòng sản phẩm (line items) trong đơn hàng.
# - `total_qty`: tổng số lượng sản phẩm.
# - `avg_price`: đơn giá trung bình trên các dòng sản phẩm.
# - `max_price`: đơn giá cao nhất trong đơn hàng.
# - `n_unique_items`: số lượng mặt hàng khác nhau.
# - `day_of_week`: ngày trong tuần khi đặt hàng.
# - `country`: quốc gia của đơn hàng.
# Đổi tên hoặc đổi thứ tự ở đây khiến nó không còn khớp với pipeline/model lúc train
# có thể làm lệch kết quả hoặc gây lỗi khi gọi `.predict_proba(...)`.
FEATURES = [
    "n_lines", "total_qty", "avg_price", "max_price",
    "n_unique_items", "day_of_week", "country",
]

# Chỉ tải model nếu file tồn tại trên đĩa để tránh làm sập tiến trình ngay lúc import khi thiếu `.pkl`;
# nếu không có file thì `MODEL` là `None` để tầng API (ví dụ `/api/health` hoặc `/api/predict`) xử lý và báo lỗi phù hợp.
MODEL = joblib.load(MODEL_PATH) if MODEL_PATH.is_file() else None