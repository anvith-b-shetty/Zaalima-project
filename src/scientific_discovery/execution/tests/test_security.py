
import subprocess


def test_docker_network_is_disabled():
    result = subprocess.run(
        [
            "docker", "run", "--rm",
            "--network", "none",
            "python:3.12-slim",
            "python", "-c",
            "import socket; "
            "s = socket.socket(); "
            "s.settimeout(2); "
            "print(s.connect_ex(('1.1.1.1', 80)))"
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    # Connection should fail because networking is disabled.
    assert result.stdout.strip() != "0"


def test_docker_root_filesystem_is_read_only():
    result = subprocess.run(
        [
            "docker", "run", "--rm",
            "--read-only",
            "python:3.12-slim",
            "python", "-c",
            "from pathlib import Path; "
            "Path('/security_test.txt').write_text('test')"
        ],
        capture_output=True,
        text=True,
    )

    assert result.returncode != 0
    assert "Read-only file system" in result.stderr

def test_container_cannot_gain_privileges():
    result = subprocess.run(
        [
            "docker", "run", "--rm",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges:true",
            "python:3.12-slim",
            "python", "-c",
            "s=open('/proc/self/status').read().splitlines(); "
            "print(next(x.split()[1] for x in s if x.startswith('NoNewPrivs:'))); "
            "print(next(x.split()[1] for x in s if x.startswith('CapEff:')))"
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    values = result.stdout.strip().splitlines()

    assert values[0] == "1"
    assert int(values[1], 16) == 0
