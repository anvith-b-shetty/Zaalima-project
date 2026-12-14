
"""
Docker-based Code Execution Engine.

Executes validated Python code inside a restricted Docker
container and returns structured experiment results with
actionable error feedback.
"""

import subprocess
import threading
import time
import uuid

from datetime import datetime, timezone

from .config import (
    DOCKER_IMAGE,
    DOCKER_NETWORK_MODE,
    DOCKER_MEMORY_LIMIT,
    DOCKER_CPU_LIMIT,
    DOCKER_PIDS_LIMIT,
    DOCKER_READ_ONLY,
    DOCKER_TMPFS_SIZE,
    MAX_OUTPUT_SIZE_BYTES,
)

from .model import ExecutionRequest, ExecutionResponse
from .output_handler import OutputHandler


class CodeExecutor:
    """Execute Python code inside an isolated Docker container."""

    def __init__(self, image: str = DOCKER_IMAGE):
        self.image = image
        self.output_handler = OutputHandler()

    @staticmethod
    def _classify_docker_error(
        error_message: str,
    ) -> tuple[str, str, list[str]]:
        """Classify Docker errors and provide corrective suggestions."""

        error = error_message.lower()

        if (
            "cannot connect to the docker daemon" in error
            or "is the docker daemon running" in error
            or "error during connect" in error
        ):
            return (
                "docker_unavailable",
                "Docker engine is unavailable.",
                [
                    "Start Docker Desktop.",
                    "Wait until the Docker engine is running.",
                    "Retry the execution.",
                ],
            )

        if (
            "image" in error
            and (
                "not found" in error
                or "pull access denied" in error
                or "manifest unknown" in error
            )
        ):
            return (
                "docker_image_error",
                "The required Docker image could not be found or downloaded.",
                [
                    "Check the configured Docker image name.",
                    "Pull the required image using Docker.",
                    "Check Docker registry access.",
                ],
            )

        return (
            "docker_error",
            "Docker could not start the execution container.",
            [
                "Check that Docker Desktop is running.",
                "Review the Docker error details.",
                "Verify that the configured Docker image is available.",
            ],
        )

    def _build_docker_error_response(
        self,
        execution_id: str,
        error_message: str,
        started_at: float,
        started_timestamp: datetime,
    ) -> ExecutionResponse:
        """Build a structured response for Docker infrastructure errors."""

        completed_timestamp = datetime.now(timezone.utc)

        error_type, message, suggestions = (
            self._classify_docker_error(error_message)
        )

        return ExecutionResponse(
            execution_id=execution_id,
            status="error",
            stderr=error_message,
            execution_time_ms=max(
                0,
                int((time.perf_counter() - started_at) * 1000),
            ),
            started_at=started_timestamp,
            completed_at=completed_timestamp,
            error_type=error_type,
            message=message,
            suggestions=suggestions,
        )

    @staticmethod
    def _is_docker_startup_error(stderr: str) -> bool:
        """Identify Docker infrastructure errors, not Python errors."""

        error = stderr.lower()

        docker_signatures = (
            "cannot connect to the docker daemon",
            "is the docker daemon running",
            "error during connect",
            "pull access denied",
            "manifest unknown",
            "unable to find image",
            "no such image",
            "error response from daemon",
            "failed to create shim task",
            "failed to start container",
        )

        return any(signature in error for signature in docker_signatures)

    def _stop_container(self, container_name: str) -> None:
        """Stop a running container."""

        try:
            subprocess.run(
                ["docker", "kill", container_name],
                capture_output=True,
                timeout=5,
                check=False,
            )
        except (subprocess.TimeoutExpired, OSError):
            pass

    def _remove_container(self, container_name: str) -> None:
        """Remove the container after execution."""

        try:
            subprocess.run(
                ["docker", "rm", "-f", container_name],
                capture_output=True,
                timeout=5,
                check=False,
            )
        except (subprocess.TimeoutExpired, OSError):
            pass

    def execute(
        self,
        request: ExecutionRequest,
    ) -> ExecutionResponse:
        """Execute validated Python code and return structured results."""

        execution_id = str(uuid.uuid4())

        container_name = (
            f"scientific-exec-{execution_id[:12]}"
        )

        started_at = time.perf_counter()
        started_timestamp = datetime.now(timezone.utc)

        command = [
            "docker",
            "run",
            "--interactive",
            "--name",
            container_name,
            "--network",
            DOCKER_NETWORK_MODE,
            "--memory",
            DOCKER_MEMORY_LIMIT,
            "--memory-swap",
            DOCKER_MEMORY_LIMIT,
            "--cpus",
            DOCKER_CPU_LIMIT,
            "--pids-limit",
            str(DOCKER_PIDS_LIMIT),
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges:true",
            "--user",
            "1000:1000",
            "--workdir",
            "/tmp",
            "--tmpfs",
            f"/tmp:rw,noexec,nosuid,nodev,size={DOCKER_TMPFS_SIZE},mode=1777",
            "--env",
            "PYTHONDONTWRITEBYTECODE=1",
        ]

        if DOCKER_READ_ONLY:
            command.append("--read-only")

        command.extend([
            self.image,
            "python",
            "-I",
            "-B",
            "-",
        ])

        try:
            process = subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                bufsize=0,
            )

        except FileNotFoundError:
            return self._build_docker_error_response(
                execution_id=execution_id,
                error_message="Docker CLI was not found on this system.",
                started_at=started_at,
                started_timestamp=started_timestamp,
            )

        except OSError as exc:
            return self._build_docker_error_response(
                execution_id=execution_id,
                error_message=f"Could not start Docker: {exc}",
                started_at=started_at,
                started_timestamp=started_timestamp,
            )

        buffers = {
            "stdout": bytearray(),
            "stderr": bytearray(),
        }

        total_output = 0
        output_lock = threading.Lock()

        output_limit_reached = threading.Event()
        kill_started = threading.Event()
        kill_lock = threading.Lock()

        execution_timed_out = False

        def stop_once():
            """Stop the container only once."""

            with kill_lock:
                if kill_started.is_set():
                    return

                kill_started.set()

            self._stop_container(container_name)

        def read_stream(stream, key):
            """Read output without storing unlimited data."""

            nonlocal total_output

            while True:
                chunk = stream.read(4096)

                if not chunk:
                    break

                should_stop = False

                with output_lock:
                    remaining = MAX_OUTPUT_SIZE_BYTES - total_output
                    keep_size = min(len(chunk), max(remaining, 0))

                    if keep_size:
                        buffers[key].extend(chunk[:keep_size])
                        total_output += keep_size

                    if len(chunk) > keep_size:
                        output_limit_reached.set()
                        should_stop = True

                if should_stop:
                    stop_once()

        stdout_thread = threading.Thread(
            target=read_stream,
            args=(process.stdout, "stdout"),
            daemon=True,
        )

        stderr_thread = threading.Thread(
            target=read_stream,
            args=(process.stderr, "stderr"),
            daemon=True,
        )

        stdout_thread.start()
        stderr_thread.start()

        try:
            # Submit Python code through standard input.
            process.stdin.write(request.code.encode("utf-8"))
            process.stdin.close()

        except (BrokenPipeError, OSError):
            pass

        try:
            process.wait(timeout=request.timeout_seconds)

        except subprocess.TimeoutExpired:
            execution_timed_out = True
            stop_once()

            try:
                process.wait(timeout=5)

            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

        finally:
            if process.stdin and not process.stdin.closed:
                process.stdin.close()

            stdout_thread.join(timeout=5)
            stderr_thread.join(timeout=5)

            self._remove_container(container_name)

        completed_timestamp = datetime.now(timezone.utc)

        execution_time_ms = int(
            (time.perf_counter() - started_at) * 1000
        )

        stdout_bytes = bytes(buffers["stdout"])
        stderr_bytes = bytes(buffers["stderr"])

        stderr_text = self.output_handler.decode_output(
            stderr_bytes
        )

        # Detect Docker infrastructure failures separately
        # from ordinary Python runtime errors.
        if (
            not execution_timed_out
            and process.returncode != 0
            and self._is_docker_startup_error(stderr_text)
        ):
            error_type, message, suggestions = (
                self._classify_docker_error(stderr_text)
            )

            return ExecutionResponse(
                execution_id=execution_id,
                status="error",
                stdout=self.output_handler.decode_output(stdout_bytes),
                stderr=stderr_text,
                exit_code=process.returncode,
                execution_time_ms=max(0, execution_time_ms),
                started_at=started_timestamp,
                completed_at=completed_timestamp,
                error_type=error_type,
                message=message,
                suggestions=suggestions,
            )

        return self.output_handler.build_response(
            stdout=stdout_bytes,
            stderr=stderr_bytes,
            exit_code=process.returncode,
            execution_time_ms=execution_time_ms,
            timed_out=execution_timed_out,
            output_limit_reached=output_limit_reached.is_set(),
            execution_id=execution_id,
            started_at=started_timestamp,
            completed_at=completed_timestamp,
        )
