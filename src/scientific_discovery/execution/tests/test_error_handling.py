
from src.scientific_discovery.execution.output_handler import OutputHandler


def test_syntax_error_feedback():
    handler = OutputHandler()

    result = handler.build_response(
        stdout=b"",
        stderr=b"SyntaxError: invalid syntax",
        exit_code=1,
        execution_time_ms=50,
    )

    assert result.status == "error"
    assert result.error_type == "syntax_error"
    assert result.message is not None
    assert len(result.suggestions) > 0


def test_name_error_feedback():
    handler = OutputHandler()

    result = handler.build_response(
        stdout=b"",
        stderr=b"NameError: name 'x' is not defined",
        exit_code=1,
        execution_time_ms=50,
    )

    assert result.error_type == "name_error"
    assert "variables" in result.suggestions[0]


def test_zero_division_error_feedback():
    handler = OutputHandler()

    result = handler.build_response(
        stdout=b"",
        stderr=b"ZeroDivisionError: division by zero",
        exit_code=1,
        execution_time_ms=50,
    )

    assert result.error_type == "zero_division_error"
    assert "zero" in result.suggestions[0]


def test_timeout_feedback():
    handler = OutputHandler()

    result = handler.build_response(
        stdout=b"",
        stderr=b"",
        exit_code=137,
        execution_time_ms=10000,
        timed_out=True,
    )

    assert result.status == "timeout"
    assert result.error_type == "timeout"
    assert len(result.suggestions) > 0


def test_output_limit_feedback():
    handler = OutputHandler()

    result = handler.build_response(
        stdout=b"A" * 100,
        stderr=b"",
        exit_code=137,
        execution_time_ms=100,
        output_limit_reached=True,
    )

    assert result.status == "error"
    assert result.error_type == "output_limit"
    assert result.truncated_output is True
    assert len(result.suggestions) > 0


def test_success_has_no_error_feedback():
    handler = OutputHandler()

    result = handler.build_response(
        stdout=b"30\n",
        stderr=b"",
        exit_code=0,
        execution_time_ms=50,
    )

    assert result.status == "success"
    assert result.error_type is None
    assert result.message is None
    assert result.suggestions == []
