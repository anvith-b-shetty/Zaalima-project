
"""
FastAPI interface for the Code Execution Engine.

Supports isolated Python code execution,
automatic SQLite result storage, and execution history.
"""

import uuid

from fastapi import APIRouter, FastAPI, HTTPException, Query

from .executor import CodeExecutor
from .retry_handler import RetryHandler
from .model import ExecutionRequest, ExecutionResponse
from .storage import ExecutionResultStorage


# Initialize the code executor
code_executor = CodeExecutor()

# Initialize retry handler
retry_handler = RetryHandler(
    executor=code_executor,
    max_retries=2,
)

# Initialize SQLite storage
result_storage = ExecutionResultStorage()


# Create API router
router = APIRouter(
    prefix="/execution",
    tags=["Code Execution"],
)


@router.post(
    "/execute",
    response_model=ExecutionResponse,
)
def execute_code(
    request: ExecutionRequest,
    retry_on_timeout: bool = False,
) -> ExecutionResponse:
    """
    Execute submitted Python code,
    store the final result in SQLite,
    and return the execution response.
    """

    # Execute code with optional timeout retry
    result = retry_handler.execute_with_retry(
        request,
        retry_on_error=retry_on_timeout,
    )

    # Ensure every result has a unique execution ID
    if not result.execution_id:
        result.execution_id = str(uuid.uuid4())

    # Save execution result in SQLite
    result_storage.save_result(
        request,
        result,
    )

    return result


@router.get("/history")
def get_execution_history(
    limit: int = Query(
        default=100,
        ge=1,
        le=1000,
    ),
) -> list[dict]:
    """Retrieve recent execution history from SQLite."""

    return result_storage.get_history(limit=limit)


@router.get("/{execution_id}")
def get_execution_result(
    execution_id: str,
) -> dict:
    """Retrieve a specific execution result by its ID."""

    result = result_storage.get_result(execution_id)

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Execution result not found",
        )

    return result


# Create FastAPI application
app = FastAPI(
    title="Scientific Discovery Code Executor",
    description=(
        "API for isolated Python code execution "
        "with persistent SQLite result storage"
    ),
    version="1.2.0",
)


# Register API router
app.include_router(router)


@app.get("/health")
def health_check():
    """Check execution service and storage availability."""

    return {
        "status": "healthy",
        "service": "Code Executor",
        "storage": "SQLite",
    }
