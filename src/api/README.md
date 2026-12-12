# API EVE — Guide d'utilisation

API FastAPI du projet **EVE (*Exoplanet Vitality Evaluator*)**, exposant l'inférence d'habitabilité d'exoplanètes, le suivi de santé et l'orchestration du cycle d'entraînement MLflow.

Pour la spécification complète, voir [ressources/definition_api.md](../../ressources/definition_api.md).

---

## 1. Installation et lancement

Depuis la racine du dépôt :

```bash
# 1. Installer les dépendances
uv sync

# 2. (Optionnel) Créer votre configuration locale
cp .env.example .env

# 3. Démarrer le serveur FastAPI en mode développement
uv run uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

- Documentation interactive Swagger : `http://localhost:8000/docs`
- Schéma OpenAPI JSON : `http://localhost:8000/openapi.json`

### Tester en local sans serveur MLflow

Si le serveur MLflow n'est pas encore démarré, vous pouvez charger directement un modèle exporté par le notebook `08_comparaison_selection_export.ipynb` en renseignant dans `.env` :

```env
MLFLOW_TRACKING_URI=
LOCAL_MODEL_PATH=artifacts/modelisation/<empreinte>/final/<cle>/pipeline.joblib
```

Sans modèle configuré, l'API démarre quand même en mode `degraded` (`GET /health` répond `200`, `POST /predict` répond `503 MODEL_NOT_READY`).

---

## 2. Routes principales

| Méthode | Route | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | État de l'API, de PostgreSQL, de MLflow et du modèle chargé |
| `POST` | `/predict` | Prédiction d'habitabilité pour une exoplanète (JSON) |
| `POST` | `/predict/file` | Prédiction par lot sur un fichier `.csv`, `.xlsx` ou `.parquet` |
| `POST` | `/train` | Déclenche `cleaning` → `training` → `validation` + promotion MLflow |
| `GET` | `/model/info` | Métadonnées du modèle actif (version, colonnes attendues, seuil) |
| `GET` | `/inferences` | Historique paginé des inférences persistées en base (`limit`, `offset`) |

---

## 3. Exemples de requêtes (`curl`)

### Diagnostic (`GET /health`)

```bash
curl http://localhost:8000/health
```

### Prédiction unitaire (`POST /predict`)

Les 4 variables `features_app` sont obligatoires (`planete_rayon_terre`, `planete_masse_terre`, `planete_flux_recu_terre`, `etoile_temperature_k`). Les autres colonnes du dictionnaire EVE sont optionnelles et les éventuelles colonnes cibles (`habitabilite_classe`, `est_habitable`) sont ignorées automatiquement.

```bash
curl -X POST http://localhost:8000/predict \
  -H "Content-Type: application/json" \
  -d '{
    "planete_nom": "Proxima Cen b",
    "etoile_nom": "Proxima Cen",
    "planete_rayon_terre": 1.03,
    "planete_masse_terre": 1.07,
    "planete_flux_recu_terre": 0.68,
    "etoile_temperature_k": 2900.0
  }'
```

### Prédiction par fichier (`POST /predict/file`)

Accepte les noms de colonnes EVE (`planete_rayon_terre`, ...) ou HWC d'origine (`P_RADIUS`, `P_MASS`, `P_FLUX`, `S_TEMPERATURE`, ...).

```bash
curl -X POST http://localhost:8000/predict/file \
  -F "file=@ressources/raw/data.csv"
```

### Déclenchement d'un entraînement (`POST /train`)

```bash
curl -X POST http://localhost:8000/train \
  -H "Content-Type: application/json" \
  -d '{
    "dataset_path": "data.csv",
    "model_id": "rf",
    "metric_threshold": 0.85
  }'
```

Si `TRAIN_API_KEY` est définie dans `.env`, ajouter l'en-tête `-H "X-API-Key: <votre_cle>"`.

### Métadonnées du modèle et historique

```bash
curl http://localhost:8000/model/info
curl "http://localhost:8000/inferences?limit=20&offset=0"
```

---

## 4. Variables d'environnement clés

Toutes les variables sont documentées dans [.env.example](../../.env.example). Les principales :

- `MLFLOW_TRACKING_URI`, `MLFLOW_MODEL_NAME`, `MLFLOW_MODEL_ALIAS` : connexion au Model Registry (`champion` par défaut).
- `LOCAL_MODEL_PATH` : repli local optionnel vers un `pipeline.joblib`.
- `DATABASE_URL` : chaîne de connexion PostgreSQL.
- `TRAINING_DATA_DIR`, `TRAINING_DEFAULT_DATASET`, `TRAINING_DEFAULT_MODEL_ID`, `TRAINING_METRIC_NAME`, `TRAINING_METRIC_THRESHOLD`, `TRAIN_API_KEY` : configuration de `POST /train`.
- `CORS_ORIGINS` : origines autorisées pour l'interface web (`src/ui/interface.html`).

---

## 5. Intégration PostgreSQL (`src/db/`) et entraînement (`src/training/`)

L'API utilise deux contrats définis dans [src/api/ports.py](ports.py) :

- `InferenceRepository` (`init_schema`, `health_status`, `save_inference`, `list_inferences`) implémenté par `PostgresInferenceRepository` (`src/db/repository.py`).
- `TrainingPipelineRunner` (`run(dataset_path, model_id, metric_name, metric_threshold)`) implémenté par `MLflowTrainingRunner` (`src/training/runner.py`).

Dans [src/api/main.py](main.py), `create_app()` branche automatiquement `PostgresInferenceRepository` lorsque `DATABASE_URL` est défini et `MLflowTrainingRunner` lorsque `MLFLOW_TRACKING_URI` est défini, et sert l'interface web [src/ui/interface.html](../ui/interface.html) sur `GET /`.

---

## 6. Tests automatisés

```bash
uv run --locked python -m unittest discover -s tests -v
```
