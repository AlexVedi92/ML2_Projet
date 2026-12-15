"""Route POST /train — déclenchement du cycle cleaning -> training -> validation."""

from __future__ import annotations

import hmac
import logging
import time
from pathlib import Path

from fastapi import APIRouter, Body, Header, Query, Request

from ..exceptions import APIError
from ..schemas import (
    ErrorResponse,
    TrainingHistoryResponse,
    TrainRequest,
    TrainResponse,
    utc_now,
)

logger = logging.getLogger("eve.api.train")
router = APIRouter(tags=["Training"])

ALLOWED_DATASET_EXTENSIONS = {".csv", ".parquet"}


def _verify_api_key(expected_key: str | None, provided_key: str | None) -> None:
    if not expected_key:
        return
    if not provided_key:
        raise APIError(
            status_code=401,
            error_code="UNAUTHORIZED",
            message="En-tête 'X-API-Key' requis pour déclencher un entraînement.",
        )
    if not hmac.compare_digest(provided_key, expected_key):
        raise APIError(
            status_code=403,
            error_code="FORBIDDEN",
            message="Clé 'X-API-Key' invalide.",
        )


def _resolve_safe_dataset_path(data_root: Path, relative_path: str) -> Path:
    """Empêche tout path traversal et vérifie que le fichier existe dans TRAINING_DATA_DIR."""
    cleaned = relative_path.strip()
    if not cleaned:
        raise APIError(
            status_code=400,
            error_code="INVALID_DATASET_PATH",
            message="Le chemin du jeu de données ne peut pas être vide.",
        )

    candidate_input = Path(cleaned)
    if candidate_input.is_absolute() or ".." in candidate_input.parts:
        raise APIError(
            status_code=400,
            error_code="INVALID_DATASET_PATH",
            message="Chemin de données non autorisé : utilisez un chemin relatif dans TRAINING_DATA_DIR.",
        )

    resolved_root = data_root.resolve()
    resolved_target = (resolved_root / candidate_input).resolve()
    try:
        resolved_target.relative_to(resolved_root)
    except ValueError as exc:
        raise APIError(
            status_code=400,
            error_code="INVALID_DATASET_PATH",
            message="Le chemin demandé sort du répertoire autorisé TRAINING_DATA_DIR.",
        ) from exc

    if resolved_target.suffix.lower() not in ALLOWED_DATASET_EXTENSIONS:
        raise APIError(
            status_code=400,
            error_code="INVALID_DATASET_PATH",
            message="Extension de jeu de données non supportée (.csv ou .parquet attendu).",
        )

    if not resolved_target.is_file():
        raise APIError(
            status_code=400,
            error_code="INVALID_DATASET_PATH",
            message=f"Jeu de données introuvable : '{cleaned}'.",
        )

    return resolved_target


@router.post(
    "/train",
    response_model=TrainResponse,
    summary="Déclencher un cycle complet cleaning -> training -> validation",
    responses={
        400: {"model": ErrorResponse, "description": "Chemin de données invalide"},
        401: {"model": ErrorResponse, "description": "X-API-Key absente"},
        403: {"model": ErrorResponse, "description": "X-API-Key invalide"},
        409: {"model": ErrorResponse, "description": "Entraînement déjà en cours"},
        422: {"model": ErrorResponse, "description": "Paramètres invalides"},
        503: {"model": ErrorResponse, "description": "Pipeline d'entraînement ou MLflow indisponible"},
    },
)
def trigger_training(
    request: Request,
    payload: TrainRequest | None = Body(default=None),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> TrainResponse:
    """Lance le pipeline d'entraînement, logue dans MLflow et promeut si le seuil est atteint
    et si le modèle est au moins aussi bon que le @champion actuel."""
    settings = request.app.state.settings
    model_manager = request.app.state.model_manager
    training_runner = request.app.state.training_runner
    training_lock = request.app.state.training_lock

    _verify_api_key(settings.train_api_key, x_api_key)

    req = payload or TrainRequest()
    dataset_rel = req.dataset_path or settings.training_default_dataset
    model_id = req.model_id or settings.training_default_model_id
    metric_name = settings.training_metric_name
    threshold = (
        req.metric_threshold
        if req.metric_threshold is not None
        else settings.training_metric_threshold
    )

    dataset_path = _resolve_safe_dataset_path(settings.training_data_root, dataset_rel)

    if not training_lock.acquire(blocking=False):
        raise APIError(
            status_code=409,
            error_code="TRAINING_IN_PROGRESS",
            message="Un entraînement est déjà en cours d'exécution. Réessayez une fois terminé.",
        )

    started_at = time.perf_counter()
    try:
        logger.info(
            "Démarrage POST /train : dataset=%s model_id=%s metric=%s threshold=%.4f",
            dataset_path,
            model_id,
            metric_name,
            threshold,
        )
        result = training_runner.run(
            dataset_path=dataset_path,
            model_id=model_id,
            metric_name=metric_name,
            metric_threshold=threshold,
        )

        promoted = bool(result["promoted"])
        if promoted:
            model_manager.reload()

        active_model = model_manager.current
        raw_metrics = dict(result.get("metrics") or {})
        if "rappel" in raw_metrics and "recall" not in raw_metrics:
            raw_metrics["recall"] = raw_metrics.pop("rappel")

        duration_s = round(float(result.get("duration_s", time.perf_counter() - started_at)), 2)
        metric_value = float(result["metric_value"])
        registered_version = (
            str(result["registered_version"]) if result.get("registered_version") is not None else None
        )
        active_version = (
            str(result["active_model_version"])
            if result.get("active_model_version") is not None
            else (active_model.version if active_model else None)
        )

        rejection_reason = result.get("rejection_reason")
        champion_version = (
            str(result["champion_version"]) if result.get("champion_version") is not None else None
        )
        champion_metric_value = (
            float(result["champion_metric_value"])
            if result.get("champion_metric_value") is not None
            else None
        )

        if promoted:
            champion_note = (
                f", >= champion v{champion_version} ({champion_metric_value:.4f})"
                if champion_metric_value is not None
                else ""
            )
            default_msg = (
                f"Modèle '{model_id}' validé ({metric_name}={metric_value:.4f} >= "
                f"seuil {threshold:.4f}{champion_note}) et promu vers l'alias "
                f"'{settings.mlflow_model_alias}' (version {registered_version})."
            )
        elif rejection_reason == "below_champion" and champion_metric_value is not None:
            default_msg = (
                f"Modèle '{model_id}' non promu : {metric_name}={metric_value:.4f} passe le seuil "
                f"({threshold:.4f}) mais est moins bon que le champion actuel "
                f"v{champion_version} ({metric_name}={champion_metric_value:.4f}). "
                f"Le modèle actif (version {active_version or 'aucun'}) reste inchangé."
            )
        else:
            default_msg = (
                f"Modèle '{model_id}' non promu ({metric_name}={metric_value:.4f} sous le "
                f"seuil {threshold:.4f}). "
                f"Le modèle actif (version {active_version or 'aucun'}) reste inchangé."
            )

        response = TrainResponse(
            status="promoted" if promoted else "rejected",
            promoted=promoted,
            run_id=str(result["run_id"]),
            model_id=str(result.get("model_id", model_id)),
            feature_set=str(result.get("feature_set", "app")),
            metric_name=str(result.get("metric_name", metric_name)),
            metric_value=metric_value,
            threshold=threshold,
            decision_threshold=(
                float(result["decision_threshold"])
                if result.get("decision_threshold") is not None
                else None
            ),
            metrics={k: float(v) for k, v in raw_metrics.items()},
            model_name=str(result.get("model_name", settings.mlflow_model_name)),
            registered_version=registered_version,
            active_model_version=active_version,
            model_alias=str(result.get("model_alias", settings.mlflow_model_alias)),
            rejection_reason=rejection_reason,
            champion_version=champion_version,
            champion_metric_value=champion_metric_value,
            champion_comparison=result.get("champion_comparison"),
            duration_s=duration_s,
            timestamp=utc_now(),
            message=str(result.get("message") or default_msg),
        )
        logger.info("Fin POST /train : %s (%.2fs)", response.message, duration_s)
        return response
    finally:
        training_lock.release()


@router.get(
    "/train/history",
    response_model=TrainingHistoryResponse,
    summary="Historique MLflow des entraînements de tous les modèles",
    responses={
        503: {"model": ErrorResponse, "description": "Serveur MLflow indisponible ou non configuré"},
    },
)
def list_training_runs(
    request: Request,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    model_id: str | None = Query(default=None, description="Filtrer par variante (ex. rf, hist, dummy)"),
    family: str | None = Query(default=None, description="Filtrer par famille (ex. arbres, lineaires, neurones)"),
    source: str | None = Query(default=None, description="Filtrer par origine (api_train, notebook_08, mlflow)"),
    experiment_name: str | None = Query(default=None, description="Filtrer par nom d'expérience MLflow"),
    promoted_only: bool = Query(default=False, description="Ne conserver que les runs promus"),
) -> TrainingHistoryResponse:
    """Retourne l'historique normalisé des runs MLflow et la synthèse comparée par modèle."""
    training_runner = request.app.state.training_runner
    active_model = request.app.state.model_manager.current

    if not hasattr(training_runner, "list_runs"):
        raise APIError(
            status_code=503,
            error_code="DEPENDENCY_UNAVAILABLE",
            message="Le moteur d'entraînement actif ne supporte pas la lecture de l'historique MLflow.",
        )

    try:
        payload = training_runner.list_runs(
            limit=limit,
            offset=offset,
            model_id=model_id,
            family=family,
            source=source,
            experiment_name=experiment_name,
            promoted_only=promoted_only,
            active_model_version=active_model.version if active_model else None,
            active_model_source=active_model.source if active_model else None,
            active_model_alias=active_model.alias if active_model else None,
        )
    except APIError:
        raise
    except Exception as exc:
        logger.exception("Erreur lors de la lecture de l'historique MLflow : %s", exc)
        raise APIError(
            status_code=503,
            error_code="DEPENDENCY_UNAVAILABLE",
            message="Le serveur MLflow est temporairement indisponible.",
        ) from exc

    return TrainingHistoryResponse.model_validate(payload)
