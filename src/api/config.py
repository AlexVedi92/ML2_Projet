"""Configuration de l'API chargée depuis les variables d'environnement."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Paramètres applicatifs de l'API EVE (cf. ressources/definition_api.md §2.6)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Serveur API
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000, ge=1, le=65535)
    log_level: str = Field(default="INFO")
    cors_origins: str = Field(
        default="http://localhost:8000,http://127.0.0.1:8000,http://localhost:3000,http://127.0.0.1:3000"
    )
    ui_dir: str | None = Field(default=None)

    # PostgreSQL (branché quand src/db sera disponible)
    database_url: str | None = Field(default=None)

    # MLflow Tracking & Model Registry
    mlflow_tracking_uri: str | None = Field(default=None)
    mlflow_experiment_name: str = Field(default="eve-habitabilite")
    mlflow_model_name: str = Field(default="eve-habitable-classifier")
    mlflow_model_alias: str = Field(default="champion")

    # Option locale de développement (chemin vers un pipeline.joblib ou son dossier final)
    local_model_path: str | None = Field(default=None)

    # Entraînement (POST /train)
    training_data_dir: str = Field(default="ressources/raw")
    training_default_dataset: str = Field(default="data.csv")
    training_default_model_id: str = Field(default="rf")
    training_metric_name: str = Field(default="ap")
    training_metric_threshold: float = Field(default=0.85, ge=0.0, le=1.0)
    train_api_key: str | None = Field(default=None)

    # Limites d'import fichier (POST /predict/file)
    max_upload_size_mb: int = Field(default=10, ge=1, le=100)
    max_batch_rows: int = Field(default=5000, ge=1, le=50000)

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
        return origins or ["*"]

    @property
    def training_data_root(self) -> Path:
        return Path(self.training_data_dir).resolve()

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    """Retourne l'instance de configuration mise en cache."""
    return Settings()
