"""Étape 3 du pipeline : validation (seuil + challenger vs champion), tracking MLflow et promotion."""

from __future__ import annotations

import json
import logging
import math
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

import mlflow
import mlflow.sklearn
from mlflow.exceptions import MlflowException
from mlflow.tracking import MlflowClient

from api.config import Settings
from api.exceptions import APIError

from .training import TrainingResult

logger = logging.getLogger("eve.training.validation")

MINIMIZE_METRICS: frozenset[str] = frozenset({"rmse", "mae", "mse", "log_loss", "brier"})


REJECTION_BELOW_THRESHOLD = "below_threshold"
REJECTION_BELOW_CHAMPION = "below_champion"


def evaluate_promotion_decision(metric_name: str, metric_value: float, threshold: float) -> bool:
    """Compare la métrique mesurée au seuil configurable (sans valeur codée en dur)."""
    if not math.isfinite(metric_value) or not math.isfinite(threshold):
        raise ValueError("La métrique et le seuil de promotion doivent être des nombres finis.")
    normalized = metric_name.strip().lower()
    if normalized in MINIMIZE_METRICS:
        return metric_value <= threshold
    return metric_value >= threshold


def evaluate_champion_comparison(
    metric_name: str, metric_value: float, champion_value: float
) -> bool:
    """Vrai si le challenger est au moins aussi bon que le champion (égalité -> promotion)."""
    return evaluate_promotion_decision(metric_name, metric_value, champion_value)


def _read_champion(
    client: MlflowClient,
    *,
    model_name: str,
    model_alias: str,
    metric_name: str,
    dataset_sha256: str,
) -> dict[str, Any]:
    """Lit le champion actuel et indique si sa métrique est comparable à celle du challenger.

    Retourne ``{"version", "metric_value", "comparison"}`` où ``comparison`` vaut :
    ``compared`` (comparaison applicable), ``no_champion``, ``metric_unavailable``,
    ``metric_mismatch`` (champion promu sur une autre métrique), ``dataset_mismatch``
    (champion entraîné sur un autre jeu de données, scores non comparables) ou ``error``
    (lecture MLflow impossible). Hors ``compared``, seule la règle du seuil s'applique.
    """
    info: dict[str, Any] = {"version": None, "metric_value": None, "comparison": "no_champion"}
    try:
        mv = client.get_model_version_by_alias(name=model_name, alias=model_alias)
    except MlflowException as exc:
        if exc.error_code in {"RESOURCE_DOES_NOT_EXIST", "INVALID_PARAMETER_VALUE"}:
            return info  # Aucun modèle enregistré ou alias absent.
        logger.warning("Lecture du champion @%s impossible : %s", model_alias, exc)
        info["comparison"] = "error"
        return info
    except Exception as exc:
        logger.warning("Lecture du champion @%s impossible : %s", model_alias, exc)
        info["comparison"] = "error"
        return info

    info["version"] = str(mv.version)
    try:
        if not mv.run_id:
            info["comparison"] = "metric_unavailable"
            return info
        champion_run = client.get_run(mv.run_id)
        champion_params = champion_run.data.params
        champion_metric = champion_params.get("metric_name")
        if champion_metric is not None and champion_metric.strip() != metric_name:
            info["comparison"] = "metric_mismatch"
            return info
        champion_dataset = champion_params.get("dataset_sha256")
        if champion_dataset is not None and champion_dataset != dataset_sha256:
            info["comparison"] = "dataset_mismatch"
            return info
        raw_value = champion_run.data.metrics.get(metric_name)
        if raw_value is None or not math.isfinite(float(raw_value)):
            info["comparison"] = "metric_unavailable"
            return info
        info["metric_value"] = float(raw_value)
        info["comparison"] = "compared"
    except Exception as exc:
        logger.warning(
            "Lecture du run du champion @%s v%s impossible, règle du seuil seule : %s",
            model_alias,
            info["version"],
            exc,
        )
        info["comparison"] = "error"
    return info


def _pip_requirements() -> list[str]:
    reqs: list[str] = []
    for pkg in ("scikit-learn", "numpy", "pandas", "joblib"):
        try:
            reqs.append(f"{pkg}=={version(pkg)}")
        except PackageNotFoundError:
            reqs.append(pkg)
    return reqs


def _current_active_version(client: MlflowClient, model_name: str, model_alias: str) -> str | None:
    try:
        mv = client.get_model_version_by_alias(name=model_name, alias=model_alias)
        return str(mv.version)
    except Exception:
        return None


def validate_and_promote(
    training_result: TrainingResult,
    *,
    settings: Settings,
    dataset_path: Path,
    dataset_sha256: str,
    cleaning_stats: dict[str, Any],
    metric_name: str,
    metric_threshold: float,
) -> dict[str, Any]:
    """Logue l'expérience dans MLflow et promeut vers @alias uniquement si validée.

    Promotion si (1) la métrique passe le seuil ET (2) elle est au moins aussi bonne que
    celle du @champion actuel (même métrique, même jeu de données). Sans champion
    comparable, seule la règle du seuil s'applique. Un refus est tracé avec
    ``rejection_reason`` (``below_threshold`` ou ``below_champion``).
    """
    tracking_uri = settings.mlflow_tracking_uri
    if not tracking_uri or not tracking_uri.strip():
        raise APIError(
            status_code=503,
            error_code="DEPENDENCY_UNAVAILABLE",
            message="MLFLOW_TRACKING_URI n'est pas configuré.",
        )

    normalized_metric = metric_name.strip()
    if normalized_metric not in training_result.metrics:
        available = ", ".join(sorted(training_result.metrics))
        raise ValueError(
            f"Métrique principale '{normalized_metric}' inconnue. Disponibles : {available}."
        )

    metric_value = float(training_result.metrics[normalized_metric])
    passes_threshold = evaluate_promotion_decision(
        normalized_metric, metric_value, metric_threshold
    )

    try:
        mlflow.set_tracking_uri(tracking_uri)
        client = MlflowClient(tracking_uri=tracking_uri)

        # Règle challenger vs champion : le seuil est nécessaire mais pas suffisant,
        # le challenger doit aussi être au moins aussi bon que le @champion actuel.
        champion = _read_champion(
            client,
            model_name=settings.mlflow_model_name,
            model_alias=settings.mlflow_model_alias,
            metric_name=normalized_metric,
            dataset_sha256=dataset_sha256,
        )
        champion_version: str | None = champion["version"]
        champion_metric_value: float | None = champion["metric_value"]
        champion_comparison: str = champion["comparison"]

        rejection_reason: str | None = None
        if not passes_threshold:
            rejection_reason = REJECTION_BELOW_THRESHOLD
        elif champion_metric_value is not None and not evaluate_champion_comparison(
            normalized_metric, metric_value, champion_metric_value
        ):
            rejection_reason = REJECTION_BELOW_CHAMPION
        promoted = rejection_reason is None

        experiment = client.get_experiment_by_name(settings.mlflow_experiment_name)
        if experiment is None:
            exp_id = client.create_experiment(settings.mlflow_experiment_name)
        else:
            exp_id = experiment.experiment_id

        params: dict[str, Any] = {
            "model_id": training_result.model_id,
            "model_label": training_result.model_label,
            "family": training_result.family,
            "feature_set": training_result.feature_set,
            "transformation": training_result.transformation,
            "expected_columns": json.dumps(training_result.expected_columns, ensure_ascii=False),
            "decision_threshold": format(training_result.decision_threshold, ".17g"),
            "metric_name": normalized_metric,
            "metric_threshold": format(float(metric_threshold), ".17g"),
            "dataset_name": dataset_path.name,
            "dataset_sha256": dataset_sha256,
            "rows_raw": cleaning_stats["rows_raw"],
            "rows_clean": cleaning_stats["rows_clean"],
            "rows_dropped": cleaning_stats["rows_dropped"],
            "champion_version": champion_version or "none",
            "champion_comparison": champion_comparison,
        }
        for key, val in training_result.hyperparameters.items():
            params[f"hyperparam_{key}"] = json.dumps(val, ensure_ascii=False, default=str)[:250]

        mlflow_metrics = {k: float(v) for k, v in training_result.metrics.items()}
        mlflow_metrics["metric_threshold"] = float(metric_threshold)
        mlflow_metrics["promoted"] = 1.0 if promoted else 0.0
        if champion_metric_value is not None:
            mlflow_metrics["champion_metric_value"] = champion_metric_value

        with mlflow.start_run(
            experiment_id=exp_id,
            run_name=f"EVE-train-{training_result.model_id}",
        ) as run:
            run_id = run.info.run_id
            mlflow.set_tags(
                {
                    "eve_source": "api_train",
                    "eve_model_id": training_result.model_id,
                    "eve_feature_set": training_result.feature_set,
                    "eve_promoted": str(promoted).lower(),
                    "eve_dataset": dataset_path.name,
                    "eve_dataset_sha256": dataset_sha256,
                    "eve_champion_version": champion_version or "none",
                    "eve_champion_comparison": champion_comparison,
                    "eve_rejection_reason": rejection_reason or "none",
                }
            )
            mlflow.log_params(params)
            mlflow.log_metrics(mlflow_metrics)

            model_info = mlflow.sklearn.log_model(
                sk_model=training_result.pipeline,
                name="model",
                serialization_format=mlflow.sklearn.SERIALIZATION_FORMAT_CLOUDPICKLE,
                pip_requirements=_pip_requirements(),
            )
            mlflow.log_dict(
                {
                    "model_id": training_result.model_id,
                    "model_label": training_result.model_label,
                    "feature_set": training_result.feature_set,
                    "expected_columns": training_result.expected_columns,
                    "decision_threshold": training_result.decision_threshold,
                    "cleaning": cleaning_stats,
                    "metrics": training_result.metrics,
                    "validation": {
                        "metric_name": normalized_metric,
                        "metric_value": metric_value,
                        "threshold": float(metric_threshold),
                        "promoted": promoted,
                        "rejection_reason": rejection_reason,
                        "champion_version": champion_version,
                        "champion_metric_value": champion_metric_value,
                        "champion_comparison": champion_comparison,
                    },
                },
                "training_summary.json",
            )

            registered_version: str | None = None
            if promoted:
                mv = mlflow.register_model(
                    model_uri=model_info.model_uri,
                    name=settings.mlflow_model_name,
                )
                registered_version = str(mv.version)
                client.set_registered_model_alias(
                    name=settings.mlflow_model_name,
                    alias=settings.mlflow_model_alias,
                    version=registered_version,
                )
                active_model_version: str | None = registered_version
                logger.info(
                    "[3/3 Validation] PROMU : %s (%s=%.4f, seuil=%.4f, champion v%s=%s, %s) "
                    "-> %s@%s v%s (run=%s)",
                    training_result.model_id,
                    normalized_metric,
                    metric_value,
                    metric_threshold,
                    champion_version or "aucune",
                    "n/a" if champion_metric_value is None else f"{champion_metric_value:.4f}",
                    champion_comparison,
                    settings.mlflow_model_name,
                    settings.mlflow_model_alias,
                    registered_version,
                    run_id,
                )
            else:
                active_model_version = champion_version or _current_active_version(
                    client,
                    settings.mlflow_model_name,
                    settings.mlflow_model_alias,
                )
                logger.warning(
                    "[3/3 Validation] REFUSÉ (%s) : %s (%s=%.4f, seuil=%.4f, champion=%s). "
                    "Modèle actif @%s inchangé (v%s, run=%s).",
                    rejection_reason,
                    training_result.model_id,
                    normalized_metric,
                    metric_value,
                    metric_threshold,
                    "n/a" if champion_metric_value is None else f"{champion_metric_value:.4f}",
                    settings.mlflow_model_alias,
                    active_model_version or "aucune",
                    run_id,
                )
    except APIError:
        raise
    except (MlflowException, OSError, ConnectionError, TimeoutError) as exc:
        logger.exception("Erreur MLflow lors de la validation/promotion : %s", exc)
        raise APIError(
            status_code=503,
            error_code="DEPENDENCY_UNAVAILABLE",
            message=f"Serveur MLflow indisponible ou erreur d'enregistrement : {exc}",
        ) from exc

    return {
        "promoted": promoted,
        "run_id": run_id,
        "model_id": training_result.model_id,
        "feature_set": training_result.feature_set,
        "metric_name": normalized_metric,
        "metric_value": metric_value,
        "decision_threshold": training_result.decision_threshold,
        "metrics": training_result.metrics,
        "model_name": settings.mlflow_model_name,
        "registered_version": registered_version,
        "active_model_version": active_model_version,
        "model_alias": settings.mlflow_model_alias,
        "rejection_reason": rejection_reason,
        "champion_version": champion_version,
        "champion_metric_value": champion_metric_value,
        "champion_comparison": champion_comparison,
    }
