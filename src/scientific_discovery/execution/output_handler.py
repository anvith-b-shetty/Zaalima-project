
"""
Output Handler for the Code Execution Engine.

Processes captured stdout and stderr, classifies errors,
and generates actionable execution feedback.
"""

from .model import ExecutionResponse


class OutputHandler:
    """Format and classify Docker execution results."""

    @staticmethod
    def decode_output(data: bytes) -> str:
        """Convert captured bytes into readable text."""
        return data.decode("utf-8", errors="replace")

    @staticmethod
    def classify_error(
        stderr: str,
        exit_code: int | None,
        timed_out: bool,
        output_limit_reached: bool,
    ) -> tuple[str | None, str | None, list[str]]:
        """Identify an error and provide useful feedback."""

        if timed_out:
            return (
                "timeout",
                "Python execution exceeded the allowed time limit.",
                [
                    "Reduce the complexity of the submitted code.",
                    "Check for infinite loops.",
                    "Increase the timeout within the configured limit.",
                ],
            )

        if output_limit_reached:
            return (
                "output_limit",
                "Execution output exceeded the maximum allowed size.",
                [
                    "Reduce the amount of printed output.",
                    "Print only the required results.",
                ],
            )

        if exit_code == 0:
            return None, None, []

        error_type = "runtime_error"
        message = "Python code execution failed."
        suggestions = [
            "Review the Python error details in stderr.",
            "Check the submitted code for runtime errors.",
        ]

        error_signatures = {
            "SyntaxError": (
                "syntax_error",
                "Check the Python syntax, indentation, and punctuation.",
            ),
            "IndentationError": (
                "indentation_error",
                "Check the indentation of the submitted code.",
            ),
            "NameError": (
                "name_error",
                "Check whether all variables and functions are defined.",
            ),
            "TypeError": (
                "type_error",
                "Check whether the operations use compatible data types.",
            ),
            "ValueError": (
                "value_error",
                "Check whether the supplied values are valid.",
            ),
            "ZeroDivisionError": (
                "zero_division_error",
                "Check that the divisor is not zero.",
            ),
            "IndexError": (
                "index_error",
                "Check that list or sequence indexes are in range.",
            ),
            "KeyError": (
                "key_error",
                "Check that the requested dictionary key exists.",
            ),
            "ImportError": (
                "import_error",
                "Check the imported module and its availability.",
            ),
            "ModuleNotFoundError": (
                "module_not_found",
                "Check whether the required module is available.",
            ),
        }

        for signature, details in error_signatures.items():
            if signature in stderr:
                error_type = details[0]
                suggestions = [details[1]]
                break

        return error_type, message, suggestions

    def build_response(
        self,
        stdout: bytes,
        stderr: bytes,
        exit_code: int | None,
        execution_time_ms: int,
        timed_out: bool = False,
        output_limit_reached: bool = False,
        execution_id: str = "",
        started_at=None,
        completed_at=None,
    ) -> ExecutionResponse:
        """Create a structured execution response."""

        stdout_text = self.decode_output(stdout)
        stderr_text = self.decode_output(stderr)

        if timed_out:
            stderr_text += "\nExecution time limit exceeded."

        elif output_limit_reached:
            stderr_text += "\nMaximum output size exceeded."

        if timed_out:
            status = "timeout"
        elif exit_code == 0 and not output_limit_reached:
            status = "success"
        else:
            status = "error"

        error_type, message, suggestions = self.classify_error(
            stderr=stderr_text,
            exit_code=exit_code,
            timed_out=timed_out,
            output_limit_reached=output_limit_reached,
        )

        return ExecutionResponse(
            execution_id=execution_id,
            status=status,
            stdout=stdout_text,
            stderr=stderr_text,
            exit_code=exit_code,
            execution_time_ms=max(0, execution_time_ms),
            started_at=started_at,
            completed_at=completed_at,
            truncated_output=output_limit_reached,
            error_type=error_type,
            message=message,
            suggestions=suggestions,
        )
