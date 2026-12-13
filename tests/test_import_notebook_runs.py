"""Import des runs MLflow du notebook 08 vers un autre serveur MLflow."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import mlflow
from mlflow.tracking import MlflowClient

from training.import_notebook_runs import IMPORT_TAG, SOURCE_TAG, import_runs


class ImportNotebookRunsTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.source_uri = f"sqlite:///{(self.tmp / 'source.db').as_posix()}"
        self.dest_uri = f"sqlite:///{(self.tmp / 'dest.db').as_posix()}"
        self.source = MlflowClient(tracking_uri=self.source_uri)
        self.dest = MlflowClient(tracking_uri=self.dest_uri)
        self.dest.create_experiment("EVE", artifact_location=(self.tmp / "dest_artifacts").as_uri())

        # Artefacts écrits sous "machine-carlos/mlruns", puis le dossier est déplacé pour
        # simuler un mlflow.db aux chemins absolus d'une autre machine.
        source_mlruns = self.tmp / "machine-carlos" / "mlruns"
        experiment_id = self.source.create_experiment("EVE", artifact_location=(source_mlruns / "1").as_uri())
        run = self.source.create_run(experiment_id, run_name="EVE-final", tags={"eve_kind": "final", "mlflow.user": "carlos"})
        self.source_run_id = run.info.run_id
        self.source.log_param(self.source_run_id, "variante_id", "rf")
        self.source.log_metric(self.source_run_id, "test_ap", 0.9, step=0)
        self.source.log_metric(self.source_run_id, "test_ap", 1.0, step=1)
        livraison = self.tmp / "livraison"
        livraison.mkdir()
        (livraison / "metadonnees.json").write_text('{"id": "rf"}', encoding="utf-8")
        self.source.log_artifact(self.source_run_id, str(livraison / "metadonnees.json"), artifact_path="livraison")
        self.source.set_terminated(self.source_run_id)

        self.moved_mlruns = self.tmp / "ailleurs" / "mlruns"
        self.moved_mlruns.parent.mkdir()
        source_mlruns.rename(self.moved_mlruns)

    def tearDown(self) -> None:
        mlflow.set_tracking_uri(None)
        self._tmp.cleanup()

    def _import(self) -> dict[str, int]:
        return import_runs(
            source_uri=self.source_uri,
            dest_uri=self.dest_uri,
            experiment_name="EVE",
            mlruns_dirs=[self.moved_mlruns],
        )

    def test_copies_run_with_tags_params_metric_history_and_artifacts(self) -> None:
        self.assertEqual(self._import(), {"imported": 1, "skipped": 0})

        experiment = self.dest.get_experiment_by_name("EVE")
        (copied,) = self.dest.search_runs([experiment.experiment_id])
        self.assertEqual(copied.info.run_name, "EVE-final")
        self.assertEqual(copied.info.status, "FINISHED")
        self.assertEqual(copied.data.tags["eve_kind"], "final")
        self.assertEqual(copied.data.tags["mlflow.user"], "carlos")
        self.assertEqual(copied.data.tags[IMPORT_TAG], self.source_run_id)
        self.assertEqual(copied.data.tags[SOURCE_TAG], "notebook_08")
        self.assertEqual(copied.data.params["variante_id"], "rf")
        history = self.dest.get_metric_history(copied.info.run_id, "test_ap")
        self.assertEqual([(m.step, m.value) for m in history], [(0, 0.9), (1, 1.0)])
        artifacts = [a.path for a in self.dest.list_artifacts(copied.info.run_id, "livraison")]
        self.assertEqual(artifacts, ["livraison/metadonnees.json"])

    def test_second_import_is_idempotent(self) -> None:
        self._import()
        self.assertEqual(self._import(), {"imported": 0, "skipped": 1})
        experiment = self.dest.get_experiment_by_name("EVE")
        self.assertEqual(len(self.dest.search_runs([experiment.experiment_id])), 1)

    def test_missing_source_experiment_imports_nothing(self) -> None:
        result = import_runs(source_uri=self.source_uri, dest_uri=self.dest_uri, experiment_name="absente")
        self.assertEqual(result, {"imported": 0, "skipped": 0})


if __name__ == "__main__":
    unittest.main()
