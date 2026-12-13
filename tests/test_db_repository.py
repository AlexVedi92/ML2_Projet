"""Tests unitaires de PostgresInferenceRepository (src/db/repository.py)."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import psycopg

from db.repository import PostgresInferenceRepository


class PostgresRepositoryTest(unittest.TestCase):
    def test_empty_database_url_raises(self) -> None:
        with self.assertRaises(ValueError):
            PostgresInferenceRepository("   ")

    def test_health_status_ok_and_unavailable(self) -> None:
        repo = PostgresInferenceRepository("postgresql://eve:pass@localhost:5432/eve_db")

        mock_conn = MagicMock()
        mock_cm = MagicMock()
        mock_cm.__enter__.return_value = mock_conn
        mock_cm.__exit__.return_value = False

        with patch("db.repository.psycopg.connect", return_value=mock_cm):
            self.assertEqual(repo.health_status(), "ok")
        mock_conn.execute.assert_called_once_with("SELECT 1")

        with patch("db.repository.psycopg.connect", side_effect=psycopg.OperationalError("down")):
            self.assertEqual(repo.health_status(), "unavailable")

    def test_save_and_list_initialize_schema_lazily(self) -> None:
        repo = PostgresInferenceRepository("postgresql://eve:pass@localhost:5432/eve_db")

        mock_conn = MagicMock()
        mock_conn.execute.return_value.fetchone.return_value = {"total": 1}
        mock_conn.execute.return_value.fetchall.return_value = [
            {
                "id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
                "created_at": datetime.now(timezone.utc),
                "input_data": {"planete_nom": "Terre"},
                "prediction": 1,
                "probability": 0.91,
                "model_version": "1",
                "model_alias": "champion",
                "status": "success",
                "latency_ms": 4.2,
                "error_message": None,
            }
        ]
        mock_cm = MagicMock()
        mock_cm.__enter__.return_value = mock_conn
        mock_cm.__exit__.return_value = False

        with patch("db.repository.psycopg.connect", return_value=mock_cm) as connect_mock:
            repo.save_inference(
                {
                    "id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
                    "created_at": datetime.now(timezone.utc),
                    "input_data": {"planete_nom": "Terre"},
                    "prediction": 1,
                    "probability": 0.91,
                    "model_version": "1",
                    "model_alias": "champion",
                    "status": "success",
                    "latency_ms": 4.2,
                    "error_message": None,
                }
            )
            self.assertTrue(repo._schema_initialized)
            rows, total = repo.list_inferences(limit=10, offset=0)

        self.assertEqual(total, 1)
        self.assertEqual(len(rows), 1)
        # 1 connect pour init_schema + 1 pour save_inference + 1 pour list_inferences
        self.assertEqual(connect_mock.call_count, 3)


if __name__ == "__main__":
    unittest.main()
