"""Lecture et normalisation de l'historique des entraînements MLflow (API + notebook 08)."""

from __future__ import annotations

import logging
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from mlflow.entities import ViewType
from mlflow.exceptions import MlflowException
from mlflow.tracking import MlflowClient

from api.config import Settings
from api.exceptions import APIError

logger = logging.getLogger("eve.training.history")

_REGISTRY_MISSING_ERROR_CODES = frozenset({"RESOURCE_DOES_NOT_EXIST", "INVALID_PARAMETER_VALUE"})
_HYPERPARAM_PREFIX = "hyperparam_"


def _sqlite_db_path(uri: str) -> Path | None:
    if not uri.startswith("sqlite:///"):
        return None
    raw = unquote(uri[len("sqlite:///") :].split("?", 1)[0])
    if not raw or raw == ":memory:":
        return None
    return Path(raw)


def _ms_to_utc(timestamp_ms: int | None) -> datetime | None:
    if timestamp_ms is None:
        return None
    try:
        return datetime.fromtimestamp(float(timestamp_ms) / 1000.0, tz=timezone.utc)
    except (ValueError, OSError, OverflowError):
        return None


def _safe_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _pick_metric(metrics: dict[str, float], *keys: str) -> float | None:
    for key in keys:
        if key in metrics:
            return metrics[key]
    return None


def _pick_str(*values: Any) -> str | None:
    for value in values:
        if value is None:
            continue
        cleaned = str(value).strip()
        if cleaned:
            return cleaned
    return None


def _parse_bool(value: Any) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        if math.isfinite(float(value)):
            return float(value) >= 0.5
        return None
    normalized = str(value).strip().lower()
    if normalized in {"true", "1", "yes", "oui"}:
        return True
    if normalized in {"false", "0", "no", "non"}:
        return False
    return None


def _extract_run_id_from_source(source: str | None) -> str | None:
    """Extrait le run_id d'une source de type runs:/<run_id>/..."""
    if not source or not source.startswith("runs:/"):
        return None
    remainder = source[len("runs:/") :]
    run_id = remainder.split("/", 1)[0].strip()
    return run_id or None


def _load_registry_index(
    client: MlflowClient,
    model_name: str,
    model_alias: str,
) -> tuple[dict[str, tuple[str, list[str]]], str | None, str | None]:
    """Indexe les versions du Model Registry par run_id et résout la version @alias active."""
    run_to_registry: dict[str, tuple[str, list[str]]] = {}
    version_to_aliases: dict[str, list[str]] = {}
    active_version: str | None = None
    active_run_id: str | None = None

    try:
        registered_model = client.get_registered_model(model_name)
    except MlflowException as exc:
        if exc.error_code in _REGISTRY_MISSING_ERROR_CODES:
            return run_to_registry, None, None
        logger.warning("Lecture du modèle enregistré '%s' impossible : %s", model_name, exc)
        return run_to_registry, None, None
    except Exception as exc:
        logger.warning("Lecture du modèle enregistré '%s' impossible : %s", model_name, exc)
        return run_to_registry, None, None

    raw_aliases = getattr(registered_model, "aliases", None) or {}
    for alias_name, ver in raw_aliases.items():
        ver_str = str(ver)
        version_to_aliases.setdefault(ver_str, []).append(str(alias_name))
        if str(alias_name) == model_alias:
            active_version = ver_str

    for aliases in version_to_aliases.values():
        aliases.sort()

    try:
        escaped_name = model_name.replace("'", "\\'")
        versions = client.search_model_versions(f"name='{escaped_name}'")
    except Exception as exc:
        logger.warning("Lecture des versions du modèle '%s' impossible : %s", model_name, exc)
        return run_to_registry, active_version, None

    for mv in versions:
        ver_str = str(mv.version)
        run_id = getattr(mv, "run_id", None)
        aliases = list(version_to_aliases.get(ver_str, []))
        if run_id:
            prev = run_to_registry.get(run_id)
            if prev is None:
                run_to_registry[run_id] = (ver_str, aliases)
            else:
                merged_aliases = sorted(set(prev[1]) | set(aliases))
                if ver_str.isdigit() and prev[0].isdigit():
                    best_ver = ver_str if int(ver_str) >= int(prev[0]) else prev[0]
                else:
                    best_ver = ver_str
                run_to_registry[run_id] = (best_ver, merged_aliases)
            if active_version is not None and ver_str == active_version:
                active_run_id = run_id

    return run_to_registry, active_version, active_run_id


def _normalize_run(
    run: Any,
    *,
    experiment_name: str,
    registry_index: dict[str, tuple[str, list[str]]],
    active_run_id: str | None,
    active_model_alias: str,
) -> dict[str, Any]:
    """Convertit un Run MLflow (POST /train ou notebook 08) en dictionnaire normalisé."""
    info = run.info
    run_id = str(info.run_id)
    raw_params = dict(run.data.params or {})
    raw_tags = {k: str(v) for k, v in (run.data.tags or {}).items() if not k.startswith("mlflow.")}

    metrics: dict[str, float] = {}
    for key, val in (run.data.metrics or {}).items():
        finite = _safe_float(val)
        if finite is not None:
            metrics[str(key)] = finite

    hyperparameters: dict[str, str] = {}
    params: dict[str, str] = {}
    for key, val in sorted(raw_params.items()):
        if key.startswith(_HYPERPARAM_PREFIX):
            hyperparameters[key[len(_HYPERPARAM_PREFIX) :]] = str(val)
        else:
            params[key] = str(val)

    eve_kind = _pick_str(raw_tags.get("eve_kind"))
    source = _pick_str(raw_tags.get("eve_source"))
    if source is None:
        if eve_kind in {"variant", "final"} or "variante_id" in raw_params:
            source = "notebook_08"
        elif "model_id" in raw_params or "eve_model_id" in raw_tags:
            source = "api_train"
        else:
            source = "mlflow"

    run_kind = eve_kind or ("api_train" if source == "api_train" else None)

    model_id = _pick_str(
        raw_params.get("model_id"),
        raw_params.get("variante_id"),
        raw_tags.get("eve_model_id"),
        raw_tags.get("eve_variant_id"),
    )
    model_label = _pick_str(
        raw_params.get("model_label"),
        raw_params.get("nom"),
        raw_params.get("modele_retenu"),
    )
    family = _pick_str(raw_params.get("family"), raw_params.get("famille"))
    feature_set = _pick_str(
        raw_params.get("feature_set"),
        raw_params.get("jeu_variables"),
        raw_tags.get("eve_feature_set"),
    )
    transformation = _pick_str(raw_params.get("transformation"))
    dataset_name = _pick_str(raw_params.get("dataset_name"), raw_tags.get("eve_dataset"))

    started_at = _ms_to_utc(getattr(info, "start_time", None))
    ended_at = _ms_to_utc(getattr(info, "end_time", None))
    duration_s: float | None = None
    if info.start_time is not None and info.end_time is not None and info.end_time >= info.start_time:
        duration_s = round((float(info.end_time) - float(info.start_time)) / 1000.0, 2)

    registered_version: str | None = None
    model_aliases: list[str] = []
    if run_id in registry_index:
        registered_version, model_aliases = registry_index[run_id]

    promoted = _parse_bool(raw_tags.get("eve_promoted"))
    if promoted is None and "promoted" in metrics:
        promoted = _parse_bool(metrics["promoted"])
    if promoted is None and registered_version is not None:
        promoted = True

    promotion_metric_name = _pick_str(raw_params.get("metric_name"))
    promotion_metric_value = (
        metrics.get(promotion_metric_name)
        if promotion_metric_name and promotion_metric_name in metrics
        else _pick_metric(metrics, "ap", "ap_cv_moyenne")
    )
    promotion_threshold = _safe_float(raw_params.get("metric_threshold"))
    if promotion_threshold is None:
        promotion_threshold = _pick_metric(metrics, "metric_threshold")

    decision_threshold = _safe_float(
        _pick_str(
            raw_params.get("decision_threshold"),
            raw_params.get("seuil_final"),
            raw_params.get("seuil_reference"),
        )
    )

    is_active_champion = (
        (active_run_id is not None and run_id == active_run_id)
        or (active_model_alias in model_aliases)
    )

    return {
        "run_id": run_id,
        "run_name": _pick_str(getattr(info, "run_name", None)),
        "experiment_id": str(info.experiment_id),
        "experiment_name": experiment_name,
        "status": str(getattr(info, "status", "UNKNOWN")),
        "source": source,
        "run_kind": run_kind,
        "model_id": model_id,
        "model_label": model_label,
        "family": family,
        "feature_set": feature_set,
        "transformation": transformation,
        "dataset_name": dataset_name,
        "started_at": started_at,
        "ended_at": ended_at,
        "duration_s": duration_s,
        "promoted": promoted,
        "promotion_metric_name": promotion_metric_name,
        "promotion_metric_value": promotion_metric_value,
        "promotion_threshold": promotion_threshold,
        "decision_threshold": decision_threshold,
        "registered_version": registered_version,
        "model_aliases": model_aliases,
        "is_active_champion": is_active_champion,
        "ap_cv": _pick_metric(metrics, "ap", "ap_cv_moyenne"),
        "ap_cv_std": _pick_metric(metrics, "ap_cv_std", "ap_cv_ecart_type"),
        "ap_oof": _pick_metric(metrics, "ap_oof"),
        "f1": _pick_metric(metrics, "f1", "f1_seuil_reference"),
        "roc_auc": _pick_metric(metrics, "roc_auc"),
        "precision": _pick_metric(metrics, "precision", "precision_seuil_reference"),
        "recall": _pick_metric(metrics, "recall", "rappel", "rappel_seuil_reference"),
        "test_ap": _pick_metric(metrics, "test_ap"),
        "test_f1": _pick_metric(metrics, "test_f1"),
        "test_roc_auc": _pick_metric(metrics, "test_roc_auc"),
        "test_precision": _pick_metric(metrics, "test_precision"),
        "test_recall": _pick_metric(metrics, "test_recall", "test_rappel"),
        "metrics": metrics,
        "params": params,
        "hyperparameters": hyperparameters,
        "tags": raw_tags,
    }


def _enrich_missing_metadata(records: list[dict[str, Any]]) -> None:
    """Complète family/feature_set/model_label manquants (ex. runs finaux NB08) depuis les autres runs du même modèle."""
    known_by_model: dict[str, dict[str, str]] = {}
    for rec in records:
        mid = rec.get("model_id")
        if not mid:
            continue
        meta = known_by_model.setdefault(mid, {})
        for field in ("model_label", "family", "feature_set"):
            if field not in meta and rec.get(field):
                meta[field] = rec[field]

    for rec in records:
        mid = rec.get("model_id")
        if not mid or mid not in known_by_model:
            continue
        meta = known_by_model[mid]
        for field in ("model_label", "family", "feature_set"):
            if not rec.get(field) and field in meta:
                rec[field] = meta[field]


def _build_models_summary(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Agrège les runs par model_id pour fournir un comparatif de tous les modèles entraînés."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for rec in records:
        key = rec.get("model_id") or rec.get("run_name") or rec["run_id"][:8]
        grouped.setdefault(key, []).append(rec)

    summaries: list[dict[str, Any]] = []
    for model_id, runs in grouped.items():
        # runs sont déjà triés du plus récent au plus ancien
        latest = runs[0]
        ap_cv_vals = [r["ap_cv"] for r in runs if r.get("ap_cv") is not None]
        test_ap_vals = [r["test_ap"] for r in runs if r.get("test_ap") is not None]
        f1_vals = [
            v
            for r in runs
            for v in (r.get("f1"), r.get("test_f1"))
            if v is not None
        ]
        label = next((r["model_label"] for r in runs if r.get("model_label")), None)
        family = next((r["family"] for r in runs if r.get("family")), None)
        feature_set = next((r["feature_set"] for r in runs if r.get("feature_set")), None)

        summaries.append(
            {
                "model_id": model_id,
                "model_label": label,
                "family": family,
                "feature_set": feature_set,
                "runs_count": len(runs),
                "promoted_count": sum(1 for r in runs if r.get("promoted") is True),
                "best_ap_cv": max(ap_cv_vals) if ap_cv_vals else None,
                "best_test_ap": max(test_ap_vals) if test_ap_vals else None,
                "best_f1": max(f1_vals) if f1_vals else None,
                "latest_run_at": latest.get("started_at"),
                "latest_run_id": latest.get("run_id"),
                "has_active_champion": any(bool(r.get("is_active_champion")) for r in runs),
            }
        )

    summaries.sort(
        key=lambda item: (
            item["best_ap_cv"] is not None,
            item["best_ap_cv"] if item["best_ap_cv"] is not None else -1.0,
            item["best_test_ap"] if item["best_test_ap"] is not None else -1.0,
            item["model_id"],
        ),
        reverse=True,
    )
    return summaries


def list_training_history(
    *,
    settings: Settings,
    limit: int = 100,
    offset: int = 0,
    model_id: str | None = None,
    family: str | None = None,
    source: str | None = None,
    experiment_name: str | None = None,
    promoted_only: bool = False,
    active_model_version: str | None = None,
    active_model_source: str | None = None,
    active_model_alias: str | None = None,
) -> dict[str, Any]:
    """Récupère et normalise tous les runs d'entraînement MLflow (toutes expériences actives)."""
    tracking_uri = settings.mlflow_tracking_uri
    if not tracking_uri or not tracking_uri.strip():
        raise APIError(
            status_code=503,
            error_code="DEPENDENCY_UNAVAILABLE",
            message="MLFLOW_TRACKING_URI n'est pas configuré.",
        )

    sqlite_path = _sqlite_db_path(tracking_uri)
    if sqlite_path is not None and not sqlite_path.is_file():
        raise APIError(
            status_code=503,
            error_code="DEPENDENCY_UNAVAILABLE",
            message=f"Base SQLite MLflow introuvable : {sqlite_path}",
        )

    resolved_alias = active_model_alias or settings.mlflow_model_alias

    try:
        client = MlflowClient(tracking_uri=tracking_uri)
        experiments = client.search_experiments(view_type=ViewType.ACTIVE_ONLY)
        exp_id_to_name = {exp.experiment_id: exp.name for exp in experiments}

        registry_index, registry_active_version, registry_active_run_id = _load_registry_index(
            client,
            settings.mlflow_model_name,
            settings.mlflow_model_alias,
        )

        active_run_id = registry_active_run_id or _extract_run_id_from_source(active_model_source)
        resolved_active_version = active_model_version or registry_active_version

        all_runs: list[Any] = []
        if exp_id_to_name:
            exp_ids = list(exp_id_to_name.keys())
            page_token: str | None = None
            while True:
                page = client.search_runs(
                    experiment_ids=exp_ids,
                    run_view_type=ViewType.ACTIVE_ONLY,
                    order_by=["attributes.start_time DESC"],
                    max_results=1000,
                    page_token=page_token,
                )
                all_runs.extend(page)
                page_token = page.token
                if not page_token or len(all_runs) >= 5000:
                    break
    except APIError:
        raise
    except (MlflowException, OSError, ConnectionError, TimeoutError) as exc:
        logger.exception("Erreur lors de la lecture de l'historique MLflow : %s", exc)
        raise APIError(
            status_code=503,
            error_code="DEPENDENCY_UNAVAILABLE",
            message=f"Serveur MLflow indisponible : {exc}",
        ) from exc

    records = [
        _normalize_run(
            run,
            experiment_name=exp_id_to_name.get(str(run.info.experiment_id), str(run.info.experiment_id)),
            registry_index=registry_index,
            active_run_id=active_run_id,
            active_model_alias=resolved_alias,
        )
        for run in all_runs
    ]
    _enrich_missing_metadata(records)

    # Tri déterministe du plus récent au plus ancien
    records.sort(
        key=lambda rec: (
            rec["started_at"].timestamp() if rec["started_at"] is not None else -1.0,
            rec["run_id"],
        ),
        reverse=True,
    )

    available_experiments = sorted({r["experiment_name"] for r in records if r.get("experiment_name")})
    available_models = sorted({r["model_id"] for r in records if r.get("model_id")})
    available_families = sorted({r["family"] for r in records if r.get("family")})
    available_sources = sorted({r["source"] for r in records if r.get("source")})

    filtered = records
    if model_id:
        target = model_id.strip().lower()
        filtered = [r for r in filtered if (r.get("model_id") or "").lower() == target]
    if family:
        target = family.strip().lower()
        filtered = [r for r in filtered if (r.get("family") or "").lower() == target]
    if source:
        target = source.strip().lower()
        filtered = [r for r in filtered if (r.get("source") or "").lower() == target]
    if experiment_name:
        target = experiment_name.strip().lower()
        filtered = [r for r in filtered if (r.get("experiment_name") or "").lower() == target]
    if promoted_only:
        filtered = [r for r in filtered if r.get("promoted") is True]

    models_summary = _build_models_summary(filtered)
    total = len(filtered)
    page_items = filtered[offset : offset + limit]

    return {
        "total": total,
        "total_all_runs": len(records),
        "limit": limit,
        "offset": offset,
        "active_model_name": settings.mlflow_model_name,
        "active_model_alias": resolved_alias,
        "active_model_version": resolved_active_version,
        "active_run_id": active_run_id,
        "experiments": available_experiments,
        "available_models": available_models,
        "available_families": available_families,
        "available_sources": available_sources,
        "models_summary": models_summary,
        "items": page_items,
    }
