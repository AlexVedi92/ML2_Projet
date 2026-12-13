"""Importe les runs MLflow du notebook 08 (mlflow.db SQLite) dans un autre serveur MLflow.

Le notebook 08 trace ses runs dans ``sqlite:///mlflow.db`` avec des artefacts locaux
(``notebooks/modelisation/mlruns``). Le serveur MLflow de Docker Compose utilise son propre
backend PostgreSQL : ce script y recopie les runs (tags, paramètres, métriques, dates,
statut et artefacts) pour qu'ils soient visibles sur http://127.0.0.1:5000.

L'import est idempotent : chaque run copié porte le tag ``eve_imported_from_run_id`` et
n'est pas réimporté au lancement suivant.

Usage :
    uv run python -m training.import_notebook_runs --dest http://127.0.0.1:5000
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

from mlflow.entities import Metric, Param, RunTag
from mlflow.tracking import MlflowClient
from mlflow.utils.file_utils import local_file_uri_to_path

logger = logging.getLogger("eve.training.import_notebook_runs")

IMPORT_TAG = "eve_imported_from_run_id"
SOURCE_TAG = "eve_source"
SOURCE_VALUE = "notebook_08"
_BATCH_SIZE = 100  # limite MLflow par appel log_batch
_MLRUNS_MARKER = "mlruns"


def _chunks(items: Sequence[Any], size: int = _BATCH_SIZE) -> Iterable[Sequence[Any]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


def _sqlite_db_path(uri: str) -> Path | None:
    prefix = "sqlite:///"
    return Path(uri[len(prefix) :]) if uri.startswith(prefix) else None


def resolve_artifact_dir(artifact_uri: str, mlruns_dirs: Sequence[Path]) -> Path | None:
    """Retrouve le dossier d'artefacts local d'un run.

    Les chemins enregistrés par le notebook sont absolus (machine d'origine). S'ils
    n'existent pas ici (autre machine, conteneur Docker), on recolle la partie qui suit
    ``mlruns/`` sur chacun des dossiers ``mlruns`` candidats.
    """
    try:
        original = Path(local_file_uri_to_path(artifact_uri))
    except Exception:
        return None
    if original.is_dir():
        return original

    parts = original.parts
    if _MLRUNS_MARKER not in parts:
        return None
    index = len(parts) - 1 - parts[::-1].index(_MLRUNS_MARKER)
    suffix = Path(*parts[index + 1 :])
    for root in mlruns_dirs:
        candidate = root / suffix
        if candidate.is_dir():
            return candidate
    return None


def _already_imported(client: MlflowClient, experiment_id: str) -> set[str]:
    imported: set[str] = set()
    page_token = None
    while True:
        page = client.search_runs(
            experiment_ids=[experiment_id],
            filter_string=f"tags.{IMPORT_TAG} != ''",
            max_results=1000,
            page_token=page_token,
        )
        imported.update(run.data.tags[IMPORT_TAG] for run in page if IMPORT_TAG in run.data.tags)
        page_token = page.token
        if not page_token:
            return imported


def _all_runs(client: MlflowClient, experiment_id: str) -> list[Any]:
    runs: list[Any] = []
    page_token = None
    while True:
        page = client.search_runs(
            experiment_ids=[experiment_id],
            order_by=["attributes.start_time ASC"],
            max_results=1000,
            page_token=page_token,
        )
        runs.extend(page)
        page_token = page.token
        if not page_token:
            return runs


def _ensure_experiment(client: MlflowClient, name: str) -> str:
    experiment = client.get_experiment_by_name(name)
    if experiment is not None:
        if experiment.lifecycle_stage == "deleted":
            client.restore_experiment(experiment.experiment_id)
        return experiment.experiment_id
    return client.create_experiment(name)


def _copy_run(
    source: MlflowClient,
    dest: MlflowClient,
    run: Any,
    dest_experiment_id: str,
    mlruns_dirs: Sequence[Path],
) -> str:
    """Recopie un run ; en cas d'échec, le run partiel est supprimé côté destination."""
    src_id = run.info.run_id
    tags = {key: value for key, value in run.data.tags.items() if key != "mlflow.runName"}
    tags.setdefault(SOURCE_TAG, SOURCE_VALUE)

    created = dest.create_run(
        dest_experiment_id,
        start_time=run.info.start_time,
        run_name=run.info.run_name,
    )
    new_id = created.info.run_id
    try:
        params = [Param(key, value) for key, value in run.data.params.items()]
        metrics = [
            Metric(key, point.value, point.timestamp, point.step)
            for key in run.data.metrics
            for point in source.get_metric_history(src_id, key)
        ]
        tag_list = [RunTag(key, value) for key, value in tags.items()]
        for batch in _chunks(params):
            dest.log_batch(new_id, params=list(batch))
        for batch in _chunks(metrics):
            dest.log_batch(new_id, metrics=list(batch))
        for batch in _chunks(tag_list):
            dest.log_batch(new_id, tags=list(batch))

        artifact_dir = resolve_artifact_dir(run.info.artifact_uri, mlruns_dirs)
        if artifact_dir is not None and any(artifact_dir.iterdir()):
            dest.log_artifacts(new_id, str(artifact_dir))
        elif artifact_dir is None:
            logger.warning(
                "Artefacts introuvables pour le run %s (%s) : run importé sans artefacts.",
                src_id,
                run.info.artifact_uri,
            )

        # Tag d'idempotence posé en dernier : un run sans ce tag n'est jamais complet.
        dest.set_tag(new_id, IMPORT_TAG, src_id)
        dest.set_terminated(new_id, status=run.info.status, end_time=run.info.end_time)
    except Exception:
        dest.delete_run(new_id)
        raise
    return new_id


def import_runs(
    *,
    source_uri: str,
    dest_uri: str,
    experiment_name: str,
    dest_experiment_name: str | None = None,
    mlruns_dirs: Sequence[Path] = (),
) -> dict[str, int]:
    """Importe les runs de ``experiment_name`` ; renvoie le nombre de runs importés/ignorés."""
    source = MlflowClient(tracking_uri=source_uri)
    dest = MlflowClient(tracking_uri=dest_uri)

    experiment = source.get_experiment_by_name(experiment_name)
    if experiment is None:
        logger.info("Expérience '%s' absente de %s : rien à importer.", experiment_name, source_uri)
        return {"imported": 0, "skipped": 0}

    dest_experiment_id = _ensure_experiment(dest, dest_experiment_name or experiment_name)
    done = _already_imported(dest, dest_experiment_id)

    imported = skipped = 0
    for run in _all_runs(source, experiment.experiment_id):
        if run.info.run_id in done:
            skipped += 1
            continue
        new_id = _copy_run(source, dest, run, dest_experiment_id, mlruns_dirs)
        imported += 1
        logger.info("Run '%s' importé (%s -> %s).", run.info.run_name, run.info.run_id, new_id)

    logger.info(
        "Import terminé dans l'expérience '%s' : %d run(s) importé(s), %d déjà présent(s).",
        dest_experiment_name or experiment_name,
        imported,
        skipped,
    )
    return {"imported": imported, "skipped": skipped}


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", default="sqlite:///mlflow.db", help="URI MLflow du notebook.")
    parser.add_argument(
        "--dest",
        default=os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"),
        help="URI du serveur MLflow cible (défaut : MLFLOW_TRACKING_URI ou http://127.0.0.1:5000).",
    )
    parser.add_argument("--experiment", default="EVE", help="Expérience à importer (défaut : EVE).")
    parser.add_argument(
        "--dest-experiment",
        default=None,
        help="Nom de l'expérience cible (défaut : même nom que la source).",
    )
    parser.add_argument(
        "--mlruns-dir",
        action="append",
        type=Path,
        default=[],
        help="Dossier mlruns où chercher les artefacts (répétable).",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s")
    args = _parse_args(argv)

    db_path = _sqlite_db_path(args.source)
    if db_path is not None and not db_path.is_file():
        logger.info("Base MLflow du notebook absente (%s) : rien à importer.", db_path)
        return 0

    mlruns_dirs = list(args.mlruns_dir)
    if db_path is not None:
        base = db_path.resolve().parent
        mlruns_dirs += [base / "notebooks" / "modelisation" / "mlruns", base / "mlruns"]

    import_runs(
        source_uri=args.source,
        dest_uri=args.dest,
        experiment_name=args.experiment,
        dest_experiment_name=args.dest_experiment,
        mlruns_dirs=mlruns_dirs,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
