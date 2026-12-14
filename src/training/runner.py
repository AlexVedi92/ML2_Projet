"""Orchestrateur du pipeline 3 étapes (cleaning -> training -> validation) pour POST /train."""

from __future__ import annotations

import hashlib
import logging
import time
from pathlib import Path
from typing import Any

from api.config import Settings
from api.exceptions import APIError

from .cleaning import clean_dataset, load_dataset, prepare_modeling_splits
from .history import list_training_history
from .training import train_and_evaluate
from .validation import validate_and_promote

logger = logging.getLogger("eve.training.runner")


def _file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class MLflowTrainingRunner:
    """Implémente le contrat TrainingPipelineRunner de l'API avec MLflow."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def run(
        self,
        *,
        dataset_path: Path,
        model_id: str,
        metric_name: str,
        metric_threshold: float,
    ) -> dict[str, Any]:
        started_at = time.perf_counter()
        try:
            logger.info("[1/3 Cleaning] Chargement du jeu de données : %s", dataset_path)
            raw_df = load_dataset(dataset_path)
            dataset_sha256 = _file_sha256(dataset_path)
            df_clean, cleaning_stats = clean_dataset(raw_df)
            train_df, test_df, config = prepare_modeling_splits(df_clean)

            logger.info("[2/3 Training] Entraînement de la variante '%s'...", model_id)
            training_result = train_and_evaluate(
                train_df,
                test_df,
                config,
                model_id=model_id,
            )
        except ValueError as exc:
            raise APIError(
                status_code=422,
                error_code="VALIDATION_ERROR",
                message=str(exc),
            ) from exc

        try:
            logger.info(
                "[3/3 Validation] Évaluation (%s vs seuil %.4f) et tracking MLflow...",
                metric_name,
                metric_threshold,
            )
            bilan = validate_and_promote(
                training_result,
                settings=self._settings,
                dataset_path=dataset_path,
                dataset_sha256=dataset_sha256,
                cleaning_stats=cleaning_stats,
                metric_name=metric_name,
                metric_threshold=metric_threshold,
            )
        except ValueError as exc:
            raise APIError(
                status_code=422,
                error_code="VALIDATION_ERROR",
                message=str(exc),
            ) from exc

        bilan["duration_s"] = round(time.perf_counter() - started_at, 2)
        return bilan

    def list_runs(
        self,
        *,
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
        return list_training_history(
            settings=self._settings,
            limit=limit,
            offset=offset,
            model_id=model_id,
            family=family,
            source=source,
            experiment_name=experiment_name,
            promoted_only=promoted_only,
            active_model_version=active_model_version,
            active_model_source=active_model_source,
            active_model_alias=active_model_alias,
        )
