"""Routes POST /predict et POST /predict/file — inférence unitaire et par lot."""

from __future__ import annotations

import io
import logging
import time
import uuid
from typing import Any

import pandas as pd
from fastapi import APIRouter, File, Request, UploadFile
from pydantic import ValidationError

from ..exceptions import APIError
from ..schemas import (
    BatchPredictItem,
    BatchPredictResponse,
    ErrorResponse,
    PredictRequest,
    PredictResponse,
    utc_now,
)

logger = logging.getLogger("eve.api.predict")
router = APIRouter(tags=["Inference"])

HABITABLE_LABELS: dict[int, str] = {
    0: "Non habitable",
    1: "Potentiellement habitable",
}

# Correspondance colonnes HWC brutes -> colonnes normalisées EVE (cf. src/ui/interface.html)
LEGACY_COLUMN_MAP: dict[str, str] = {
    "p_name": "planete_nom",
    "s_name": "etoile_nom",
    "p_radius": "planete_rayon_terre",
    "p_mass": "planete_masse_terre",
    "p_semi_major_axis": "planete_demi_grand_axe_ua",
    "p_eccentricity": "planete_excentricite",
    "p_flux": "planete_flux_recu_terre",
    "s_mass": "etoile_masse_soleil",
    "s_radius": "etoile_rayon_soleil",
    "s_temperature": "etoile_temperature_k",
    "s_luminosity": "etoile_luminosite_soleil",
    "s_metallicity": "etoile_metallicite_dex",
    "s_age": "etoile_age_gyr",
    "s_type_temp": "etoile_type_spectral",
    "p_mass_origin": "masse_origine",
    "p_mass_limit": "masse_est_une_borne",
    "p_eccentricity_limit": "excentricite_est_une_borne",
    "s_age_limit": "age_est_une_borne",
}

MASS_ORIGIN_MAP: dict[str, str] = {
    "Mass": "mesuree",
    "M-R relationship": "estimee_depuis_rayon",
    "Msini": "minimale_msini",
    "Msin(i)/sin(i)": "msini_corrigee_inclinaison",
}


def _safe_persist(repository: Any, record: dict[str, Any]) -> None:
    """Persiste une trace d'inférence sans faire planter la réponse en cas d'erreur secondaire."""
    try:
        repository.save_inference(record)
    except Exception as exc:
        logger.error("Échec de persistance de l'inférence %s : %s", record.get("id"), exc)


def _normalize_uploaded_row(raw_row: dict[str, Any]) -> dict[str, Any]:
    """Normalise les noms de colonnes (EVE ou HWC) et les valeurs NaN d'une ligne importée."""
    normalized: dict[str, Any] = {}
    for raw_key, raw_val in raw_row.items():
        key_clean = str(raw_key).strip()
        key_lower = key_clean.lower()
        target_key = LEGACY_COLUMN_MAP.get(key_lower, key_clean)

        val = None if pd.isna(raw_val) else raw_val
        if isinstance(val, str):
            val = val.strip()
            if val == "":
                val = None

        if target_key == "masse_origine" and isinstance(val, str):
            val = MASS_ORIGIN_MAP.get(val, val)
        if target_key in {"masse_est_une_borne", "excentricite_est_une_borne", "age_est_une_borne"}:
            if val is not None:
                try:
                    val = abs(int(float(val)))
                except (ValueError, TypeError):
                    pass

        # Ne pas écraser une colonne EVE déjà renseignée par une colonne legacy
        if target_key not in normalized or normalized[target_key] is None:
            normalized[target_key] = val
    return normalized


def _parse_uploaded_dataframe(content: bytes, extension: str) -> pd.DataFrame:
    buffer = io.BytesIO(content)
    try:
        if extension == "csv":
            return pd.read_csv(buffer)
        if extension == "xlsx":
            return pd.read_excel(buffer)
        if extension == "parquet":
            return pd.read_parquet(buffer)
    except Exception as exc:
        raise APIError(
            status_code=400,
            error_code="INVALID_FILE_CONTENT",
            message=f"Impossible de lire le fichier .{extension} : {exc}",
        ) from exc
    raise APIError(
        status_code=400,
        error_code="INVALID_FILE_FORMAT",
        message="Format non supporté. Utilisez un fichier .csv, .xlsx ou .parquet.",
    )


@router.post(
    "/predict",
    response_model=PredictResponse,
    summary="Prédire l'habitabilité d'une exoplanète",
    responses={
        422: {"model": ErrorResponse, "description": "Erreur de validation Pydantic"},
        500: {"model": ErrorResponse, "description": "Erreur interne lors de l'inférence"},
        503: {"model": ErrorResponse, "description": "Modèle actif indisponible"},
    },
)
def predict_one(payload: PredictRequest, request: Request) -> PredictResponse:
    """Exécute l'inférence sur une exoplanète et enregistre le résultat en base."""
    model_manager = request.app.state.model_manager
    repository = request.app.state.repository

    model = model_manager.require_model()
    inference_id = str(uuid.uuid4())
    started_at = time.perf_counter()
    timestamp = utc_now()
    input_storage = payload.to_storage_dict()

    try:
        features = payload.to_feature_dict(model.expected_columns)
        predictions, probabilities, used_model = model_manager.predict_batch([features])
        pred_class = int(predictions[0])
        probability = round(float(probabilities[0]), 6)
        latency_ms = round((time.perf_counter() - started_at) * 1000.0, 2)
    except APIError:
        raise
    except Exception as exc:
        latency_ms = round((time.perf_counter() - started_at) * 1000.0, 2)
        logger.exception("Erreur lors de l'inférence %s : %s", inference_id, exc)
        _safe_persist(
            repository,
            {
                "id": inference_id,
                "created_at": timestamp,
                "input_data": input_storage,
                "prediction": None,
                "probability": None,
                "model_version": model.version,
                "model_alias": model.alias,
                "status": "error",
                "latency_ms": latency_ms,
                "error_message": str(exc),
            },
        )
        raise APIError(
            status_code=500,
            error_code="INTERNAL_ERROR",
            message="Erreur interne lors de l'exécution de l'inférence.",
        ) from exc

    _safe_persist(
        repository,
        {
            "id": inference_id,
            "created_at": timestamp,
            "input_data": input_storage,
            "prediction": pred_class,
            "probability": probability,
            "model_version": used_model.version,
            "model_alias": used_model.alias,
            "status": "success",
            "latency_ms": latency_ms,
            "error_message": None,
        },
    )

    logger.info(
        "Inférence %s effectuée : planete=%s prediction=%d prob=%.4f version=%s (%.2f ms)",
        inference_id,
        payload.planete_nom or "-",
        pred_class,
        probability,
        used_model.version,
        latency_ms,
    )

    return PredictResponse(
        inference_id=inference_id,
        planete_nom=payload.planete_nom,
        prediction=1 if pred_class == 1 else 0,
        prediction_label=HABITABLE_LABELS.get(pred_class, str(pred_class)),
        probability=probability,
        decision_threshold=round(used_model.decision_threshold, 6),
        model_name=used_model.name,
        model_version=used_model.version,
        model_alias=used_model.alias,
        timestamp=timestamp,
        latency_ms=latency_ms,
    )


@router.post(
    "/predict/file",
    response_model=BatchPredictResponse,
    summary="Inférence par lot sur un fichier CSV, XLSX ou Parquet",
    responses={
        400: {"model": ErrorResponse, "description": "Format ou contenu de fichier invalide"},
        413: {"model": ErrorResponse, "description": "Fichier trop volumineux ou trop de lignes"},
        503: {"model": ErrorResponse, "description": "Modèle actif indisponible"},
    },
)
async def predict_file(request: Request, file: UploadFile = File(...)) -> BatchPredictResponse:
    """Valide et prédit un lot d'exoplanètes depuis un fichier .csv, .xlsx ou .parquet."""
    settings = request.app.state.settings
    model_manager = request.app.state.model_manager
    repository = request.app.state.repository

    model = model_manager.require_model()
    started_at = time.perf_counter()
    timestamp = utc_now()

    file_name = file.filename or "upload"
    extension = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""
    if extension not in {"csv", "xlsx", "parquet"}:
        raise APIError(
            status_code=400,
            error_code="INVALID_FILE_FORMAT",
            message="Format non supporté. Utilisez un fichier .csv, .xlsx ou .parquet.",
        )

    content = await file.read()
    if len(content) > settings.max_upload_bytes:
        raise APIError(
            status_code=413,
            error_code="PAYLOAD_TOO_LARGE",
            message=f"Le fichier dépasse la taille maximale autorisée ({settings.max_upload_size_mb} Mo).",
        )

    df = _parse_uploaded_dataframe(content, extension)
    if len(df) > settings.max_batch_rows:
        raise APIError(
            status_code=413,
            error_code="PAYLOAD_TOO_LARGE",
            message=f"Le fichier dépasse la limite autorisée de {settings.max_batch_rows} lignes.",
        )

    validated_entries: list[tuple[int, PredictRequest]] = []
    items_by_index: dict[int, BatchPredictItem] = {}

    for idx, raw_row in enumerate(df.to_dict(orient="records")):
        normalized = _normalize_uploaded_row(raw_row)
        try:
            req_model = PredictRequest.model_validate(normalized)
            validated_entries.append((idx, req_model))
        except ValidationError as exc:
            first_err = exc.errors()[0] if exc.errors() else {"msg": str(exc)}
            loc = ".".join(str(p) for p in first_err.get("loc", ()))
            reason = f"{loc}: {first_err.get('msg')}" if loc else str(first_err.get("msg"))
            items_by_index[idx] = BatchPredictItem(
                row_index=idx,
                planete_nom=normalized.get("planete_nom"),
                etoile_nom=normalized.get("etoile_nom"),
                status="error",
                error=reason,
            )

    used_model = model
    if validated_entries:
        feature_rows = [req.to_feature_dict(model.expected_columns) for _, req in validated_entries]
        predictions, probabilities, used_model = model_manager.predict_batch(feature_rows)
        per_row_latency = round(((time.perf_counter() - started_at) * 1000.0) / len(validated_entries), 2)

        for (idx, req_model), pred_class, prob in zip(validated_entries, predictions, probabilities):
            inference_id = str(uuid.uuid4())
            prob_rounded = round(float(prob), 6)
            pred_int = 1 if int(pred_class) == 1 else 0
            items_by_index[idx] = BatchPredictItem(
                row_index=idx,
                inference_id=inference_id,
                planete_nom=req_model.planete_nom,
                etoile_nom=req_model.etoile_nom,
                prediction=pred_int,
                prediction_label=HABITABLE_LABELS.get(pred_int, str(pred_int)),
                probability=prob_rounded,
                status="success",
            )
            _safe_persist(
                repository,
                {
                    "id": inference_id,
                    "created_at": timestamp,
                    "input_data": req_model.to_storage_dict(),
                    "prediction": pred_int,
                    "probability": prob_rounded,
                    "model_version": used_model.version,
                    "model_alias": used_model.alias,
                    "status": "success",
                    "latency_ms": per_row_latency,
                    "error_message": None,
                },
            )

    ordered_items = [items_by_index[i] for i in range(len(df))]
    succeeded_items = [item for item in ordered_items if item.status == "success"]
    habitable_count = sum(1 for item in succeeded_items if item.prediction == 1)
    avg_prob = (
        round(sum(item.probability for item in succeeded_items if item.probability is not None) / len(succeeded_items), 6)
        if succeeded_items
        else None
    )
    total_latency_ms = round((time.perf_counter() - started_at) * 1000.0, 2)

    return BatchPredictResponse(
        file_name=file_name,
        total_rows=len(df),
        succeeded=len(succeeded_items),
        failed=len(df) - len(succeeded_items),
        habitable_count=habitable_count,
        average_probability=avg_prob,
        model_name=used_model.name,
        model_version=used_model.version,
        model_alias=used_model.alias,
        timestamp=timestamp,
        latency_ms=total_latency_ms,
        results=ordered_items,
    )
