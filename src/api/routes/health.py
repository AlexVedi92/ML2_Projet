"""Route GET /health — diagnostic de l'API et de ses dépendances."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ..schemas import HealthModelInfo, HealthResponse, HealthServices, utc_now

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="État de santé de l'API et des dépendances",
    responses={
        200: {"description": "API opérationnelle (healthy ou degraded si modèle non encore promu)"},
        503: {"description": "Dépendance critique (PostgreSQL ou MLflow) indisponible"},
    },
)
def get_health(request: Request) -> JSONResponse:
    """Vérifie la disponibilité de l'API, de PostgreSQL, de MLflow et du modèle actif."""
    settings = request.app.state.settings
    model_manager = request.app.state.model_manager
    repository = request.app.state.repository

    db_status = repository.health_status()
    mlflow_status = model_manager.mlflow_health_status()
    loaded_model = model_manager.current

    if db_status == "unavailable" or mlflow_status == "unavailable":
        overall_status = "unhealthy"
        http_status = 503
    elif loaded_model is None or db_status == "not_configured" or mlflow_status == "not_configured":
        overall_status = "degraded"
        http_status = 200
    else:
        overall_status = "healthy"
        http_status = 200

    payload = HealthResponse(
        status=overall_status,
        timestamp=utc_now(),
        services=HealthServices(
            api="ok",
            database=db_status,
            mlflow=mlflow_status,
        ),
        model=HealthModelInfo(
            loaded=loaded_model is not None,
            name=loaded_model.name if loaded_model else settings.mlflow_model_name,
            alias=loaded_model.alias if loaded_model else settings.mlflow_model_alias,
            version=loaded_model.version if loaded_model else None,
            source=loaded_model.source if loaded_model else None,
        ),
    )
    return JSONResponse(status_code=http_status, content=payload.model_dump(mode="json"))
