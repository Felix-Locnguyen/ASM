"""Health-check APIs for the system."""

from fastapi import APIRouter

# Import the MODEL object initialized/loaded upstream (two levels up: ..ml_model).
# Model loading usually lives in its own module (e.g. at app startup) so it is
# not reloaded on every request.
from ..ml_model import MODEL

# Create a sub-router (endpoint group) tagged "health" to group docs in Swagger UI (/docs).
# Later main.py uses `app.include_router(router)` to attach these routes to the app.
router = APIRouter(tags=["health"])


@router.get(
    "/api/health",
    summary="API health check",
    description="Returns API status and whether the Machine Learning model has been loaded.",
)
def health_check():
    """Check the API is running and the model is ready for prediction."""
    # Reaching this line means the FastAPI/uvicorn process is alive -> "status": "ok".
    # `MODEL is not None` is True if the model loaded into memory, False if not yet or on error.
    # Load balancers, Docker healthchecks or monitoring usually call this to know if the service is ready.
    return {"status": "ok", "model_loaded": MODEL is not None}
