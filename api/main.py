"""API phân loại giá trị hóa đơn (Invoice Value Classification API) — FastAPI (cổng 8000).

File này chỉ lắp ráp ứng dụng; chi tiết nằm ở:
    api/config.py       -> thư mục gốc dự án, DATABASE_URL, MODEL_PATH
    api/database.py     -> engine/session + get_db
    api/models.py       -> các bảng DB (Invoice, Prediction)
    api/schemas.py      -> cấu trúc JSON đầu vào/đầu ra
    api/ml_model.py     -> tải model.pkl + thứ tự FEATURES
    api/routers/        -> các endpoint (health, predictions, invoices, stats, evaluation, auth)

Chạy: uvicorn api.main:app --reload
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from api.database import Base, engine
from api.routers import auth, evaluation, health, invoices, predictions, stats
from api.config import ROOT_DIR

Base.metadata.create_all(bind=engine)  # tự tạo các bảng trong DB nếu chưa tồn tại

app = FastAPI(title="Invoice Value Classification API")

# Cấu hình CORS để trình duyệt từ các origin bên dưới được phép gọi API
app.add_middleware(
    CORSMiddleware,
    # Chỉ cho phép các origin local này (localhost và 127.0.0.1 được tính là hai origin khác nhau)
    allow_origins=[
        "http://localhost:5500",
        "http://localhost:5501",
        "http://127.0.0.1:5500",
        "http://127.0.0.1:5501",
    ],
    allow_credentials=True,  # cho phép gửi cookie / thông tin xác thực xuyên origin
    allow_methods=["*"], # cho phép mọi phương thức HTTP (GET, POST, PUT, DELETE...)
    allow_headers=["*"], # cho phép mọi header trong request (nên siết chặt lại khi lên production)
)

# Đăng ký các router (một số nhóm có prefix /api để tách biệt với route gốc / static)
app.include_router(health.router)
app.include_router(predictions.router)
app.include_router(invoices.router, prefix="/api")
app.include_router(stats.router, prefix="/api")
app.include_router(evaluation.router, prefix="/api")
app.include_router(auth.router, prefix="/api")

# Mount thư mục giao diện tĩnh (`web/`) ở đường dẫn gốc `/` (đặt cuối để không đè route API)
app.mount("/", StaticFiles(directory=ROOT_DIR / "web", html=True), name="web")