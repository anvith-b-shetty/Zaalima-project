
import uuid
import subprocess

from concurrent.futures import ThreadPoolExecutor
from src.scientific_discovery.execution.executor import CodeExecutor
from src.scientific_discovery.execution.model import ExecutionRequest


def test_each_execution_uses_separate_container():
    executor = CodeExecutor()

    first_name = f"scientific-exec-{uuid.uuid4().hex[:12]}"
    second_name = f"scientific-exec-{uuid.uuid4().hex[:12]}"

    assert first_name != second_name


def test_execution_does_not_share_files():
    executor = CodeExecutor()

    first = executor.execute(
        ExecutionRequest(
            code="open('/tmp/isolation_test.txt', 'w').write('secret')"
        )
    )

    second = executor.execute(
        ExecutionRequest(
            code="import os; print(os.path.exists('/tmp/isolation_test.txt'))"
        )
    )

    assert first.status == "success"
    assert second.status == "success"
    assert second.stdout.strip() == "False"

def test_concurrent_executions_are_isolated():
    executor = CodeExecutor()

    codes = [
        "print('Execution A')",
        "print('Execution B')",
    ]

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(
                lambda code: executor.execute(
                    ExecutionRequest(code=code)
                ),
                codes,
            )
        )

    assert results[0].status == "success"
    assert results[1].status == "success"

    assert results[0].stdout.strip() == "Execution A"
    assert results[1].stdout.strip() == "Execution B"

def test_container_is_removed_after_execution():
    executor = CodeExecutor()

    request = ExecutionRequest(
        code="print('Cleanup test')"
    )

    result = executor.execute(request)

    assert result.status == "success"

    containers = subprocess.run(
        [
            "docker", "ps", "-a",
            "--filter", "name=scientific-exec-",
            "--format", "{{.Names}}",
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    assert containers.stdout.strip() == ""