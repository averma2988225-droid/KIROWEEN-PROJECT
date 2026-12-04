"""Execution policy for repository code.

The process runner is suitable only for trusted local fixtures. Remote targets must
opt into an externally enforced sandbox; Python monkeypatches are not a boundary.
"""
from __future__ import annotations

import shutil
import subprocess


class SandboxError(RuntimeError):
    pass


def validate(mode: str, remote: bool = False) -> None:
    if mode not in {"process", "docker"}:
        raise SandboxError(f"unknown sandbox mode: {mode}")
    if remote and mode != "docker":
        raise SandboxError("remote repositories require --sandbox docker")
    if mode == "docker":
        if not shutil.which("docker"):
            raise SandboxError("Docker sandbox is required but docker was not found")
        try:
            subprocess.run(["docker", "info"], check=True, capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.SubprocessError) as exc:
            raise SandboxError("Docker sandbox is required but the Docker daemon is unavailable") from exc

