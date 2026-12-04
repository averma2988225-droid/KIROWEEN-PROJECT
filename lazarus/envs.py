"""Time-machine environments: rebuild a repo's original-era Python + packages with uv."""
from __future__ import annotations
import shutil
import subprocess
import sys
import platform
from pathlib import Path


class EnvError(RuntimeError):
    pass


def _uv() -> list:
    exe = shutil.which("uv")
    return [exe] if exe else [sys.executable, "-m", "uv"]


def run(cmd, cwd=None, timeout=600):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def to_cutoff(as_of: str) -> str:
    """'2020-01-01' -> '2020-01-01T00:00:00Z' (uv --exclude-newer format)."""
    return f"{as_of}T00:00:00Z" if len(as_of) == 10 else as_of


def make_env(dest, python: str, exclude_newer: str | None = None, packages=(), requirements=None, timeout=900) -> Path:
    """Create a venv with `python`; install packages as they existed at `exclude_newer`."""
    uv, dest = _uv(), Path(dest)
    rc, _, err = run(uv + ["python", "install", python], timeout=timeout)
    if rc:
        raise EnvError(f"could not install Python {python}: {err.strip()[-300:]}")
    rc, _, err = run(uv + ["venv", "-q", "--python", python, str(dest)], timeout=timeout)
    if rc:
        raise EnvError(f"could not create Python {python} env: {err.strip()[-300:]}")
    py = dest / (Path("Scripts") / "python.exe" if platform.system() == "Windows" else Path("bin") / "python")
    if not py.exists():
        raise EnvError(f"created environment has no interpreter at {py}")
    cmd = uv + ["pip", "install", "-q", "--python", str(py)]
    if exclude_newer:
        cmd += ["--exclude-newer", to_cutoff(exclude_newer)]
    if requirements:
        cmd += ["-r", str(requirements)]
    cmd += list(packages)
    if requirements or packages:
        rc, _, err = run(cmd, timeout=timeout)
        if rc:
            raise EnvError(f"install failed in Python {python} env: {err.strip()[-400:]}")
    return py


def freeze(py) -> dict:
    rc, out, _ = run(_uv() + ["pip", "freeze", "--python", str(py)])
    pk = {}
    for ln in out.splitlines():
        if "==" in ln:
            n, v = ln.split("==", 1)
            pk[n.strip()] = v.strip()
    return pk


def metadata(py, method="uv", as_of=None) -> dict:
    """Return reproducibility metadata without executing repository code."""
    rc, out, err = run([str(py), "--version"])
    if rc:
        raise EnvError(f"could not inspect interpreter {py}: {err.strip()[-200:]}")
    return {
        "method": method,
        "python": out.strip(),
        "platform": platform.platform(),
        "architecture": platform.machine(),
        "as_of": as_of,
    }
