"""GET /api/evaluation — dataset analysis + model metrics (ml/evaluation.json)."""
import json

from fastapi import APIRouter, HTTPException

from ..config import ROOT_DIR

router = APIRouter(tags=["evaluation"])

# Written by `python ml/evaluate.py` (step 5 of the ML pipeline)
EVAL_PATH = ROOT_DIR / "ml" / "evaluation.json"


@router.get("/evaluation")
def evaluation():
    """Chart data for the Analysis page; regenerate with `python ml/evaluate.py`."""
    if not EVAL_PATH.is_file():
        raise HTTPException(
            status_code=404,
            detail="evaluation.json not found — run: python ml/evaluate.py",
        )
    return json.loads(EVAL_PATH.read_text(encoding="utf-8"))
