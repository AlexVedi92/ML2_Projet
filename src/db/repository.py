from __future__ import annotations

import logging
from typing import Any, Literal

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

logger = logging.getLogger("eve.db.repository")


class PostgresInferenceRepository:
    """Persiste les inférences de l'API EVE dans PostgreSQL."""

    def __init__(self, database_url: str) -> None:
        if not database_url.strip():
            raise ValueError("DATABASE_URL ne peut pas être vide.")
        self._database_url = database_url
        self._schema_initialized = False

    def init_schema(self) -> None:
        """Crée la table d'historique si elle n'existe pas."""
        with psycopg.connect(self._database_url, connect_timeout=5) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS inferences (
                    id UUID PRIMARY KEY,
                    created_at TIMESTAMPTZ NOT NULL,
                    input_data JSONB NOT NULL,
                    prediction INTEGER,
                    probability DOUBLE PRECISION,
                    model_version VARCHAR(64) NOT NULL,
                    model_alias VARCHAR(64) NOT NULL DEFAULT 'champion',
                    status VARCHAR(16) NOT NULL
                        CHECK (status IN ('success', 'error')),
                    latency_ms DOUBLE PRECISION,
                    error_message TEXT
                )
                """
            )
        self._schema_initialized = True

    def health_status(self) -> Literal["ok", "unavailable"]:
        """Vérifie que PostgreSQL accepte une connexion."""
        try:
            with psycopg.connect(self._database_url, connect_timeout=3) as connection:
                connection.execute("SELECT 1")
        except psycopg.Error:
            logger.exception("PostgreSQL est indisponible.")
            return "unavailable"
        return "ok"

    def save_inference(self, record: dict[str, Any]) -> None:
        """Enregistre une inférence réussie ou en erreur."""
        if not self._schema_initialized:
            self.init_schema()
        with psycopg.connect(self._database_url, connect_timeout=5) as connection:
            connection.execute(
                """
                INSERT INTO inferences (
                    id,
                    created_at,
                    input_data,
                    prediction,
                    probability,
                    model_version,
                    model_alias,
                    status,
                    latency_ms,
                    error_message
                )
                VALUES (
                    %s::uuid,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s
                )
                """,
                (
                    record["id"],
                    record["created_at"],
                    Jsonb(record["input_data"]),
                    record["prediction"],
                    record["probability"],
                    record["model_version"],
                    record["model_alias"],
                    record["status"],
                    record["latency_ms"],
                    record["error_message"],
                ),
            )

    def list_inferences(
        self,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        """Retourne les inférences les plus récentes et le nombre total."""
        if not self._schema_initialized:
            self.init_schema()
        with psycopg.connect(
            self._database_url,
            row_factory=dict_row,
            connect_timeout=5,
        ) as connection:
            total_row = connection.execute(
                "SELECT COUNT(*) AS total FROM inferences"
            ).fetchone()

            rows = connection.execute(
                """
                SELECT
                    id::text AS id,
                    created_at,
                    input_data,
                    prediction,
                    probability,
                    model_version,
                    model_alias,
                    status,
                    latency_ms,
                    error_message
                FROM inferences
                ORDER BY created_at DESC, id DESC
                LIMIT %s OFFSET %s
                """,
                (limit, offset),
            ).fetchall()

        return rows, total_row["total"]