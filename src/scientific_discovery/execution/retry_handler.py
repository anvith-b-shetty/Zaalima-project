
from .executor import CodeExecutor
from .model import ExecutionRequest, ExecutionResponse


class RetryHandler:
    """Manage controlled retries of Python code execution."""

    def __init__(
        self,
        executor: CodeExecutor | None = None,
        max_retries: int = 2,
    ):
        if max_retries < 0:
            raise ValueError("max_retries cannot be negative")

        self.executor = executor or CodeExecutor()
        self.max_retries = max_retries

    def execute_with_retry(
        self,
        request: ExecutionRequest,
        retry_on_error: bool = False,
    ) -> ExecutionResponse:
        """Execute code and optionally retry failed executions."""

        result = self.executor.execute(request)

        if not retry_on_error:
            return result

        for _ in range(self.max_retries):
            # Do not retry invalid or unsuccessful execution types
            # automatically without an updated request.
            if result.status != "timeout":
                break

            result = self.executor.execute(request)

        return result
