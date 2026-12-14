"""Tests unitaires et d'intégration de l'historique des entraînements MLflow (GET /train/history)."""

from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import mlflow
from fastapi.testclient import TestClient
from mlflow.exceptions import MlflowException
from mlflow.tracking import MlflowClient

from api.config import Settings
from api.main import create_app
from tests.test_api import InMemoryRepository
from tests.test_training import _synthetic_hwc_dataframe


class TrainingHistoryEndpointTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

        self.dataset_path = self.tmp / "hwc_sample.csv"
        _synthetic_hwc_dataframe(n_stars=30).to_csv(self.dataset_path, index=False)

        self.tracking_uri = f"sqlite:///{(self.tmp / 'mlflow.db').as_posix()}"
        self.client = MlflowClient(tracking_uri=self.tracking_uri)
        self.settings = Settings(
            _env_file=None,
            mlflow_tracking_uri=self.tracking_uri,
            mlflow_experiment_name="eve-habitabilite",
            mlflow_model_name="eve-history-classifier",
            mlflow_model_alias="champion",
            local_model_path=None,
            database_url=None,
            training_data_dir=str(self.tmp),
            training_default_dataset="hwc_sample.csv",
            training_default_model_id="rf",
            training_metric_name="ap",
            training_metric_threshold=0.80,
        )

    def tearDown(self) -> None:
        mlflow.set_tracking_uri(None)

    def _seed_notebook_runs(self) -> tuple[str, str, str]:
        """Crée une expérience 'EVE' contenant 2 variantes + 1 run final du notebook 08."""
        exp_id = self.client.create_experiment(
            "EVE", artifact_location=(self.tmp / "mlruns_nb").as_uri()
        )

        # Variante 1 : hist (arbres)
        r_hist = self.client.create_run(
            exp_id,
            run_name="EVE-variante-hist",
            tags={"eve_kind": "variant", "eve_variant_id": "hist", "eve_source": "notebook_08"},
        )
        self.client.log_param(r_hist.info.run_id, "variante_id", "hist")
        self.client.log_param(r_hist.info.run_id, "nom", "Gradient boosting")
        self.client.log_param(r_hist.info.run_id, "famille", "arbres")
        self.client.log_param(r_hist.info.run_id, "jeu_variables", "app")
        self.client.log_param(r_hist.info.run_id, "transformation", "brut")
        self.client.log_param(r_hist.info.run_id, "seuil_reference", "0.5")
        self.client.log_param(r_hist.info.run_id, "hyperparam_max_iter", "140")
        self.client.log_metric(r_hist.info.run_id, "ap_cv_moyenne", 0.9604)
        self.client.log_metric(r_hist.info.run_id, "ap_cv_ecart_type", 0.021)
        self.client.log_metric(r_hist.info.run_id, "f1_seuil_reference", 0.88)
        self.client.log_metric(r_hist.info.run_id, "precision_seuil_reference", 0.85)
        self.client.log_metric(r_hist.info.run_id, "rappel_seuil_reference", 0.91)
        self.client.set_terminated(r_hist.info.run_id)
        time.sleep(0.01)

        # Variante 2 : mlp (neurones)
        r_mlp = self.client.create_run(
            exp_id,
            run_name="EVE-variante-mlp",
            tags={"eve_kind": "variant", "eve_variant_id": "mlp"},
        )
        self.client.log_param(r_mlp.info.run_id, "variante_id", "mlp")
        self.client.log_param(r_mlp.info.run_id, "nom", "MLP scikit-learn")
        self.client.log_param(r_mlp.info.run_id, "famille", "neurones")
        self.client.log_param(r_mlp.info.run_id, "jeu_variables", "app")
        self.client.log_param(r_mlp.info.run_id, "hyperparam_alpha", "0.002")
        self.client.log_metric(r_mlp.info.run_id, "ap_cv_moyenne", 0.8035)
        self.client.log_metric(r_mlp.info.run_id, "f1_seuil_reference", 0.72)
        self.client.set_terminated(r_mlp.info.run_id)
        time.sleep(0.01)

        # Run final notebook 08 pour hist (sans param famille -> doit être enrichi)
        r_final = self.client.create_run(
            exp_id,
            run_name="EVE-final-test",
            tags={"eve_kind": "final", "eve_variant_id": "hist"},
        )
        self.client.log_param(r_final.info.run_id, "variante_id", "hist")
        self.client.log_param(r_final.info.run_id, "modele_retenu", "Gradient boosting")
        self.client.log_param(r_final.info.run_id, "seuil_final", "0.48")
        self.client.log_metric(r_final.info.run_id, "test_ap", 0.9912)
        self.client.log_metric(r_final.info.run_id, "test_f1", 0.93)
        self.client.log_metric(r_final.info.run_id, "test_roc_auc", 0.998)
        self.client.log_metric(r_final.info.run_id, "test_rappel", 0.95)
        self.client.set_terminated(r_final.info.run_id)

        return r_hist.info.run_id, r_mlp.info.run_id, r_final.info.run_id

    def test_history_combines_api_train_and_notebook_runs_with_filters(self) -> None:
        r_hist_id, r_mlp_id, r_final_id = self._seed_notebook_runs()
        repo = InMemoryRepository(status="ok")
        app = create_app(settings=self.settings, repository=repo)

        with TestClient(app) as client:
            # 1. Entraîne rf (promu -> @champion v1) puis dummy (refusé)
            r_rf = client.post(
                "/train",
                json={"dataset_path": "hwc_sample.csv", "model_id": "rf", "metric_threshold": 0.80},
            )
            self.assertEqual(r_rf.status_code, 200, r_rf.text)
            rf_run_id = r_rf.json()["run_id"]

            r_dummy = client.post(
                "/train",
                json={"dataset_path": "hwc_sample.csv", "model_id": "dummy", "metric_threshold": 0.80},
            )
            self.assertEqual(r_dummy.status_code, 200, r_dummy.text)
            dummy_run_id = r_dummy.json()["run_id"]

            # 2. GET /train/history sans filtre -> les 5 runs des 2 expériences
            resp = client.get("/train/history")
            self.assertEqual(resp.status_code, 200, resp.text)
            body = resp.json()

            self.assertEqual(body["total"], 5)
            self.assertEqual(body["total_all_runs"], 5)
            self.assertEqual(body["active_model_version"], "1")
            self.assertEqual(body["active_run_id"], rf_run_id)
            self.assertCountEqual(body["experiments"], ["EVE", "eve-habitabilite"])
            self.assertCountEqual(body["available_models"], ["dummy", "hist", "mlp", "rf"])
            self.assertCountEqual(body["available_families"], ["arbres", "lineaires", "neurones"])
            self.assertCountEqual(body["available_sources"], ["api_train", "notebook_08"])

            by_id = {item["run_id"]: item for item in body["items"]}
            self.assertTrue(by_id[rf_run_id]["is_active_champion"])
            self.assertTrue(by_id[rf_run_id]["promoted"])
            self.assertEqual(by_id[rf_run_id]["registered_version"], "1")
            self.assertIn("champion", by_id[rf_run_id]["model_aliases"])
            self.assertIn("n_estimators", by_id[rf_run_id]["hyperparameters"])

            self.assertFalse(by_id[dummy_run_id]["promoted"])
            self.assertFalse(by_id[dummy_run_id]["is_active_champion"])
            self.assertIsNone(by_id[dummy_run_id]["registered_version"])

            # Vérifie la normalisation des runs notebook 08
            self.assertEqual(by_id[r_hist_id]["source"], "notebook_08")
            self.assertAlmostEqual(by_id[r_hist_id]["ap_cv"], 0.9604, places=4)
            self.assertAlmostEqual(by_id[r_hist_id]["recall"], 0.91, places=4)
            self.assertEqual(by_id[r_hist_id]["hyperparameters"]["max_iter"], "140")

            # Run final NB08 enrichi avec family/feature_set depuis la variante hist
            self.assertEqual(by_id[r_final_id]["family"], "arbres")
            self.assertEqual(by_id[r_final_id]["feature_set"], "app")
            self.assertAlmostEqual(by_id[r_final_id]["test_ap"], 0.9912, places=4)
            self.assertAlmostEqual(by_id[r_final_id]["test_recall"], 0.95, places=4)

            # Vérifie la synthèse agrégée par modèle
            summary_by_model = {m["model_id"]: m for m in body["models_summary"]}
            self.assertEqual(summary_by_model["hist"]["runs_count"], 2)
            self.assertAlmostEqual(summary_by_model["hist"]["best_ap_cv"], 0.9604, places=4)
            self.assertAlmostEqual(summary_by_model["hist"]["best_test_ap"], 0.9912, places=4)
            self.assertTrue(summary_by_model["rf"]["has_active_champion"])
            self.assertEqual(summary_by_model["rf"]["promoted_count"], 1)

            # 3. Filtres individuels
            r_only_promoted = client.get("/train/history?promoted_only=true").json()
            self.assertEqual(r_only_promoted["total"], 1)
            self.assertEqual(r_only_promoted["items"][0]["run_id"], rf_run_id)

            r_family = client.get("/train/history?family=neurones").json()
            self.assertEqual(r_family["total"], 1)
            self.assertEqual(r_family["items"][0]["run_id"], r_mlp_id)

            r_source = client.get("/train/history?source=api_train").json()
            self.assertEqual(r_source["total"], 2)

            r_exp = client.get("/train/history?experiment_name=EVE").json()
            self.assertEqual(r_exp["total"], 3)

            r_model = client.get("/train/history?model_id=hist").json()
            self.assertEqual(r_model["total"], 2)

            # 4. Pagination
            r_page = client.get("/train/history?limit=2&offset=1").json()
            self.assertEqual(r_page["total"], 5)
            self.assertEqual(len(r_page["items"]), 2)
            self.assertEqual(r_page["offset"], 1)

    def test_history_returns_503_when_sqlite_missing(self) -> None:
        missing_settings = self.settings.model_copy(
            update={"mlflow_tracking_uri": f"sqlite:///{(self.tmp / 'absent.db').as_posix()}"}
        )
        app = create_app(settings=missing_settings, repository=InMemoryRepository(status="ok"))
        with TestClient(app) as client:
            resp = client.get("/train/history")
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.json()["error_code"], "DEPENDENCY_UNAVAILABLE")

    def test_history_returns_503_when_mlflow_raises(self) -> None:
        app = create_app(settings=self.settings, repository=InMemoryRepository(status="ok"))
        with mock.patch.object(
            MlflowClient,
            "search_experiments",
            side_effect=MlflowException("MLflow down"),
        ):
            with TestClient(app) as client:
                resp = client.get("/train/history")
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.json()["error_code"], "DEPENDENCY_UNAVAILABLE")


if __name__ == "__main__":
    unittest.main()
