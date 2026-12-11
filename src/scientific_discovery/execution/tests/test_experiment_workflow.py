
"""Integration tests for the experiment execution workflow."""

import pytest
from fastapi.testclient import TestClient

from src.scientific_discovery.execution import api
from src.scientific_discovery.execution.model import ExecutionResponse
from src.scientific_discovery.execution.storage import ExecutionResultStorage


@pytest.fixture
def workflow_client(tmp_path, monkeypatch):
    """Create an API client with isolated SQLite storage."""

    test_database = tmp_path / "workflow_test.db"
    test_storage = ExecutionResultStorage(test_database)

    monkeypatch.setattr(api, "result_storage", test_storage)

    return TestClient(api.app), test_storage


def test_successful_experiment_is_saved(workflow_client, monkeypatch):
    """Successful execution should be stored and retrievable."""

    client, storage = workflow_client

    def mock_execute(request):
        return ExecutionResponse(
            execution_id="workflow-success-001",
            status="success",
            stdout="30\n",
            stderr="",
            exit_code=0,
            execution_time_ms=100,
        )

    monkeypatch.setattr(api.code_executor, "execute", mock_execute)

    response = client.post(
        "/execution/execute",
        json={"code": "print(10 + 20)"},
    )

    assert response.status_code == 200
    assert response.json()["execution_id"] == "workflow-success-001"

    saved_result = storage.get_result("workflow-success-001")

    assert saved_result is not None
    assert saved_result["status"] == "success"
    assert saved_result["stdout"] == "30\n"


def test_failed_experiment_is_saved(workflow_client, monkeypatch):
    """Failed execution should also be stored."""

    client, storage = workflow_client

    def mock_execute(request):
        return ExecutionResponse(
            execution_id="workflow-error-001",
            status="error",
            stdout="",
            stderr="ZeroDivisionError: division by zero",
            exit_code=1,
            execution_time_ms=100,
            error_type="zero_division_error",
            message="Python execution failed.",
            suggestions=["Check that the divisor is not zero."],
        )

    monkeypatch.setattr(api.code_executor, "execute", mock_execute)

    response = client.post(
        "/execution/execute",
        json={"code": "print(1 / 0)"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "error"

    saved_result = storage.get_result("workflow-error-001")

    assert saved_result is not None
    assert saved_result["status"] == "error"
    assert "ZeroDivisionError" in saved_result["stderr"]


def test_experiment_appears_in_history(workflow_client, monkeypatch):
    """Executed experiments should appear in the history endpoint."""

    client, storage = workflow_client

    def mock_execute(request):
        return ExecutionResponse(
            execution_id="workflow-history-001",
            status="success",
            stdout="Experiment completed\n",
            exit_code=0,
            execution_time_ms=150,
        )

    monkeypatch.setattr(api.code_executor, "execute", mock_execute)

    execution_response = client.post(
        "/execution/execute",
        json={"code": "print('Experiment completed')"},
    )

    assert execution_response.status_code == 200

    history_response = client.get("/execution/history")

    assert history_response.status_code == 200

    execution_ids = [
        item["execution_id"]
        for item in history_response.json()
    ]

    assert "workflow-history-001" in execution_ids


def test_execution_can_be_retrieved_by_id(workflow_client, monkeypatch):
    """An execution should be retrievable through its API endpoint."""

    client, storage = workflow_client

    def mock_execute(request):
        return ExecutionResponse(
            execution_id="workflow-detail-001",
            status="success",
            stdout="Experiment result: 42\n",
            exit_code=0,
            execution_time_ms=120,
        )

    monkeypatch.setattr(api.code_executor, "execute", mock_execute)

    client.post(
        "/execution/execute",
        json={"code": "print(42)"},
    )

    response = client.get("/execution/workflow-detail-001")

    assert response.status_code == 200
    assert response.json()["execution_id"] == "workflow-detail-001"
    assert response.json()["stdout"] == "Experiment result: 42\n"
