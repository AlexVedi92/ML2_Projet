"""Point d'entrée de l'application FastAPI du projet EVE."""

from __future__ import annotations

import logging
import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from db import PostgresInferenceRepository
from training import MLflowTrainingRunner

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

    if training_runner is not None:
        resolved_training_runner = training_runner
    elif resolved_settings.mlflow_tracking_uri and resolved_settings.mlflow_tracking_uri.strip():
        resolved_training_runner = MLflowTrainingRunner(resolved_settings)
    else:
        resolved_training_runner = NullTrainingRunner()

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

    ui_dir = _resolve_ui_dir(resolved_settings)
    if ui_dir is not None:
        _mount_ui_routes(app, ui_dir)

    return app


def _resolve_ui_dir(settings: Settings) -> Path | None:
    """Résout le dossier src/ui/ en local comme dans un conteneur Docker."""
    candidates: list[Path] = []
    if settings.ui_dir and settings.ui_dir.strip():
        candidates.append(Path(settings.ui_dir.strip()))
    candidates.append(Path(__file__).resolve().parent.parent / "ui")
    candidates.append(Path.cwd() / "src" / "ui")

    for candidate in candidates:
        if (candidate / "interface.html").is_file():
            return candidate.resolve()
    return None


def _mount_ui_routes(app: FastAPI, ui_dir: Path) -> None:
    """Expose l'interface web directement depuis FastAPI."""
    html_path = ui_dir / "interface.html"
    css_path = ui_dir / "interface.css"
    logo_path = ui_dir / "logo.svg"
    favicon_ico_path = ui_dir / "favicon.ico"
    apple_touch_icon_path = ui_dir / "apple-touch-icon.png"

    @app.get("/", include_in_schema=False)
    def serve_ui() -> FileResponse:
        return FileResponse(html_path, media_type="text/html")

    if css_path.is_file():

        @app.get("/interface.css", include_in_schema=False)
        def serve_ui_css() -> FileResponse:
            return FileResponse(css_path, media_type="text/css")

    if logo_path.is_file():

        @app.get("/logo.svg", include_in_schema=False)
        def serve_ui_logo() -> FileResponse:
            return FileResponse(logo_path, media_type="image/svg+xml")

    if favicon_ico_path.is_file():

        @app.get("/favicon.ico", include_in_schema=False)
        def serve_ui_favicon() -> FileResponse:
            return FileResponse(favicon_ico_path, media_type="image/x-icon")

    if apple_touch_icon_path.is_file():

        @app.get("/apple-touch-icon.png", include_in_schema=False)
        def serve_ui_apple_touch_icon() -> FileResponse:
            return FileResponse(apple_touch_icon_path, media_type="image/png")


app = create_app()
