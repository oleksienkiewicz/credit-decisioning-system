"""
Inference service: loads the model artifact and returns PD and the top SHAP reasons for an application.

Run from the repo root: uvicorn model_service.main:app --reload
"""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException

from model_service.explain import top_reasons
from model_service.schemas import HealthResponse, ScoreRequest, ScoreResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_PATH = REPO_ROOT / "artifacts" / "credit_model_v2.joblib"
MODEL_PATH = Path(os.environ.get("MODEL_PATH", DEFAULT_MODEL_PATH))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the artifact at startup; start in degraded mode if it is missing."""
    try:
        app.state.artifact = joblib.load(MODEL_PATH)
        logger.info("Loaded model %s from %s", app.state.artifact["model_version"], MODEL_PATH)
    except FileNotFoundError:
        app.state.artifact = None
        logger.error("Model artifact not found at %s, starting in degraded mode", MODEL_PATH)
    yield


app = FastAPI(title="Credit scoring service", lifespan=lifespan)


@app.get("/health", response_model=HealthResponse)
def health():
    """Return service status and the loaded model version."""
    artifact = app.state.artifact
    if artifact is None:
        return HealthResponse(status="degraded", model_loaded=False)
    return HealthResponse(
        status="ok",
        model_loaded=True,
        model_version=artifact["model_version"],
    )


@app.post("/score", response_model=ScoreResponse)
def score(request: ScoreRequest):
    """Return the probability of default and the top SHAP reasons for one application."""
    artifact = app.state.artifact
    if artifact is None:
        raise HTTPException(status_code=503, detail="Model is not loaded. Please try again later.")

    df = pd.DataFrame([request.model_dump()])
    pd_value = float(artifact["pipeline"].predict_proba(df)[:, 1][0])
    reasons = top_reasons(artifact["pipeline"], df)

    return ScoreResponse(
        probability_of_default=pd_value, reasons=reasons, model_version=artifact["model_version"]
    )
