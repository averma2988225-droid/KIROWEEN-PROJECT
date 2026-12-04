import pytest

from lazarus.sandbox import SandboxError, validate
from lazarus.oracle import run_driver


def test_remote_process_execution_is_rejected():
    with pytest.raises(SandboxError, match="require --sandbox docker"):
        validate("process", remote=True)


def test_unknown_sandbox_is_rejected():
    with pytest.raises(SandboxError, match="unknown sandbox"):
        validate("unknown", remote=False)


def test_docker_mode_never_falls_back_to_host_process(tmp_path):
    with pytest.raises(SandboxError, match="refusing unsafe fallback"):
        run_driver("python", tmp_path, sandbox="docker")
