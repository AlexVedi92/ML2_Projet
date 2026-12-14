"""Smoke test end-to-end de la stack Docker Compose EVE (API + MLflow + PostgreSQL + UI).

Utilise uniquement la bibliothèque standard Python afin de tourner sans dépendance externe
dans un runner GitHub Actions ou en local.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

SAMPLE_FILENAME = "ci_sample.csv"

CSV_COLUMNS = [
    "P_NAME",
    "S_NAME",
    "P_HABITABLE",
    "P_RADIUS",
    "P_MASS",
    "P_DENSITY",
    "P_GRAVITY",
    "P_ESCAPE",
    "P_PERIOD",
    "P_SEMI_MAJOR_AXIS",
    "P_ECCENTRICITY",
    "P_FLUX",
    "P_TEMP_EQUIL",
    "S_MASS",
    "S_RADIUS",
    "S_TEMPERATURE",
    "S_LUMINOSITY",
    "S_METALLICITY",
    "S_AGE",
    "S_TYPE_TEMP",
    "P_DETECTION",
    "P_MASS_ORIGIN",
    "P_MASS_LIMIT",
    "P_ECCENTRICITY_LIMIT",
    "S_AGE_LIMIT",
]


def write_synthetic_dataset(target_path: Path, n_stars: int = 24) -> None:
    """Génère un mini catalogue brut HWC pour valider cleaning -> training -> validation."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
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
                    "S_METALLICITY": 0.0,
                    "S_AGE": 25.0 if (i == 4 and j == 1) else 4.5,
                    "S_TYPE_TEMP": "M" if is_pos else "G",
                    "P_DETECTION": "Transit",
                    "P_MASS_ORIGIN": "Msini" if is_pos else "Mass",
                    "P_MASS_LIMIT": -1 if is_pos else 0,
                    "P_ECCENTRICITY_LIMIT": 0,
                    "S_AGE_LIMIT": 0,
                }
            )
    with target_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def http_request(
    method: str,
    url: str,
    payload: dict[str, Any] | None = None,
    timeout: float = 120.0,
) -> tuple[int, str, str]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return resp.status, resp.headers.get("Content-Type", ""), body
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return exc.code, exc.headers.get("Content-Type", ""), body


def wait_for_health(base_url: str, timeout_s: int = 120) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_s
    last_error = "aucune réponse"
    while time.monotonic() < deadline:
        try:
            status, _, body = http_request("GET", f"{base_url}/health", timeout=5.0)
            if status == 200:
                data = json.loads(body)
                services = data.get("services", {})
                if (
                    services.get("api") == "ok"
                    and services.get("database") == "ok"
                    and services.get("mlflow") == "ok"
                ):
                    return data
                last_error = f"services non prêts: {services}"
            else:
                last_error = f"HTTP {status}: {body}"
        except Exception as exc:
            last_error = str(exc)
        time.sleep(2.0)
    raise RuntimeError(f"API/MLflow/PostgreSQL non prêts après {timeout_s}s ({last_error})")


def assert_eq(actual: Any, expected: Any, label: str) -> None:
    if actual != expected:
        raise AssertionError(f"{label} : attendu {expected!r}, reçu {actual!r}")


def run_smoke_test(base_url: str, data_dir: Path) -> None:
    base = base_url.rstrip("/")
    sample_path = data_dir / SAMPLE_FILENAME
    write_synthetic_dataset(sample_path)

    try:
        print("[1/8] Vérification GET /health (API + PostgreSQL + MLflow)...")
        health = wait_for_health(base)
        print(f"      status={health['status']} services={health['services']}")

        print("[2/8] Vérification GET / (interface web)...")
        status, content_type, html = http_request("GET", f"{base}/", timeout=10.0)
        assert_eq(status, 200, "GET / status")
        if "text/html" not in content_type or "EVE" not in html:
            raise AssertionError(f"Interface web invalide (content-type={content_type!r})")

        print("[3/8] Vérification POST /train (rf -> promotion @champion)...")
        status, _, body = http_request(
            "POST",
            f"{base}/train",
            {"dataset_path": SAMPLE_FILENAME, "model_id": "rf", "metric_threshold": 0.80},
            timeout=180.0,
        )
        assert_eq(status, 200, f"POST /train rf status ({body})")
        train_rf = json.loads(body)
        assert_eq(train_rf["status"], "promoted", "POST /train rf status métier")
        assert_eq(train_rf["promoted"], True, "POST /train rf promoted")
        promoted_version = str(train_rf["active_model_version"])
        if not promoted_version:
            raise AssertionError("active_model_version vide après promotion")
        print(
            f"      promu version={promoted_version} "
            f"{train_rf['metric_name']}={train_rf['metric_value']:.4f}"
        )

        print("[4/8] Vérification GET /health et GET /model/info après promotion...")
        status, _, body = http_request("GET", f"{base}/health", timeout=10.0)
        assert_eq(status, 200, "GET /health post-train status")
        health_after = json.loads(body)
        assert_eq(health_after["status"], "healthy", "GET /health status global")
        assert_eq(health_after["model"]["loaded"], True, "GET /health model.loaded")
        assert_eq(str(health_after["model"]["version"]), promoted_version, "GET /health model.version")

        status, _, body = http_request("GET", f"{base}/model/info", timeout=10.0)
        assert_eq(status, 200, "GET /model/info status")
        model_info = json.loads(body)
        assert_eq(str(model_info["version"]), promoted_version, "GET /model/info version")

        print("[5/8] Vérification POST /train (dummy -> rejet sans écraser @champion)...")
        status, _, body = http_request(
            "POST",
            f"{base}/train",
            {"dataset_path": SAMPLE_FILENAME, "model_id": "dummy", "metric_threshold": 0.80},
            timeout=180.0,
        )
        assert_eq(status, 200, f"POST /train dummy status ({body})")
        train_dummy = json.loads(body)
        assert_eq(train_dummy["status"], "rejected", "POST /train dummy status métier")
        assert_eq(train_dummy["promoted"], False, "POST /train dummy promoted")
        assert_eq(
            str(train_dummy["active_model_version"]),
            promoted_version,
            "POST /train dummy ne doit pas remplacer le modèle actif",
        )

        print("[6/8] Vérification POST /predict (entrée valide)...")
        status, _, body = http_request(
            "POST",
            f"{base}/predict",
            {
                "planete_nom": "Proxima Cen b",
                "etoile_nom": "Proxima Cen",
                "planete_rayon_terre": 1.03,
                "planete_masse_terre": 1.07,
                "planete_flux_recu_terre": 0.68,
                "etoile_temperature_k": 2900.0,
            },
            timeout=30.0,
        )
        assert_eq(status, 200, f"POST /predict status ({body})")
        pred = json.loads(body)
        inference_id = str(pred["inference_id"])
        assert_eq(str(pred["model_version"]), promoted_version, "POST /predict model_version")
        if pred["prediction"] not in (0, 1):
            raise AssertionError(f"Prédiction inattendue : {pred['prediction']!r}")
        print(
            f"      inference_id={inference_id} prediction={pred['prediction']} "
            f"prob={pred['probability']}"
        )

        print("[7/8] Vérification POST /predict (entrée invalide -> 422)...")
        status, _, _ = http_request(
            "POST",
            f"{base}/predict",
            {
                "planete_nom": "Invalid Planet",
                "planete_rayon_terre": -1.0,
                "planete_masse_terre": 1.0,
                "planete_flux_recu_terre": 1.0,
                "etoile_temperature_k": 5000.0,
            },
            timeout=15.0,
        )
        assert_eq(status, 422, "POST /predict invalide status")

        print("[8/8] Vérification GET /inferences (persistance PostgreSQL)...")
        status, _, body = http_request("GET", f"{base}/inferences?limit=20&offset=0", timeout=15.0)
        assert_eq(status, 200, f"GET /inferences status ({body})")
        inferences = json.loads(body)
        if int(inferences.get("total", 0)) < 1:
            raise AssertionError("Aucune inférence trouvée dans PostgreSQL")
        matching = [item for item in inferences.get("items", []) if item.get("id") == inference_id]
        if not matching:
            raise AssertionError(f"Inférence {inference_id} absente de PostgreSQL")
        assert_eq(matching[0]["status"], "success", "Inférence PostgreSQL status")
        assert_eq(
            str(matching[0]["model_version"]),
            promoted_version,
            "Inférence PostgreSQL model_version",
        )
        print("OK — Tous les contrôles E2E Docker Compose ont réussi.")
    finally:
        sample_path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke test E2E de la stack Docker Compose EVE.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="URL de base de l'API.")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("ressources/raw"),
        help="Dossier monté dans TRAINING_DATA_DIR.",
    )
    args = parser.parse_args()
    try:
        run_smoke_test(args.base_url, args.data_dir)
    except Exception as exc:
        print(f"ÉCHEC du smoke test E2E : {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
