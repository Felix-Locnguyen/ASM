"""Invoice Value Classification API — FastAPI (port 8000).

This file only assembles the app; the details live in:
    api/config.py       -> project root, DATABASE_URL, MODEL_PATH
    api/database.py     -> engine/session + get_db
    api/models.py       -> tables (Invoice, Prediction)
    api/schemas.py      -> JSON shapes in/out
    api/ml_model.py     -> load model.pkl + FEATURES order
    api/routers/        -> the endpoints (health, predictions, invoices, stats, evaluation, auth)

Run: uvicorn api.main:app --reload
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from api.database import Base, engine
from api.routers import auth, evaluation, health, invoices, predictions, stats
from api.config import ROOT_DIR

Base.metadata.create_all(bind=engine)  # create predictions table if missing

app = FastAPI(title="Invoice Value Classification API")

# CORS config so browsers on the origins below may call the API
app.add_middleware(
    CORSMiddleware,
    # Only these local origins are allowed (localhost and 127.0.0.1 are different origins)
    allow_origins=[
        "http://localhost:5500",
        "http://localhost:5501",
        "http://127.0.0.1:5500",
        "http://127.0.0.1:5501",
    ],
    allow_credentials=True,  # allow cross-origin cookies/credentials
    allow_methods=["*"], # allow every HTTP method
    allow_headers=["*"], # allow every request header (tighten for production)
)

app.include_router(health.router)
app.include_router(predictions.router)
app.include_router(invoices.router, prefix="/api")
app.include_router(stats.router, prefix="/api")
app.include_router(evaluation.router, prefix="/api")
app.include_router(auth.router, prefix="/api")

app.mount("/", StaticFiles(directory=ROOT_DIR / "web", html=True), name="web")
