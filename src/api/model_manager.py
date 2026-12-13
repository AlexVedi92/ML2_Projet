"""Gestionnaire thread-safe du modèle actif (MLflow Model Registry ou artefact local)."""

from __future__ import annotations

import hashlib
import json
import logging
import tempfile
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Literal
from urllib.parse import unquote, urlparse

import joblib
import numpy as np
import pandas as pd

from .config import Settings
from .exceptions import APIError
from .schemas import FEATURES_APP, FEATURES_ETENDU, TARGET_AND_RESERVED_COLUMNS, utc_now

logger = logging.getLogger("eve.api.model_manager")

# Alias affiché quand le modèle servi vient d'un run final du notebook 08 (hors Registry) :
# il n'est pas passé par la validation de POST /train, il ne doit pas se dire @champion.
NOTEBOOK_FINAL_ALIAS = "notebook-final"
_REGISTRY_MISSING_ERROR_CODES = frozenset({"RESOURCE_DOES_NOT_EXIST", "INVALID_PARAMETER_VALUE"})


@dataclass(frozen=True)
class LoadedModel:
    """Instantané immuable du modèle actuellement servi en mémoire."""

    pipeline: Any
    name: str
    alias: str
    version: str
    source: str
    expected_columns: tuple[str, ...]
    feature_set: str | None
    decision_threshold: float
    loaded_at: datetime


def _extract_decision_threshold(pipeline: Any, fallback: float = 0.5) -> float:
    """Extrait le seuil embarqué (FixedThresholdClassifier) s'il est présent."""
    estimator = pipeline
    if hasattr(pipeline, "named_steps") and "modele" in pipeline.named_steps:
        estimator = pipeline.named_steps["modele"]
    threshold = getattr(estimator, "threshold", None)
    if threshold is not None:
        return float(threshold)
    return float(fallback)


def _extract_expected_columns(pipeline: Any, meta: dict[str, Any] | None = None) -> tuple[str, ...]:
    """Détermine les colonnes d'entrée attendues par la pipeline (sans colonne cible)."""
    if meta and isinstance(meta.get("colonnes_attendues"), list) and meta["colonnes_attendues"]:
        cols = [c for c in meta["colonnes_attendues"] if c not in TARGET_AND_RESERVED_COLUMNS]
        return tuple(cols)
    feature_names = getattr(pipeline, "feature_names_in_", None)
    if feature_names is not None and len(feature_names) > 0:
        cols = [str(c) for c in feature_names if str(c) not in TARGET_AND_RESERVED_COLUMNS]
        return tuple(cols)
    return FEATURES_APP


def _infer_feature_set(expected_columns: tuple[str, ...], meta: dict[str, Any] | None = None) -> str:
    if meta and meta.get("jeu_variables"):
        return str(meta["jeu_variables"])
    if set(expected_columns) == set(FEATURES_APP):
        return "app"
    if set(expected_columns) == set(FEATURES_ETENDU):
        return "etendu"
    return "custom"


def _compute_positive_scores(pipeline: Any, X: pd.DataFrame) -> np.ndarray:
    """Calcule la probabilité (ou score) de la classe positive (est_habitable = 1)."""
    if hasattr(pipeline, "predict_proba"):
        classes = list(getattr(pipeline, "classes_", [0, 1]))
        pos_index = classes.index(1) if 1 in classes else -1
        scores = pipeline.predict_proba(X)[:, pos_index]
    elif hasattr(pipeline, "decision_function"):
        raw = np.asarray(pipeline.decision_function(X), dtype=float)
        scores = 1.0 / (1.0 + np.exp(-np.clip(raw, -50.0, 50.0)))
    else:
        scores = np.asarray(pipeline.predict(X), dtype=float)
    scores = np.asarray(scores, dtype=float)
    if scores.ndim != 1 or not np.isfinite(scores).all():
        raise ValueError("Le modèle a produit des scores non finis ou de forme invalide.")
    return scores


def _sqlite_db_path(uri: str) -> Path | None:
    """Extrait le chemin fichier d'une URI sqlite:/// (None si :memory: ou autre schéma)."""
    if not uri.startswith("sqlite:///"):
        return None
    raw = unquote(uri[len("sqlite:///") :].split("?", 1)[0])
    if not raw or raw == ":memory:":
        return None
    return Path(raw)


def _file_uri_path(uri: str) -> Path | None:
    """Extrait le chemin d'une URI file://."""
    if not uri.startswith("file://"):
        return None
    parsed = urlparse(uri)
    raw = unquote(parsed.path)
    return Path(raw) if raw else None


class ModelManager:
    """Charge, expose et recharge atomiquement le modèle actif pour l'inférence."""

    def __init__(self, settings: Settings, initial_model: LoadedModel | None = None) -> None:
        self._settings = settings
        self._lock = threading.RLock()
        self._current: LoadedModel | None = initial_model

    @property
    def current(self) -> LoadedModel | None:
        with self._lock:
            return self._current

    def set_model(self, model: LoadedModel | None) -> None:
        """Remplace atomiquement le modèle actif (utile au rechargement et aux tests)."""
        with self._lock:
            self._current = model

    def load_active_model(self) -> LoadedModel | None:
        """Tente de charger le modèle actif depuis MLflow Registry ou le chemin local."""
        if self._settings.mlflow_tracking_uri:
            loaded = self._load_from_mlflow()
            if loaded is not None:
                self.set_model(loaded)
                return loaded

        if self._settings.local_model_path:
            loaded = self._load_from_local_path(Path(self._settings.local_model_path))
            if loaded is not None:
                self.set_model(loaded)
                return loaded

        logger.warning(
            "Aucun modèle actif chargé au démarrage (MLflow=%s, local=%s). "
            "L'API démarre en mode dégradé en attendant un modèle @%s.",
            self._settings.mlflow_tracking_uri or "non configuré",
            self._settings.local_model_path or "non configuré",
            self._settings.mlflow_model_alias,
        )
        return None

    def reload(self) -> LoadedModel | None:
        """Recharge le modèle actif depuis la source configurée."""
        logger.info(
            "Rechargement du modèle %s@%s...",
            self._settings.mlflow_model_name,
            self._settings.mlflow_model_alias,
        )
        return self.load_active_model()

    def _load_from_mlflow(self) -> LoadedModel | None:
        """Charge models:/<MLFLOW_MODEL_NAME>@<MLFLOW_MODEL_ALIAS> ou le dernier run final."""
        try:
            import mlflow  # type: ignore[import-not-found]
            from mlflow.exceptions import MlflowException  # type: ignore[import-not-found]
            from mlflow.tracking import MlflowClient  # type: ignore[import-not-found]
        except ImportError:
            logger.warning(
                "MLFLOW_TRACKING_URI est défini mais le paquet 'mlflow' n'est pas installé."
            )
            return None

        tracking_uri = self._settings.mlflow_tracking_uri
        if not tracking_uri:
            return None

        sqlite_path = _sqlite_db_path(tracking_uri)
        if sqlite_path is not None and not sqlite_path.is_file():
            logger.warning("Base SQLite MLflow introuvable : %s", sqlite_path)
            return None

        name = self._settings.mlflow_model_name
        alias = self._settings.mlflow_model_alias
        model_uri = f"models:/{name}@{alias}"

        try:
            mlflow.set_tracking_uri(tracking_uri)
            client = MlflowClient(tracking_uri=tracking_uri)
        except Exception as exc:
            logger.warning("Connexion au serveur MLflow impossible (%s) : %s", tracking_uri, exc)
            return None

        try:
            mv = client.get_model_version_by_alias(name=name, alias=alias)
        except MlflowException as exc:
            # Repli vers les runs du notebook 08 uniquement si le modèle ou l'alias
            # n'existe pas encore dans le Registry (et non sur une erreur quelconque).
            if exc.error_code in _REGISTRY_MISSING_ERROR_CODES:
                logger.info("Pas de modèle '%s' dans le Registry : %s", model_uri, exc)
                return self._load_latest_final_run(client)
            logger.warning("Lecture du Registry MLflow impossible pour '%s' : %s", model_uri, exc)
            return None
        except Exception as exc:
            logger.warning("Lecture du Registry MLflow impossible pour '%s' : %s", model_uri, exc)
            return None

        try:
            pipeline = mlflow.sklearn.load_model(model_uri)

            meta: dict[str, Any] = {}
            run = client.get_run(mv.run_id) if getattr(mv, "run_id", None) else None
            if run is not None:
                params = run.data.params or {}
                if "decision_threshold" in params:
                    meta["seuil"] = float(params["decision_threshold"])
                if "feature_set" in params:
                    meta["jeu_variables"] = params["feature_set"]
                if "expected_columns" in params:
                    try:
                        meta["colonnes_attendues"] = json.loads(params["expected_columns"])
                    except json.JSONDecodeError:
                        pass

            expected_columns = _extract_expected_columns(pipeline, meta)
            threshold = _extract_decision_threshold(pipeline, fallback=float(meta.get("seuil", 0.5)))
            loaded = LoadedModel(
                pipeline=pipeline,
                name=name,
                alias=alias,
                version=str(mv.version),
                source=model_uri,
                expected_columns=expected_columns,
                feature_set=_infer_feature_set(expected_columns, meta),
                decision_threshold=threshold,
                loaded_at=utc_now(),
            )
            logger.info(
                "Modèle chargé depuis MLflow : %s (version=%s, seuil=%.4f, colonnes=%d)",
                model_uri,
                loaded.version,
                loaded.decision_threshold,
                len(loaded.expected_columns),
            )
            return loaded
        except Exception as exc:
            logger.warning("Impossible de charger le modèle MLflow '%s' : %s", model_uri, exc)
            return None

    def _load_latest_final_run(self, client: Any) -> LoadedModel | None:
        """Fallback compatible notebook 08 : charge le dernier run tagué eve_kind='final'."""
        try:
            experiment = client.get_experiment_by_name(self._settings.mlflow_experiment_name)
            if experiment is None:
                return None

            runs = client.search_runs(
                experiment_ids=[experiment.experiment_id],
                filter_string="tags.eve_kind = 'final' AND attributes.status = 'FINISHED'",
                order_by=["attributes.start_time DESC"],
                max_results=5,
            )
        except Exception as exc:
            logger.warning("Recherche des runs finaux MLflow impossible : %s", exc)
            return None

        # Du plus récent au plus ancien : un run invalide n'empêche pas d'en servir un plus ancien.
        for run in runs:
            loaded = self._load_final_run(client, run)
            if loaded is not None:
                return loaded
        return None

    def _load_final_run(self, client: Any, run: Any) -> LoadedModel | None:
        """Charge et vérifie (SHA-256) le pipeline livré par un run final du notebook 08."""
        run_id = run.info.run_id
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                meta_local = Path(
                    client.download_artifacts(run_id, "livraison/metadonnees.json", tmpdir)
                )
                pipeline_local = Path(
                    client.download_artifacts(run_id, "livraison/pipeline.joblib", tmpdir)
                )

                meta = json.loads(meta_local.read_text(encoding="utf-8"))
                expected_sha = meta.get("sha256_pipeline")
                actual_sha = hashlib.sha256(pipeline_local.read_bytes()).hexdigest()
                if expected_sha and actual_sha != expected_sha:
                    logger.warning(
                        "Empreinte SHA-256 invalide pour le run final '%s' (%s != %s).",
                        run_id,
                        actual_sha,
                        expected_sha,
                    )
                    return None

                pipeline = joblib.load(pipeline_local)

            expected_columns = _extract_expected_columns(pipeline, meta)
            threshold = _extract_decision_threshold(
                pipeline, fallback=float(meta.get("seuil", 0.5))
            )
            variant_id = str(meta.get("id") or run.data.tags.get("eve_variant_id") or "final")
            loaded = LoadedModel(
                pipeline=pipeline,
                name=self._settings.mlflow_model_name,
                alias=NOTEBOOK_FINAL_ALIAS,
                version=f"{variant_id}@run-{run_id[:8]}",
                source=f"runs:/{run_id}/livraison/pipeline.joblib",
                expected_columns=expected_columns,
                feature_set=_infer_feature_set(expected_columns, meta),
                decision_threshold=threshold,
                loaded_at=utc_now(),
            )
            logger.info(
                "Modèle chargé depuis le run MLflow final '%s' (version=%s, seuil=%.4f)",
                run_id,
                loaded.version,
                loaded.decision_threshold,
            )
            return loaded
        except Exception as exc:
            logger.warning("Impossible de charger le run final MLflow '%s' : %s", run_id, exc)
            return None

    def _load_from_local_path(self, path: Path) -> LoadedModel | None:
        """Charge un artefact local pipeline.joblib (+ metadonnees.json si présent)."""
        resolved = path.resolve()
        if resolved.is_dir():
            pipeline_path = resolved / "pipeline.joblib"
            meta_path = resolved / "metadonnees.json"
        else:
            pipeline_path = resolved
            meta_path = resolved.parent / "metadonnees.json"

        if not pipeline_path.is_file():
            logger.warning("Artefact local introuvable : %s", pipeline_path)
            return None

        try:
            pipeline = joblib.load(pipeline_path)
            meta: dict[str, Any] = {}
            if meta_path.is_file():
                meta = json.loads(meta_path.read_text(encoding="utf-8"))

            expected_columns = _extract_expected_columns(pipeline, meta)
            threshold = _extract_decision_threshold(pipeline, fallback=float(meta.get("seuil", 0.5)))
            version = str(meta.get("id") or meta.get("sha256_pipeline", "local")[:12] or "local")
            loaded = LoadedModel(
                pipeline=pipeline,
                name=self._settings.mlflow_model_name,
                alias=self._settings.mlflow_model_alias,
                version=version,
                source=str(pipeline_path),
                expected_columns=expected_columns,
                feature_set=_infer_feature_set(expected_columns, meta),
                decision_threshold=threshold,
                loaded_at=utc_now(),
            )
            logger.info(
                "Modèle local chargé : %s (version=%s, seuil=%.4f, colonnes=%d)",
                pipeline_path,
                loaded.version,
                loaded.decision_threshold,
                len(loaded.expected_columns),
            )
            return loaded
        except Exception as exc:
            logger.warning("Impossible de charger le modèle local '%s' : %s", pipeline_path, exc)
            return None

    def mlflow_health_status(self) -> Literal["ok", "unavailable", "not_configured"]:
        """Vérifie la joignabilité du serveur MLflow Tracking ou du backend SQLite si configuré."""
        uri = self._settings.mlflow_tracking_uri
        if not uri:
            return "not_configured"
        if uri.startswith(("http://", "https://")):
            health_url = f"{uri.rstrip('/')}/health"
            try:
                req = urllib.request.Request(health_url, method="GET")
                with urllib.request.urlopen(req, timeout=2.0) as response:
                    return "ok" if 200 <= response.status < 400 else "unavailable"
            except (urllib.error.URLError, TimeoutError, OSError):
                return "unavailable"
        sqlite_path = _sqlite_db_path(uri)
        if sqlite_path is not None:
            return "ok" if sqlite_path.is_file() else "unavailable"
        file_path = _file_uri_path(uri)
        if file_path is not None:
            return "ok" if file_path.exists() else "unavailable"
        return "ok"

    def require_model(self) -> LoadedModel:
        """Retourne le modèle actif ou lève une erreur 503 MODEL_NOT_READY."""
        model = self.current
        if model is None:
            raise APIError(
                status_code=503,
                error_code="MODEL_NOT_READY",
                message=(
                    f"Aucun modèle actif '{self._settings.mlflow_model_name}@"
                    f"{self._settings.mlflow_model_alias}' n'est chargé en mémoire. "
                    "Lancez un entraînement via POST /train."
                ),
            )
        return model

    def predict_batch(
        self, rows: list[dict[str, Any]]
    ) -> tuple[list[int], list[float], LoadedModel]:
        """Exécute l'inférence sur un lot de dictionnaires alignés sur les colonnes du modèle."""
        model = self.require_model()
        aligned_rows = [
            {col: row.get(col, np.nan) for col in model.expected_columns}
            for row in rows
        ]
        X = pd.DataFrame(aligned_rows, columns=list(model.expected_columns))
        probabilities = _compute_positive_scores(model.pipeline, X)
        raw_predictions = np.asarray(model.pipeline.predict(X)).astype(int)
        return raw_predictions.tolist(), [float(p) for p in probabilities], model
