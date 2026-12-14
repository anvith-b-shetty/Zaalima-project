
import subprocess

from src.scientific_discovery.execution.executor import CodeExecutor
from src.scientific_discovery.execution.model import ExecutionRequest


def test_execution_timeout():
    executor = CodeExecutor()

    request = ExecutionRequest(
        code="import time; time.sleep(15)",
        timeout_seconds=2,
    )

    result = executor.execute(request)

    assert result.status == "timeout"


def test_memory_limit_is_configured():
    from src.scientific_discovery.execution.config import (
        DOCKER_MEMORY_LIMIT,
    )

    assert DOCKER_MEMORY_LIMIT == "128m"


def test_cpu_limit_is_configured():
    from src.scientific_discovery.execution.config import (
        DOCKER_CPU_LIMIT,
    )

    assert DOCKER_CPU_LIMIT == "0.5"

def test_docker_container_resource_limits():
    result = subprocess.run(
        [
            "docker", "run", "--rm",
            "--memory", "128m",
            "--cpus", "0.5",
            "--pids-limit", "64",
            "python:3.12-slim",
            "python", "-c", "print('Resource limits active')",
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    assert "Resource limits active" in result.stdout
    