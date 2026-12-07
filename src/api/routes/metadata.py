"""Routes complémentaires : GET /model/info et GET /inferences."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from ..schemas import (
    ErrorResponse,
    InferenceRecord,
    InferencesListResponse,
    ModelInfoResponse,
)

router = APIRouter(tags=["Metadata"])


@router.get(
    "/model/info",
    response_model=ModelInfoResponse,
    summary="Métadonnées du modèle actif actuellement servi",
    responses={503: {"model": ErrorResponse, "description": "Aucun modèle chargé"}},
)
def get_model_info(request: Request) -> ModelInfoResponse:
    model = request.app.state.model_manager.require_model()
    return ModelInfoResponse(
        name=model.name,
        alias=model.alias,
        version=model.version,
        source=model.source,
        feature_set=model.feature_set,
        expected_columns=list(model.expected_columns),
        decision_threshold=round(model.decision_threshold, 6),
        loaded_at=model.loaded_at,
    )


@router.get(
    "/inferences",
    response_model=InferencesListResponse,
    summary="Historique paginé des dernières inférences persistées",
    responses={503: {"model": ErrorResponse, "description": "Base PostgreSQL indisponible"}},
)
def list_inferences(
    request: Request,
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> InferencesListResponse:
    repository = request.app.state.repository
    rows, total = repository.list_inferences(limit=limit, offset=offset)
    items = [InferenceRecord.model_validate(row) for row in rows]
    return InferencesListResponse(total=total, limit=limit, offset=offset, items=items)
