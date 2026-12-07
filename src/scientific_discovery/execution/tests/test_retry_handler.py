
from unittest.mock import Mock

from src.scientific_discovery.execution.retry_handler import RetryHandler
from src.scientific_discovery.execution.model import (
    ExecutionRequest,
    ExecutionResponse,
)


def test_successful_execution_does_not_retry():
    executor = Mock()
    executor.execute.return_value = ExecutionResponse(
        status="success",
        stdout="30",
        exit_code=0,
    )

    handler = RetryHandler(executor=executor)

    result = handler.execute_with_retry(
        ExecutionRequest(code="print(10 + 20)"),
        retry_on_error=True,
    )

    assert result.status == "success"
    assert executor.execute.call_count == 1


def test_timeout_can_be_retried():
    executor = Mock()
    executor.execute.side_effect = [
        ExecutionResponse(status="timeout"),
        ExecutionResponse(status="success", stdout="30", exit_code=0),
    ]

    handler = RetryHandler(executor=executor, max_retries=2)

    result = handler.execute_with_retry(
        ExecutionRequest(code="print(10 + 20)"),
        retry_on_error=True,
    )

    assert result.status == "success"
    assert executor.execute.call_count == 2


def test_runtime_error_is_not_retried():
    executor = Mock()
    executor.execute.return_value = ExecutionResponse(
        status="error",
        stderr="ZeroDivisionError",
        exit_code=1,
    )

    handler = RetryHandler(executor=executor, max_retries=2)

    result = handler.execute_with_retry(
        ExecutionRequest(code="print(1 / 0)"),
        retry_on_error=True,
    )

    assert result.status == "error"
    assert executor.execute.call_count == 1


def test_retry_can_be_disabled():
    executor = Mock()
    executor.execute.return_value = ExecutionResponse(
        status="timeout"
    )

    handler = RetryHandler(executor=executor)

    result = handler.execute_with_retry(
        ExecutionRequest(code="print('test')"),
        retry_on_error=False,
    )

    assert result.status == "timeout"
    assert executor.execute.call_count == 1
 