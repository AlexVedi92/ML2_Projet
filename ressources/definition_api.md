# Définition de l'API — Projet EVE (*Exoplanet Vitality Evaluator*)

> Document de spécification de l'API FastAPI du projet **ML2_Projet (EVE)**, rédigé à partir du cahier des charges (`ressources/cdc-ML.pdf`), du guide développeur (`README-dev.md`), de la carte Trello **Définition de l'API**, du dictionnaire de données (`ressources/dictionnaire_donnees_final.md`), de la modélisation finalisée (`src/ml2_projet/` et `notebooks/modelisation/08_comparaison_selection_export.ipynb`) et de l'interface fusionnée sur `main` (`src/ui/interface.html`).

---

## 1. Objectifs de l'API

### 1.1 Contexte et rôle dans l'architecture

L'API FastAPI constitue le **point d'entrée unique de production** entre l'interface utilisateur (`ui`), le suivi/registre de modèles (`mlflow`) et la base relationnelle (`postgres`), le tout orchestré par Docker Compose.

Elle permet de passer de l'exploration en notebook au service prédictif complet :

1. **Exposer l'inférence (`POST /predict`)** sur le modèle validé et actif du **MLflow Model Registry** (chargé via un alias stable, par exemple `champion`).
2. **Déclencher un cycle complet d'entraînement (`POST /train`)** exécutant les trois étapes obligatoires `cleaning` → `training` → `validation`, traçant le run dans MLflow et ne promouvant le modèle que si la métrique atteint le seuil configuré **et** qu'elle est au moins aussi bonne que celle du modèle `@champion` actuel.
3. **Garantir la qualité des données** par une validation stricte **Pydantic** en entrée et des **réponses JSON explicites** (succès comme erreurs).
4. **Assurer la traçabilité** en enregistrant chaque requête d'inférence et son résultat dans **PostgreSQL** avec la version exacte du modèle utilisé.
5. **Fournir un diagnostic rapide (`GET /health`)** sur la disponibilité de l'API, de PostgreSQL, de MLflow et du modèle actif.

### 1.2 Périmètre : obligatoire, recommandé et complémentaire

| Niveau | Éléments | Source |
| :--- | :--- | :--- |
| **Obligatoire (CDC & Trello)** | `POST /predict`, `POST /train`, `GET /health`, validation Pydantic, chargement depuis MLflow Model Registry (alias stable), persistance PostgreSQL, réponses JSON explicites et codes HTTP adaptés | `cdc-ML.pdf` §3, §6, §7, §9 & carte Trello |
| **Recommandé (CDC §18)** | Logs structurés lisibles, protection optionnelle de `POST /train` par clé configurée (`X-API-Key`), jeu d'exemples dans la doc OpenAPI (`/docs`), contrat de données strict | `cdc-ML.pdf` §17, §18 |
| **Complémentaire (alignement UI & démo)** | `POST /predict/file` (import CSV/XLSX/Parquet prévu dans `interface.html`), `GET /model/info`, `GET /inferences`, service des fichiers statiques UI (`GET /`) | `src/ui/interface.html` & `cdc-ML.pdf` §8 |

---

## 2. Architecture et documentation de fonctionnement

### 2.1 Vue d'ensemble des flux

```mermaid
flowchart LR
    UI["Interface Web (src/ui)"] -->|POST /predict| API["Service FastAPI (src/api)"]
    Admin["Client / Étudiant"] -->|POST /train| API
    API -->|Charge models:/eve-habitable@champion| MLflow["MLflow Tracking & Model Registry"]
    API -->|Log params, métriques, artefacts & alias| MLflow
    API -->|INSERT / SELECT inferences| PG["PostgreSQL (src/db)"]
    MLflow -->|Backend store| PG
    API -->|Appelle cleaning / training / validation| Train["Pipeline ML (src/training)"]
```

### 2.2 Fonctionnement détaillé du flux d'inférence (`POST /predict`)

1. Réception d'un payload JSON contenant les caractéristiques d'une exoplanète et de son étoile hôte.
2. **Validation Pydantic** : vérification des types, des champs obligatoires (`features_app`), des bornes physiques (valeurs strictement positives, excentricité dans `[0, 1[`, etc.) et rejet des valeurs `NaN`/`Infinity`. Toute colonne cible (`est_habitable`, `habitabilite_classe`, `habitabilite_libelle`) éventuellement transmise est **ignorée** avant l'inférence.
3. **Vérification du modèle actif** : l'API utilise le pipeline scikit-learn chargé en mémoire depuis MLflow (`models:/<MLFLOW_MODEL_NAME>@<MLFLOW_MODEL_ALIAS>`). Si aucun modèle n'est encore promu ou si le registre est injoignable, l'API renvoie `503 Service Unavailable`.
4. **Préparation & prédiction** :
   - Construction d'un `DataFrame` d'une ligne aligné sur les `colonnes_attendues` du modèle actif (par défaut les 4 colonnes `features_app` pour le modèle gagnant `rf` ; les variables optionnelles absentes sont passées à `NaN` et imputées par la `Pipeline` scikit-learn).
   - Calcul du score/probabilité de la classe positive (`est_habitable = 1`) via `predict_proba` (ou `decision_function`) et de la classe prédite (`0` ou `1`) directement via `pipeline.predict(X)` — la `Pipeline` construite par `src/ml2_projet/modeles.py` embarque déjà le seuil OOF dans un `FixedThresholdClassifier`.
   - Mesure de `latency_ms`.
5. **Persistance PostgreSQL** : insertion d'une ligne dans la table `inferences` (`id`, `created_at`, `input_data` en JSONB, `prediction`, `model_version`, `status`, `latency_ms`). En cas d'échec d'inférence après validation, une trace avec `status = "error"` est également enregistrée si la base est accessible.
6. **Réponse JSON** : retour des résultats complets (`200 OK`) incluant `inference_id`, `prediction`, `prediction_label`, `probability`, `model_version`, `timestamp` et `latency_ms`.

### 2.3 Fonctionnement détaillé du flux d'entraînement (`POST /train`)

1. **Contrôle d'accès et concurrence** :
   - Si `TRAIN_API_KEY` est définie dans l'environnement, vérification de l'en-tête HTTP `X-API-Key` (`401`/`403` sinon).
   - Un verrou empêche deux entraînements simultanés (`409 Conflict` si un entraînement est déjà en cours).
2. **Étape 1 — Cleaning (`src/training/cleaning.py`)** :
   - Vérification que le chemin de données demandé reste dans le répertoire autorisé (`TRAINING_DATA_DIR`, protection contre le *path traversal*).
   - Nettoyage reproductible (règles physiques, typage, normalisation des libellés, gestion des valeurs aberrantes).
3. **Étape 2 — Training (`src/training/training.py`, réutilisant `src/ml2_projet/`)** :
   - Découpage reproductible groupé par étoile hôte (`etoile_nom`) avec graine aléatoire fixe (`graine = 42`), sans fuite entre train et validation.
   - Construction et entraînement de la `Pipeline` scikit-learn via `src/ml2_projet/modeles.py` (imputation, encodage/transformation selon la variante, estimateur, puis calibrage du seuil de décision F1 hors pli via `src/ml2_projet/selection.py` et encapsulation dans `FixedThresholdClassifier`). Par défaut, la variante retenue à l'issue du notebook 08 est **`rf`** (*Forêt aléatoire · équilibrée*, 300 arbres, `features_app`, transformation `brut`, AP CV = `0.9765 ± 0.0198`, seuil OOF = `0.4967`).
   - Enregistrement dans MLflow Tracking : paramètres, métriques (`ap`, `f1`, `roc_auc`, `precision`, `recall`), jeu de variables (`app` ou `etendu`), empreinte des données et artefact modèle.
4. **Étape 3 — Validation et promotion (`src/training/validation.py`)** :
   - **Règle challenger vs champion** : un modèle n'est promu que si les **deux** conditions suivantes sont vraies.
     1. **Seuil** : la métrique principale configurée (`TRAINING_METRIC_NAME`, par exemple `ap` ou `f1`) respecte le seuil configurable (`TRAINING_METRIC_THRESHOLD`, jamais codé en dur) :
        - Métrique à maximiser (`ap`, `f1`, `roc_auc`) : `metric_value >= threshold`.
        - Métrique à minimiser (le cas échéant) : `metric_value <= threshold`.
     2. **Champion** : la métrique est au moins aussi bonne que celle du modèle `@champion` actuel (`>=` à maximiser, `<=` à minimiser). En cas d'**égalité**, le challenger est promu (ré-entraîner le même modèle reste possible). Le score du champion est lu dans MLflow (`get_model_version_by_alias` → `run_id` → métriques du run).
   - **Repli sur le seuil seul** : la comparaison au champion est ignorée (champ `champion_comparison`) s'il n'y a pas encore de champion (`no_champion`), si son run n'a pas de valeur pour cette métrique (`metric_unavailable`), s'il a été promu sur une autre métrique (`metric_mismatch`), s'il a été entraîné sur un **autre jeu de données** (paramètre `dataset_sha256` différent → scores non comparables, `dataset_mismatch`), ou si la lecture MLflow du champion échoue (`error`, simple avertissement dans les logs, l'entraînement n'échoue pas).
   - **Si promu** : création d'une nouvelle version dans le MLflow Model Registry, réaffectation de l'alias stable `champion` vers cette version, et **rechargement atomique** du modèle en mémoire dans l'API.
   - **Si refusé** : le run et la décision (`promoted = false`) sont logués dans MLflow et dans les logs applicatifs, avec le motif `rejection_reason` (`below_threshold` : sous le seuil ; `below_champion` : au-dessus du seuil mais moins bon que le champion), `champion_version` et `champion_metric_value` (params, métriques, tags `eve_*` et `training_summary.json`) ; **le modèle `@champion` actif reste strictement inchangé**.

### 2.4 Gestion du cycle de vie du modèle dans FastAPI

- **Au démarrage (`lifespan`)** :
  1. Initialisation du pool PostgreSQL et création automatique du schéma SQL (`CREATE TABLE IF NOT EXISTS inferences ...`).
  2. Tentative de chargement du modèle `models:/<MLFLOW_MODEL_NAME>@<MLFLOW_MODEL_ALIAS>` en mémoire.
  3. Si aucun modèle n'existe encore dans le Registry (premier démarrage à vide), l'API démarre néanmoins normalement afin de permettre l'appel à `POST /train` et `GET /health`.
- **Rechargement thread-safe** : le modèle actif, sa version et ses métadonnées sont stockés dans un gestionnaire centralisé (`ModelManager`) protégé par un verrou lors des mises à jour après un `POST /train` promu.

### 2.5 Persistance PostgreSQL (conforme au CDC §9)

Table minimale `inferences` (créée automatiquement au démarrage via `src/db/`) :

```sql
CREATE TABLE IF NOT EXISTS inferences (
    id              UUID PRIMARY KEY,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    input_data      JSONB NOT NULL,
    prediction      INTEGER,
    probability     DOUBLE PRECISION,
    model_version   VARCHAR(64) NOT NULL,
    model_alias     VARCHAR(64) NOT NULL DEFAULT 'champion',
    status          VARCHAR(16) NOT NULL CHECK (status IN ('success', 'error')),
    latency_ms      DOUBLE PRECISION,
    error_message   TEXT
);
```

- Aucune donnée personnelle ni identifiant sensible n'est stocké (données strictement astronomiques).
- Les 7 colonnes exigées par le CDC §9 (`id`, `created_at`, `input_data`, `prediction`, `model_version`, `status`, `latency_ms`) sont toutes présentes.

### 2.6 Variables d'environnement attendues (`.env.example`)

| Variable | Exemple | Rôle |
| :--- | :--- | :--- |
| `API_HOST` | `0.0.0.0` | Interface d'écoute FastAPI |
| `API_PORT` | `8000` | Port d'écoute FastAPI |
| `LOG_LEVEL` | `INFO` | Niveau de logs (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |
| `DATABASE_URL` | `postgresql://eve:changeme@postgres:5432/eve_db` | Chaîne de connexion PostgreSQL |
| `MLFLOW_TRACKING_URI` | `http://mlflow:5000` | URL du serveur MLflow |
| `MLFLOW_EXPERIMENT_NAME` | `eve-habitabilite` | Nom de l'expérience MLflow |
| `MLFLOW_MODEL_NAME` | `eve-habitable-classifier` | Nom du modèle dans le Model Registry |
| `MLFLOW_MODEL_ALIAS` | `champion` | Alias stable chargé par l'API |
| `LOCAL_MODEL_PATH` | *(vide en prod)* | Chemin local optionnel vers un `pipeline.joblib` (ou son dossier) pour tester sans MLflow |
| `TRAINING_DATA_DIR` | `/app/ressources/raw` | Répertoire racine autorisé pour les jeux de données |
| `TRAINING_DEFAULT_DATASET` | `data.csv` | Fichier par défaut utilisé par `POST /train` (relatif à `TRAINING_DATA_DIR`) |
| `TRAINING_DEFAULT_MODEL_ID` | `rf` | Variante par défaut du catalogue `src/ml2_projet/modeles.py` (gagnant du notebook 08) |
| `TRAINING_METRIC_NAME` | `ap` | Métrique principale évaluée (`ap` ou `f1`) |
| `TRAINING_METRIC_THRESHOLD` | `0.85` | Seuil configurable de promotion du modèle (le gagnant `rf` atteint `0.9765` en AP CV) |
| `TRAIN_API_KEY` | *(vide en local)* | Clé optionnelle requise dans `X-API-Key` pour `POST /train` |
| `CORS_ORIGINS` | `http://localhost:8000,http://localhost:3000` | Origines autorisées pour l'interface web |
| `MAX_UPLOAD_SIZE_MB` | `10` | Taille maximale d'un fichier envoyé sur `POST /predict/file` (en Mo) |
| `MAX_BATCH_ROWS` | `5000` | Nombre maximal de lignes traitées par `POST /predict/file` |

### 2.7 Structure cible du code (`cdc-ML.pdf` §10)

```text
src/
├── ml2_projet/            # [Existant sur main] Bibliothèque de modélisation (catalogue, CV par étoile, sélection)
│   ├── essai.py
│   ├── etude.py
│   ├── modeles.py
│   ├── modelisation.py
│   ├── selection.py
│   ├── diagnostics.py
│   ├── mlp_pondere.py
│   └── reseau_tabulaire.py
├── ui/                    # [Existant sur main] Interface web (formulaire 25 colonnes + import fichier)
│   ├── interface.html
│   └── interface.css
├── api/                   # [Implémenté] Service FastAPI (guide : src/api/README.md)
│   ├── __init__.py
│   ├── main.py            # Factory create_app, lifespan, CORS, routeurs
│   ├── config.py          # Chargement des variables d'environnement (pydantic-settings)
│   ├── logging_config.py  # Configuration des logs lisibles
│   ├── exceptions.py      # Exceptions APIError et enveloppes JSON standardisées
│   ├── schemas.py         # Modèles Pydantic (requêtes, réponses, erreurs)
│   ├── ports.py           # Contrats d'intégration pour src/db/ et src/training/
│   ├── model_manager.py   # Chargement/rechargement MLflow (@champion) ou joblib local
│   ├── README.md          # Guide d'utilisation et de test de l'API
│   └── routes/
│       ├── __init__.py
│       ├── health.py      # GET /health
│       ├── predict.py     # POST /predict et POST /predict/file
│       ├── train.py       # POST /train
│       └── metadata.py    # GET /model/info et GET /inferences
├── db/                    # [À créer] Persistance PostgreSQL
│   ├── __init__.py
│   ├── connection.py      # Connexion PostgreSQL & healthcheck DB
│   └── repository.py      # Création du schéma et CRUD table inferences
└── training/              # [À créer] Pipeline d'entraînement 3 étapes + MLflow
    ├── __init__.py
    ├── cleaning.py        # Étape 1 : nettoyage réutilisable (portage notebooks 03/04)
    ├── training.py        # Étape 2 : entraînement (via src/ml2_projet/) + logging MLflow
    └── validation.py      # Étape 3 : validation seuil + challenger vs champion, promotion Model Registry (@champion)
```

---

## 3. Définition des routes

### 3.1 Tableau récapitulatif

| Méthode | Route | Priorité | Rôle | Codes HTTP |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/health` | **Obligatoire** | État de l'API, PostgreSQL, MLflow et modèle actif | `200`, `503` |
| `POST` | `/predict` | **Obligatoire** | Inférence sur une exoplanète + enregistrement PostgreSQL | `200`, `422`, `500`, `503` |
| `POST` | `/train` | **Obligatoire** | Exécute `cleaning` → `training` → `validation`, logue MLflow et promeut si seuil atteint et champion égalé ou battu | `200`, `400`, `401`, `403`, `409`, `422`, `500`, `503` |
| `POST` | `/predict/file` | Complémentaire (UI) | Inférence par lot sur un fichier `.csv`, `.xlsx` ou `.parquet` | `200`, `400`, `413`, `422`, `503` |
| `GET` | `/model/info` | Complémentaire | Métadonnées du modèle `@champion` actuellement servi | `200`, `503` |
| `GET` | `/inferences` | Complémentaire | Historique paginé des dernières inférences stockées en base | `200`, `503` |
| `GET` | `/docs` | Natif FastAPI | Documentation interactive Swagger / OpenAPI 3.1 | `200` |

### 3.2 Détail par route

#### `GET /health`
- **Objectif** : diagnostiquer immédiatement si l'API est vivante et si ses dépendances critiques répondent.
- **Vérifications effectuées** :
  - `api` : toujours `"ok"` si le processus répond.
  - `database` : `"ok"`, `"unavailable"` ou `"not_configured"` (tant que `src/db/` n'est pas encore branché).
  - `mlflow` : `"ok"`, `"unavailable"` ou `"not_configured"` (si `MLFLOW_TRACKING_URI` n'est pas renseigné).
  - `model` : présence d'un modèle `@champion` chargé en mémoire (avec `version` et `source`).
- **Code HTTP** :
  - `200 OK` si aucune dépendance configurée n'est en panne (`status: "healthy"` si tout est actif ; `status: "degraded"` si aucun modèle n'est encore chargé ou si DB/MLflow ne sont pas encore configurés, afin d'autoriser le démarrage et le premier `POST /train`).
  - `503 Service Unavailable` si PostgreSQL ou MLflow est configuré mais inaccessible (`status: "unhealthy"`).

#### `POST /predict`
- **Objectif** : prédire si une exoplanète est potentiellement habitable (`est_habitable ∈ {0, 1}`) à partir de ses paramètres physiques, puis persister l'inférence dans PostgreSQL.
- **Content-Type** : `application/json`.
- **Contrat d'entrée** : voir section 4.1 (4 variables `features_app` obligatoires + 12 variables `features_etendu` optionnelles + 2 métadonnées optionnelles).
- **Effet de bord** : insertion d'une ligne dans la table PostgreSQL `inferences`.

#### `POST /train`
- **Objectif** : exécuter la pipeline complète (`cleaning`, `training`, `validation`), enregistrer le run dans MLflow et mettre à jour l'alias `@champion` uniquement si le seuil configuré est respecté **et** que le modèle est au moins aussi bon que le champion actuel (cf. §2.3, étape 3).
- **Content-Type** : `application/json` (corps optionnel : `{}` utilise la configuration par défaut).
- **En-tête optionnel** : `X-API-Key: <clé>` (vérifié uniquement si `TRAIN_API_KEY` est configurée).
- **Paramètres d'entrée autorisés** :
  - `dataset_path` (`str`, optionnel) : chemin relatif dans `TRAINING_DATA_DIR` (défaut : `TRAINING_DEFAULT_DATASET`). Tout chemin absolu ou contenant `..` est rejeté (`400`).
  - `model_id` (`str`, optionnel, défaut : `TRAINING_DEFAULT_MODEL_ID` = `"rf"`) : identifiant d'une variante du catalogue `src/ml2_projet/modeles.py` (ex. `rf`, `hist_etendu`, `hist`, `rf_etendu`, `extra`, `mlp`, `torch`, `logit_l2_etendu`). Chaque identifiant fixe son jeu de variables (`app` ou `etendu`) et sa transformation.
  - `metric_threshold` (`float`, optionnel, dans `[0.0, 1.0]`) : surcharge ponctuelle du seuil `TRAINING_METRIC_THRESHOLD` (utile pour la démonstration d'un entraînement accepté puis refusé, cf. CDC §11 & §13).

#### `POST /predict/file` *(complémentaire pour l'onglet fichier de `interface.html`)*
- **Content-Type** : `multipart/form-data` avec champ `file` (`.csv`, `.xlsx` ou `.parquet`, limites configurables `MAX_UPLOAD_SIZE_MB=10` et `MAX_BATCH_ROWS=5000`).
- Normalise les noms de colonnes (noms EVE ou noms HWC d'origine `P_RADIUS`, `P_MASS`, `P_FLUX`, `S_TEMPERATURE`, etc.) ainsi que `masse_origine`, valide chaque ligne avec `PredictRequest`, prédit les lignes valides en lot et enregistre chaque inférence en base.
- Retourne un récapitulatif (`file_name`, `total_rows`, `succeeded`, `failed`, `habitable_count`, `average_probability`, `model_version`, `results[]`).
- Codes d'erreur dédiés : `400` (`INVALID_FILE_FORMAT` / `INVALID_FILE_CONTENT`), `413` (`PAYLOAD_TOO_LARGE`), `503` (`MODEL_NOT_READY`).

---

## 4. Contrat de données et format des réponses JSON

### 4.1 Schéma d'entrée Pydantic — `POST /predict`

Les noms de champs reprennent exactement le dictionnaire de données final (`ressources/dictionnaire_donnees_final.md`) et le notebook 04 (`config_modelisation.json`).

#### A. Variables obligatoires (`features_app` — 4 champs)

| Champ | Type | Contraintes Pydantic | Unité | Description |
| :--- | :--- | :--- | :--- | :--- |
| `planete_rayon_terre` | `float` | `> 0`, `<= 100`, fini | R⊕ | Rayon de la planète en rayons terrestres |
| `planete_masse_terre` | `float` | `> 0`, `<= 100000`, fini | M⊕ | Masse de la planète en masses terrestres |
| `planete_flux_recu_terre` | `float` | `> 0`, `<= 1000000`, fini | S⊕ | Flux stellaire incident moyen reçu |
| `etoile_temperature_k` | `float` | `>= 100`, `<= 60000`, fini | K | Température effective photosphérique de l'étoile |

#### B. Variables optionnelles (`features_etendu` — 12 champs, défaut `null`)

> Si le modèle actif utilise `features_etendu`, les valeurs `null` sont imputées automatiquement par la `Pipeline` scikit-learn. S'il utilise `features_app`, ces champs sont validés s'ils sont fournis et conservés dans `input_data` (traçabilité), mais seules les colonnes attendues par le modèle sont transmises à l'estimateur.

| Champ | Type | Contraintes / valeurs autorisées | Unité | Description |
| :--- | :--- | :--- | :--- | :--- |
| `planete_demi_grand_axe_ua` | `float \| None` | `> 0`, `<= 10000` | UA | Demi-grand axe de l'orbite |
| `planete_excentricite` | `float \| None` | `>= 0`, `< 1` | — | Excentricité orbitale (`0` = cercle) |
| `etoile_masse_soleil` | `float \| None` | `> 0`, `<= 150` | M☉ | Masse de l'étoile hôte |
| `etoile_rayon_soleil` | `float \| None` | `> 0`, `<= 1000` | R☉ | Rayon de l'étoile hôte |
| `etoile_luminosite_soleil` | `float \| None` | `> 0`, `<= 1000000` | L☉ | Luminosité bolométrique de l'étoile |
| `etoile_metallicite_dex` | `float \| None` | `>= -5.0`, `<= 2.0` | dex | Métallicité stellaire `[Fe/H]` |
| `etoile_age_gyr` | `float \| None` | `>= 0`, `<= 20.0` | Gyr | Âge estimé de l'étoile (`0` autorisé par le formulaire UI) |
| `etoile_type_spectral` | `Literal["O","B","A","F","G","K","M","BD","WD","PSR"] \| None` | Normalisé en majuscule | — | Type spectral simplifié (aligné sur le sélecteur de `interface.html`) |
| `masse_origine` | `Literal["mesuree","estimee_depuis_rayon","minimale_msini","msini_corrigee_inclinaison"] \| None` | Valeur normalisée | — | Provenance de la masse planétaire |
| `masse_est_une_borne` | `Literal[0, 1] \| None` | `0` ou `1` | — | Drapeau de borne sur la masse |
| `excentricite_est_une_borne` | `Literal[0, 1] \| None` | `0` ou `1` | — | Drapeau de borne sur l'excentricité |
| `age_est_une_borne` | `Literal[0, 1] \| None` | `0` ou `1` | — | Drapeau de borne sur l'âge stellaire |

#### C. Métadonnées optionnelles de contexte (non passées au modèle ML)

| Champ | Type | Contraintes | Description |
| :--- | :--- | :--- | :--- |
| `planete_nom` | `str \| None` | `max_length=120`, trim | Nom de la planète (affichage & traçabilité) |
| `etoile_nom` | `str \| None` | `max_length=120`, trim | Nom de l'étoile hôte |

#### Règles anti-fuite et valeurs interdites
- Tout nombre `NaN`, `Infinity` ou `-Infinity` est rejeté (`422 Unprocessable Entity`).
- Les champs cibles (`est_habitable`, `habitabilite_classe`, `habitabilite_libelle`) et `fold` ne font **jamais** partie des features passées au modèle.

---

### 4.2 Exemples de requêtes et réponses JSON

#### 1. `POST /predict` — Requête minimale (`features_app`)

```json
{
  "planete_nom": "Proxima Cen b",
  "etoile_nom": "Proxima Cen",
  "planete_rayon_terre": 1.03,
  "planete_masse_terre": 1.07,
  "planete_flux_recu_terre": 0.68,
  "etoile_temperature_k": 2900.0
}
```

#### 2. `POST /predict` — Réponse `200 OK`

```json
{
  "inference_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "planete_nom": "Proxima Cen b",
  "prediction": 1,
  "prediction_label": "Potentiellement habitable",
  "probability": 0.8742,
  "decision_threshold": 0.4967,
  "model_name": "eve-habitable-classifier",
  "model_version": "3",
  "model_alias": "champion",
  "timestamp": "2026-12-07T10:15:30.124Z",
  "latency_ms": 14.6
}
```

> Champs obligatoires CDC §7 couverts : `prediction`, `model_version`, `timestamp` (horodatage), `inference_id` (identifiant de l'inférence).

---

#### 3. `POST /train` — Requête

```json
{
  "dataset_path": "data.csv",
  "model_id": "rf",
  "metric_threshold": 0.85
}
```

#### 4. `POST /train` — Réponse `200 OK` (modèle promu)

```json
{
  "status": "promoted",
  "promoted": true,
  "run_id": "a1b2c3d4e5f64789a0b1c2d3e4f56789",
  "model_id": "rf",
  "feature_set": "app",
  "metric_name": "ap",
  "metric_value": 0.9765,
  "threshold": 0.85,
  "decision_threshold": 0.4967,
  "metrics": {
    "ap": 0.9765,
    "ap_oof": 0.9721,
    "f1": 0.9381,
    "roc_auc": 0.9985,
    "precision": 0.9298,
    "recall": 0.9464
  },
  "model_name": "eve-habitable-classifier",
  "registered_version": "4",
  "active_model_version": "4",
  "model_alias": "champion",
  "rejection_reason": null,
  "champion_version": "3",
  "champion_metric_value": 0.9765,
  "champion_comparison": "compared",
  "duration_s": 6.42,
  "timestamp": "2026-12-07T10:20:11.810Z",
  "message": "Modèle 'rf' validé (ap=0.9765 >= seuil 0.8500, >= champion v3 (0.9765)) et promu vers l'alias 'champion' (version 4)."
}
```

#### 5. `POST /train` — Réponse `200 OK` (modèle refusé sous le seuil)

```json
{
  "status": "rejected",
  "promoted": false,
  "run_id": "9876543210fedcba9876543210fedcba",
  "model_id": "dummy",
  "feature_set": "app",
  "metric_name": "ap",
  "metric_value": 0.0131,
  "threshold": 0.85,
  "decision_threshold": 0.5000,
  "metrics": {
    "ap": 0.0131,
    "ap_oof": 0.0131,
    "f1": 0.0000,
    "roc_auc": 0.5000,
    "precision": 0.0000,
    "recall": 0.0000
  },
  "model_name": "eve-habitable-classifier",
  "registered_version": null,
  "active_model_version": "4",
  "model_alias": "champion",
  "rejection_reason": "below_threshold",
  "champion_version": "4",
  "champion_metric_value": 0.9765,
  "champion_comparison": "compared",
  "duration_s": 1.12,
  "timestamp": "2026-12-07T10:25:02.405Z",
  "message": "Modèle 'dummy' non promu (ap=0.0131 sous le seuil 0.8500). Le modèle actif (version 4) reste inchangé."
}
```

#### 6. `POST /train` — Réponse `200 OK` (modèle refusé car moins bon que le champion)

Même structure que l'exemple 5 ; seuls les champs de décision changent (ex. `rf_etendu`, AP `0.948`, au-dessus du seuil mais sous le champion `rf` v4) :

```json
{
  "status": "rejected",
  "promoted": false,
  "model_id": "rf_etendu",
  "metric_name": "ap",
  "metric_value": 0.948,
  "threshold": 0.85,
  "registered_version": null,
  "active_model_version": "4",
  "rejection_reason": "below_champion",
  "champion_version": "4",
  "champion_metric_value": 0.9765,
  "champion_comparison": "compared",
  "message": "Modèle 'rf_etendu' non promu : ap=0.9480 passe le seuil (0.8500) mais est moins bon que le champion actuel v4 (ap=0.9765). Le modèle actif (version 4) reste inchangé."
}
```

> Champs obligatoires CDC §7 couverts : `status`, `run_id`, `metric_name`/`metric_value`, `threshold`, `promoted` (décision de promotion). Les champs `rejection_reason`, `champion_version`, `champion_metric_value` et `champion_comparison` sont optionnels (rétrocompatibles) et expliquent la décision.

---

#### 6. `GET /health` — Réponse `200 OK`

```json
{
  "status": "healthy",
  "timestamp": "2026-12-04T10:26:00.000Z",
  "services": {
    "api": "ok",
    "database": "ok",
    "mlflow": "ok"
  },
  "model": {
    "loaded": true,
    "name": "eve-habitable-classifier",
    "alias": "champion",
    "version": "4",
    "source": "models:/eve-habitable-classifier@champion"
  }
}
```

---

#### 7. Format d'erreur JSON standardisé

Toutes les erreurs retournent une enveloppe JSON cohérente et explicite :

```json
{
  "error_code": "VALIDATION_ERROR",
  "message": "Les données d'entrée ne respectent pas le contrat attendu.",
  "details": [
    {
      "field": "planete_excentricite",
      "reason": "Input should be less than 1",
      "received": 1.25
    }
  ],
  "timestamp": "2026-12-04T10:27:12.318Z"
}
```

| Code HTTP | `error_code` | Cas d'usage |
| :--- | :--- | :--- |
| `400` | `INVALID_DATASET_PATH` / `INVALID_FILE_FORMAT` / `INVALID_FILE_CONTENT` | Chemin de données hors `TRAINING_DATA_DIR`, fichier inexistant, extension ou contenu invalide |
| `401` | `UNAUTHORIZED` | En-tête `X-API-Key` absent sur `POST /train` (si protection activée) |
| `403` | `FORBIDDEN` | Clé `X-API-Key` invalide |
| `409` | `TRAINING_IN_PROGRESS` | Un entraînement est déjà en cours d'exécution |
| `413` | `PAYLOAD_TOO_LARGE` | Fichier uploadé dépassant `MAX_UPLOAD_SIZE_MB` ou `MAX_BATCH_ROWS` |
| `422` | `VALIDATION_ERROR` | Échec de validation Pydantic (champ manquant, type incorrect, valeur hors borne physique) |
| `500` | `INTERNAL_ERROR` | Erreur interne inattendue lors de l'inférence ou de l'entraînement |
| `503` | `MODEL_NOT_READY` / `DEPENDENCY_UNAVAILABLE` | Aucun modèle `@champion` disponible dans MLflow, ou MLflow/PostgreSQL indisponible |

---

## 5. Points d'alignement avec le dépôt existant (`main`, PR #36)

Suite à la fusion sur `main` de la modélisation complète (notebooks `05` à `08`, `src/ml2_projet/`) et de la nouvelle interface (`src/ui/interface.html`, PR #35), cinq points de synchronisation sont à prendre en compte pour l'implémentation de l'API et la carte **Liaison interface / API** :

1. **Chemin des endpoints dans `src/ui/interface.html`** :
   - L'interface appelle actuellement `${baseUrl}/api/predict` et `${baseUrl}/api/predict-file`.
   - Le cahier des charges (§7) impose `POST /predict` et `POST /train`.
   - **Décision recommandée** : exposer officiellement `POST /predict`, `POST /train`, `GET /health` (et `POST /predict/file`) à la racine, puis mettre à jour les URL dans `src/ui/interface.html` lors de la tâche *Liaison interface / API*.
2. **Mapping des champs de réponse côté UI** :
   - L'interface lit actuellement `data.statut ?? data.prediction`, `data.score` et `data.detail` (et `data.score_moyen` / `data.results` pour le lot fichier).
   - Elle devra être reliée aux champs normalisés `prediction_label`, `probability`, `model_version`, `inference_id` et `timestamp` (pour afficher la prédiction et sa traçabilité).
3. **Champs supplémentaires envoyés par l'interface (25 colonnes)** :
   - Le formulaire fusionné sur `main` envoie les 25 colonnes du dictionnaire EVE, incluant `habitabilite_classe` (cible optionnelle), `etoile_type_spectral` avec les valeurs étendues (`BD`, `WD`, `PSR`), et 6 variables non utilisées par `features_app`/`features_etendu` (`planete_densite_terre`, `planete_gravite_terre`, `planete_vitesse_liberation_terre`, `planete_periode_jours`, `planete_temp_equilibre_k`, `methode_detection`).
   - Le schéma Pydantic de `POST /predict` utilisera `extra="ignore"` (et un filtrage strict sur les colonnes attendues par le modèle avant l'inférence) afin de rester compatible avec le formulaire tout en **garantissant qu'aucune colonne cible n'entre jamais dans le modèle ni ne provoque de fuite de données**.
   - **Mise à jour** : ces 7 champs ignorés (`habitabilite_classe` et les 6 variables ci-dessus) ont depuis été retirés du formulaire manuel. Il n'envoie plus que les 18 colonnes du schéma `PredictRequest` (identifiants, 4 `features_app` et 12 variables `features_etendu`). L'import de fichiers tolère toujours ces colonnes : elles sont simplement ignorées par l'aperçu local et par l'API.
4. **Cohérence avec la modélisation finalisée (`src/ml2_projet/` & notebook 08)** :
   - Le gagnant retenu en validation croisée est **`rf`** (*Forêt aléatoire · équilibrée* sur les **4 variables `features_app`**, AP CV = `0.9765 ± 0.0198`, seuil OOF = `0.4967`, test final AP = `1.0` / F1 = `0.9333`).
   - Le pipeline scikit-learn produit par `construire_pipeline(..., seuil=seuil)` embarque `FixedThresholdClassifier`, et les clés de métriques internes de `src/ml2_projet/modelisation.py` utilisent `rappel` (à mapper vers `recall` dans le JSON de `POST /train`).
   - Les étapes de nettoyage (`03_nettoyage_donnees.ipynb` / `04_preparation_modelisation.ipynb`) n'étant pas encore extraites en module Python, `src/training/cleaning.py`, `training.py` et `validation.py` (avec intégration MLflow Tracking & Model Registry) restent à implémenter pour brancher `POST /train` de bout en bout.
5. **Dépendances Python (`pyproject.toml`) et ports d'intégration (`src/api/ports.py`)** :
   - Les dépendances de l'API (`fastapi`, `uvicorn[standard]`, `pydantic-settings`, `python-multipart`, `openpyxl`, `httpx`) sont ajoutées à `pyproject.toml` / `uv.lock` et validées sous Python 3.14.
   - `src/api/ports.py` expose deux contrats explicites (`InferenceRepository` pour `src/db/` et `TrainingPipelineRunner` pour `src/training/`) injectables via `create_app(...)` afin de brancher PostgreSQL et MLflow sans modifier les routes.
   - Lors de l'intégration de `mlflow` et `psycopg`, vérifier leur compatibilité avec `requires-python = ">=3.14"` (sinon ajuster la contrainte ou utiliser Python 3.12/3.13 dans Docker).

---

## 6. Plan de vérification (carte *Test de l'API* & CDC §13)

Tests locaux automatisés implémentés dans `tests/test_api.py` (exécutables via `uv run --locked python -m unittest discover -s tests -v`) :

- `GET /health` : retourne `200` quand les dépendances répondent ; retourne `503` si PostgreSQL ou MLflow est simulé indisponible.
- `POST /predict` avec entrée valide minimale (`features_app`) et complète (`features_etendu`) : retourne `200`, format JSON conforme, et vérifie l'insertion réelle d'une ligne dans PostgreSQL avec `model_version`.
- `POST /predict` avec entrée invalide (champ obligatoire manquant, rayon négatif, excentricité `>= 1`, `NaN`) : retourne `422` avec le format d'erreur standardisé.
- `POST /predict` sans modèle promu : retourne `503` (`MODEL_NOT_READY`).
- `POST /train` avec métrique au-dessus et à la limite du seuil (`metric >= threshold`) : logue dans MLflow, crée une nouvelle version dans le Registry et déplace l'alias `@champion`.
- `POST /train` avec métrique sous le seuil (`metric < threshold`) : retourne `status = "rejected"`, `promoted = false`, `rejection_reason = "below_threshold"`, et vérifie que le modèle `@champion` actif n'a pas été remplacé.
- Règle challenger vs champion (`tests/test_training.py`, `ChallengerVsChampionTest`) : un modèle fort est promu, puis un modèle plus faible mais au-dessus du seuil est refusé (`rejection_reason = "below_champion"`, run logué avec `promoted = 0`, `champion_version`, `champion_metric_value`) sans déplacer `@champion` ; une égalité et un meilleur modèle sont promus ; repli sur le seuil seul si le champion a été entraîné sur un autre jeu de données ou si sa lecture MLflow échoue.
- `POST /train` avec chemin de données non autorisé (`../etc/passwd`) : retourne `400` (`INVALID_DATASET_PATH`).
