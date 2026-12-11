
"""
SQLite storage for Code Execution Engine results.

Stores submitted code and structured execution results
so experiments can be retrieved, searched, and analyzed.
"""

import json
import sqlite3
from datetime import date, datetime
from pathlib import Path

from .model import ExecutionRequest, ExecutionResponse


# Default database location: project_root/data/execution_results.db
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATABASE_PATH = PROJECT_ROOT / "data" / "execution_results.db"

VALID_STATUSES = {"success", "error", "timeout"}


class ExecutionResultStorage:
    """Persist, retrieve, search, and analyze execution results."""

    def __init__(
        self,
        database_path: str | Path = DEFAULT_DATABASE_PATH,
    ):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize_database()

    def _connect(self):
        """Create a database connection."""
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    @staticmethod
    def _validate_limit(limit: int):
        """Validate the number of history records requested."""
        if limit < 1:
            raise ValueError("Limit must be greater than zero")

    def initialize_database(self):
        """Create the table and safely migrate older database schemas."""

        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS execution_results (
                    execution_id TEXT PRIMARY KEY,
                    code TEXT NOT NULL,
                    language TEXT NOT NULL,
                    status TEXT NOT NULL,
                    stdout TEXT,
                    stderr TEXT,
                    exit_code INTEGER,
                    execution_time_ms INTEGER NOT NULL,
                    started_at TEXT,
                    completed_at TEXT,
                    truncated_output INTEGER NOT NULL DEFAULT 0,
                    saved_at TEXT NOT NULL,
                    error_type TEXT,
                    message TEXT,
                    suggestions TEXT
                )
                """
            )

            # Add new fields to existing databases without deleting records.
            existing_columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(execution_results)"
                ).fetchall()
            }

            migrations = {
                "error_type": "ALTER TABLE execution_results ADD COLUMN error_type TEXT",
                "message": "ALTER TABLE execution_results ADD COLUMN message TEXT",
                "suggestions": "ALTER TABLE execution_results ADD COLUMN suggestions TEXT",
            }

            for column, migration_sql in migrations.items():
                if column not in existing_columns:
                    connection.execute(migration_sql)

    @staticmethod
    def _row_to_dict(row) -> dict:
        """Convert a database row into a response-friendly dictionary."""

        result = dict(row)

        raw_suggestions = result.get("suggestions")

        if raw_suggestions:
            try:
                result["suggestions"] = json.loads(raw_suggestions)
            except (TypeError, json.JSONDecodeError):
                result["suggestions"] = []
        else:
            result["suggestions"] = []

        return result

    def save_result(
        self,
        request: ExecutionRequest,
        response: ExecutionResponse,
    ) -> None:
        """Save an execution request and its complete result."""

        if not response.execution_id:
            raise ValueError("Execution ID cannot be empty")

        with self._connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO execution_results (
                    execution_id,
                    code,
                    language,
                    status,
                    stdout,
                    stderr,
                    exit_code,
                    execution_time_ms,
                    started_at,
                    completed_at,
                    truncated_output,
                    saved_at,
                    error_type,
                    message,
                    suggestions
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    response.execution_id,
                    request.code,
                    request.language,
                    response.status,
                    response.stdout,
                    response.stderr,
                    response.exit_code,
                    response.execution_time_ms,
                    response.started_at.isoformat()
                    if response.started_at else None,
                    response.completed_at.isoformat()
                    if response.completed_at else None,
                    int(response.truncated_output),
                    datetime.now().astimezone().isoformat(),
                    response.error_type,
                    response.message,
                    json.dumps(response.suggestions),
                ),
            )

    def get_result(self, execution_id: str) -> dict | None:
        """Retrieve one execution result by its ID."""

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM execution_results
                WHERE execution_id = ?
                """,
                (execution_id,),
            ).fetchone()

        return self._row_to_dict(row) if row else None

    def get_history(self, limit: int = 100) -> list[dict]:
        """Retrieve recent execution results."""

        self._validate_limit(limit)

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM execution_results
                ORDER BY saved_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return [self._row_to_dict(row) for row in rows]

    def get_history_by_status(
        self,
        status: str,
        limit: int = 100,
    ) -> list[dict]:
        """Retrieve execution history filtered by status."""

        self._validate_limit(limit)

        status = status.lower().strip()

        if status not in VALID_STATUSES:
            raise ValueError(
                "Status must be success, error, or timeout"
            )

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM execution_results
                WHERE LOWER(status) = ?
                ORDER BY saved_at DESC
                LIMIT ?
                """,
                (status, limit),
            ).fetchall()

        return [self._row_to_dict(row) for row in rows]

    def search_history(
        self,
        search_term: str,
        limit: int = 100,
    ) -> list[dict]:
        """Search execution history by code, output, or error feedback."""

        self._validate_limit(limit)

        search_term = search_term.strip()

        if not search_term:
            raise ValueError("Search term cannot be empty")

        pattern = f"%{search_term}%"

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM execution_results
                WHERE code LIKE ?
                   OR stdout LIKE ?
                   OR stderr LIKE ?
                   OR error_type LIKE ?
                   OR message LIKE ?
                   OR suggestions LIKE ?
                ORDER BY saved_at DESC
                LIMIT ?
                """,
                (
                    pattern,
                    pattern,
                    pattern,
                    pattern,
                    pattern,
                    pattern,
                    limit,
                ),
            ).fetchall()

        return [self._row_to_dict(row) for row in rows]

    def get_history_by_date_range(
        self,
        start_date: str,
        end_date: str,
        limit: int = 100,
    ) -> list[dict]:
        """
        Retrieve history saved between two inclusive ISO dates.

        Expected format: YYYY-MM-DD.
        """

        self._validate_limit(limit)

        try:
            start = date.fromisoformat(start_date)
            end = date.fromisoformat(end_date)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                "Dates must use YYYY-MM-DD format"
            ) from exc

        if start > end:
            raise ValueError(
                "Start date cannot be later than end date"
            )

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM execution_results
                WHERE DATE(saved_at) BETWEEN ? AND ?
                ORDER BY saved_at DESC
                LIMIT ?
                """,
                (start.isoformat(), end.isoformat(), limit),
            ).fetchall()

        return [self._row_to_dict(row) for row in rows]

    def get_history_statistics(self) -> dict:
        """Return summary statistics for all stored executions."""

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT
                    COUNT(*) AS total_executions,
                    SUM(CASE WHEN LOWER(status) = 'success'
                        THEN 1 ELSE 0 END) AS success_count,
                    SUM(CASE WHEN LOWER(status) = 'error'
                        THEN 1 ELSE 0 END) AS error_count,
                    SUM(CASE WHEN LOWER(status) = 'timeout'
                        THEN 1 ELSE 0 END) AS timeout_count,
                    COALESCE(AVG(execution_time_ms), 0)
                        AS average_execution_time_ms
                FROM execution_results
                """
            ).fetchone()

        return {
            "total_executions": row["total_executions"],
            "success_count": row["success_count"] or 0,
            "error_count": row["error_count"] or 0,
            "timeout_count": row["timeout_count"] or 0,
            "average_execution_time_ms": round(
                row["average_execution_time_ms"], 2
            ),
        }
