"""Execution policy for repository code.

The process runner is suitable only for trusted local fixtures. Remote targets must
opt into an externally enforced sandbox; Python monkeypatches are not a boundary.
"""
from __future__ import annotations

import shutil


class SandboxError(RuntimeError):
    pass


def validate(mode: str, remote: bool = False) -> None:
    if mode not in {"process", "docker"}:
        raise SandboxError(f"unknown sandbox mode: {mode}")
    if remote and mode != "docker":
        raise SandboxError("remote repositories require --sandbox docker")
    if mode == "docker" and not shutil.which("docker"):
        raise SandboxError("Docker sandbox is required but docker was not found")

