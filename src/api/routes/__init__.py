"""Routeurs FastAPI de l'API EVE."""

from .health import router as health_router
from .metadata import router as metadata_router
from .predict import router as predict_router
from .train import router as train_router

__all__ = ["health_router", "metadata_router", "predict_router", "train_router"]
