# ML2_Projet — EVE (*Exoplanet Vitality Evaluator*)

Application MLOps complète d'évaluation de l'habitabilité des exoplanètes, reliant l'exploration en notebooks, une pipeline d'entraînement reproductible, **MLflow Tracking & Model Registry**, une **API FastAPI**, une **interface web** et une base **PostgreSQL**.

## Contributeurs

- Alexandre Avedissian
- Candice Giami
- Carlos Okinda
- Joe Haifa
- Nathan Thibaudeau

---

## Architecture du système

```mermaid
flowchart LR
    UI["Interface Web (src/ui/interface.html)\nservie sur GET /"] -->|POST /predict, /predict/file, /train\nGET /health, /model/info, /inferences| API["API FastAPI (src/api)"]
    API -->|Étape 1-2-3 : cleaning → training → validation| Train["Pipeline ML (src/training + src/ml2_projet)"]
    Train -->|Log params, métriques, modèle & alias @champion| MLflow["MLflow Server (:5000)\nTracking + Model Registry"]
    API -->|Charge models:/eve-habitable-classifier@champion| MLflow
    API -->|INSERT / SELECT inferences| PG["PostgreSQL 17 (:5432)\neve_db + mlflow_db"]
    MLflow -->|Backend store SQLAlchemy| PG
```

---

## 1. Lancement complet avec Docker Compose (recommandé)

### Prérequis

- Docker Desktop / Docker Engine avec `docker compose`
- Le catalogue brut placé localement dans `ressources/raw/data.csv` (ignoré par Git)

### Démarrage

```bash
# 1. Créer le fichier .env (modifier POSTGRES_PASSWORD si souhaité)
cp .env.example .env

# 2. Construire et démarrer PostgreSQL, MLflow et l'API (+ interface web)
docker compose up --build
```

Une fois les services sains :

- **Interface web EVE** : http://localhost:8000
- **Documentation API Swagger** : http://localhost:8000/docs
- **Diagnostic santé API** : http://localhost:8000/health
- **Interface MLflow & Model Registry** : http://127.0.0.1:5000 (sur macOS, `localhost:5000` peut tomber sur le récepteur AirPlay)

### Runs du notebook 08 dans le MLflow Docker

Le notebook 08 trace ses runs dans `mlflow.db` (SQLite, à la racine du dépôt), que le serveur MLflow de Docker ne lit pas. Au démarrage, le service `mlflow-import` recopie ces runs (tags, paramètres, métriques, artefacts) dans l'expérience **`EVE`** du serveur, puis s'arrête. L'import est idempotent : un run déjà copié (tag `eve_imported_from_run_id`) n'est pas dupliqué. Sans `mlflow.db`, le service ne fait rien.

Après avoir relancé le notebook, pour importer les nouveaux runs sans redémarrer la stack :

```bash
docker compose run --rm mlflow-import
# ou depuis la machine hôte :
uv run python -m training.import_notebook_runs --dest http://127.0.0.1:5000
```

### Remise à zéro complète

> **Attention** : cette commande supprime les volumes nommés (`postgres_data` et `mlflow_artifacts`), effaçant l'historique des inférences et les modèles MLflow enregistrés.

```bash
docker compose down -v
```

---

## 2. Lancement en développement local (hors Docker) avec `uv`

### Prérequis

- Python `>= 3.14`
- [`uv`](https://docs.astral.sh/uv/)

### Installation

```bash
uv sync --locked
cp .env.example .env
```

### Option A — Infra Docker (`postgres` + `mlflow`) et API lancée en local

```bash
docker compose up -d postgres mlflow
uv run uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

### Option B — Charger directement le `mlflow.db` issu du notebook 08 (sans serveur MLflow)

Dans `.env` :

```env
MLFLOW_TRACKING_URI=sqlite:///mlflow.db
MLFLOW_EXPERIMENT_NAME=EVE
DATABASE_URL=
```

Puis démarrer l'API :

```bash
uv run uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

---

## 3. Scénario de démonstration complet

Depuis l'interface http://localhost:8000 (ou via `curl`) :

1. **Vérifier la santé initiale** : `GET /health` retourne `degraded` tant qu'aucun modèle `@champion` n'est promu (`postgres` et `mlflow` sont `ok`).
2. **Entraîner et promouvoir le modèle gagnant (`rf`)** via l'onglet **Entraînement (MLflow)** ou :
   ```bash
   curl -X POST http://localhost:8000/train \
     -H "Content-Type: application/json" \
     -d '{"dataset_path": "data.csv", "model_id": "rf", "metric_threshold": 0.85}'
   ```
   La pipeline exécute `cleaning` → `training` → `validation`, enregistre le run dans MLflow, crée la version `1` dans `eve-habitable-classifier`, place l'alias `@champion` et recharge le modèle dans l'API. `GET /health` passe à `healthy`.
3. **Vérifier le refus d'un modèle sous le seuil (`dummy`)** :
   ```bash
   curl -X POST http://localhost:8000/train \
     -H "Content-Type: application/json" \
     -d '{"dataset_path": "data.csv", "model_id": "dummy", "metric_threshold": 0.85}'
   ```
   Le run est logué dans MLflow avec `status = "rejected"`, `promoted = false`, `rejection_reason = "below_threshold"`, et le modèle actif `@champion` reste en version `1`.

   > **Règle challenger vs champion** : passer le seuil ne suffit pas. Un modèle n'est promu que s'il est aussi **au moins aussi bon que le `@champion` actuel** sur la même métrique (égalité acceptée) et le même jeu de données. Par exemple, entraîner `rf_etendu` (AP ≈ 0.948) après `rf` (AP ≈ 0.976) renvoie `status = "rejected"` avec `rejection_reason = "below_champion"`, et le message indique la version et le score du champion. Sans champion comparable (premier entraînement, autre dataset, autre métrique), seule la règle du seuil s'applique.
4. **Exécuter une prédiction unitaire (`POST /predict`)** depuis le formulaire (ex. preset *Proxima Cen b*) ou :
   ```bash
   curl -X POST http://localhost:8000/predict \
     -H "Content-Type: application/json" \
     -d '{"planete_nom":"Proxima Cen b","etoile_nom":"Proxima Cen","planete_rayon_terre":1.03,"planete_masse_terre":1.07,"planete_flux_recu_terre":0.68,"etoile_temperature_k":2900.0}'
   ```
5. **Exécuter une prédiction par lot (`POST /predict/file`)** : dans l'onglet **Import de fichier**, déposer [`ressources/exemples/exemple_import_predictions.csv`](ressources/exemples/exemple_import_predictions.csv) (ou sa variante `.xlsx`). Le fichier contient 30 planètes réelles et 10 candidates HWC (cf. [`ressources/exemples/README.md`](ressources/exemples/README.md)). Ou en ligne de commande :
   ```bash
   curl -X POST http://localhost:8000/predict/file -F "file=@ressources/exemples/exemple_import_predictions.csv"
   ```
6. **Contrôler la persistance PostgreSQL** : ouvrir l'onglet **Historique (PostgreSQL)** dans l'interface ou appeler :
   ```bash
   curl "http://localhost:8000/inferences?limit=10&offset=0"
   ```

---

## 4. Tests automatisés

```bash
uv run --locked python -m unittest discover -s tests -v
```

---

## 5. Notebooks d'exploration et modélisation

Depuis la racine du dépôt, avec le catalogue dans `ressources/raw/data.csv` :

```bash
uv run --locked jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=1200 notebooks/preprocessing/03_nettoyage_donnees.ipynb notebooks/preprocessing/04_preparation_modelisation.ipynb
uv run --locked jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=1200 "notebooks/modelisation/0*.ipynb"
```

Pour plus de détails sur le contrat complet de l'API, voir [ressources/definition_api.md](ressources/definition_api.md) et [src/api/README.md](src/api/README.md).

---

## 6. Pipeline CI/CD (GitHub Actions)

Le workflow [`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml) s'exécute automatiquement sur les `push` et Pull Requests vers `dev` et `main` (ainsi que manuellement via *Run workflow*) :

1. **`checks`** : contrôle `uv lock --check`, validation de `compose.yml`, lint Ruff (`src/` et `tests/`) et vérification de l'hygiène Git (`.env`, `.venv`, `.parquet`, `mlflow.db`).
2. **`tests`** : exécution de la suite `unittest` (`uv run --locked python -m unittest discover -s tests -v`) sous Python 3.14.
3. **`docker-e2e`** : build de l'image Docker, démarrage de la stack complète (`postgres`, `mlflow`, `api`) et exécution du smoke test E2E [`.github/scripts/smoke_e2e.py`](.github/scripts/smoke_e2e.py) (`GET /`, `GET /health`, `POST /train` promu + rejeté, `POST /predict` valide + invalide, `GET /inferences`).
4. **`publish-image` (CD)** : uniquement sur `push` sur `main` ou sur tag `v*`, construction et publication de l'image Docker sur GitHub Container Registry (`ghcr.io`).
