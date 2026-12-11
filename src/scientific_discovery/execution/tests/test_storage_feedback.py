
import sqlite3
from datetime import datetime, timezone

from src.scientific_discovery.execution.model import (
    ExecutionRequest,
    ExecutionResponse,
)
from src.scientific_discovery.execution.storage import (
    ExecutionResultStorage,
)


def test_error_feedback_is_saved_and_retrieved(tmp_path):
    """Error feedback should survive SQLite storage and retrieval."""

    database = tmp_path / "feedback.db"
    storage = ExecutionResultStorage(database)

    request = ExecutionRequest(code="print(1 / 0)")

    response = ExecutionResponse(
        execution_id="feedback-001",
        status="error",
        stderr="ZeroDivisionError: division by zero",
        exit_code=1,
        execution_time_ms=100,
        error_type="zero_division_error",
        message="Python execution failed.",
        suggestions=["Check that the divisor is not zero."],
    )

    storage.save_result(request, response)

    result = storage.get_result("feedback-001")

    assert result is not None
    assert result["error_type"] == "zero_division_error"
    assert result["message"] == "Python execution failed."
    assert result["suggestions"] == [
        "Check that the divisor is not zero."
    ]


def test_error_feedback_is_searchable(tmp_path):
    """History search should find stored error feedback."""

    storage = ExecutionResultStorage(
        tmp_path / "search_feedback.db"
    )

    request = ExecutionRequest(code="print(1 / 0)")

    response = ExecutionResponse(
        execution_id="feedback-002",
        status="error",
        error_type="zero_division_error",
        message="Division error occurred.",
        suggestions=["Check the divisor."],
    )

    storage.save_result(request, response)

    results = storage.search_history("zero_division_error")

    assert len(results) == 1
    assert results[0]["execution_id"] == "feedback-002"


def test_old_database_records_survive_migration(tmp_path):
    """Existing database records should survive schema migration."""

    database = tmp_path / "old_database.db"

    now = datetime.now(timezone.utc).isoformat()

    # Create a database using the previous schema.
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            CREATE TABLE execution_results (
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

        connection.execute(
            """
            INSERT INTO execution_results (
                execution_id, code, language, status,
                stdout, stderr, exit_code, execution_time_ms,
                started_at, completed_at, truncated_output, saved_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "old-execution-001",
                "print(42)",
                "python",
                "success",
                "42\n",
                "",
                0,
                100,
                now,
                now,
                0,
                now,
            ),
        )

    # Initialize the updated storage class to trigger migration.
    storage = ExecutionResultStorage(database)

    result = storage.get_result("old-execution-001")

    assert result is not None
    assert result["code"] == "print(42)"
    assert result["stdout"] == "42\n"
    assert result["status"] == "success"

    # Old records should receive safe defaults for new fields.
    assert result["error_type"] is None
    assert result["message"] is None
    assert result["suggestions"] == []
