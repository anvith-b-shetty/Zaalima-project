
"""
FastAPI interface for the Code Execution Engine.

Supports isolated Python execution, SQLite result storage,
execution history, searching, filtering, and statistics.
"""

import uuid

from fastapi import APIRouter, FastAPI, HTTPException, Query

from .executor import CodeExecutor
from .retry_handler import RetryHandler
from .model import ExecutionRequest, ExecutionResponse
from .storage import ExecutionResultStorage


# Initialize execution components
code_executor = CodeExecutor()

retry_handler = RetryHandler(
    executor=code_executor,
    max_retries=2,
)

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
    """Execute code, store its result, and return the response."""

    result = retry_handler.execute_with_retry(
        request,
        retry_on_error=retry_on_timeout,
    )

    if not result.execution_id:
        result.execution_id = str(uuid.uuid4())

    result_storage.save_result(request, result)

    return result


@router.get("/history")
def get_execution_history(
    limit: int = Query(default=100, ge=1, le=1000),
) -> list[dict]:
    """Retrieve recent execution history."""
    return result_storage.get_history(limit=limit)


@router.get("/history/status/{status}")
def get_history_by_status(
    status: str,
    limit: int = Query(default=100, ge=1, le=1000),
) -> list[dict]:
    """Retrieve execution history filtered by status."""

    try:
        return result_storage.get_history_by_status(
            status=status,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


@router.get("/history/search")
def search_execution_history(
    search_term: str = Query(min_length=1),
    limit: int = Query(default=100, ge=1, le=1000),
) -> list[dict]:
    """Search execution history by code or output."""

    try:
        return result_storage.search_history(
            search_term=search_term,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


@router.get("/history/date-range")
def get_history_by_date_range(
    start_date: str,
    end_date: str,
    limit: int = Query(default=100, ge=1, le=1000),
) -> list[dict]:
    """Retrieve execution history within an inclusive date range."""

    try:
        return result_storage.get_history_by_date_range(
            start_date=start_date,
            end_date=end_date,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


@router.get("/history/statistics")
def get_history_statistics() -> dict:
    """Return execution history statistics."""
    return result_storage.get_history_statistics()


@router.get("/{execution_id}")
def get_execution_result(
    execution_id: str,
) -> dict:
    """Retrieve one execution result by its ID."""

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
        "API for isolated Python execution with "
        "persistent SQLite storage and experiment history tracking"
    ),
    version="1.3.0",
)


app.include_router(router)


@app.get("/health")
def health_check():
    """Check execution service and storage availability."""

    return {
        "status": "healthy",
        "service": "Code Executor",
        "storage": "SQLite",
    }
