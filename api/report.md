# Báo cáo: Cấu trúc và vai trò các file trong `api/`

## 1. Tổng quan

Thư mục `api/` chứa backend của ứng dụng phân loại giá trị hóa đơn, được xây dựng
bằng FastAPI. Backend nhận request từ giao diện web, kiểm tra dữ liệu, truy vấn cơ
sở dữ liệu, gọi model Machine Learning và trả kết quả dưới dạng JSON.

## 2. File khởi chạy và cấu hình

| File | Vai trò |
|---|---|
| [`api/main.py`](./api/main.py) | Tạo ứng dụng FastAPI; cấu hình CORS; đăng ký các router; tạo những bảng ORM chưa tồn tại; phục vụ giao diện tĩnh trong `web/`. |
| [`api/index.py`](./api/index.py) | Entry point cho Vercel, xuất biến `app` từ `api.main` để nền tảng nạp ứng dụng. |
| [`api/config.py`](./api/config.py) | Xác định đường dẫn thư mục gốc và file model, đồng thời lấy `DATABASE_URL` từ module dùng chung trong `ml/`. |
| [`api/database.py`](./api/database.py) | Tạo SQLAlchemy engine, session factory và hàm `get_db()` để cung cấp rồi đóng session theo request. |
| [`api/__init__.py`](./api/__init__.py) | Đánh dấu `api/` là Python package, cho phép import các module bên trong. |

## 3. Mô hình dữ liệu và kiểm tra dữ liệu

| File | Vai trò |
|---|---|
| [`api/models.py`](./api/models.py) | Khai báo các bảng SQLAlchemy: hóa đơn (`Invoice`), lịch sử dự đoán (`Prediction`), tài khoản (`User`), mã OTP (`OtpCode`) và phiên đăng nhập (`UserSession`). |
| [`api/schemas.py`](./api/schemas.py) | Định nghĩa cấu trúc request/response bằng Pydantic; kiểm tra dữ liệu đầu vào và định dạng dữ liệu trả về. |

## 4. Model Machine Learning và tiện ích

| File | Vai trò |
|---|---|
| [`api/ml_model.py`](./api/ml_model.py) | Nạp `ml/model.pkl` bằng Joblib và khai báo thứ tự các đặc trưng đầu vào. Thứ tự này cần khớp với lúc huấn luyện model. |
| [`api/auth_utils.py`](./api/auth_utils.py) | Cung cấp các hàm băm và xác minh mật khẩu bằng bcrypt, tạo/kiểm tra token phiên, mã OTP, SHA-256 và thời hạn hết hạn. |
| [`api/email_utils.py`](./api/email_utils.py) | Gửi email mã OTP qua Gmail SMTP bằng các biến môi trường `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER` và `SMTP_PASSWORD`. |
| [`api/seed_admin.py`](./api/seed_admin.py) | Script tạo tài khoản admin đầu tiên trong database. Mật khẩu ngẫu nhiên được in một lần khi tạo thành công. |

## 5. Các router và endpoint

Các router nằm trong `api/routers/`. Mỗi router phụ trách một nhóm endpoint:

| File | Chức năng chính |
|---|---|
| [`api/routers/predictions.py`](./api/routers/predictions.py) | `POST /api/predict` tạo đặc trưng từ đơn hàng, gọi model để dự đoán `High`, `Medium` hoặc `Low`, rồi lưu kết quả. `GET /api/predictions` trả lịch sử dự đoán. |
| [`api/routers/invoices.py`](./api/routers/invoices.py) | `GET /api/invoices` trả danh sách hóa đơn có phân trang và bộ lọc. `GET /api/invoices/{invoice_no}` trả chi tiết hóa đơn cùng các dòng hàng. |
| [`api/routers/stats.py`](./api/routers/stats.py) | `GET /api/stats` tổng hợp số hóa đơn, doanh thu, phân bố nhãn, thống kê theo quốc gia/tháng và ngưỡng phân loại. |
| [`api/routers/evaluation.py`](./api/routers/evaluation.py) | `GET /api/evaluation` đọc dữ liệu phân tích và đánh giá từ `ml/evaluation.json`. |
| [`api/routers/health.py`](./api/routers/health.py) | `GET /api/health` kiểm tra API hoạt động và cho biết model đã được nạp hay chưa. |
| [`api/routers/auth.py`](./api/routers/auth.py) | Xử lý đăng nhập, thông tin người dùng hiện tại, đăng xuất và quy trình quên mật khẩu qua OTP. Các endpoint gồm `/api/auth/login`, `/me`, `/logout`, `/forgot-password`, `/verify-otp` và `/reset-password`. |
| [`api/routers/__init__.py`](./api/routers/__init__.py) | Đánh dấu thư mục `routers/` là Python package. |

## 6. Luồng xử lý request

1. Request được tiếp nhận bởi FastAPI app trong `api/main.py`.
2. Router tương ứng xử lý request và dùng schema trong `api/schemas.py` để kiểm tra dữ liệu.
3. Nếu cần truy cập database, router lấy session từ `api/database.py`.
4. Nếu cần dự đoán, router sử dụng model được nạp trong `api/ml_model.py`.
5. FastAPI trả kết quả JSON cho giao diện hoặc client.

## 7. Lưu ý triển khai

- Vercel khởi chạy ứng dụng qua `api/index.py`, sau đó import app từ `api/main.py`.
- `DATABASE_URL` phải được cấu hình trong **Vercel Project → Settings → Environment
  Variables**. Không lưu giá trị bí mật trong file được commit lên Git.
- Database cần có dữ liệu hóa đơn và các bảng `raw_orders`, `label_thresholds` cho
  những endpoint cần truy vấn chúng. `Base.metadata.create_all()` chỉ tạo các bảng
  ORM đã khai báo; nó không nạp dữ liệu hóa đơn.
- Giao diện được phục vụ cùng domain với API nên frontend gọi API bằng các URL tương
  đối, ví dụ `/api/stats` và `/api/predict`.
