
"""
SQLite storage for Code Execution Engine results.

Stores submitted code and structured execution results
so experiments can be retrieved later.
"""

import sqlite3
from datetime import datetime
from pathlib import Path

from .model import ExecutionRequest, ExecutionResponse


# Default database location: project_root/data/execution_results.db
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATABASE_PATH = (
    PROJECT_ROOT / "data" / "execution_results.db"
)


class ExecutionResultStorage:
    """Persist and retrieve execution results using SQLite."""

    def __init__(
        self,
        database_path: str | Path = DEFAULT_DATABASE_PATH,
    ):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )
        self.initialize_database()

    def _connect(self):
        """Create a database connection."""
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize_database(self):
        """Create the execution results table if it does not exist."""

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
                    saved_at TEXT NOT NULL
                )
                """
            )

    def save_result(
        self,
        request: ExecutionRequest,
        response: ExecutionResponse,
    ) -> None:
        """Save an execution request and its result."""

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
                    saved_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                ),
            )

    def get_result(
        self,
        execution_id: str,
    ) -> dict | None:
        """Retrieve one execution result by its ID."""

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM execution_results
                WHERE execution_id = ?
                """,
                (execution_id,),
            ).fetchone()

        return dict(row) if row else None

    def get_history(
        self,
        limit: int = 100,
    ) -> list[dict]:
        """Retrieve recent execution results."""

        if limit < 1:
            raise ValueError("Limit must be greater than zero")

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM execution_results
                ORDER BY saved_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return [dict(row) for row in rows]
