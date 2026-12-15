"""Modèles Pydantic (requêtes, réponses et erreurs) de l'API EVE."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal, Sequence

from pydantic import BaseModel, ConfigDict, Field, field_validator

FEATURES_APP: tuple[str, ...] = (
    "planete_rayon_terre",
    "planete_masse_terre",
    "planete_flux_recu_terre",
    "etoile_temperature_k",
)

FEATURES_ETENDU: tuple[str, ...] = (
    *FEATURES_APP,
    "planete_demi_grand_axe_ua",
    "planete_excentricite",
    "etoile_masse_soleil",
    "etoile_rayon_soleil",
    "etoile_luminosite_soleil",
    "etoile_metallicite_dex",
    "etoile_age_gyr",
    "etoile_type_spectral",
    "masse_origine",
    "masse_est_une_borne",
    "excentricite_est_une_borne",
    "age_est_une_borne",
)

TARGET_AND_RESERVED_COLUMNS: frozenset[str] = frozenset(
    {
        "est_habitable",
        "habitabilite_classe",
        "habitabilite_libelle",
        "fold",
    }
)

SpectralType = Literal["O", "B", "A", "F", "G", "K", "M", "BD", "WD", "PSR"]
MassOrigin = Literal[
    "mesuree",
    "estimee_depuis_rayon",
    "minimale_msini",
    "msini_corrigee_inclinaison",
]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _blank_to_none(value: Any) -> Any:
    if isinstance(value, str) and value.strip() == "":
        return None
    return value


class PredictRequest(BaseModel):
    """Contrat d'entrée pour POST /predict (aligné sur le dictionnaire EVE et interface.html)."""

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "planete_nom": "Proxima Cen b",
                    "etoile_nom": "Proxima Cen",
                    "planete_rayon_terre": 1.03,
                    "planete_masse_terre": 1.07,
                    "planete_flux_recu_terre": 0.68,
                    "etoile_temperature_k": 2900.0,
                },
                {
                    "planete_nom": "Kepler-186 f",
                    "etoile_nom": "Kepler-186",
                    "planete_rayon_terre": 1.17,
                    "planete_masse_terre": 1.71,
                    "planete_flux_recu_terre": 0.29,
                    "etoile_temperature_k": 3755.0,
                    "planete_demi_grand_axe_ua": 0.43,
                    "planete_excentricite": 0.04,
                    "etoile_masse_soleil": 0.54,
                    "etoile_rayon_soleil": 0.52,
                    "etoile_luminosite_soleil": 0.05,
                    "etoile_metallicite_dex": -0.26,
                    "etoile_age_gyr": 4.0,
                    "etoile_type_spectral": "M",
                    "masse_origine": "estimee_depuis_rayon",
                    "masse_est_une_borne": 0,
                    "excentricite_est_une_borne": 1,
                    "age_est_une_borne": 0,
                },
            ]
        },
    )

    # A. Variables obligatoires (features_app)
    planete_rayon_terre: float = Field(
        ...,
        gt=0,
        le=100,
        allow_inf_nan=False,
        description="Rayon de la planète en rayons terrestres (R⊕).",
    )
    planete_masse_terre: float = Field(
        ...,
        gt=0,
        le=100000,
        allow_inf_nan=False,
        description="Masse de la planète en masses terrestres (M⊕).",
    )
    planete_flux_recu_terre: float = Field(
        ...,
        gt=0,
        le=1000000,
        allow_inf_nan=False,
        description="Flux stellaire incident moyen reçu (S⊕).",
    )
    etoile_temperature_k: float = Field(
        ...,
        ge=100,
        le=60000,
        allow_inf_nan=False,
        description="Température effective photosphérique de l'étoile (K).",
    )

    # B. Variables optionnelles (features_etendu)
    planete_demi_grand_axe_ua: float | None = Field(
        default=None, gt=0, le=10000, allow_inf_nan=False
    )
    planete_excentricite: float | None = Field(
        default=None, ge=0, lt=1, allow_inf_nan=False
    )
    etoile_masse_soleil: float | None = Field(
        default=None, gt=0, le=150, allow_inf_nan=False
    )
    etoile_rayon_soleil: float | None = Field(
        default=None, gt=0, le=1000, allow_inf_nan=False
    )
    etoile_luminosite_soleil: float | None = Field(
        default=None, gt=0, le=1000000, allow_inf_nan=False
    )
    etoile_metallicite_dex: float | None = Field(
        default=None, ge=-5.0, le=2.0, allow_inf_nan=False
    )
    etoile_age_gyr: float | None = Field(
        default=None, ge=0.0, le=20.0, allow_inf_nan=False
    )
    etoile_type_spectral: SpectralType | None = Field(default=None)
    masse_origine: MassOrigin | None = Field(default=None)
    masse_est_une_borne: Literal[0, 1] | None = Field(default=None)
    excentricite_est_une_borne: Literal[0, 1] | None = Field(default=None)
    age_est_une_borne: Literal[0, 1] | None = Field(default=None)

    # C. Métadonnées optionnelles de contexte (jamais passées au modèle ML)
    planete_nom: str | None = Field(default=None, max_length=120)
    etoile_nom: str | None = Field(default=None, max_length=120)

    @field_validator(
        "planete_demi_grand_axe_ua",
        "planete_excentricite",
        "etoile_masse_soleil",
        "etoile_rayon_soleil",
        "etoile_luminosite_soleil",
        "etoile_metallicite_dex",
        "etoile_age_gyr",
        "masse_origine",
        "masse_est_une_borne",
        "excentricite_est_une_borne",
        "age_est_une_borne",
        mode="before",
    )
    @classmethod
    def normalize_blank(cls, value: Any) -> Any:
        return _blank_to_none(value)

    @field_validator("etoile_type_spectral", mode="before")
    @classmethod
    def normalize_spectral_type(cls, value: Any) -> Any:
        value = _blank_to_none(value)
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("planete_nom", "etoile_nom", mode="before")
    @classmethod
    def normalize_names(cls, value: Any) -> Any:
        value = _blank_to_none(value)
        if isinstance(value, str):
            return value.strip()
        return value

    def to_feature_dict(self, expected_columns: Sequence[str]) -> dict[str, Any]:
        """Extrait uniquement les colonnes attendues par le modèle (anti-fuite)."""
        dumped = self.model_dump()
        return {
            col: dumped.get(col)
            for col in expected_columns
            if col not in TARGET_AND_RESERVED_COLUMNS
        }

    def to_storage_dict(self) -> dict[str, Any]:
        """Payload validé et nettoyé pour la traçabilité en base."""
        return self.model_dump(exclude_none=False)


class PredictResponse(BaseModel):
    """Réponse JSON de POST /predict."""

    inference_id: str
    planete_nom: str | None = None
    prediction: Literal[0, 1]
    prediction_label: str
    probability: float
    decision_threshold: float
    model_name: str
    model_version: str
    model_alias: str
    timestamp: datetime
    latency_ms: float


class BatchPredictItem(BaseModel):
    """Résultat unitaire au sein d'un lot POST /predict/file."""

    row_index: int
    inference_id: str | None = None
    planete_nom: str | None = None
    etoile_nom: str | None = None
    prediction: Literal[0, 1] | None = None
    prediction_label: str | None = None
    probability: float | None = None
    status: Literal["success", "error"]
    error: str | None = None


class BatchPredictResponse(BaseModel):
    """Réponse JSON de POST /predict/file."""

    file_name: str
    total_rows: int
    succeeded: int
    failed: int
    habitable_count: int
    average_probability: float | None = None
    model_name: str
    model_version: str
    model_alias: str
    timestamp: datetime
    latency_ms: float
    results: list[BatchPredictItem]


class TrainRequest(BaseModel):
    """Paramètres optionnels de déclenchement pour POST /train."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "dataset_path": "data.csv",
                    "model_id": "rf",
                    "metric_threshold": 0.85,
                }
            ]
        },
    )

    dataset_path: str | None = Field(
        default=None,
        description="Chemin relatif dans TRAINING_DATA_DIR (défaut : TRAINING_DEFAULT_DATASET).",
    )
    model_id: str | None = Field(
        default=None,
        description="Identifiant d'une variante du catalogue src/ml2_projet/modeles.py (défaut : rf).",
    )
    metric_threshold: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        allow_inf_nan=False,
        description="Surcharge ponctuelle du seuil TRAINING_METRIC_THRESHOLD.",
    )


class TrainResponse(BaseModel):
    """Réponse JSON de POST /train."""

    status: Literal["promoted", "rejected"]
    promoted: bool
    run_id: str
    model_id: str
    feature_set: str
    metric_name: str
    metric_value: float
    threshold: float
    decision_threshold: float | None = None
    metrics: dict[str, float]
    model_name: str
    registered_version: str | None = None
    active_model_version: str | None = None
    model_alias: str
    rejection_reason: Literal["below_threshold", "below_champion"] | None = Field(
        default=None,
        description="Motif du refus : sous le seuil, ou moins bon que le @champion actuel.",
    )
    champion_version: str | None = Field(
        default=None,
        description="Version du @champion au moment de la décision (None si aucun).",
    )
    champion_metric_value: float | None = Field(
        default=None,
        description="Score du @champion sur la même métrique (None si non comparable).",
    )
    champion_comparison: str | None = Field(
        default=None,
        description=(
            "Statut de la comparaison : compared, no_champion, metric_unavailable, "
            "metric_mismatch, dataset_mismatch ou error."
        ),
    )
    duration_s: float
    timestamp: datetime
    message: str


class TrainingRunRecord(BaseModel):
    """Résumé normalisé d'un run d'entraînement MLflow (API POST /train ou notebook 08)."""

    run_id: str
    run_name: str | None = None
    experiment_id: str
    experiment_name: str
    status: str
    source: str
    run_kind: str | None = None
    model_id: str | None = None
    model_label: str | None = None
    family: str | None = None
    feature_set: str | None = None
    transformation: str | None = None
    dataset_name: str | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    duration_s: float | None = None

    promoted: bool | None = None
    promotion_metric_name: str | None = None
    promotion_metric_value: float | None = None
    promotion_threshold: float | None = None
    decision_threshold: float | None = None
    registered_version: str | None = None
    model_aliases: list[str] = Field(default_factory=list)
    is_active_champion: bool = False

    ap_cv: float | None = None
    ap_cv_std: float | None = None
    ap_oof: float | None = None
    f1: float | None = None
    roc_auc: float | None = None
    precision: float | None = None
    recall: float | None = None
    test_ap: float | None = None
    test_f1: float | None = None
    test_roc_auc: float | None = None
    test_precision: float | None = None
    test_recall: float | None = None

    metrics: dict[str, float] = Field(default_factory=dict)
    params: dict[str, str] = Field(default_factory=dict)
    hyperparameters: dict[str, str] = Field(default_factory=dict)
    tags: dict[str, str] = Field(default_factory=dict)


class ModelHistorySummary(BaseModel):
    """Synthèse agrégée des entraînements par variante de modèle."""

    model_id: str
    model_label: str | None = None
    family: str | None = None
    feature_set: str | None = None
    runs_count: int
    promoted_count: int
    best_ap_cv: float | None = None
    best_test_ap: float | None = None
    best_f1: float | None = None
    latest_run_at: datetime | None = None
    latest_run_id: str | None = None
    has_active_champion: bool = False


class TrainingHistoryResponse(BaseModel):
    """Réponse JSON de GET /train/history."""

    total: int
    total_all_runs: int
    limit: int
    offset: int
    active_model_name: str
    active_model_alias: str
    active_model_version: str | None = None
    active_run_id: str | None = None
    experiments: list[str] = Field(default_factory=list)
    available_models: list[str] = Field(default_factory=list)
    available_families: list[str] = Field(default_factory=list)
    available_sources: list[str] = Field(default_factory=list)
    models_summary: list[ModelHistorySummary] = Field(default_factory=list)
    items: list[TrainingRunRecord] = Field(default_factory=list)


class HealthServices(BaseModel):
    api: Literal["ok"]
    database: Literal["ok", "unavailable", "not_configured"]
    mlflow: Literal["ok", "unavailable", "not_configured"]


class HealthModelInfo(BaseModel):
    loaded: bool
    name: str
    alias: str
    version: str | None = None
    source: str | None = None


class HealthResponse(BaseModel):
    status: Literal["healthy", "degraded", "unhealthy"]
    timestamp: datetime
    services: HealthServices
    model: HealthModelInfo


class ModelInfoResponse(BaseModel):
    name: str
    alias: str
    version: str
    source: str
    feature_set: str | None = None
    expected_columns: list[str]
    decision_threshold: float
    loaded_at: datetime


class InferenceRecord(BaseModel):
    id: str
    created_at: datetime
    input_data: dict[str, Any]
    prediction: int | None = None
    probability: float | None = None
    model_version: str
    model_alias: str = "champion"
    status: Literal["success", "error"]
    latency_ms: float | None = None
    error_message: str | None = None


class InferencesListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[InferenceRecord]


class ErrorDetail(BaseModel):
    field: str | None = None
    reason: str
    received: Any = None


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    details: list[ErrorDetail] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=utc_now)
