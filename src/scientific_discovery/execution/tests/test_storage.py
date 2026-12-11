
from datetime import datetime, timezone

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
    """Create an isolated temporary SQLite database."""
    database_path = tmp_path / "test_execution.db"
    return ExecutionResultStorage(database_path)


def create_request(code="print(10 + 20)"):
    return ExecutionRequest(code=code)


def create_response(
    execution_id="test-execution-001",
    status="success",
    stdout="30\n",
    stderr="",
):
    now = datetime.now(timezone.utc)

    return ExecutionResponse(
        execution_id=execution_id,
        status=status,
        stdout=stdout,
        stderr=stderr,
        exit_code=0 if status == "success" else 1,
        execution_time_ms=120,
        started_at=now,
        completed_at=now,
        truncated_output=False,
    )


def test_database_initialization(storage):
    """Database should initialize successfully."""
    assert storage.database_path.exists()


def test_save_and_retrieve_result(storage):
    """Saved execution results should be retrievable."""
    request = create_request()
    response = create_response()

    storage.save_result(request, response)

    result = storage.get_result(response.execution_id)

    assert result is not None
    assert result["execution_id"] == response.execution_id
    assert result["code"] == request.code
    assert result["status"] == "success"
    assert result["stdout"] == "30\n"
    assert result["exit_code"] == 0


def test_retrieve_nonexistent_result(storage):
    """Unknown execution IDs should return None."""
    result = storage.get_result("unknown-id")

    assert result is None


def test_save_error_result(storage):
    """Error output should also be stored."""
    request = create_request("print(1 / 0)")
    response = create_response(
        execution_id="error-execution",
        status="error",
        stdout="",
        stderr="ZeroDivisionError",
    )

    storage.save_result(request, response)

    result = storage.get_result("error-execution")

    assert result["status"] == "error"
    assert result["stderr"] == "ZeroDivisionError"


def test_execution_history(storage):
    """History should contain saved executions."""
    for number in range(3):
        request = create_request(f"print({number})")
        response = create_response(
            execution_id=f"execution-{number}",
            stdout=f"{number}\n",
        )
        storage.save_result(request, response)

    history = storage.get_history()

    assert len(history) == 3
    assert {
        item["execution_id"] for item in history
    } == {
        "execution-0",
        "execution-1",
        "execution-2",
    }


def test_history_limit(storage):
    """History should respect the requested limit."""
    for number in range(3):
        storage.save_result(
            create_request(),
            create_response(execution_id=f"execution-{number}"),
        )

    history = storage.get_history(limit=2)

    assert len(history) == 2


def test_invalid_history_limit(storage):
    """Invalid history limits should raise ValueError."""
    with pytest.raises(ValueError):
        storage.get_history(limit=0)


def test_empty_execution_id(storage):
    """Results without an execution ID should not be saved."""
    request = create_request()
    response = create_response(execution_id="")

    with pytest.raises(ValueError):
        storage.save_result(request, response)
