
"""
FastAPI interface for the Code Execution Engine.
"""

from fastapi import APIRouter, FastAPI

from .executor import CodeExecutor
from .retry_handler import RetryHandler
from .model import ExecutionRequest, ExecutionResponse


# Initialize the executor and retry handler
code_executor = CodeExecutor()
retry_handler = RetryHandler(
    executor=code_executor,
    max_retries=2,
)

# Create the API router
router = APIRouter(
    prefix="/execution",
    tags=["Code Execution"]
)


@router.post(
    "/execute",
    response_model=ExecutionResponse
)
def execute_code(
    request: ExecutionRequest,
    retry_on_timeout: bool = False,
) -> ExecutionResponse:
    """Execute submitted Python code with optional timeout retry."""

    return retry_handler.execute_with_retry(
        request,
        retry_on_error=retry_on_timeout,
    )


# Create the FastAPI application
app = FastAPI(
    title="Scientific Discovery Code Executor",
    description="API for isolated Python code execution",
    version="1.1.0"
)


# Register the execution router
app.include_router(router)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "Code Executor"
    }
