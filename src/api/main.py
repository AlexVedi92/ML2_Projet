"""Point d'entrée de l'application FastAPI du projet EVE."""

from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from db import PostgresInferenceRepository

from .config import Settings, get_settings
from .exceptions import register_exception_handlers
from .logging_config import configure_logging
from .model_manager import ModelManager
from .ports import (
    InferenceRepository,
    NullInferenceRepository,
    NullTrainingRunner,
    TrainingPipelineRunner,
)
from .routes import health_router, metadata_router, predict_router, train_router

logger = logging.getLogger("eve.api.main")


def create_app(
    *,
    settings: Settings | None = None,
    model_manager: ModelManager | None = None,
    repository: InferenceRepository | None = None,
    training_runner: TrainingPipelineRunner | None = None,
) -> FastAPI:
    """Fabrique l'application FastAPI avec injection de dépendances propre."""
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)

    resolved_model_manager = model_manager or ModelManager(resolved_settings)
    if repository is not None:
        resolved_repository = repository
    elif resolved_settings.database_url and resolved_settings.database_url.strip():
        resolved_repository = PostgresInferenceRepository(
            resolved_settings.database_url
        )
    else:
        resolved_repository = NullInferenceRepository()

    resolved_training_runner = training_runner or NullTrainingRunner()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        logger.info("Démarrage de l'API EVE (host=%s, port=%d)", resolved_settings.api_host, resolved_settings.api_port)
        try:
            application.state.repository.init_schema()
        except Exception as exc:
            logger.warning("Initialisation du schéma DB impossible au démarrage : %s", exc)

        if application.state.model_manager.current is None:
            application.state.model_manager.load_active_model()

        yield
        logger.info("Arrêt de l'API EVE.")

    app = FastAPI(
        title="EVE — Exoplanet Vitality Evaluator API",
        description=(
            "API FastAPI de prédiction d'habitabilité d'exoplanètes et d'orchestration "
            "du cycle d'entraînement MLflow."
        ),
        version="0.1.0",
        lifespan=lifespan,
    )

    app.state.settings = resolved_settings
    app.state.model_manager = resolved_model_manager
    app.state.repository = resolved_repository
    app.state.training_runner = resolved_training_runner
    app.state.training_lock = threading.Lock()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    app.include_router(health_router)
    app.include_router(predict_router)
    app.include_router(train_router)
    app.include_router(metadata_router)

    return app


app = create_app()
