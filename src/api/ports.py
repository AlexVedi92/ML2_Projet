"""Interfaces (ports) permettant de brancher src/db/ et src/training/ sans modifier l'API."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Literal, Protocol

from .exceptions import APIError

logger = logging.getLogger("eve.api.ports")


class InferenceRepository(Protocol):
    """Contrat attendu pour la couche de persistance PostgreSQL (src/db/)."""

    def init_schema(self) -> None:
        """Crée la table inferences si elle n'existe pas."""

    def health_status(self) -> Literal["ok", "unavailable", "not_configured"]:
        """Retourne l'état de disponibilité de PostgreSQL."""

    def save_inference(self, record: dict[str, Any]) -> None:
        """Enregistre une inférence (succès ou erreur)."""

    def list_inferences(self, limit: int = 50, offset: int = 0) -> tuple[list[dict[str, Any]], int]:
        """Retourne (items, total) triés du plus récent au plus ancien."""


class TrainingPipelineRunner(Protocol):
    """Contrat attendu pour le pipeline d'entraînement 3 étapes + MLflow (src/training/)."""

    def run(
        self,
        *,
        dataset_path: Path,
        model_id: str,
        metric_name: str,
        metric_threshold: float,
    ) -> dict[str, Any]:
        """Exécute cleaning -> training -> validation et retourne le bilan JSON compatible TrainResponse."""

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
        """Retourne l'historique normalisé des runs MLflow de tous les modèles."""


class NullInferenceRepository:
    """Implémentation par défaut tant que src/db/ n'est pas encore branché."""

    def init_schema(self) -> None:
        logger.info("Persistance PostgreSQL non configurée (module src/db/ en attente).")

    def health_status(self) -> Literal["ok", "unavailable", "not_configured"]:
        return "not_configured"

    def save_inference(self, record: dict[str, Any]) -> None:
        logger.warning(
            "Inférence %s non persistée : module src/db/ non encore connecté.",
            record.get("id"),
        )

    def list_inferences(self, limit: int = 50, offset: int = 0) -> tuple[list[dict[str, Any]], int]:
        raise APIError(
            status_code=503,
            error_code="DEPENDENCY_UNAVAILABLE",
            message="La base de données PostgreSQL (src/db/) n'est pas encore connectée.",
        )


class NullTrainingRunner:
    """Implémentation par défaut tant que src/training/ (MLflow) n'est pas encore branché."""

    def run(
        self,
        *,
        dataset_path: Path,
        model_id: str,
        metric_name: str,
        metric_threshold: float,
    ) -> dict[str, Any]:
        raise APIError(
            status_code=503,
            error_code="DEPENDENCY_UNAVAILABLE",
            message=(
                "Le pipeline d'entraînement (src/training/ : cleaning, training, validation + MLflow) "
                "n'est pas encore connecté à l'API."
            ),
        )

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
        raise APIError(
            status_code=503,
            error_code="DEPENDENCY_UNAVAILABLE",
            message="Serveur MLflow non configuré : impossible de lire l'historique des entraînements.",
        )
