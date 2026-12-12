"""Chargement du modèle par l'API depuis un MLflow local (runs du notebook 08)."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import joblib
import mlflow
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
from mlflow.exceptions import MlflowException
from mlflow.tracking import MlflowClient
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.model_selection import FixedThresholdClassifier
from sklearn.pipeline import Pipeline

from api.config import Settings
from api.main import create_app
from api.model_manager import NOTEBOOK_FINAL_ALIAS, ModelManager

COLONNES = [
    "planete_rayon_terre",
    "planete_masse_terre",
    "planete_flux_recu_terre",
    "etoile_temperature_k",
]


def _pipeline() -> Pipeline:
    X = pd.DataFrame(
        {
            "planete_rayon_terre": [1.0, 1.05, 1.15, 0.95, 11.2, 8.5, 4.0, 12.0],
            "planete_masse_terre": [1.0, 1.1, 1.6, 0.85, 317.8, 95.0, 15.0, 400.0],
            "planete_flux_recu_terre": [1.0, 0.68, 0.35, 1.1, 50.0, 120.0, 0.01, 500.0],
            "etoile_temperature_k": [5778.0, 2900.0, 3755.0, 5200.0, 6200.0, 7500.0, 3000.0, 8000.0],
        }
    )
    y = np.array([1, 1, 1, 1, 0, 0, 0, 0])
    rf = RandomForestClassifier(n_estimators=10, random_state=0)
    pipeline = Pipeline(
        [
            ("imputation", SimpleImputer(strategy="median")),
            ("modele", FixedThresholdClassifier(rf, threshold=0.42, pos_label=1)),
        ]
    )
    return pipeline.fit(X, y)


class MLflowFinalRunLoadingTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.tracking_uri = f"sqlite:///{(self.tmp / 'mlflow.db').as_posix()}"
        self.client = MlflowClient(tracking_uri=self.tracking_uri)
        self.experiment_id = self.client.create_experiment(
            "EVE", artifact_location=(self.tmp / "mlruns").as_uri()
        )
        self.settings = Settings(
            _env_file=None,
            mlflow_tracking_uri=self.tracking_uri,
            mlflow_experiment_name="EVE",
            local_model_path=None,
            database_url=None,
        )

    def tearDown(self) -> None:
        mlflow.set_tracking_uri(None)
        self._tmp.cleanup()

    def _log_final_run(self, *, kind: str = "final", corrupt_sha: bool = False) -> str:
        """Reproduit la cellule MLflow du notebook 08 pour le run final."""
        livraison = self.tmp / f"livraison-{kind}-{corrupt_sha}"
        livraison.mkdir()
        pipeline_path = livraison / "pipeline.joblib"
        joblib.dump(_pipeline(), pipeline_path)
        sha = hashlib.sha256(pipeline_path.read_bytes()).hexdigest()
        meta = {
            "id": "rf",
            "jeu_variables": "app",
            "colonnes_attendues": COLONNES,
            "seuil": 0.42,
            "sha256_pipeline": "0" * 64 if corrupt_sha else sha,
        }
        (livraison / "metadonnees.json").write_text(json.dumps(meta), encoding="utf-8")

        run = self.client.create_run(self.experiment_id, run_name=f"EVE-{kind}", tags={"eve_kind": kind})
        run_id = run.info.run_id
        self.client.log_artifact(run_id, str(pipeline_path), artifact_path="livraison")
        self.client.log_artifact(run_id, str(livraison / "metadonnees.json"), artifact_path="livraison")
        self.client.set_terminated(run_id)
        return run_id

    def test_api_serves_latest_final_run(self) -> None:
        self._log_final_run(kind="variant")
        run_id = self._log_final_run()

        app = create_app(settings=self.settings)
        with TestClient(app) as client:
            info = client.get("/model/info")
            self.assertEqual(info.status_code, 200, info.text)
            body = info.json()
            self.assertEqual(body["source"], f"runs:/{run_id}/livraison/pipeline.joblib")
            self.assertEqual(body["version"], f"rf@run-{run_id[:8]}")
            self.assertEqual(body["feature_set"], "app")
            # Hors Registry : le modèle ne doit pas se présenter comme @champion.
            self.assertEqual(body["alias"], NOTEBOOK_FINAL_ALIAS)
            self.assertAlmostEqual(body["decision_threshold"], 0.42)

            health = client.get("/health").json()
            self.assertEqual(health["services"]["mlflow"], "ok")

            payload = {
                "planete_nom": "Proxima Cen b",
                "etoile_nom": "Proxima Cen",
                "planete_rayon_terre": 1.03,
                "planete_masse_terre": 1.07,
                "planete_flux_recu_terre": 0.68,
                "etoile_temperature_k": 2900.0,
            }
            pred = client.post("/predict", json=payload)
            self.assertEqual(pred.status_code, 200, pred.text)

    def test_rejects_pipeline_whose_sha_does_not_match_metadata(self) -> None:
        self._log_final_run(corrupt_sha=True)
        self.assertIsNone(ModelManager(self.settings).load_active_model())

    def test_falls_back_to_older_final_run_when_newest_is_invalid(self) -> None:
        valid_run_id = self._log_final_run()
        time.sleep(0.01)  # start_time distinct pour un tri déterministe
        self._log_final_run(corrupt_sha=True)
        loaded = ModelManager(self.settings).load_active_model()
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.source, f"runs:/{valid_run_id}/livraison/pipeline.joblib")

    def test_registry_error_does_not_fall_back_to_notebook_run(self) -> None:
        self._log_final_run()
        error = MlflowException("Registry indisponible", error_code="INTERNAL_ERROR")
        with mock.patch.object(MlflowClient, "get_model_version_by_alias", side_effect=error):
            self.assertIsNone(ModelManager(self.settings).load_active_model())

    def test_no_final_run_leaves_api_degraded(self) -> None:
        self._log_final_run(kind="variant")
        self.assertIsNone(ModelManager(self.settings).load_active_model())

    def test_health_unavailable_when_sqlite_file_missing(self) -> None:
        settings = self.settings.model_copy(
            update={"mlflow_tracking_uri": f"sqlite:///{(self.tmp / 'absent.db').as_posix()}"}
        )
        self.assertEqual(ModelManager(settings).mlflow_health_status(), "unavailable")


if __name__ == "__main__":
    unittest.main()
