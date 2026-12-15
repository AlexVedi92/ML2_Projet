"""Tests unitaires et d'intégration de l'API FastAPI EVE."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.model_selection import FixedThresholdClassifier
from sklearn.pipeline import Pipeline

from api.config import Settings
from api.main import create_app
from api.model_manager import LoadedModel, ModelManager
from api.schemas import FEATURES_APP, utc_now


def _build_fitted_pipeline(threshold: float = 0.4967) -> Pipeline:
    """Construit une vraie Pipeline scikit-learn avec FixedThresholdClassifier."""
    X = pd.DataFrame(
        {
            "planete_rayon_terre": [1.0, 1.05, 1.15, 0.95, 11.2, 8.5, 4.0, 12.0],
            "planete_masse_terre": [1.0, 1.1, 1.6, 0.85, 317.8, 95.0, 15.0, 400.0],
            "planete_flux_recu_terre": [1.0, 0.68, 0.35, 1.1, 50.0, 120.0, 0.01, 500.0],
            "etoile_temperature_k": [5778.0, 2900.0, 3755.0, 5200.0, 6200.0, 7500.0, 3000.0, 8000.0],
        }
    )
    y = np.array([1, 1, 1, 1, 0, 0, 0, 0])
    rf = RandomForestClassifier(n_estimators=20, class_weight="balanced", random_state=42)
    pipeline = Pipeline(
        [
            ("imputation", SimpleImputer(strategy="median")),
            ("modele", FixedThresholdClassifier(rf, threshold=threshold, pos_label=1)),
        ]
    )
    pipeline.fit(X, y)
    return pipeline


class InMemoryRepository:
    """Doublure en mémoire du contrat InferenceRepository (src/db/)."""

    def __init__(self, status: str = "ok") -> None:
        self.status = status
        self.schema_initialized = False
        self.records: list[dict[str, Any]] = []

    def init_schema(self) -> None:
        self.schema_initialized = True

    def health_status(self) -> str:
        return self.status

    def save_inference(self, record: dict[str, Any]) -> None:
        self.records.append(record)

    def list_inferences(self, limit: int = 50, offset: int = 0) -> tuple[list[dict[str, Any]], int]:
        ordered = list(reversed(self.records))
        return ordered[offset : offset + limit], len(ordered)


class StubTrainingRunner:
    """Doublure du contrat TrainingPipelineRunner (src/training/)."""

    def __init__(self, metric_value: float, registered_version: str = "2") -> None:
        self.metric_value = metric_value
        self.registered_version = registered_version
        self.calls: list[dict[str, Any]] = []

    def run(
        self,
        *,
        dataset_path: Path,
        model_id: str,
        metric_name: str,
        metric_threshold: float,
    ) -> dict[str, Any]:
        self.calls.append(
            {
                "dataset_path": dataset_path,
                "model_id": model_id,
                "metric_name": metric_name,
                "metric_threshold": metric_threshold,
            }
        )
        promoted = self.metric_value >= metric_threshold
        return {
            "promoted": promoted,
            "run_id": "run-test-123456",
            "model_id": model_id,
            "feature_set": "app",
            "metric_name": metric_name,
            "metric_value": self.metric_value,
            "decision_threshold": 0.4967,
            "metrics": {
                "ap": self.metric_value,
                "f1": 0.9381 if promoted else 0.4,
                "roc_auc": 0.99 if promoted else 0.7,
                "precision": 0.93 if promoted else 0.4,
                "rappel": 0.95 if promoted else 0.4,
            },
            "registered_version": self.registered_version if promoted else None,
        }


class APITest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmpdir.cleanup)
        self.tmp_path = Path(self._tmpdir.name)
        self.dataset_file = self.tmp_path / "data.csv"
        self.dataset_file.write_text("P_NAME,P_RADIUS\nTerre,1.0\n", encoding="utf-8")

        self.settings = Settings(
            training_data_dir=str(self.tmp_path),
            training_default_dataset="data.csv",
            training_default_model_id="rf",
            training_metric_name="ap",
            training_metric_threshold=0.85,
            mlflow_tracking_uri=None,
            database_url=None,
        )
        self.pipeline = _build_fitted_pipeline(threshold=0.4967)
        self.loaded_model = LoadedModel(
            pipeline=self.pipeline,
            name=self.settings.mlflow_model_name,
            alias=self.settings.mlflow_model_alias,
            version="1",
            source="models:/eve-habitable-classifier@champion",
            expected_columns=FEATURES_APP,
            feature_set="app",
            decision_threshold=0.4967,
            loaded_at=utc_now(),
        )
        self.valid_minimal_payload = {
            "planete_nom": "Proxima Cen b",
            "etoile_nom": "Proxima Cen",
            "planete_rayon_terre": 1.03,
            "planete_masse_terre": 1.07,
            "planete_flux_recu_terre": 0.68,
            "etoile_temperature_k": 2900.0,
        }

    def _make_client(
        self,
        *,
        settings: Settings | None = None,
        initial_model: LoadedModel | None = None,
        with_model: bool = True,
        repo: InMemoryRepository | None = None,
        runner: Any = None,
        mlflow_status: str = "ok",
    ) -> tuple[TestClient, ModelManager, InMemoryRepository]:
        cfg = settings or self.settings
        manager = ModelManager(cfg, initial_model=initial_model if initial_model is not None else (self.loaded_model if with_model else None))
        manager.mlflow_health_status = lambda: mlflow_status  # type: ignore[method-assign]
        repository = repo or InMemoryRepository(status="ok")
        app = create_app(
            settings=cfg,
            model_manager=manager,
            repository=repository,
            training_runner=runner,
        )
        return TestClient(app), manager, repository

    # ------------------------------------------------------------------
    # GET /health
    # ------------------------------------------------------------------
    def test_health_healthy_when_dependencies_and_model_ready(self) -> None:
        client, _, _ = self._make_client(mlflow_status="ok")
        with client:
            resp = client.get("/health")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["status"], "healthy")
        self.assertEqual(body["services"], {"api": "ok", "database": "ok", "mlflow": "ok"})
        self.assertTrue(body["model"]["loaded"])
        self.assertEqual(body["model"]["version"], "1")

    def test_health_degraded_200_when_no_model_loaded(self) -> None:
        client, _, _ = self._make_client(with_model=False, mlflow_status="ok")
        with client:
            resp = client.get("/health")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["status"], "degraded")
        self.assertFalse(body["model"]["loaded"])

    def test_health_503_when_database_or_mlflow_unavailable(self) -> None:
        client_db, _, _ = self._make_client(repo=InMemoryRepository(status="unavailable"))
        with client_db:
            resp_db = client_db.get("/health")
        self.assertEqual(resp_db.status_code, 503)
        self.assertEqual(resp_db.json()["status"], "unhealthy")

        client_mlflow, _, _ = self._make_client(mlflow_status="unavailable")
        with client_mlflow:
            resp_mlflow = client_mlflow.get("/health")
        self.assertEqual(resp_mlflow.status_code, 503)
        self.assertEqual(resp_mlflow.json()["status"], "unhealthy")

    # ------------------------------------------------------------------
    # POST /predict
    # ------------------------------------------------------------------
    def test_predict_minimal_and_persists_inference(self) -> None:
        client, _, repo = self._make_client()
        with client:
            resp = client.post("/predict", json=self.valid_minimal_payload)
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertIn(body["prediction"], (0, 1))
        self.assertEqual(body["model_version"], "1")
        self.assertEqual(body["model_alias"], "champion")
        self.assertEqual(body["planete_nom"], "Proxima Cen b")
        self.assertAlmostEqual(body["decision_threshold"], 0.4967, places=4)
        self.assertGreaterEqual(body["latency_ms"], 0.0)

        # Vérifie la persistance en base
        self.assertEqual(len(repo.records), 1)
        saved = repo.records[0]
        self.assertEqual(saved["id"], body["inference_id"])
        self.assertEqual(saved["model_version"], "1")
        self.assertEqual(saved["status"], "success")

    def test_predict_full_ui_payload_ignores_target_and_accepts_extended_spectral(self) -> None:
        payload = {
            **self.valid_minimal_payload,
            "habitabilite_classe": 2,
            "est_habitable": 1,
            "planete_densite_terre": 0.98,
            "etoile_type_spectral": "bd",  # minuscule -> normalisé en BD
            "etoile_age_gyr": 0.0,
            "masse_origine": "minimale_msini",
            "masse_est_une_borne": 0,
            "excentricite_est_une_borne": 0,
            "age_est_une_borne": 0,
        }
        client, _, repo = self._make_client()
        with client:
            resp = client.post("/predict", json=payload)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(repo.records[0]["input_data"]["etoile_type_spectral"], "BD")
        self.assertNotIn("est_habitable", repo.records[0]["input_data"])
        self.assertNotIn("habitabilite_classe", repo.records[0]["input_data"])

    def test_predict_validation_errors_return_422_envelope(self) -> None:
        client, _, _ = self._make_client()
        invalid_cases = [
            {"planete_rayon_terre": 1.0},  # champs obligatoires manquants
            {**self.valid_minimal_payload, "planete_rayon_terre": -2.0},  # rayon négatif
            {**self.valid_minimal_payload, "planete_excentricite": 1.0},  # excentricité >= 1
            {**self.valid_minimal_payload, "etoile_type_spectral": "Z"},  # type spectral inconnu
        ]
        with client:
            for invalid in invalid_cases:
                resp = client.post("/predict", json=invalid)
                self.assertEqual(resp.status_code, 422)
                body = resp.json()
                self.assertEqual(body["error_code"], "VALIDATION_ERROR")
                self.assertTrue(len(body["details"]) >= 1)
                self.assertIn("timestamp", body)

    def test_predict_rejects_nan_in_raw_json(self) -> None:
        client, _, _ = self._make_client()
        raw_body = (
            '{"planete_rayon_terre": NaN, "planete_masse_terre": 1.0, '
            '"planete_flux_recu_terre": 1.0, "etoile_temperature_k": 5778.0}'
        )
        with client:
            resp = client.post("/predict", content=raw_body, headers={"Content-Type": "application/json"})
        self.assertEqual(resp.status_code, 422)
        self.assertEqual(resp.json()["error_code"], "VALIDATION_ERROR")

    def test_predict_returns_503_when_no_model_loaded(self) -> None:
        client, _, _ = self._make_client(with_model=False)
        with client:
            resp = client.post("/predict", json=self.valid_minimal_payload)
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.json()["error_code"], "MODEL_NOT_READY")

    # ------------------------------------------------------------------
    # POST /predict/file
    # ------------------------------------------------------------------
    def test_predict_file_csv_with_legacy_hwc_columns(self) -> None:
        csv_content = (
            "P_NAME,S_NAME,P_RADIUS,P_MASS,P_FLUX,S_TEMPERATURE,P_MASS_ORIGIN\n"
            "Proxima Cen b,Proxima Cen,1.03,1.07,0.68,2900,Msini\n"
            "Bad Planet,Bad Star,-5.0,1.0,1.0,5000,Mass\n"
        ).encode("utf-8")
        client, _, repo = self._make_client()
        with client:
            resp = client.post(
                "/predict/file",
                files={"file": ("catalog.csv", io.BytesIO(csv_content), "text/csv")},
            )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["total_rows"], 2)
        self.assertEqual(body["succeeded"], 1)
        self.assertEqual(body["failed"], 1)
        self.assertEqual(body["results"][0]["status"], "success")
        self.assertEqual(body["results"][1]["status"], "error")
        self.assertEqual(len(repo.records), 1)

    def test_predict_file_rejects_unsupported_extension(self) -> None:
        client, _, _ = self._make_client()
        with client:
            resp = client.post(
                "/predict/file",
                files={"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")},
            )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["error_code"], "INVALID_FILE_FORMAT")

    # ------------------------------------------------------------------
    # POST /train
    # ------------------------------------------------------------------
    def test_train_promoted_triggers_model_reload(self) -> None:
        runner = StubTrainingRunner(metric_value=0.9765, registered_version="2")
        client, manager, _ = self._make_client(runner=runner)

        reloaded = {"called": False}

        def fake_reload() -> LoadedModel:
            reloaded["called"] = True
            updated = LoadedModel(
                pipeline=self.pipeline,
                name=self.settings.mlflow_model_name,
                alias="champion",
                version="2",
                source="models:/eve-habitable-classifier@champion",
                expected_columns=FEATURES_APP,
                feature_set="app",
                decision_threshold=0.4967,
                loaded_at=utc_now(),
            )
            manager.set_model(updated)
            return updated

        manager.reload = fake_reload  # type: ignore[method-assign]

        with client:
            resp = client.post("/train", json={"dataset_path": "data.csv", "model_id": "rf", "metric_threshold": 0.85})
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertTrue(body["promoted"])
        self.assertEqual(body["status"], "promoted")
        self.assertEqual(body["registered_version"], "2")
        self.assertEqual(body["active_model_version"], "2")
        self.assertIn("recall", body["metrics"])
        self.assertTrue(reloaded["called"])

    def test_train_rejected_keeps_active_model_unchanged(self) -> None:
        runner = StubTrainingRunner(metric_value=0.60, registered_version="2")
        client, manager, _ = self._make_client(runner=runner)
        reloaded = {"called": False}
        manager.reload = lambda: reloaded.__setitem__("called", True)  # type: ignore[method-assign]

        with client:
            resp = client.post("/train", json={"metric_threshold": 0.85})
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertFalse(body["promoted"])
        self.assertEqual(body["status"], "rejected")
        self.assertIsNone(body["registered_version"])
        self.assertEqual(body["active_model_version"], "1")
        self.assertFalse(reloaded["called"])

    def test_train_rejects_path_traversal(self) -> None:
        runner = StubTrainingRunner(metric_value=0.95)
        client, _, _ = self._make_client(runner=runner)
        with client:
            resp = client.post("/train", json={"dataset_path": "../etc/passwd"})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["error_code"], "INVALID_DATASET_PATH")

    def test_train_api_key_protection(self) -> None:
        secured_settings = self.settings.model_copy(update={"train_api_key": "secret-eve-key"})
        runner = StubTrainingRunner(metric_value=0.95)
        client, _, _ = self._make_client(settings=secured_settings, runner=runner)
        with client:
            r_missing = client.post("/train", json={})
            r_wrong = client.post("/train", json={}, headers={"X-API-Key": "wrong"})
            r_ok = client.post("/train", json={}, headers={"X-API-Key": "secret-eve-key"})
        self.assertEqual(r_missing.status_code, 401)
        self.assertEqual(r_missing.json()["error_code"], "UNAUTHORIZED")
        self.assertEqual(r_wrong.status_code, 403)
        self.assertEqual(r_wrong.json()["error_code"], "FORBIDDEN")
        self.assertEqual(r_ok.status_code, 200)

    def test_train_conflict_when_already_running(self) -> None:
        runner = StubTrainingRunner(metric_value=0.95)
        client, _, _ = self._make_client(runner=runner)
        with client:
            client.app.state.training_lock.acquire()
            try:
                resp = client.post("/train", json={})
            finally:
                client.app.state.training_lock.release()
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json()["error_code"], "TRAINING_IN_PROGRESS")

    def test_train_returns_503_when_training_module_not_connected(self) -> None:
        client, _, _ = self._make_client(runner=None)
        with client:
            resp = client.post("/train", json={})
            hist_resp = client.get("/train/history")
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.json()["error_code"], "DEPENDENCY_UNAVAILABLE")
        self.assertEqual(hist_resp.status_code, 503)
        self.assertEqual(hist_resp.json()["error_code"], "DEPENDENCY_UNAVAILABLE")

    # ------------------------------------------------------------------
    # Local joblib model loading & metadata routes
    # ------------------------------------------------------------------
    def test_local_model_path_loading_and_metadata_endpoints(self) -> None:
        model_dir = self.tmp_path / "exported_model"
        model_dir.mkdir()
        joblib.dump(self.pipeline, model_dir / "pipeline.joblib")
        (model_dir / "metadonnees.json").write_text(
            json.dumps(
                {
                    "id": "rf",
                    "jeu_variables": "app",
                    "colonnes_attendues": list(FEATURES_APP),
                    "seuil": 0.4967,
                }
            ),
            encoding="utf-8",
        )
        local_settings = self.settings.model_copy(update={"local_model_path": str(model_dir)})
        repo = InMemoryRepository(status="ok")
        app = create_app(settings=local_settings, repository=repo)
        with TestClient(app) as client:
            info_resp = client.get("/model/info")
            self.assertEqual(info_resp.status_code, 200)
            info = info_resp.json()
            self.assertEqual(info["version"], "rf")
            self.assertEqual(info["feature_set"], "app")
            self.assertEqual(info["expected_columns"], list(FEATURES_APP))

            pred_resp = client.post("/predict", json=self.valid_minimal_payload)
            self.assertEqual(pred_resp.status_code, 200)

            hist_resp = client.get("/inferences?limit=10&offset=0")
            self.assertEqual(hist_resp.status_code, 200)
            hist = hist_resp.json()
            self.assertEqual(hist["total"], 1)
            self.assertEqual(len(hist["items"]), 1)

    def test_ui_routes_serve_html_css_and_logo(self) -> None:
        client, _, _ = self._make_client()
        with client:
            html_resp = client.get("/")
            css_resp = client.get("/interface.css")
            logo_resp = client.get("/logo.svg")
            favicon_resp = client.get("/favicon.ico")
            apple_icon_resp = client.get("/apple-touch-icon.png")
        self.assertEqual(html_resp.status_code, 200)
        self.assertIn("Projet EVE", html_resp.text)
        self.assertIn("/predict", html_resp.text)
        self.assertIn('href="favicon.ico"', html_resp.text)
        self.assertIn('href="logo.svg"', html_resp.text)
        self.assertIn('href="apple-touch-icon.png"', html_resp.text)
        self.assertIn("/train/history", html_resp.text)
        self.assertIn("training-history-section", html_resp.text)
        self.assertEqual(css_resp.status_code, 200)
        self.assertIn("#bg-canvas", css_resp.text)
        self.assertEqual(logo_resp.status_code, 200)
        self.assertEqual(logo_resp.headers["content-type"], "image/svg+xml")
        self.assertEqual(favicon_resp.status_code, 200)
        self.assertEqual(favicon_resp.headers["content-type"], "image/x-icon")
        self.assertEqual(apple_icon_resp.status_code, 200)
        self.assertEqual(apple_icon_resp.headers["content-type"], "image/png")

    def test_ui_serves_wider_layout_and_sortable_tables(self) -> None:
        client, _, _ = self._make_client()
        with client:
            html_resp = client.get("/")
            css_resp = client.get("/interface.css")
        self.assertEqual(html_resp.status_code, 200)
        self.assertIn("max-w-[1440px]", html_resp.text)
        self.assertIn("sortFileTable", html_resp.text)
        self.assertIn("sortHistoryTable", html_resp.text)
        self.assertIn("resetFileTableSort", html_resp.text)
        self.assertIn("resetHistoryTableSort", html_resp.text)
        self.assertEqual(css_resp.status_code, 200)
        self.assertIn(".sort-th-btn", css_resp.text)
        self.assertIn('input[type="password"]', css_resp.text)

    def test_inferences_returns_503_when_repository_fails(self) -> None:
        repo = InMemoryRepository(status="ok")

        def broken_list(limit: int = 50, offset: int = 0) -> tuple[list[dict[str, Any]], int]:
            raise RuntimeError("connexion perdue")

        repo.list_inferences = broken_list  # type: ignore[method-assign]
        client, _, _ = self._make_client(repo=repo)
        with client:
            resp = client.get("/inferences")
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.json()["error_code"], "DEPENDENCY_UNAVAILABLE")


if __name__ == "__main__":
    unittest.main()
