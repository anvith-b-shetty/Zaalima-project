
from src.scientific_discovery.execution.executor import CodeExecutor


def test_docker_daemon_error():
    error_type, message, suggestions = (
        CodeExecutor._classify_docker_error(
            "Cannot connect to the Docker daemon"
        )
    )

    assert error_type == "docker_unavailable"
    assert "Docker engine" in message
    assert len(suggestions) >= 2


def test_docker_image_not_found():
    error_type, message, suggestions = (
        CodeExecutor._classify_docker_error(
            "Image python:3.12-slim not found"
        )
    )

    assert error_type == "docker_image_error"
    assert "image" in message.lower()
    assert len(suggestions) >= 2


def test_docker_generic_error():
    error_type, message, suggestions = (
        CodeExecutor._classify_docker_error(
            "Docker container creation failed"
        )
    )

    assert error_type == "docker_error"
    assert "container" in message.lower()
    assert len(suggestions) >= 2


def test_detect_docker_daemon_failure():
    assert CodeExecutor._is_docker_startup_error(
        "Cannot connect to the Docker daemon"
    )


def test_detect_missing_image():
    assert CodeExecutor._is_docker_startup_error(
        "Unable to find image python:3.12-slim"
    )


def test_python_runtime_error_is_not_docker_error():
    assert not CodeExecutor._is_docker_startup_error(
        "ZeroDivisionError: division by zero"
    )
