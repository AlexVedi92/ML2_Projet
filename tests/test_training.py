"""Tests unitaires et d'intégration de la pipeline d'entraînement et de MLflow."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import mlflow
import pandas as pd
from fastapi.testclient import TestClient
from sklearn.dummy import DummyClassifier
from sklearn.pipeline import Pipeline

from api.config import Settings
from api.exceptions import APIError
from api.main import create_app
from tests.test_api import InMemoryRepository
from training.cleaning import clean_dataset, prepare_modeling_splits
from training.training import TrainingResult
from training.validation import (
    evaluate_champion_comparison,
    evaluate_promotion_decision,
    validate_and_promote,
)


def _synthetic_hwc_dataframe(n_stars: int = 24) -> pd.DataFrame:
    """Construit un mini catalogue brut HWC avec étoiles distinctes et deux classes."""
    rows: list[dict[str, object]] = []
    for i in range(n_stars):
        is_pos = i < 10
        star = f"Star-{i:02d}"
        for j in range(2):
            rows.append(
                {
                    "P_NAME": f"{star} {chr(ord('b') + j)}",
                    "S_NAME": star if i != 0 else " ",
                    "P_HABITABLE": (1 if i % 2 == 0 else 2) if (is_pos and j == 0) else 0,
                    "P_RADIUS": 1.05 if (is_pos and j == 0) else 8.5 + i * 0.2,
                    "P_MASS": 1.15 if (is_pos and j == 0) else 150.0 + i * 5.0,
                    "P_DENSITY": 0.98 if (is_pos and j == 0) else 0.4,
                    "P_GRAVITY": 1.02,
                    "P_ESCAPE": 1.03,
                    "P_PERIOD": 12.0 + i,
                    "P_SEMI_MAJOR_AXIS": 0.08 if is_pos else 0.9,
                    "P_ECCENTRICITY": -0.1 if (i == 3 and j == 1) else 0.03,
                    "P_FLUX": 0.85 if (is_pos and j == 0) else 90.0 + i * 3.0,
                    "P_TEMP_EQUIL": 250.0 if is_pos else 1100.0,
                    "S_MASS": 0.4 if is_pos else 1.2,
                    "S_RADIUS": 0.45 if is_pos else 1.3,
                    "S_TEMPERATURE": 3400.0 if (is_pos and j == 0) else 6100.0 + i * 10.0,
                    "S_LUMINOSITY": 0.03 if is_pos else 1.8,
                    "S_METALLICITY": 7.79 if (star == "TOI-1408") else 0.0,
                    "S_AGE": 25.0 if (i == 4 and j == 1) else 4.5,
                    "S_TYPE_TEMP": "M" if is_pos else "G",
                    "P_DETECTION": "Transit",
                    "P_MASS_ORIGIN": "Msini" if is_pos else "Mass",
                    "P_MASS_LIMIT": -1 if is_pos else 0,
                    "P_ECCENTRICITY_LIMIT": 0,
                    "S_AGE_LIMIT": 0,
                }
            )
    # Ajoute TOI-1408 pour vérifier la règle spécifique + une ligne cœur invalide à écarter
    rows.append(
        {
            **rows[-1],
            "P_NAME": "TOI-1408 b",
            "S_NAME": "TOI-1408",
            "P_HABITABLE": 0,
            "S_METALLICITY": 7.79,
        }
    )
    rows.append(
        {
            **rows[-1],
            "P_NAME": "Broken Planet b",
            "S_NAME": "Broken Star",
            "P_HABITABLE": 0,
            "P_RADIUS": -2.0,  # <= 0 -> NaN -> ligne cœur exclue
            "S_METALLICITY": 0.0,
        }
    )
    return pd.DataFrame(rows)


class CleaningAndValidationTest(unittest.TestCase):
    def test_clean_dataset_applies_physical_bounds_and_drops_incomplete_core(self) -> None:
        raw = _synthetic_hwc_dataframe()
        df_clean, stats = clean_dataset(raw)

        self.assertEqual(stats["rows_raw"], len(raw))
        self.assertEqual(stats["rows_dropped"], 1)
        self.assertNotIn("Broken Planet b", set(df_clean["planete_nom"]))

        # S_NAME vide reconstitué depuis P_NAME
        star0_rows = df_clean[df_clean["planete_nom"] == "Star-00 b"]
        self.assertEqual(star0_rows["etoile_nom"].iloc[0], "Star-00")

        # TOI-1408 métallicité aberrante (7.79) -> NaN
        toi = df_clean[df_clean["planete_nom"] == "TOI-1408 b"]
        self.assertTrue(pd.isna(toi["etoile_metallicite_dex"].iloc[0]))

        # Excentricité négative et âge > 13.8 -> NaN
        self.assertTrue(
            pd.isna(df_clean.loc[df_clean["planete_nom"] == "Star-03 c", "planete_excentricite"].iloc[0])
        )
        self.assertTrue(
            pd.isna(df_clean.loc[df_clean["planete_nom"] == "Star-04 c", "etoile_age_gyr"].iloc[0])
        )

        # Standardisation de masse_origine et valeur absolue des bornes
        self.assertEqual(star0_rows["masse_origine"].iloc[0], "minimale_msini")
        self.assertEqual(int(star0_rows["masse_est_une_borne"].iloc[0]), 1)

    def test_prepare_modeling_splits_prevents_star_leakage(self) -> None:
        df_clean, _ = clean_dataset(_synthetic_hwc_dataframe())
        train_df, test_df, cfg = prepare_modeling_splits(df_clean)

        self.assertFalse(set(train_df["etoile_nom"]) & set(test_df["etoile_nom"]))
        self.assertTrue(train_df.groupby("etoile_nom")["fold"].nunique().eq(1).all())
        self.assertEqual(cfg["tailles"], {"train": len(train_df), "test": len(test_df)})

    def test_parity_with_local_raw_dataset_if_present(self) -> None:
        raw_path = Path("ressources/raw/data.csv")
        if not raw_path.is_file():
            self.skipTest("ressources/raw/data.csv absent en local.")
        df_clean, stats = clean_dataset(pd.read_csv(raw_path))
        self.assertEqual(stats["rows_clean"], 5358)
        self.assertEqual(stats["positives_clean"], 70)
        self.assertEqual(len(df_clean), 5358)

    def test_training_package_imports_before_api(self) -> None:
        # Interpréteur neuf : `training` importé en premier ne doit pas boucler avec `api`.
        result = subprocess.run(
            [sys.executable, "-c", "import training; print(training.MLflowTrainingRunner.__name__)"],
            capture_output=True,
            text=True,
            env={**os.environ, "MLFLOW_DISABLE_AGENT_HINT": "1"},
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_evaluate_promotion_decision_boundaries(self) -> None:
        # Métrique à maximiser (ap) : au-dessus, à la limite, au-dessous
        self.assertTrue(evaluate_promotion_decision("ap", 0.90, 0.85))
        self.assertTrue(evaluate_promotion_decision("ap", 0.85, 0.85))
        self.assertFalse(evaluate_promotion_decision("ap", 0.8499, 0.85))

        # Métrique à minimiser (rmse) : au-dessous, à la limite, au-dessus
        self.assertTrue(evaluate_promotion_decision("rmse", 0.12, 0.15))
        self.assertTrue(evaluate_promotion_decision("rmse", 0.15, 0.15))
        self.assertFalse(evaluate_promotion_decision("rmse", 0.16, 0.15))

        with self.assertRaises(ValueError):
            evaluate_promotion_decision("ap", float("nan"), 0.85)

    def test_evaluate_champion_comparison_tie_promotes(self) -> None:
        self.assertTrue(evaluate_champion_comparison("ap", 0.95, 0.95))
        self.assertFalse(evaluate_champion_comparison("ap", 0.948, 0.976))
        self.assertTrue(evaluate_champion_comparison("ap", 0.98, 0.976))
        # Métrique à minimiser : plus bas = meilleur
        self.assertTrue(evaluate_champion_comparison("rmse", 0.10, 0.12))
        self.assertFalse(evaluate_champion_comparison("rmse", 0.13, 0.12))


def _fake_training_result(model_id: str, ap: float) -> TrainingResult:
    """Résultat d'entraînement minimal avec une AP imposée (contrôle exact de la décision)."""
    pipeline = Pipeline([("clf", DummyClassifier(strategy="prior"))])
    pipeline.fit(pd.DataFrame({"x": [0.0, 1.0, 2.0, 3.0]}), [0, 1, 0, 1])
    return TrainingResult(
        model_id=model_id,
        model_label=model_id,
        family="test",
        feature_set="app",
        transformation="aucune",
        expected_columns=["x"],
        decision_threshold=0.5,
        pipeline=pipeline,
        metrics={"ap": ap, "f1": 0.5},
        hyperparameters={},
    )


class ChallengerVsChampionTest(unittest.TestCase):
    """Règle de promotion : seuil ET au moins aussi bon que le @champion actuel."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.dataset_path = self.tmp / "hwc_sample.csv"
        self.dataset_path.write_text("x\n0\n", encoding="utf-8")
        self.tracking_uri = f"sqlite:///{(self.tmp / 'mlflow.db').as_posix()}"
        self.settings = Settings(
            _env_file=None,
            mlflow_tracking_uri=self.tracking_uri,
            mlflow_experiment_name="eve-test-champion",
            mlflow_model_name="eve-test-champion-classifier",
            mlflow_model_alias="champion",
            local_model_path=None,
            database_url=None,
        )
        self.client = mlflow.tracking.MlflowClient(tracking_uri=self.tracking_uri)

    def tearDown(self) -> None:
        mlflow.set_tracking_uri(None)

    def _train(self, model_id: str, ap: float, *, dataset_sha256: str = "sha-a") -> dict:
        return validate_and_promote(
            _fake_training_result(model_id, ap),
            settings=self.settings,
            dataset_path=self.dataset_path,
            dataset_sha256=dataset_sha256,
            cleaning_stats={"rows_raw": 4, "rows_clean": 4, "rows_dropped": 0},
            metric_name="ap",
            metric_threshold=0.85,
        )

    def _champion_version(self) -> str:
        return str(
            self.client.get_model_version_by_alias(
                self.settings.mlflow_model_name, self.settings.mlflow_model_alias
            ).version
        )

    def test_weaker_challenger_above_threshold_is_rejected_then_better_one_promoted(self) -> None:
        # 1. Aucun champion : règle du seuil seule -> rf promu v1
        first = self._train("rf", 0.976)
        self.assertTrue(first["promoted"])
        self.assertEqual(first["registered_version"], "1")
        self.assertEqual(first["champion_comparison"], "no_champion")
        self.assertIsNone(first["rejection_reason"])

        # 2. Challenger au-dessus du seuil mais moins bon que le champion -> refusé
        weaker = self._train("rf_etendu", 0.948)
        self.assertFalse(weaker["promoted"])
        self.assertEqual(weaker["rejection_reason"], "below_champion")
        self.assertEqual(weaker["champion_comparison"], "compared")
        self.assertEqual(weaker["champion_version"], "1")
        self.assertAlmostEqual(weaker["champion_metric_value"], 0.976)
        self.assertIsNone(weaker["registered_version"])
        self.assertEqual(weaker["active_model_version"], "1")
        self.assertEqual(self._champion_version(), "1")

        # Le refus reste tracé dans MLflow
        run = self.client.get_run(weaker["run_id"])
        self.assertEqual(run.data.metrics["promoted"], 0.0)
        self.assertAlmostEqual(run.data.metrics["champion_metric_value"], 0.976)
        self.assertEqual(run.data.params["champion_version"], "1")
        self.assertEqual(run.data.tags["eve_rejection_reason"], "below_champion")
        summary = mlflow.artifacts.load_dict(
            f"{run.info.artifact_uri}/training_summary.json"
        )
        self.assertEqual(summary["validation"]["rejection_reason"], "below_champion")
        self.assertEqual(summary["validation"]["champion_version"], "1")

        # 3. Sous le seuil : motif below_threshold, champion inchangé
        low = self._train("dummy", 0.10)
        self.assertFalse(low["promoted"])
        self.assertEqual(low["rejection_reason"], "below_threshold")
        self.assertEqual(self._champion_version(), "1")

        # 4. Égalité avec le champion (ré-entraînement du même modèle) -> promu v2
        tie = self._train("rf", 0.976)
        self.assertTrue(tie["promoted"])
        self.assertEqual(tie["registered_version"], "2")

        # 5. Meilleur challenger -> promu v3 et devient le champion
        better = self._train("hist", 0.99)
        self.assertTrue(better["promoted"])
        self.assertEqual(better["registered_version"], "3")
        self.assertEqual(better["champion_version"], "2")
        self.assertEqual(self._champion_version(), "3")

    def test_champion_on_other_dataset_falls_back_to_threshold(self) -> None:
        self._train("rf", 0.976, dataset_sha256="sha-a")
        other = self._train("rf_etendu", 0.948, dataset_sha256="sha-b")
        self.assertTrue(other["promoted"])
        self.assertEqual(other["champion_comparison"], "dataset_mismatch")
        self.assertIsNone(other["champion_metric_value"])
        self.assertEqual(self._champion_version(), "2")

    def test_champion_read_failure_falls_back_to_threshold(self) -> None:
        champion_run_id = self._train("rf", 0.976)["run_id"]
        real_get_run = mlflow.tracking.MlflowClient.get_run

        def failing_get_run(client, run_id):
            # Seule la lecture du run du champion échoue (MLflow appelle get_run ailleurs).
            if run_id == champion_run_id:
                raise ConnectionError("MLflow injoignable")
            return real_get_run(client, run_id)

        with mock.patch.object(
            mlflow.tracking.MlflowClient, "get_run", autospec=True, side_effect=failing_get_run
        ):
            with self.assertLogs("eve.training.validation", level="WARNING"):
                result = self._train("rf_etendu", 0.948)
        self.assertTrue(result["promoted"])
        self.assertEqual(result["champion_comparison"], "error")
        self.assertEqual(result["champion_version"], "1")

    def test_missing_tracking_uri_still_raises(self) -> None:
        self.settings = Settings(_env_file=None, mlflow_tracking_uri=None)
        with self.assertRaises(APIError):
            self._train("rf", 0.976)


class EndToEndTrainAndPredictTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

        self.dataset_path = self.tmp / "hwc_sample.csv"
        _synthetic_hwc_dataframe(n_stars=30).to_csv(self.dataset_path, index=False)

        self.tracking_uri = f"sqlite:///{(self.tmp / 'mlflow.db').as_posix()}"
        # Initialise la base SQLite MLflow vide (simule un serveur MLflow démarré sans modèle)
        mlflow.tracking.MlflowClient(tracking_uri=self.tracking_uri)
        self.settings = Settings(
            _env_file=None,
            mlflow_tracking_uri=self.tracking_uri,
            mlflow_experiment_name="eve-test-exp",
            mlflow_model_name="eve-test-classifier",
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

    def test_train_promotes_model_then_rejected_keeps_active_champion(self) -> None:
        repo = InMemoryRepository(status="ok")
        app = create_app(settings=self.settings, repository=repo)

        with TestClient(app) as client:
            # 1. Démarrage sans modèle : dégradé, /predict renvoie 503
            h1 = client.get("/health")
            self.assertEqual(h1.status_code, 200)
            self.assertEqual(h1.json()["status"], "degraded")

            # 2. Entraînement validé (rf >= 0.80) -> promotion + rechargement
            r_train_ok = client.post(
                "/train",
                json={"dataset_path": "hwc_sample.csv", "model_id": "rf", "metric_threshold": 0.80},
            )
            self.assertEqual(r_train_ok.status_code, 200, r_train_ok.text)
            body_ok = r_train_ok.json()
            self.assertTrue(body_ok["promoted"])
            self.assertEqual(body_ok["status"], "promoted")
            self.assertEqual(body_ok["registered_version"], "1")
            self.assertEqual(body_ok["active_model_version"], "1")
            self.assertGreaterEqual(body_ok["metric_value"], 0.80)

            # 3. /model/info et /predict utilisent maintenant la version 1 promue
            info = client.get("/model/info")
            self.assertEqual(info.status_code, 200)
            self.assertEqual(info.json()["version"], "1")

            pred = client.post(
                "/predict",
                json={
                    "planete_nom": "Testia b",
                    "etoile_nom": "Testia",
                    "planete_rayon_terre": 1.05,
                    "planete_masse_terre": 1.15,
                    "planete_flux_recu_terre": 0.85,
                    "etoile_temperature_k": 3400.0,
                },
            )
            self.assertEqual(pred.status_code, 200, pred.text)
            self.assertEqual(pred.json()["model_version"], "1")
            self.assertEqual(len(repo.records), 1)

            # 4. Entraînement sous le seuil (dummy < 0.80) -> rejeté, version 1 conservée
            r_train_ko = client.post(
                "/train",
                json={"dataset_path": "hwc_sample.csv", "model_id": "dummy", "metric_threshold": 0.80},
            )
            self.assertEqual(r_train_ko.status_code, 200, r_train_ko.text)
            body_ko = r_train_ko.json()
            self.assertFalse(body_ko["promoted"])
            self.assertEqual(body_ko["status"], "rejected")
            self.assertIsNone(body_ko["registered_version"])
            self.assertEqual(body_ko["active_model_version"], "1")
            self.assertEqual(body_ko["rejection_reason"], "below_threshold")
            self.assertEqual(body_ko["champion_version"], "1")
            self.assertIn("sous le seuil", body_ko["message"])

            # Le modèle actif reste v1
            self.assertEqual(client.get("/model/info").json()["version"], "1")

            # 5. Variante inconnue -> 422 VALIDATION_ERROR
            r_bad = client.post("/train", json={"model_id": "inconnu"})
            self.assertEqual(r_bad.status_code, 422)
            self.assertEqual(r_bad.json()["error_code"], "VALIDATION_ERROR")


if __name__ == "__main__":
    unittest.main()
