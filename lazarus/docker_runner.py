"""Disposable Docker execution for Lazarus probe drivers."""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import tempfile
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path


class DockerError(RuntimeError):
    pass


BUILD_TIMEOUT = 1800


@dataclass
class DockerEnvironment:
    image: str
    python: str
    requirements: Path | None
    packages: tuple[str, ...]
    exclude_newer: str | None


def _docker() -> str:
    docker = shutil.which("docker")
    if not docker:
        raise DockerError("Docker CLI was not found")
    try:
        subprocess.run([docker, "info"], check=True, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError) as exc:
        raise DockerError("Docker daemon is unavailable") from exc
    return docker


def build_environment(python: str, requirements: Path | None = None, packages=(), exclude_newer: str | None = None) -> DockerEnvironment:
    docker = _docker()
    image = f"lazarus-{hashlib.sha256(f'{python}|{exclude_newer}|{packages}'.encode()).hexdigest()[:16]}"
    with tempfile.TemporaryDirectory(prefix="lz_docker_build_") as context:
        context_path = Path(context)
        req_path = context_path / "requirements.txt"
        lines = []
        if requirements and requirements.exists():
            lines.extend(requirements.read_text().splitlines())
        lines.extend(packages)
        req_path.write_text("\n".join(lines) + ("\n" if lines else ""))
        cutoff = exclude_newer or ""
        dockerfile = context_path / "Dockerfile"
        dockerfile.write_text(
            f"FROM python:{python}-slim\n"
            "RUN python -m pip install --no-cache-dir uv\n"
            "COPY requirements.txt /tmp/requirements.txt\n"
            f"RUN if [ -s /tmp/requirements.txt ]; then if [ -n '{cutoff}' ]; then uv pip install --system --exclude-newer '{cutoff}T00:00:00Z' -r /tmp/requirements.txt; else uv pip install --system -r /tmp/requirements.txt; fi; fi\n"
            "RUN useradd --uid 65532 --no-create-home --shell /usr/sbin/nologin lazarus\n"
        )
        try:
            result = subprocess.run([docker, "build", "--tag", image, "--force-rm", str(context_path)],
                                    capture_output=True, text=True, timeout=BUILD_TIMEOUT)
        except subprocess.TimeoutExpired as exc:
            subprocess.run([docker, "image", "rm", "--force", image], capture_output=True, text=True, timeout=20)
            raise DockerError(f"Docker image build timed out after {BUILD_TIMEOUT}s") from exc
        if result.returncode:
            raise DockerError(f"Docker image build failed: {result.stderr[-800:]}")
    return DockerEnvironment(image, python, requirements, tuple(packages), exclude_newer)


def run_container(environment: DockerEnvironment, source: Path, command: list[str], timeout: int = 300, driver: Path | None = None, extra_mounts=()) -> subprocess.CompletedProcess:
    docker = _docker()
    name = f"lazarus-{uuid.uuid4().hex[:12]}"
    source = source.resolve()
    args = [
        docker, "run", "--name", name, "--rm", "--network", "none", "--read-only",
        "--mount", f"type=bind,source={source},target=/workspace,readonly",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m", "--user", "65532:65532",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
        "--pids-limit", "64", "--memory", "512m", "--cpus", "1", environment.image,
        *command,
    ]
    if driver:
        image_index = args.index(environment.image)
        args[image_index:image_index] = ["--mount", f"type=bind,source={driver.resolve()},target=/opt/lazarus/driver.py,readonly"]
    for source_path, target in extra_mounts:
        image_index = args.index(environment.image)
        args[image_index:image_index] = ["--mount", f"type=bind,source={Path(source_path).resolve()},target={target},readonly"]
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        subprocess.run([docker, "rm", "--force", name], capture_output=True, text=True, timeout=20)
        raise DockerError(f"Docker container timed out after {timeout}s") from exc
    finally:
        subprocess.run([docker, "rm", "--force", name], capture_output=True, text=True, timeout=20)


def remove_environment(environment: DockerEnvironment) -> None:
    docker = _docker()
    subprocess.run([docker, "image", "rm", "--force", environment.image], capture_output=True, text=True, timeout=60)


@contextmanager
def managed_environment(*args, **kwargs):
    environment = build_environment(*args, **kwargs)
    try:
        yield environment
    finally:
        try:
            remove_environment(environment)
        except DockerError:
            pass
