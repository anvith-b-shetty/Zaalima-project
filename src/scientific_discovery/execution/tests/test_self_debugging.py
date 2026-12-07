
from unittest.mock import Mock

from src.scientific_discovery.execution.model import (
    ExecutionRequest,
    ExecutionResponse,
)


def test_corrected_code_can_be_executed_after_error():
    executor = Mock()

    executor.execute.side_effect = [
        ExecutionResponse(
            status="error",
            stderr="ZeroDivisionError",
            exit_code=1,
        ),
        ExecutionResponse(
            status="success",
            stdout="10",
            exit_code=0,
        ),
    ]

    # First execution: faulty code
    first_result = executor.execute(
        ExecutionRequest(code="print(10 / 0)")
    )

    assert first_result.status == "error"

    # Simulate the AI agent submitting corrected code
    corrected_result = executor.execute(
        ExecutionRequest(code="print(5 + 5)")
    )

    assert corrected_result.status == "success"
    assert corrected_result.stdout == "10"
    assert executor.execute.call_count == 2
