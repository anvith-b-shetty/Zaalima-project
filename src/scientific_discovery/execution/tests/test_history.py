
from datetime import date, datetime, timezone

import pytest

from src.scientific_discovery.execution.model import (
    ExecutionRequest,
    ExecutionResponse,
)
from src.scientific_discovery.execution.storage import (
    ExecutionResultStorage,
)


@pytest.fixture
def storage(tmp_path):
    database = tmp_path / "test_history.db"
    return ExecutionResultStorage(database)


def save_execution(storage, execution_id, code, status, stdout=""):
    request = ExecutionRequest(code=code)

    response = ExecutionResponse(
        execution_id=execution_id,
        status=status,
        stdout=stdout,
        stderr="",
        exit_code=0 if status == "success" else 1,
        execution_time_ms=100,
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
        truncated_output=False,
    )

    storage.save_result(request, response)


def test_filter_history_by_status(storage):
    save_execution(storage, "1", "print(10)", "success")
    save_execution(storage, "2", "print(1/0)", "error")
    save_execution(storage, "3", "print(20)", "success")

    results = storage.get_history_by_status("success")

    assert len(results) == 2
    assert all(item["status"] == "success" for item in results)


def test_filter_history_invalid_status(storage):
    with pytest.raises(ValueError):
        storage.get_history_by_status("unknown")


def test_search_history_by_code(storage):
    save_execution(storage, "1", "print(hello)", "success")
    save_execution(storage, "2", "print(123)", "success")

    results = storage.search_history("hello")

    assert len(results) == 1
    assert results[0]["execution_id"] == "1"


def test_search_history_by_output(storage):
    save_execution(
        storage, "1", "print(123)", "success", stdout="Hello World"
    )

    results = storage.search_history("Hello World")

    assert len(results) == 1
    assert results[0]["execution_id"] == "1"


def test_search_history_empty_term(storage):
    with pytest.raises(ValueError):
        storage.search_history("   ")


def test_filter_history_by_date_range(storage):
    save_execution(storage, "1", "print(10)", "success")

    today = date.today().isoformat()
    results = storage.get_history_by_date_range(today, today)

    assert len(results) == 1


def test_invalid_date_format(storage):
    with pytest.raises(ValueError):
        storage.get_history_by_date_range(
            "invalid-date", "2026-12-31"
        )


def test_reversed_date_range(storage):
    with pytest.raises(ValueError):
        storage.get_history_by_date_range(
            "2026-12-31", "2026-01-01"
        )


def test_history_statistics(storage):
    save_execution(storage, "1", "print(10)", "success")
    save_execution(storage, "2", "print(1/0)", "error")
    save_execution(storage, "3", "print(20)", "timeout")

    stats = storage.get_history_statistics()

    assert stats["total_executions"] == 3
    assert stats["success_count"] == 1
    assert stats["error_count"] == 1
    assert stats["timeout_count"] == 1
    assert stats["average_execution_time_ms"] == 100.0


def test_empty_history_statistics(storage):
    stats = storage.get_history_statistics()

    assert stats["total_executions"] == 0
    assert stats["success_count"] == 0
    assert stats["error_count"] == 0
    assert stats["timeout_count"] == 0
