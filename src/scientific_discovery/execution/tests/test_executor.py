
"""
Unit tests for the Code Executor and Output Handler.
"""

from datetime import timezone

from src.scientific_discovery.execution.output_handler import OutputHandler
from src.scientific_discovery.execution.model import ExecutionRequest
from src.scientific_discovery.execution.executor import CodeExecutor


def test_successful_execution():
    handler = OutputHandler()

    result = handler.build_response(
        stdout=b"30\n",
        stderr=b"",
        exit_code=0,
        execution_time_ms=100,
    )

    assert result.status == "success"
    assert result.stdout == "30\n"
    assert result.stderr == ""
    assert result.exit_code == 0


def test_runtime_error():
    handler = OutputHandler()

    result = handler.build_response(
        stdout=b"",
        stderr=b"ZeroDivisionError",
        exit_code=1,
        execution_time_ms=100,
    )

    assert result.status == "error"
    assert "ZeroDivisionError" in result.stderr
    assert result.exit_code == 1


def test_timeout_handling():
    handler = OutputHandler()

    result = handler.build_response(
        stdout=b"",
        stderr=b"",
        exit_code=137,
        execution_time_ms=10000,
        timed_out=True,
    )

    assert result.status == "timeout"
    assert "Execution time limit exceeded" in result.stderr


def test_output_limit_handling():
    handler = OutputHandler()

    result = handler.build_response(
        stdout=b"A" * 10000,
        stderr=b"",
        exit_code=0,
        execution_time_ms=100,
        output_limit_reached=True,
    )

    assert result.status == "error"
    assert result.truncated_output is True
    assert len(result.stdout.encode("utf-8")) == 10000
    assert "Maximum output size exceeded" in result.stderr


def test_invalid_utf8_output():
    handler = OutputHandler()

    result = handler.build_response(
        stdout=b"Hello\xff",
        stderr=b"",
        exit_code=0,
        execution_time_ms=100,
    )

    assert result.status == "success"
    assert "\ufffd" in result.stdout


def test_negative_execution_time():
    handler = OutputHandler()

    result = handler.build_response(
        stdout=b"",
        stderr=b"",
        exit_code=0,
        execution_time_ms=-10,
    )

    assert result.execution_time_ms == 0


def test_execution_response_has_metadata():
    executor = CodeExecutor()

    result = executor.execute(
        ExecutionRequest(code="print(10 + 20)")
    )

    assert result.execution_id
    assert result.status == "success"
    assert result.started_at is not None
    assert result.completed_at is not None
    assert result.execution_time_ms >= 0


def test_execution_id_is_unique():
    executor = CodeExecutor()

    first = executor.execute(
        ExecutionRequest(code="print('first')")
    )

    second = executor.execute(
        ExecutionRequest(code="print('second')")
    )

    assert first.execution_id != second.execution_id


def test_execution_timestamps_are_utc():
    executor = CodeExecutor()

    result = executor.execute(
        ExecutionRequest(code="print('timestamp test')")
    )

    assert result.started_at.tzinfo == timezone.utc
    assert result.completed_at.tzinfo == timezone.utc
    assert result.completed_at >= result.started_at
